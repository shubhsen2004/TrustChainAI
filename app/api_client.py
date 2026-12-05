import os

import requests
import streamlit as st


BASE_URL = os.getenv("API_URL", "http://127.0.0.1:8000").rstrip("/")


def request(method: str, path: str, **kwargs):
    try:
        response = requests.request(method, f"{BASE_URL}{path}", timeout=15, **kwargs)
        response.raise_for_status()
        return response
    except requests.HTTPError as exc:
        st.error(exc.response.text)
    except requests.RequestException as exc:
        st.error(f"TrustChain API unavailable: {exc}")
    st.stop()
