from trustchain.ui_layout import setup
import json
from pathlib import Path

import pandas as pd
import streamlit as st

from trustchain.ui_client import request

setup()
st.title("Apply")
st.caption("Choose a synthetic applicant or upload an application with supporting document text.")
root = Path(__file__).resolve().parents[2]
sample_dir = root / "data/samples"
applicants = pd.read_csv(sample_dir / "applicants_sample.csv")
with (sample_dir / "documents_sample.jsonl").open(encoding="utf-8") as stream:
    sample_docs = {row["applicant_id"]: row["documents"] for row in map(json.loads, stream)}

mode = st.radio("Application source", ["Sample applicant", "Upload JSON"], horizontal=True)
if mode == "Sample applicant":
    applicant_id = st.selectbox("Applicant", applicants["applicant_id"])
    row = applicants.loc[applicants["applicant_id"] == applicant_id].iloc[0]
    loan, income, debt = st.columns(3)
    loan.metric("Requested loan", f"INR {row['loan_amnt']:,.0f}")
    income.metric("Monthly income", f"INR {row['monthly_income']:,.0f}")
    debt.metric("Debt-to-income", f"{row['dti_ratio']:.1%}")
    with st.expander("Supporting documents"):
        for document in sample_docs.get(applicant_id, []):
            st.markdown(f"**{document['doc_type'].replace('_', ' ').title()}**")
            st.text(document["text"])
    payload = {"applicant": json.loads(row.to_json()), "documents": sample_docs.get(applicant_id, [])}
else:
    upload = st.file_uploader("Application and documents", type="json")
    st.caption('Use a JSON object with an "applicant" object and a "documents" array.')
    if upload is None:
        st.stop()
    try:
        payload = json.load(upload)
    except (ValueError, UnicodeError):
        st.error("Upload a valid JSON file.")
        st.stop()

if st.button("Evaluate application", type="primary"):
    st.session_state["decision_trace"] = request("POST", "/decide", json=payload).json()
    st.switch_page("pages/2_Decision.py")
