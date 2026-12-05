from collections.abc import Iterable
from dataclasses import asdict

import networkx as nx

from trustchain.schemas import Evidence

from .conflict import comparable_pairs, compare_claims


def build_evidence_graph(evidence: Iterable[Evidence]) -> nx.Graph:
    claims = list(evidence)
    graph = nx.Graph()
    for claim in claims:
        attributes = asdict(claim)
        attributes["timestamp"] = claim.timestamp.isoformat() if claim.timestamp else None
        graph.add_node(claim.id, **attributes)
    for left, right in comparable_pairs(claims):
        conflict = compare_claims(left, right)
        if conflict is None:
            graph.add_edge(left.id, right.id, relation="supports")
        else:
            graph.add_edge(
                left.id, right.id, relation="contradicts",
                conflict_type=conflict.type, severity=conflict.severity,
            )
    return graph
