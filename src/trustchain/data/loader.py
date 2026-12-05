"""Applicant loading for TrustChain.

Two sources are supported:
  1. Lending Club accepted-loans CSV (real repayment outcomes).
  2. A realistic synthetic generator (fallback, so the pipeline always runs).

Both return the same standardized schema. Monetary values are scaled to an
INR-like range so that the loan domain feels consistent for an Indian audience.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

# Lending Club values are in USD. This factor maps them to an INR-like range.
INR_SCALE = 8.0

FIRST_NAMES = [
    "Aarav", "Vivaan", "Aditya", "Rohan", "Karan", "Arjun", "Rahul", "Amit",
    "Priya", "Ananya", "Neha", "Pooja", "Sneha", "Kavya", "Riya", "Isha",
    "Sanjay", "Vikram", "Manish", "Deepak", "Meera", "Sunita", "Anjali", "Divya",
]
LAST_NAMES = [
    "Sharma", "Verma", "Gupta", "Singh", "Kumar", "Patel", "Reddy", "Iyer",
    "Nair", "Mehta", "Joshi", "Das", "Chopra", "Mishra", "Yadav", "Jha",
]
EMPLOYERS = [
    "Apex Textiles Pvt Ltd", "BrightPath Logistics", "Cedar Foods Ltd",
    "Delta Engineering Works", "EverGreen Agro", "Falcon Retail Pvt Ltd",
    "GreenLeaf Pharma", "Horizon IT Services", "Indus Steel Traders",
    "Jupiter Packaging", "Kaveri Constructions", "Lotus Hospitality",
    "Metro Auto Parts", "Nova Digital Solutions", "Orion Plastics",
    "Pinnacle Finance Services",
]
CITIES = [
    "Patna", "Lucknow", "Jaipur", "Pune", "Indore", "Bhopal", "Nagpur",
    "Kolkata", "Ranchi", "Chandigarh", "Ahmedabad", "Hyderabad", "Chennai",
    "Bengaluru", "Delhi", "Mumbai",
]
PURPOSES = [
    "debt_consolidation", "credit_card", "home_improvement", "major_purchase",
    "small_business", "medical", "car", "other",
]
HOME_OWNERSHIP = ["RENT", "MORTGAGE", "OWN"]

BASE_COLUMNS = [
    "issue_date", "loan_amnt", "term_months", "int_rate", "annual_inc",
    "monthly_income", "dti_ratio", "emp_length_years", "home_ownership",
    "purpose", "fico", "delinq_2yrs", "open_acc", "revol_util", "default",
]

_LC_WANTED = {
    "loan_amnt", "term", "int_rate", "emp_length", "home_ownership",
    "annual_inc", "issue_d", "loan_status", "purpose", "dti", "delinq_2yrs",
    "fico_range_low", "fico_range_high", "open_acc", "revol_util",
}


def _col(df: pd.DataFrame, name: str, default) -> pd.Series:
    """Return a column if present, otherwise a constant series."""
    if name in df.columns:
        return df[name]
    return pd.Series(default, index=df.index)


def _pct_to_float(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series.astype(str).str.rstrip("%"), errors="coerce")


def load_lending_club(path: str | Path, nrows: int | None = None) -> pd.DataFrame:
    """Load and standardize a Lending Club accepted-loans CSV."""
    df = pd.read_csv(
        path, usecols=lambda c: c in _LC_WANTED, nrows=nrows, low_memory=False
    )
    required = {"loan_status", "annual_inc", "dti", "issue_d", "loan_amnt"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Lending Club file is missing columns: {sorted(missing)}")

    status_map = {"Fully Paid": 0, "Charged Off": 1, "Default": 1}
    df = df[df["loan_status"].isin(status_map)].copy()
    df["default"] = df["loan_status"].map(status_map).astype(int)
    df["issue_date"] = pd.to_datetime(df["issue_d"], format="%b-%Y", errors="coerce")

    term = _col(df, "term", "36 months").astype(str).str.extract(r"(\d+)")[0]
    term_months = pd.to_numeric(term, errors="coerce").fillna(36).astype(int)

    emp = _col(df, "emp_length", "3 years").astype(str)
    emp_years = pd.to_numeric(emp.str.extract(r"(\d+)")[0], errors="coerce")
    emp_years[emp.str.startswith("<")] = 0
    emp_years = emp_years.fillna(3)

    fico = (
        pd.to_numeric(_col(df, "fico_range_low", 690), errors="coerce")
        + pd.to_numeric(_col(df, "fico_range_high", 694), errors="coerce")
    ) / 2

    revol = _pct_to_float(_col(df, "revol_util", "50")) / 100.0

    annual_inc = pd.to_numeric(df["annual_inc"], errors="coerce") * INR_SCALE
    dti = pd.to_numeric(df["dti"], errors="coerce") / 100.0

    out = pd.DataFrame(
        {
            "issue_date": df["issue_date"],
            "loan_amnt": (pd.to_numeric(df["loan_amnt"], errors="coerce") * INR_SCALE).round(-2),
            "term_months": term_months,
            "int_rate": _pct_to_float(_col(df, "int_rate", "12")),
            "annual_inc": annual_inc.round(-2),
            "monthly_income": (annual_inc / 12.0).round(-2),
            "dti_ratio": dti.clip(0, 1.5),
            "emp_length_years": emp_years.astype(int),
            "home_ownership": _col(df, "home_ownership", "RENT").astype(str),
            "purpose": _col(df, "purpose", "other").astype(str),
            "fico": fico.fillna(690),
            "delinq_2yrs": pd.to_numeric(_col(df, "delinq_2yrs", 0), errors="coerce").fillna(0),
            "open_acc": pd.to_numeric(_col(df, "open_acc", 10), errors="coerce").fillna(10),
            "revol_util": revol.fillna(revol.median()).clip(0, 1.5),
            "default": df["default"],
        }
    )
    out = out.dropna(subset=["issue_date", "loan_amnt", "annual_inc", "dti_ratio"])
    out = out[out["annual_inc"] > 0]
    return out[BASE_COLUMNS].reset_index(drop=True)


def generate_synthetic_applicants(n: int = 20000, seed: int = 42) -> pd.DataFrame:
    """Generate realistic synthetic applicants with a risk-driven default flag."""
    rng = np.random.default_rng(seed)

    annual_inc = np.exp(rng.normal(np.log(520000), 0.55, n)).round(-2)
    loan_amnt = np.clip(annual_inc * rng.uniform(0.10, 0.60, n), 10000, 400000).round(-2)
    term_months = rng.choice([36, 60], n, p=[0.7, 0.3])
    fico = np.clip(rng.normal(695, 35, n), 600, 840).round()
    dti_ratio = np.clip(rng.normal(0.18, 0.09, n), 0.0, 0.7)
    delinq = np.clip(rng.poisson(0.3, n), 0, 6)
    open_acc = np.clip(rng.poisson(11, n), 2, 40)
    revol_util = np.clip(rng.normal(0.5, 0.25, n), 0.0, 1.2)
    emp_length = rng.integers(0, 11, n)
    int_rate = np.clip(6 + (840 - fico) * 0.06 + rng.normal(0, 1.5, n), 5, 30).round(2)

    start = pd.Timestamp("2015-01-01")
    span_days = (pd.Timestamp("2018-12-31") - start).days
    issue_date = start + pd.to_timedelta(rng.integers(0, span_days, n), unit="D")

    z = (
        -3.0
        - 0.025 * (fico - 690)
        + 3.0 * dti_ratio
        + 0.3 * delinq
        + 0.9 * revol_util
        - 0.4 * (np.log(annual_inc) - np.log(520000))
    )
    p_default = 1.0 / (1.0 + np.exp(-z))
    default = (rng.random(n) < p_default).astype(int)

    return pd.DataFrame(
        {
            "issue_date": issue_date,
            "loan_amnt": loan_amnt,
            "term_months": term_months,
            "int_rate": int_rate,
            "annual_inc": annual_inc,
            "monthly_income": (annual_inc / 12.0).round(-2),
            "dti_ratio": dti_ratio.round(4),
            "emp_length_years": emp_length,
            "home_ownership": rng.choice(HOME_OWNERSHIP, n, p=[0.5, 0.35, 0.15]),
            "purpose": rng.choice(PURPOSES, n),
            "fico": fico,
            "delinq_2yrs": delinq,
            "open_acc": open_acc,
            "revol_util": revol_util.round(4),
            "default": default,
        }
    )


def _finalize(df: pd.DataFrame, seed: int) -> pd.DataFrame:
    """Sort by date, assign ids, and add profile fields (name, age, city, ...)."""
    rng = np.random.default_rng(seed + 1)
    df = df.sort_values("issue_date").reset_index(drop=True)
    n = len(df)

    df.insert(0, "applicant_id", [f"A-{i:07d}" for i in range(n)])
    df["applicant_name"] = [
        f"{a} {b}" for a, b in zip(rng.choice(FIRST_NAMES, n), rng.choice(LAST_NAMES, n))
    ]

    age = np.clip(rng.normal(38, 10, n), 21, 70).astype(int)
    young = rng.random(n) < 0.02  # a few under-age applicants to exercise the policy engine
    age[young] = rng.integers(18, 21, young.sum())
    df["age"] = age

    df["employer_name"] = rng.choice(EMPLOYERS, n)
    df["city"] = rng.choice(CITIES, n)
    df["kyc_verified"] = rng.random(n) > 0.03
    return df


def load_applicants(
    source: str = "auto",
    raw_path: str | Path | None = None,
    n: int = 20000,
    seed: int = 42,
    nrows: int | None = None,
) -> tuple[pd.DataFrame, str]:
    """Load applicants from Lending Club or the synthetic generator.

    source: "auto" (Lending Club if raw_path exists, else synthetic),
            "lending_club", or "synthetic".
    Returns (dataframe, source_name_used).
    """
    if source not in {"auto", "lending_club", "synthetic"}:
        raise ValueError("source must be one of: auto, lending_club, synthetic")

    path_ok = raw_path is not None and Path(raw_path).exists()
    use_lc = source == "lending_club" or (source == "auto" and path_ok)

    if use_lc:
        if not path_ok:
            raise FileNotFoundError(f"Lending Club file not found: {raw_path}")
        df = load_lending_club(raw_path, nrows=nrows)
        if n and len(df) > n:
            df = df.sample(n=n, random_state=seed)
        return _finalize(df, seed), "lending_club"

    return _finalize(generate_synthetic_applicants(n, seed), seed), "synthetic"
