from trustchain.ui_layout import setup
import pandas as pd
import streamlit as st

from trustchain.ui_client import request

setup()
st.title("Model metrics")
st.caption("Evaluation on synthetic applicants. Review calibration quality and automation coverage.")
metrics = request("GET", "/metrics").json()
serving = metrics["serving_calibration"]
st.subheader("Live repayment calibration")
st.write("Repayment calibration active" if serving["active"] else "Using baseline calibration")
st.caption(
    f"{serving['eligible_outcomes']} eligible outcomes · minimum {serving['min_samples']} · "
    "both repaid and defaulted loans required"
)
st.code(serving["calibration_version"], language=None)
st.subheader("Recorded outcome error attribution")
attributions = request("GET", "/attributions").json()
st.caption("Diagnostic categories use the decision-time evidence and rules. They are not proof of cause. Outcomes for rejected applications must be interpreted with care.")
st.write(f"{attributions['outcomes_recorded']} decisions with outcomes · {attributions['unavailable']} unavailable for attribution")
if attributions["errors"]:
    errors = pd.DataFrame(attributions["errors"])
    st.bar_chart(errors["category"].value_counts())
    st.dataframe(errors, hide_index=True)
else:
    st.info("No attributable decision errors in recorded outcomes yet.")
st.subheader("Original model evaluation")
st.dataframe(pd.DataFrame(metrics["test_metrics"]).T)
for chart in ("reliability_diagram", "risk_coverage"):
    st.image(request("GET", f"/metrics/chart/{chart}").content)
if metrics["replay"]:
    st.subheader("Calibration over time")
    st.line_chart(pd.DataFrame(metrics["replay"]).set_index("month")[["baseline_ece", "rolling_ece"]])
