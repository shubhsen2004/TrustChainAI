import pandas as pd

from trustchain.data.loader import load_applicants
from trustchain.data.synthetic_docs import (
    NoiseConfig,
    generate_documents,
    load_documents_jsonl,
    save_documents_jsonl,
)


def _small_df(n=500):
    df, source = load_applicants(source="synthetic", n=n, seed=1)
    assert source == "synthetic"
    return df


def test_applicant_schema():
    df = _small_df()
    for col in ["applicant_id", "issue_date", "monthly_income", "dti_ratio", "default", "age", "city"]:
        assert col in df.columns
    assert df["applicant_id"].is_unique
    assert set(df["default"].unique()) <= {0, 1}
    assert df["issue_date"].is_monotonic_increasing


def test_documents_and_ground_truth_are_consistent():
    df = _small_df()
    docs, truth = generate_documents(df, NoiseConfig(), seed=1)
    assert len(docs) == len(df) == len(truth)

    for aid, doc_list in docs.items():
        types = {d["doc_type"] for d in doc_list}
        assert {"application_form", "kyc"} <= types

    merged = truth.set_index("applicant_id")
    for aid, doc_list in docs.items():
        types = {d["doc_type"] for d in doc_list}
        missing = {t for t in ["salary_slip", "bank_statement", "itr"] if t not in types}
        recorded = set(filter(None, merged.loc[aid, "missing_items"].split("|")))
        assert missing == recorded


def test_noise_rates_are_close_to_config():
    df = _small_df(4000)
    _, truth = generate_documents(df, NoiseConfig(income_mismatch_rate=0.15), seed=2)
    rate = truth["has_income_conflict"].mean()
    assert 0.11 < rate < 0.19


def test_jsonl_roundtrip(tmp_path):
    df = _small_df(50)
    docs, _ = generate_documents(df, NoiseConfig(), seed=3)
    path = tmp_path / "docs.jsonl"
    save_documents_jsonl(docs, path)
    loaded = load_documents_jsonl(path)
    assert loaded == docs
    assert isinstance(pd.Timestamp(df["issue_date"].iloc[0]), pd.Timestamp)
