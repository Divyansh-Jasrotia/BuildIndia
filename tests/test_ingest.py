from app.ingest import split_clauses


def test_split_numbered_clauses() -> None:
    text = """14.2(b): Owners must install sprinklers.

9.4(a): Owners must not install sprinklers."""
    clauses = split_clauses(text)
    assert [clause.citation for clause in clauses] == ["14.2(b)", "9.4(a)"]
    assert clauses[0].text.startswith("14.2(b):")


def test_split_paragraph_fallback() -> None:
    clauses = split_clauses("First paragraph.\n\nSecond paragraph.")
    assert len(clauses) == 2
    assert clauses[1].citation == "Clause 2"
