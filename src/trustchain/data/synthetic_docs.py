"""Synthetic supporting documents for each applicant.

For every applicant we generate an application form, a KYC record and (usually)
a salary slip, bank statement and ITR. Controlled noise is injected so that we
KNOW the ground truth:

  - income conflicts   (stated income inflated versus other documents)
  - address conflicts  (application city differs from bank statement city)
  - employer conflicts (application employer differs from salary slip employer)
  - missing documents  (salary slip / bank statement / ITR absent)
  - stale documents    (document dated far in the past, lower reliability)

Ground truth is returned in a separate table, never inside the documents, so
the conflict detector in Phase 3 can be evaluated honestly.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

SOURCE_RELIABILITY = {
    "application_form": 0.40,
    "salary_slip": 0.70,
    "bank_statement": 0.90,
    "itr": 0.85,
    "kyc": 0.95,
}
REQUIRED_DOCS = ["salary_slip", "bank_statement", "itr"]
STALE_RELIABILITY_FACTOR = 0.6


@dataclass
class NoiseConfig:
    income_mismatch_rate: float = 0.15
    income_inflation_low: float = 1.25
    income_inflation_high: float = 1.80
    address_mismatch_rate: float = 0.08
    employer_mismatch_rate: float = 0.06
    missing_itr_rate: float = 0.20
    missing_salary_slip_rate: float = 0.10
    missing_bank_statement_rate: float = 0.04
    stale_document_rate: float = 0.07


def noise_from_config(data_cfg: dict | None) -> NoiseConfig:
    """Build a NoiseConfig from the `data` section of configs/config.yaml."""
    cfg = data_cfg or {}
    noise = NoiseConfig()
    key_map = {
        "noise_rate_income_mismatch": "income_mismatch_rate",
        "noise_rate_address_mismatch": "address_mismatch_rate",
        "noise_rate_employer_mismatch": "employer_mismatch_rate",
        "noise_rate_missing_itr": "missing_itr_rate",
        "noise_rate_missing_salary_slip": "missing_salary_slip_rate",
        "noise_rate_missing_bank_statement": "missing_bank_statement_rate",
        "noise_rate_stale_document": "stale_document_rate",
    }
    for cfg_key, attr in key_map.items():
        if cfg_key in cfg:
            setattr(noise, attr, float(cfg[cfg_key]))
    return noise


def _money(x: float) -> str:
    return f"INR {x:,.0f}"


def render_text(doc_type: str, fields: dict, doc_date: str) -> str:
    """Render a document as plain text, the way an OCR step would produce it."""
    if doc_type == "application_form":
        return (
            "LOAN APPLICATION FORM\n"
            f"Date: {doc_date}\n"
            f"Applicant Name: {fields['name']}\n"
            f"Age: {fields['age']}\n"
            f"City: {fields['city']}\n"
            f"Employer: {fields['employer']}\n"
            f"Stated Monthly Income: {_money(fields['stated_monthly_income'])}\n"
            f"Loan Amount Requested: {_money(fields['loan_amnt'])}\n"
            f"Tenure: {fields['term_months']} months\n"
        )
    if doc_type == "salary_slip":
        return (
            "SALARY SLIP\n"
            f"Date: {doc_date}\n"
            f"Employee Name: {fields['name']}\n"
            f"Employer: {fields['employer']}\n"
            f"Net Monthly Salary: {_money(fields['net_monthly_salary'])}\n"
        )
    if doc_type == "bank_statement":
        return (
            "BANK STATEMENT SUMMARY (LAST 6 MONTHS)\n"
            f"Statement Date: {doc_date}\n"
            f"Account Holder: {fields['account_holder']}\n"
            f"Registered City: {fields['address_city']}\n"
            f"Average Monthly Credit: {_money(fields['avg_monthly_credit'])}\n"
        )
    if doc_type == "itr":
        return (
            "INCOME TAX RETURN ACKNOWLEDGEMENT\n"
            f"Filed On: {doc_date}\n"
            f"Assessment Year: {fields['assessment_year']}\n"
            f"Total Annual Income: {_money(fields['annual_income'])}\n"
        )
    if doc_type == "kyc":
        status = "VERIFIED" if fields["verified"] else "NOT VERIFIED"
        return f"KYC RECORD\nDate: {doc_date}\nKYC Status: {status}\n"
    raise ValueError(f"Unknown doc_type: {doc_type}")


def _doc_date(app_date: pd.Timestamp, stale: bool, rng: np.random.Generator) -> str:
    days = int(rng.integers(200, 420)) if stale else int(rng.integers(5, 60))
    return (app_date - pd.Timedelta(days=days)).date().isoformat()


def _make_doc(
    applicant_id: str,
    doc_type: str,
    fields: dict,
    app_date: pd.Timestamp,
    stale: bool,
    rng: np.random.Generator,
) -> dict:
    doc_date = _doc_date(app_date, stale, rng)
    reliability = SOURCE_RELIABILITY[doc_type] * (STALE_RELIABILITY_FACTOR if stale else 1.0)
    return {
        "doc_id": f"{applicant_id}-{doc_type}",
        "doc_type": doc_type,
        "doc_date": doc_date,
        "source_reliability": round(reliability, 3),
        "fields": fields,
        "text": render_text(doc_type, fields, doc_date),
    }


def generate_documents(
    df: pd.DataFrame, noise: NoiseConfig | None = None, seed: int = 42
) -> tuple[dict[str, list[dict]], pd.DataFrame]:
    """Generate documents for every applicant.

    Returns:
        docs_by_applicant: {applicant_id: [document, ...]}
        truth_df: one row per applicant with ground-truth conflict/missing flags
    """
    noise = noise or NoiseConfig()
    rng = np.random.default_rng(seed + 7)
    n = len(df)

    income_conflict = rng.random(n) < noise.income_mismatch_rate
    inflation = rng.uniform(noise.income_inflation_low, noise.income_inflation_high, n)
    address_conflict = rng.random(n) < noise.address_mismatch_rate
    employer_conflict = rng.random(n) < noise.employer_mismatch_rate
    stale_flag = rng.random(n) < noise.stale_document_rate
    miss_salary = rng.random(n) < noise.missing_salary_slip_rate
    miss_bank = rng.random(n) < noise.missing_bank_statement_rate
    miss_itr = rng.random(n) < noise.missing_itr_rate

    cities = sorted(df["city"].unique())
    employers = sorted(df["employer_name"].unique())

    docs_by_applicant: dict[str, list[dict]] = {}
    truth_rows: list[dict] = []

    for i, row in enumerate(df.itertuples(index=False)):
        aid = str(row.applicant_id)
        app_date = pd.Timestamp(row.issue_date)
        true_income = float(row.monthly_income)
        name = str(row.applicant_name)

        present = {
            "salary_slip": not miss_salary[i],
            "bank_statement": not miss_bank[i],
            "itr": not miss_itr[i],
        }
        stale_target = None
        if stale_flag[i]:
            candidates = [d for d, ok in present.items() if ok]
            if candidates:
                stale_target = str(rng.choice(candidates))

        stated = true_income * (inflation[i] if income_conflict[i] else rng.normal(1.0, 0.02))
        docs: list[dict] = []

        docs.append(
            _make_doc(
                aid,
                "application_form",
                {
                    "name": name,
                    "age": int(row.age),
                    "city": str(row.city),
                    "employer": str(row.employer_name),
                    "stated_monthly_income": round(float(stated), -2),
                    "loan_amnt": float(row.loan_amnt),
                    "term_months": int(row.term_months),
                },
                app_date,
                False,
                rng,
            )
        )
        docs.append(
            _make_doc(aid, "kyc", {"verified": bool(row.kyc_verified)}, app_date, False, rng)
        )

        if present["salary_slip"]:
            other_employers = [e for e in employers if e != row.employer_name]
            slip_employer = (
                str(rng.choice(other_employers)) if employer_conflict[i] else str(row.employer_name)
            )
            docs.append(
                _make_doc(
                    aid,
                    "salary_slip",
                    {
                        "name": name,
                        "employer": slip_employer,
                        "net_monthly_salary": round(float(true_income * rng.normal(1.0, 0.02)), -2),
                    },
                    app_date,
                    stale_target == "salary_slip",
                    rng,
                )
            )

        if present["bank_statement"]:
            other_cities = [c for c in cities if c != row.city]
            bank_city = str(rng.choice(other_cities)) if address_conflict[i] else str(row.city)
            docs.append(
                _make_doc(
                    aid,
                    "bank_statement",
                    {
                        "account_holder": name,
                        "address_city": bank_city,
                        "avg_monthly_credit": round(float(true_income * rng.normal(1.0, 0.03)), -2),
                    },
                    app_date,
                    stale_target == "bank_statement",
                    rng,
                )
            )

        if present["itr"]:
            docs.append(
                _make_doc(
                    aid,
                    "itr",
                    {
                        "assessment_year": f"AY {app_date.year}",
                        "annual_income": round(float(true_income * 12 * rng.normal(1.0, 0.03)), -2),
                    },
                    app_date,
                    stale_target == "itr",
                    rng,
                )
            )

        docs_by_applicant[aid] = docs

        # Ground truth counts a conflict only if it is observable from present documents.
        any_income_source = any(present.values())
        has_income_conflict = bool(income_conflict[i] and any_income_source)
        has_address_conflict = bool(address_conflict[i] and present["bank_statement"])
        has_employer_conflict = bool(employer_conflict[i] and present["salary_slip"])
        missing_items = [d for d, ok in present.items() if not ok]

        truth_rows.append(
            {
                "applicant_id": aid,
                "has_income_conflict": has_income_conflict,
                "has_address_conflict": has_address_conflict,
                "has_employer_conflict": has_employer_conflict,
                "has_stale_doc": stale_target is not None,
                "missing_items": "|".join(missing_items),
                "n_missing": len(missing_items),
                "n_conflicts": int(has_income_conflict)
                + int(has_address_conflict)
                + int(has_employer_conflict),
            }
        )

    return docs_by_applicant, pd.DataFrame(truth_rows)


def save_documents_jsonl(docs_by_applicant: dict[str, list[dict]], path: str | Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for aid, docs in docs_by_applicant.items():
            f.write(json.dumps({"applicant_id": aid, "documents": docs}) + "\n")


def load_documents_jsonl(path: str | Path) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    with Path(path).open(encoding="utf-8") as f:
        for line in f:
            if line.strip():
                rec = json.loads(line)
                out[rec["applicant_id"]] = rec["documents"]
    return out
