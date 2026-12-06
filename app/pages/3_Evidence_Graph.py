from trustchain.ui_layout import setup
from datetime import date

import networkx as nx
import altair as alt
import streamlit as st

from trustchain.evidence.graph import build_evidence_graph
from trustchain.schemas import Evidence

setup()
st.title("Evidence graph")
trace = st.session_state.get("decision_trace")
if trace is None:
    st.page_link("pages/1_Apply.py", label="Review an application")
    st.stop()

claims = [
    Evidence(**{**row, "timestamp": date.fromisoformat(row["timestamp"]) if row["timestamp"] else None})
    for row in trace["evidence"]
]
graph = build_evidence_graph(claims)
positions = nx.spring_layout(graph, seed=42)
nodes = [
    {"x": x, "y": y, "claim": claim.field.replace("_", " "),
     "source": claim.source, "value": str(claim.value)}
    for claim in claims for x, y in [positions[claim.id]]
]
edges = [
    {"x": positions[left][0], "y": positions[left][1],
     "end_x": positions[right][0], "end_y": positions[right][1], "relation": data["relation"]}
    for left, right, data in graph.edges(data=True)
]
axes = {"x": alt.X("x:Q", axis=None), "y": alt.Y("y:Q", axis=None)}
links = alt.Chart(alt.Data(values=edges)).mark_rule(strokeWidth=2).encode(
    **axes, x2="end_x:Q", y2="end_y:Q",
    color=alt.Color("relation:N", scale=alt.Scale(
        domain=["supports", "contradicts"], range=["#15803d", "#dc2626"],
    )),
)
points = alt.Chart(alt.Data(values=nodes)).encode(**axes)
st.altair_chart(links + points.mark_circle(size=90).encode(tooltip=["source:N", "claim:N", "value:N"])
                + points.mark_text(dy=-12).encode(text="claim:N"))
st.dataframe(trace["evidence"], hide_index=True)
