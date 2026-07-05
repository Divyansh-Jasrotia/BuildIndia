from __future__ import annotations

import json
import os
import re
from typing import Any

from anthropic import Anthropic
from pydantic import ValidationError

from app.models import Clause, FormalRule, Modality
from app.vocabulary import CONTROLLED_VOCABULARY, vocabulary_warning


EXTRACTION_SYSTEM_PROMPT = """You convert municipal building-code clauses into structured logical rules.
Return ONLY valid JSON matching this schema:
{
  "rule_id": "string",
  "source_citation": "string",
  "raw_text": "string",
  "modality": "OBLIGATION | PROHIBITION | PERMISSION | EXCEPTION",
  "actor": "controlled vocabulary actor",
  "action": "controlled vocabulary action",
  "conditions": [{"attribute": "controlled vocabulary attribute", "operator": "==|!=|>|>=|<|<=", "value": "string, number, or boolean"}],
  "exceptions": [],
  "jurisdiction": "string",
  "effective_date": null,
  "mapping_warnings": ["strings for uncertain mappings"]
}
Never invent legal advice. If a term does not map cleanly, choose the nearest controlled term and add a mapping warning."""


EXPLANATION_SYSTEM_PROMPT = """Explain a formal contradiction in plain English.
Use only the supplied clauses and citations. Do not provide legal advice or claim the law is invalid.
Explain that the conflict is among the structured rules as encoded."""


def _client() -> Anthropic | None:
    if not os.getenv("ANTHROPIC_API_KEY"):
        return None
    return Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])


def _model() -> str:
    return os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-6")


def formalize_clause(clause: Clause) -> tuple[FormalRule, bool, list[str]]:
    client = _client()
    if client is None:
        rule = fallback_formalize(clause)
        return rule, False, ["ANTHROPIC_API_KEY is not set; used deterministic demo formalizer."]

    prompt = (
        f"Controlled vocabulary:\n{json.dumps(CONTROLLED_VOCABULARY, indent=2)}\n\n"
        f"Clause id: {clause.clause_id}\nCitation: {clause.citation}\nText: {clause.text}"
    )
    last_error = ""
    for attempt in range(2):
        user_prompt = prompt if not last_error else f"{prompt}\n\nPrevious validation error: {last_error}"
        message = client.messages.create(
            model=_model(),
            max_tokens=1200,
            temperature=0,
            system=EXTRACTION_SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_prompt}],
        )
        raw = "".join(block.text for block in message.content if getattr(block, "type", "") == "text")
        try:
            data = json.loads(_extract_json(raw))
            data["rule_id"] = data.get("rule_id") or clause.clause_id
            rule = FormalRule.model_validate(data)
            warnings = _term_warnings(rule)
            rule.mapping_warnings.extend(warnings)
            return rule, True, warnings
        except (json.JSONDecodeError, ValidationError, ValueError) as exc:
            last_error = str(exc)
    rule = fallback_formalize(clause)
    rule.mapping_warnings.append(f"LLM extraction failed after retry: {last_error}")
    return rule, False, rule.mapping_warnings


def explain_contradiction(contradiction: dict[str, Any], rules: list[FormalRule]) -> tuple[str, bool]:
    client = _client()
    core_ids = set(contradiction.get("unsat_core", []))
    core_rules = [rule for rule in rules if rule.rule_id in core_ids]
    fallback = fallback_explanation(contradiction, core_rules)
    if client is None:
        return fallback, False

    payload = {
        "contradiction": contradiction,
        "clauses": [
            {
                "rule_id": rule.rule_id,
                "citation": rule.source_citation,
                "raw_text": rule.raw_text,
                "modality": rule.modality.value,
            }
            for rule in core_rules
        ],
    }
    message = client.messages.create(
        model=_model(),
        max_tokens=900,
        temperature=0,
        system=EXPLANATION_SYSTEM_PROMPT,
        messages=[{"role": "user", "content": json.dumps(payload, indent=2)}],
    )
    text = "".join(block.text for block in message.content if getattr(block, "type", "") == "text").strip()
    return text or fallback, True


