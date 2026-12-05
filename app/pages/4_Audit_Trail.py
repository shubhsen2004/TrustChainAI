from urllib.parse import quote

import streamlit as st

from trustchain.ui_client import request

st.title("Audit trail")
trace = st.session_state.get("decision_trace", {})
decision_id = st.text_input("Decision ID", value=trace.get("decision_id", ""))
if st.button("Look up decision", disabled=not decision_id.strip()):
    st.json(request("GET", f"/audit/{quote(decision_id.strip(), safe='')}").json())
if st.button("Verify audit chain"):
    result = request("GET", "/verify-chain").json()
    if result["valid"]:
        st.success("Audit chain verified.")
    else:
        st.error(f"First invalid record: {result['broken_at']}")
