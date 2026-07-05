# LegalLint

LegalLint is a hackathon MVP for detecting formal contradictions in building-code and municipal regulation clauses. It does not act as a legal chatbot. Instead, it uses an LLM only for two narrow tasks: converting clauses into structured rules and explaining a solver-produced contradiction in plain English.

The core claim is deliberately modest: these structured rules, as encoded, are logically inconsistent.

## Architecture

```text
Browser UI
  | paste/upload text, edit extracted JSON
  v
FastAPI
  | /ingest       heuristic clause splitter
  | /formalize    Anthropic JSON extraction, with validation and retry
  | /analyze      graph build + Z3 checks
  | /explain      Anthropic explanation of the unsat core
  v
SQLite report store

Rule JSON -> networkx graph
Rule JSON -> grouped Z3 solver per actor/action -> contradictions, redundancies, sampled gaps
```

## What It Includes

- FastAPI backend with the requested API endpoints.
- Jinja2 browser UI served by FastAPI.
- Pydantic schema for formalized rules.
- Controlled vocabulary for actors, actions, and attributes.
- networkx knowledge graph serialized for a simple SVG graph view.
- Z3 contradiction checks using tracked assertions and unsat cores.
- Redundancy and sampled gap checks.
- SQLite persistence for reports.
- Anthropic SDK integration, configured by environment variables.
- Deterministic demo fallback when `ANTHROPIC_API_KEY` is absent, surfaced in the UI as a warning.
- Seed building-code demo data with one contradiction, one redundant pair, one gap, and noise rules.
- Unit tests for schema validation, Z3 analysis, and clause splitting.

## Run With Docker

```bash
cp .env.example .env
docker-compose up --build
```

Open `http://localhost:8000`.

To use live LLM extraction and explanations, set:

```bash
ANTHROPIC_API_KEY=your_key_here
ANTHROPIC_MODEL=claude-sonnet-4-6
```

Without a key, the app still runs the included demo through a deterministic formalizer and says so in the UI.

## Run Locally

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
make run
```

On Windows without `make`:

```bash
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000`.

## Demo Flow

1. Click **Load Demo Data**.
2. Click **1. Split Clauses**.
3. Click **2. Extract Rules**.
4. Review or edit the extracted JSON.
5. Click **3. Run Z3**.
6. Point to the contradiction report and the unsat core. That is the mathematical proof for the encoded rules.

## API Endpoints

- `POST /ingest` accepts raw text, JSON `{ "text": "..." }`, form text, or `.txt`/`.pdf` upload and returns clauses.
- `POST /formalize` accepts clauses and returns structured rules plus mapping warnings.
- `POST /analyze` accepts structured rules and returns graph data, contradictions, redundancies, gaps, and a saved report id.
- `POST /explain` accepts one contradiction plus rules and returns a plain-English explanation.
- `GET /reports/{id}` returns a saved report.
- `GET /vocabulary` returns the controlled vocabulary.
- `GET /seed-data` returns the bundled demo text for the UI.

## Tests

```bash
pytest -q
```

## The Honest Hard Part

Natural-language legal text does not automatically become clean logic. The hardest part is normalization: mapping phrases such as "modern sprinkler retrofit" and "automatic sprinkler system" onto the same controlled action. LegalLint makes that step inspectable. The JSON is editable, unmapped or low-confidence terms are surfaced as warnings, and the solver only reasons over the structured rules that are visible to the user.

## Known Limitations

- PDF parsing uses lightweight text extraction and works best on selectable-text PDFs.
- The deterministic fallback formalizer exists only so the demo works without a network key.
- Exception handling is modeled in the schema but not deeply encoded into Z3.
- Gap detection samples plausible vocabulary values instead of proving universal coverage.
- The graph visualization is intentionally simple and local.
- The app does not determine what the law means. It detects conflicts in the formalized representation.

## Future Improvements

- Add robust PDF extraction with citation preservation.
- Add a review queue for low-confidence vocabulary mappings.
- Encode exceptions and parent-rule references more completely.
- Add richer condition domains and jurisdiction/effective-date reasoning.
- Persist graph entities and relationships in normalized SQLite tables.
- Add diffing between human-edited rules and LLM output.
- Add authenticated project workspaces for repeated regulatory review.
