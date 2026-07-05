from __future__ import annotations

from datetime import date
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator


class Modality(str, Enum):
    obligation = "OBLIGATION"
    prohibition = "PROHIBITION"
    permission = "PERMISSION"
    exception = "EXCEPTION"


class Condition(BaseModel):
    attribute: str
    operator: Literal["==", "!=", ">", ">=", "<", "<="]
    value: str | int | float | bool


class FormalRule(BaseModel):
    rule_id: str
    source_citation: str
    raw_text: str
    modality: Modality
    actor: str
    action: str
    conditions: list[Condition] = Field(default_factory=list)
    exceptions: list[Condition | str] = Field(default_factory=list)
    jurisdiction: str = "Demo City"
    effective_date: date | None = None
    mapping_warnings: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def normalized_terms_are_present(self) -> "FormalRule":
        if not self.actor.strip():
            raise ValueError("actor is required")
        if not self.action.strip():
            raise ValueError("action is required")
        return self


class Clause(BaseModel):
    clause_id: str
    citation: str
    text: str


class IngestRequest(BaseModel):
    text: str


class IngestResponse(BaseModel):
    clauses: list[Clause]


class FormalizeRequest(BaseModel):
    clauses: list[Clause]


class FormalizeResponse(BaseModel):
    rules: list[FormalRule]
    warnings: list[str] = Field(default_factory=list)
    used_llm: bool = False


class AnalyzeRequest(BaseModel):
    rules: list[FormalRule]


class ExplainRequest(BaseModel):
    contradiction: dict[str, Any]
    rules: list[FormalRule]


class ExplainResponse(BaseModel):
    explanation: str
    used_llm: bool = False


class ReportResponse(BaseModel):
    report_id: int
    rules: list[FormalRule]
    graph: dict[str, Any]
    contradictions: list[dict[str, Any]]
    redundancies: list[dict[str, Any]]
    gaps: list[dict[str, Any]]
