import pytest
from pydantic import ValidationError

from app.models import FormalRule


def test_formal_rule_schema_accepts_valid_rule() -> None:
    rule = FormalRule.model_validate(
        {
            "rule_id": "R1",
            "source_citation": "Demo 1",
            "raw_text": "Owners must install sprinklers over 75 feet.",
            "modality": "OBLIGATION",
            "actor": "building_owner",
            "action": "install_sprinkler_system",
            "conditions": [{"attribute": "building_height_ft", "operator": ">", "value": 75}],
            "exceptions": [],
            "jurisdiction": "Demo City",
            "effective_date": None,
        }
    )
    assert rule.conditions[0].attribute == "building_height_ft"


def test_formal_rule_schema_rejects_bad_operator() -> None:
    with pytest.raises(ValidationError):
        FormalRule.model_validate(
            {
                "rule_id": "R1",
                "source_citation": "Demo 1",
                "raw_text": "Owners must install sprinklers.",
                "modality": "OBLIGATION",
                "actor": "building_owner",
                "action": "install_sprinkler_system",
                "conditions": [{"attribute": "building_height_ft", "operator": "ABOUT", "value": 75}],
            }
        )
