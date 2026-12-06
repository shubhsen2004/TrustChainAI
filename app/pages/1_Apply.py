from trustchain.ui_layout import setup
import json
import hashlib
from datetime import date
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

mode = st.radio("Application source", ["Sample applicant", "Upload JSON", "Upload documents"], horizontal=True)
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
elif mode == "Upload JSON":
    upload = st.file_uploader("Application and documents", type="json")
    st.caption('Use a JSON object with an "applicant" object and a "documents" array.')
    if upload is None:
        st.stop()
    try:
        payload = json.load(upload)
    except (ValueError, UnicodeError):
        st.error("Upload a valid JSON file.")
        st.stop()

else:
    st.caption("Upload PDF, Word or photos of English documents. Scanned PDFs and photos use OCR. Review the extracted text before evaluating.")
    uploads = st.file_uploader("Supporting files", type=["pdf", "doc", "docx", "png", "jpg", "jpeg", "webp", "bmp", "tif", "tiff"], accept_multiple_files=True)
    if not uploads:
        st.stop()
    if len(uploads) > 5:
        st.error("Upload at most 5 documents per application.")
        st.stop()
    documents = []
    labels = {"salary_slip": "Salary slip", "bank_statement": "Bank statement", "itr": "Income tax return", "kyc": "KYC record", "application_form": "Application form"}
    for index, upload in enumerate(uploads):
        content = upload.getvalue()
        digest = hashlib.sha256(content).hexdigest()
        with st.expander(upload.name, expanded=True):
            kind = st.selectbox("Document type", list(labels), format_func=labels.get, key=f"kind-{index}-{digest}")
            dated = st.date_input("Document date", value=date.today(), key=f"date-{index}-{digest}")
            cache_key = f"extracted-{digest}"
            if st.button("Extract text", key=f"extract-{index}-{digest}"):
                with st.spinner("Reading document..."):
                    result = request("POST", "/documents/extract", files={"file": (upload.name, content, upload.type)}).json()
                    st.session_state[cache_key] = result
            if cache_key not in st.session_state:
                st.info("Extract this document before evaluating.")
                continue
            result = st.session_state[cache_key]
            st.caption(f"Read using {result['read_method']}. Check OCR spelling and amounts.")
            text = st.text_area("Review extracted text", value=result["text"], height=180, key=f"text-{index}-{digest}")
            documents.append({"doc_id": f"upload-{index}-{digest[:12]}", "doc_type": kind, "doc_date": dated.isoformat(), "text": text})
    st.subheader("Applicant details")
    st.caption("Enter the applicant's financial details. Document uploads do not invent model inputs.")
    applicant = {}
    left, right = st.columns(2)
    fields = [("age", "Age", 21, 100), ("loan_amnt", "Requested loan (INR)", 1, 100000000), ("term_months", "Tenure (months)", 1, 600), ("int_rate", "Interest rate (%)", 0.0, 100.0), ("annual_inc", "Annual income (INR)", 1, 1000000000), ("dti_ratio", "Debt-to-income ratio (0 to 1)", 0.0, 1.0), ("emp_length_years", "Employment (years)", 0, 80), ("fico", "Credit score", 300, 850), ("delinq_2yrs", "Delinquencies in 2 years", 0, 100), ("open_acc", "Open credit accounts", 0, 1000), ("revol_util", "Revolving utilization (0 to 1)", 0.0, 1.0)]
    for index, (field, label, minimum, maximum) in enumerate(fields):
        with left if index % 2 == 0 else right:
            applicant[field] = st.number_input(label, min_value=minimum, max_value=maximum, value=None, key=f"input-{field}")
    applicant["home_ownership"] = st.selectbox("Home ownership", ["RENT", "OWN", "MORTGAGE"], index=None)
    applicant["purpose"] = st.selectbox("Loan purpose", ["debt_consolidation", "credit_card", "home_improvement", "major_purchase", "small_business", "medical", "car", "other"], index=None)
    if any(value is None for value in applicant.values()) or len(documents) != len(uploads):
        st.info("Read every document and complete applicant details to continue.")
        st.stop()
    payload = {"applicant": applicant, "documents": documents}

if st.button("Evaluate application", type="primary"):
    st.session_state["decision_trace"] = request("POST", "/decide", json=payload).json()
    st.switch_page("pages/2_Decision.py")
