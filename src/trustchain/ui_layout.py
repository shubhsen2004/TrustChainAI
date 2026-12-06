import streamlit as st


def setup():
    st.set_page_config(page_title="TrustChain", page_icon="◈", layout="wide")
    st.markdown("""
    <style>
    .stApp {background:radial-gradient(ellipse at 100% 0%,#e0f3ed 0%,transparent 40%),#f5f7f9}
    [data-testid="stSidebar"] {background:#102c38}
    [data-testid="stSidebar"] * {color:#eef8f4 !important}
    .block-container {max-width:1250px;padding-top:3rem}
    h1 {letter-spacing:-1.5px;font-weight:750 !important}
    h2,h3 {letter-spacing:-.5px}
    [data-testid="stMetric"] {background:white;border:1px solid #e2e9ed;border-radius:16px;padding:20px}
    [data-testid="stMetricValue"] {color:#087f72}
    .stButton>button {border-radius:10px;min-height:44px}
    [data-testid="stDataFrame"] {border-radius:12px}
    .hero {background:#102c38;border-radius:24px;padding:44px;color:#effaf6;margin:16px 0 28px}
    .hero h2 {font-size:42px;color:#effaf6;margin:0 0 12px;max-width:760px}
    .hero p {color:#b8d7d4;font-size:18px;max-width:680px;line-height:1.65}
    </style>
    """, unsafe_allow_html=True)
    st.sidebar.markdown("## ◈ TrustChain")
    st.sidebar.caption("LOAN REVIEW WORKSPACE")
    st.sidebar.divider()
    st.sidebar.caption("Synthetic applicant demo")
