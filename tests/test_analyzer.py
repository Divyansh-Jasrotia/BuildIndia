from app.analyzer import analyze_rules
from app.models import FormalRule


def rule(rule_id: str, modality: str, conditions: list[dict]) -> FormalRule:
    return FormalRule.model_validate(
        {
            "rule_id": rule_id,
            "source_citation": rule_id,
            "raw_text": rule_id,
            "modality": modality,
            "actor": "building_owner",
            "action": "install_sprinkler_system",
            "conditions": conditions,
            "exceptions": [],
            "jurisdiction": "Demo City",
            "effective_date": None,
        }
    )


def test_analyzer_finds_unsat_contradiction_on_overlap() -> None:
    rules = [
        rule("A", "OBLIGATION", [{"attribute": "building_height_ft", "operator": ">", "value": 75}]),
        rule("B", "PROHIBITION", [{"attribute": "historic_landmark", "operator": "==", "value": True}]),
    ]
    result = analyze_rules(rules)
    assert result["contradictions"]
    assert set(result["contradictions"][0]["unsat_core"]) == {"A", "B"}


def test_analyzer_does_not_conflict_when_conditions_do_not_overlap() -> None:
    rules = [
        rule("A", "OBLIGATION", [{"attribute": "occupancy_type", "operator": "==", "value": "residential"}]),
        rule("B", "PROHIBITION", [{"attribute": "occupancy_type", "operator": "==", "value": "commercial"}]),
    ]
    result = analyze_rules(rules)
    assert result["contradictions"] == []


def test_analyzer_finds_redundant_specific_rule() -> None:
    rules = [
        rule("A", "OBLIGATION", [{"attribute": "building_height_ft", "operator": ">", "value": 50}]),
        rule("B", "OBLIGATION", [{"attribute": "building_height_ft", "operator": ">", "value": 75}]),
    ]
    result = analyze_rules(rules)
    assert result["redundancies"][0]["redundant_rule_id"] == "B"
