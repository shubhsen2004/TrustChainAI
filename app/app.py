import streamlit as st

st.set_page_config(page_title="TrustChain", page_icon="🔍")
st.title("TrustChain")
st.page_link("pages/1_Apply.py", label="Review an application")
st.page_link("pages/4_Audit_Trail.py", label="Look up an audit trail")
st.page_link("pages/5_Metrics.py", label="View model metrics")
