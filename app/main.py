from __future__ import annotations

from pathlib import Path
from io import BytesIO
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pypdf import PdfReader

from app.analyzer import analyze_rules
from app.graph_store import build_graph
from app.ingest import split_clauses
from app.llm import explain_contradiction, formalize_clause
from app.models import (
    AnalyzeRequest,
    ExplainRequest,
    ExplainResponse,
    FormalizeRequest,
    FormalizeResponse,
    IngestResponse,
    ReportResponse,
)
from app.storage import load_report, save_report
from app.vocabulary import CONTROLLED_VOCABULARY


BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "app" / "static"
TEMPLATE_DIR = BASE_DIR / "app" / "templates"
SEED_PATH = BASE_DIR / "seed_data" / "building_codes_demo.txt"

app = FastAPI(
    title="LegalLint",
    description="Formal contradiction detector for laws and regulations.",
    version="0.1.0",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
templates = Jinja2Templates(directory=TEMPLATE_DIR)


@app.get("/")
def index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


@app.get("/seed-data")
def seed_data() -> dict[str, str]:
    return {"text": SEED_PATH.read_text(encoding="utf-8")}


@app.post("/ingest", response_model=IngestResponse)
async def ingest(
    request: Request,
    file: UploadFile | None = File(default=None),
    text: str | None = Form(default=None),
) -> IngestResponse:
    body_text = text
    content_type = request.headers.get("content-type", "")
    if file is not None:
        suffix = Path(file.filename or "").suffix.lower()
        raw = await file.read()
        if suffix == ".pdf":
            body_text = _extract_pdf_text(raw)
        else:
            body_text = raw.decode("utf-8", errors="replace")
    elif "application/json" in content_type:
        payload = await request.json()
        body_text = _coerce_text_payload(payload.get("text", ""))
    elif body_text is None:
        body_text = (await request.body()).decode("utf-8", errors="replace")
    return IngestResponse(clauses=split_clauses(body_text or ""))


@app.post("/formalize", response_model=FormalizeResponse)
def formalize(payload: FormalizeRequest) -> FormalizeResponse:
    rules = []
    warnings = []
    used_llm = False
    for clause in payload.clauses:
        rule, rule_used_llm, rule_warnings = formalize_clause(clause)
        used_llm = used_llm or rule_used_llm
        warnings.extend([f"{rule.rule_id}: {warning}" for warning in rule_warnings])
        rules.append(rule)
    return FormalizeResponse(rules=rules, warnings=warnings, used_llm=used_llm)


@app.post("/analyze")
def analyze(payload: AnalyzeRequest) -> dict[str, Any]:
    _, graph_data = build_graph(payload.rules)
    analysis = analyze_rules(payload.rules)
    report = {
        "rules": [rule.model_dump(mode="json") for rule in payload.rules],
        "graph": graph_data,
        **analysis,
    }
    report_id = save_report(report)
    return {"report_id": report_id, **report}


@app.post("/explain", response_model=ExplainResponse)
def explain(payload: ExplainRequest) -> ExplainResponse:
    explanation, used_llm = explain_contradiction(payload.contradiction, payload.rules)
    return ExplainResponse(explanation=explanation, used_llm=used_llm)


@app.get("/reports/{report_id}", response_model=ReportResponse)
def get_report(report_id: int) -> ReportResponse:
    report = load_report(report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Report not found")
    return ReportResponse(report_id=report_id, **report)


@app.get("/vocabulary")
def vocabulary() -> dict[str, Any]:
    return CONTROLLED_VOCABULARY


def _extract_pdf_text(raw: bytes) -> str:
    try:
        reader = PdfReader(BytesIO(raw))
        return "\n\n".join(page.extract_text() or "" for page in reader.pages)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Could not extract text from PDF: {exc}") from exc


def _coerce_text_payload(value: Any) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, dict) and isinstance(value.get("value"), str):
        return value["value"]
    raise HTTPException(status_code=400, detail="JSON field 'text' must be a string.")
