import streamlit as st
from trustchain.ui_layout import setup

setup()
st.title("TrustChain")
st.markdown("""
<div class="hero">
<h2>Every decision.<br>A clear trail of evidence.</h2>
<p>Review loan applications with calibrated risk scores, cross-document checks and a verifiable decision history.</p>
</div>
""", unsafe_allow_html=True)
left, middle, right = st.columns(3)
with left:
    st.subheader("Review an application")
    st.write("Compare applicant details with supporting documents and see the resulting decision.")
    st.page_link("pages/1_Apply.py", label="Start a review", icon="↗")
with middle:
    st.subheader("Follow the evidence")
    st.write("Inspect the reasoning behind a decision and verify the integrity of its audit trail.")
    st.page_link("pages/4_Audit_Trail.py", label="Open audit trail", icon="↗")
with right:
    st.subheader("Understand performance")
    st.write("Explore calibration quality and the trade-off between automation and human review.")
    st.page_link("pages/5_Metrics.py", label="Explore metrics", icon="↗")
