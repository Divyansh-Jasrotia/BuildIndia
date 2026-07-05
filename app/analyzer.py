from __future__ import annotations

from itertools import product
from typing import Any

from z3 import And, Bool, BoolVal, Implies, Not, Real, Solver, String, StringVal, unsat, sat

from app.models import Condition, FormalRule, Modality
from app.vocabulary import CONTROLLED_VOCABULARY


def analyze_rules(rules: list[FormalRule]) -> dict[str, Any]:
    groups: dict[tuple[str, str], list[FormalRule]] = {}
    for rule in rules:
        if rule.modality in {Modality.obligation, Modality.prohibition}:
            groups.setdefault((rule.actor, rule.action), []).append(rule)

    contradictions: list[dict[str, Any]] = []
    redundancies: list[dict[str, Any]] = []
    gaps: list[dict[str, Any]] = []
    for (actor, action), group in groups.items():
        contradictions.extend(_find_contradictions(actor, action, group))
        redundancies.extend(_find_redundancies(actor, action, group))
        gap = _find_gap(actor, action, group)
        if gap:
            gaps.append(gap)

    return {
        "contradictions": contradictions,
        "redundancies": redundancies,
        "gaps": gaps,
    }


def _find_contradictions(actor: str, action: str, rules: list[FormalRule]) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    obligations = [rule for rule in rules if rule.modality == Modality.obligation]
    prohibitions = [rule for rule in rules if rule.modality == Modality.prohibition]
    for obligation in obligations:
        for prohibition in prohibitions:
            if not _conditions_can_overlap(obligation.conditions, prohibition.conditions):
                continue
            solver = Solver()
            action_var = Bool(f"{actor}_{action}")
            obligation_condition = _z3_conditions(obligation.conditions)
            prohibition_condition = _z3_conditions(prohibition.conditions)
            solver.assert_and_track(Implies(obligation_condition, action_var), obligation.rule_id)
            solver.assert_and_track(Implies(prohibition_condition, Not(action_var)), prohibition.rule_id)
            solver.assert_and_track(obligation_condition, f"{obligation.rule_id}_conditions")
            solver.assert_and_track(prohibition_condition, f"{prohibition.rule_id}_conditions")
            if solver.check() == unsat:
                core = [str(item) for item in solver.unsat_core() if not str(item).endswith("_conditions")]
                results.append(
                    {
                        "type": "direct_contradiction",
                        "actor": actor,
                        "action": action,
                        "rule_ids": [obligation.rule_id, prohibition.rule_id],
                        "citations": [obligation.source_citation, prohibition.source_citation],
                        "unsat_core": core,
                        "overlap_conditions": _overlap_summary(obligation, prohibition),
                        "confidence": "mathematically proven for the encoded rules",
                    }
                )
    return results


def _find_redundancies(actor: str, action: str, rules: list[FormalRule]) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for i, broad in enumerate(rules):
        for specific in rules[i + 1 :]:
            if broad.modality != specific.modality:
                continue
            first = _redundancy_pair(actor, action, broad, specific)
            second = _redundancy_pair(actor, action, specific, broad)
            if first:
                results.append(first)
            elif second:
                results.append(second)
    return results


def _redundancy_pair(actor: str, action: str, broad: FormalRule, specific: FormalRule) -> dict[str, Any] | None:
    solver = Solver()
    solver.add(And(_z3_conditions(specific.conditions), Not(_z3_conditions(broad.conditions))))
    if solver.check() == unsat:
        return {
            "type": "redundant_rule",
            "actor": actor,
            "action": action,
            "redundant_rule_id": specific.rule_id,
            "covered_by_rule_id": broad.rule_id,
            "citations": [specific.source_citation, broad.source_citation],
            "reason": "The redundant rule's conditions imply the covering rule's conditions and both impose the same modality.",
        }
    return None


def _find_gap(actor: str, action: str, rules: list[FormalRule]) -> dict[str, Any] | None:
    attributes = sorted({condition.attribute for rule in rules for condition in rule.conditions})
    if not attributes:
        return None
    samples = []
    for attribute in attributes:
        values = CONTROLLED_VOCABULARY["attributes"].get(attribute, {}).get("samples", [])
        if values:
            samples.append((attribute, values))
    if not samples:
        return None

    for values in product(*[entry[1] for entry in samples]):
        assignment = dict(zip([entry[0] for entry in samples], values))
        if all(not _conditions_hold(rule.conditions, assignment) for rule in rules):
            return {
                "type": "uncovered_case",
                "actor": actor,
                "action": action,
                "example_assignment": assignment,
                "reason": "No obligation or prohibition antecedent is true for this plausible sampled condition combination.",
            }
    return None


def _conditions_can_overlap(left: list[Condition], right: list[Condition]) -> bool:
    solver = Solver()
    solver.add(_z3_conditions(left + right))
    return solver.check() == sat


def _z3_conditions(conditions: list[Condition]):
    if not conditions:
        return BoolVal(True)
    return And(*[_z3_condition(condition) for condition in conditions])


def _z3_condition(condition: Condition):
    variable = _z3_var(condition.attribute, condition.value)
    value = _z3_value(condition.value)
    if condition.operator == "==":
        return variable == value
    if condition.operator == "!=":
        return variable != value
    if condition.operator == ">":
        return variable > value
    if condition.operator == ">=":
        return variable >= value
    if condition.operator == "<":
        return variable < value
    if condition.operator == "<=":
        return variable <= value
    raise ValueError(f"Unsupported operator {condition.operator}")


def _z3_var(attribute: str, sample_value: Any):
    if isinstance(sample_value, bool):
        return Bool(attribute)
    if isinstance(sample_value, (int, float)):
        return Real(attribute)
    return String(attribute)


def _z3_value(value: Any):
    if isinstance(value, bool):
        return BoolVal(value)
    if isinstance(value, (int, float)):
        return value
    return StringVal(str(value))


def _conditions_hold(conditions: list[Condition], assignment: dict[str, Any]) -> bool:
    return all(_condition_holds(condition, assignment) for condition in conditions)


def _condition_holds(condition: Condition, assignment: dict[str, Any]) -> bool:
    if condition.attribute not in assignment:
        return False
    left = assignment[condition.attribute]
    right = condition.value
    if condition.operator == "==":
        return left == right
    if condition.operator == "!=":
        return left != right
    if condition.operator == ">":
        return left > right
    if condition.operator == ">=":
        return left >= right
    if condition.operator == "<":
        return left < right
    if condition.operator == "<=":
        return left <= right
    return False


def _overlap_summary(left: FormalRule, right: FormalRule) -> str:
    fragments = []
    for condition in left.conditions + right.conditions:
        fragments.append(f"{condition.attribute} {condition.operator} {condition.value}")
    return " and ".join(fragments) if fragments else "both rules apply unconditionally"
