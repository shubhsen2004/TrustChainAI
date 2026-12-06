from trustchain.ui_layout import setup
from urllib.parse import quote
import json

import streamlit as st

from trustchain.ui_client import request

setup()
st.title("Audit trail")
trace = st.session_state.get("decision_trace", {})
decision_id = st.text_input("Decision ID", value=trace.get("decision_id", ""))
if st.button("Look up decision", disabled=not decision_id.strip()):
    st.session_state["audit_record"] = request("GET", f"/audit/{quote(decision_id.strip(), safe='')}").json()
record = st.session_state.get("audit_record")
if record and record["trace"]["decision_id"] == decision_id.strip():
    st.subheader(record["trace"]["decision"].replace("_", " ").title())
    st.caption(record["trace"]["timestamp"])
    st.download_button("Download audit record", json.dumps(record, indent=2),
                       file_name=f"audit-{decision_id.strip()}.json", mime="application/json")
    with st.expander("Inspect complete trace"):
        st.json(record)
    st.subheader("Repayment feedback")
    outcome = st.radio("Observed outcome", ["Repaid", "Defaulted"], horizontal=True)
    if st.button("Record outcome"):
        request("POST", "/outcome", json={"decision_id": decision_id.strip(), "default": int(outcome == "Defaulted")})
        st.success("Outcome recorded in the audit chain.")
        st.session_state["audit_record"] = request("GET", f"/audit/{quote(decision_id.strip(), safe='')}").json()
if st.button("Verify audit chain"):
    result = request("GET", "/verify-chain").json()
    if result["valid"]:
        st.success("Audit chain verified.")
    else:
        st.error(f"First invalid record: {result['broken_at']}")
