import streamlit as st

st.title("Decision")
trace = st.session_state.get("decision_trace")
if trace is None:
    st.page_link("pages/1_Apply.py", label="Review an application")
    st.stop()

st.subheader(trace["decision"].replace("_", " ").title())
st.code(trace["decision_id"])
pd = trace["model"]["calibrated_pd"]
if pd is not None:
    st.metric("Probability of default", f"{pd:.1%}")
    st.json(trace["confidence"])
st.dataframe(trace["policy_checks"], hide_index=True)
if trace["missing_information"]:
    st.write("Missing evidence", trace["missing_information"])
st.page_link("pages/3_Evidence_Graph.py", label="View evidence graph")
