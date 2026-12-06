import streamlit as st
from trustchain.ui_layout import setup
setup()

st.title("Decision")
trace = st.session_state.get("decision_trace")
if trace is None:
    st.page_link("pages/1_Apply.py", label="Review an application")
    st.stop()

st.subheader(trace["decision"].replace("_", " ").title())
st.caption(f"Review reference · {trace['decision_id']}")
pd = trace["model"]["calibrated_pd"]
if pd is not None:
    confidence = trace["confidence"]
    risk, certainty, evidence = st.columns(3)
    risk.metric("Probability of default", f"{pd:.1%}")
    certainty.metric("Decision confidence", f"{confidence['final']:.1%}")
    evidence.metric("Evidence claims", len(trace["evidence"]))
    st.subheader("Confidence breakdown")
    cols = st.columns(3)
    for col, label, key in zip(cols, ["Base confidence", "Conflict penalty", "Missing evidence penalty"],
                              ["base", "conflict_penalty", "missing_penalty"]):
        col.metric(label, f"{confidence[key]:.1%}")
st.subheader("Policy checks")
st.dataframe(trace["policy_checks"], hide_index=True)
if trace["missing_information"]:
    st.write("Missing evidence", trace["missing_information"])
st.page_link("pages/3_Evidence_Graph.py", label="View evidence graph")
