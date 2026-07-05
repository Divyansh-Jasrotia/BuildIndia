from __future__ import annotations

import re

from app.models import Clause


SECTION_RE = re.compile(
    r"(?m)^\s*(?:Section\s+)?(?P<citation>[A-Z]?\d+(?:\.\d+)*(?:\([a-z0-9]+\))?)\s*[-:.)]\s*"
)


def split_clauses(text: str) -> list[Clause]:
    cleaned = text.strip()
    if not cleaned:
        return []

    matches = list(SECTION_RE.finditer(cleaned))
    clauses: list[Clause] = []
    if not matches:
        paragraphs = [p.strip() for p in re.split(r"\n\s*\n", cleaned) if p.strip()]
        return [
            Clause(clause_id=f"C{i + 1}", citation=f"Clause {i + 1}", text=p)
            for i, p in enumerate(paragraphs)
        ]

    for i, match in enumerate(matches):
        start = match.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(cleaned)
        citation = match.group("citation")
        body = cleaned[start:end].strip()
        full_text = f"{citation}: {body}"
        clauses.append(Clause(clause_id=f"C{i + 1}", citation=citation, text=full_text))
    return clauses
