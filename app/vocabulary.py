CONTROLLED_VOCABULARY = {
    "actors": [
        "building_owner",
        "contractor",
        "fire_marshal",
        "historic_preservation_board",
    ],
    "actions": [
        "install_sprinkler_system",
        "maintain_fire_alarm",
        "provide_accessible_entrance",
        "store_flammable_material",
        "submit_retrofit_plan",
    ],
    "attributes": {
        "building_height_ft": {"type": "number", "samples": [45, 60, 80, 120]},
        "occupancy_type": {"type": "enum", "samples": ["residential", "commercial", "assembly"]},
        "historic_landmark": {"type": "boolean", "samples": [True, False]},
        "floor_area_sqft": {"type": "number", "samples": [3000, 8000, 15000]},
        "construction_type": {"type": "enum", "samples": ["new", "renovation", "temporary"]},
        "stores_flammable_material": {"type": "boolean", "samples": [True, False]},
    },
}


def vocabulary_warning(term_kind: str, term: str) -> str | None:
    allowed = CONTROLLED_VOCABULARY.get(term_kind)
    if isinstance(allowed, list) and term not in allowed:
        return f"Unmapped {term_kind[:-1]} term '{term}' is outside the controlled vocabulary."
    return None