def _extract_json(text: str) -> str:
    fenced = re.search(r"```(?:json)?\s*(.*?)```", text, flags=re.S)
    if fenced:
        return fenced.group(1).strip()
    return text.strip()


def _term_warnings(rule: FormalRule) -> list[str]:
    warnings: list[str] = []
    for kind, term in (("actors", rule.actor), ("actions", rule.action)):
        warning = vocabulary_warning(kind, term)
        if warning:
            warnings.append(warning)
    for condition in rule.conditions:
        if condition.attribute not in CONTROLLED_VOCABULARY["attributes"]:
            warnings.append(f"Unmapped attribute term '{condition.attribute}' is outside the controlled vocabulary.")
    return warnings


def fallback_formalize(clause: Clause) -> FormalRule:
    text = clause.text.lower()
    modality = Modality.permission
    if any(word in text for word in ["must not", "shall not", "prohibited", "may not"]):
        modality = Modality.prohibition
    elif any(word in text for word in ["must", "shall", "required"]):
        modality = Modality.obligation
    elif "except" in text:
        modality = Modality.exception

    actor = "building_owner"
    if "contractor" in text:
        actor = "contractor"
    elif "fire marshal" in text:
        actor = "fire_marshal"
    elif "historic preservation" in text:
        actor = "historic_preservation_board"

    action = "install_sprinkler_system"
    if "alarm" in text:
        action = "maintain_fire_alarm"
    elif "accessible entrance" in text or "accessible" in text:
        action = "provide_accessible_entrance"
    elif "flammable" in text:
        action = "store_flammable_material"
    elif "retrofit plan" in text or "plan" in text:
        action = "submit_retrofit_plan"

    conditions = []
    height = re.search(r"(?:over|greater than|above)\s+(\d+)\s*(?:feet|ft)", text)
    if height:
        conditions.append({"attribute": "building_height_ft", "operator": ">", "value": int(height.group(1))})
    at_least_height = re.search(r"(?:at least|not less than)\s+(\d+)\s*(?:feet|ft)", text)
    if at_least_height:
        conditions.append({"attribute": "building_height_ft", "operator": ">=", "value": int(at_least_height.group(1))})
    area = re.search(r"(?:over|greater than|above)\s+([\d,]+)\s*(?:square feet|sqft)", text)
    if area:
        conditions.append({"attribute": "floor_area_sqft", "operator": ">", "value": int(area.group(1).replace(",", ""))})
    for occupancy in ("residential", "commercial", "assembly"):
        if occupancy in text:
            conditions.append({"attribute": "occupancy_type", "operator": "==", "value": occupancy})
    if "historic landmark" in text or "landmark" in text:
        conditions.append({"attribute": "historic_landmark", "operator": "==", "value": True})
    if "new construction" in text:
        conditions.append({"attribute": "construction_type", "operator": "==", "value": "new"})
    if "renovation" in text:
        conditions.append({"attribute": "construction_type", "operator": "==", "value": "renovation"})
    if "stores flammable" in text or "store flammable" in text:
        conditions.append({"attribute": "stores_flammable_material", "operator": "==", "value": True})

    rule = FormalRule(
        rule_id=clause.clause_id,
        source_citation=f"Municipal Code Sec. {clause.citation}",
        raw_text=clause.text,
        modality=modality,
        actor=actor,
        action=action,
        conditions=conditions,
        exceptions=[],
        jurisdiction="Demo City",
        effective_date=None,
    )
    rule.mapping_warnings.extend(_term_warnings(rule))
    return rule


def fallback_explanation(contradiction: dict[str, Any], core_rules: list[FormalRule]) -> str:
    if len(core_rules) < 2:
        return "The solver found an inconsistency in the encoded rules, but the cited core was incomplete."
    citations = ", ".join(f"{rule.source_citation} ({rule.modality.value})" for rule in core_rules)
    condition_text = contradiction.get("overlap_conditions", "their conditions overlap")
    return (
        f"As encoded, {citations} regulate the same actor/action pair in opposite ways. "
        f"When {condition_text}, one rule requires the action and another prohibits it. "
        "Z3 reports this tracked rule set as UNSAT, so the conflict is mathematical for these structured rules, not a legal conclusion."
    )
