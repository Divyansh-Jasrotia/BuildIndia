from __future__ import annotations

import json
from typing import Any

import networkx as nx

from app.models import FormalRule


def build_graph(rules: list[FormalRule]) -> tuple[nx.Graph, dict[str, Any]]:
    graph = nx.Graph()
    for rule in rules:
        graph.add_node(
            rule.rule_id,
            label=rule.source_citation,
            modality=rule.modality.value,
            actor=rule.actor,
            action=rule.action,
        )

    for i, left in enumerate(rules):
        for right in rules[i + 1 :]:
            reasons: list[str] = []
            if left.actor == right.actor:
                reasons.append("shared_actor")
            if left.action == right.action:
                reasons.append("shared_action")
            left_attrs = {condition.attribute for condition in left.conditions}
            right_attrs = {condition.attribute for condition in right.conditions}
            shared_attrs = sorted(left_attrs & right_attrs)
            if shared_attrs:
                reasons.append("shared_attributes:" + ",".join(shared_attrs))
            if reasons:
                graph.add_edge(left.rule_id, right.rule_id, relationship=", ".join(reasons))

    data = {
        "nodes": [
            {"id": node, **attrs}
            for node, attrs in graph.nodes(data=True)
        ],
        "links": [
            {"source": left, "target": right, **attrs}
            for left, right, attrs in graph.edges(data=True)
        ],
    }
    return graph, data


def graph_json(graph_data: dict[str, Any]) -> str:
    return json.dumps(graph_data, sort_keys=True)
