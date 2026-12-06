"""Check real Groq extraction using synthetic text."""
import json
import os
from pathlib import Path
import sys

from dotenv import load_dotenv
import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from trustchain.evidence.llm import configured_llm


def main() -> int:
    load_dotenv(ROOT / ".env", override=False)
    if not os.getenv("GROQ_API_KEY", "").strip():
        print("GROQ_API_KEY missing. Save it in the project .env file first.")
        return 1
    try:
        extract = configured_llm()
        result = json.loads(extract(
            "salary_slip",
            "Synthetic test document\nEmployer: Apex Ltd\nThe employee earns INR 50,000 per month.",
        ))
        if result.get("monthly_income") != 50000 or result.get("employer") != "Apex Ltd":
            print("Groq responded, but the synthetic extraction check failed.")
            return 1
    except requests.HTTPError as exc:
        print(f"Groq request failed: HTTP {exc.response.status_code}.")
        return 1
    except requests.RequestException:
        print("Groq request failed: connection or timeout error.")
        return 1
    except (ValueError, KeyError, IndexError, TypeError, AttributeError):
        print("Groq response did not contain the expected JSON fields.")
        return 1
    print("Real Groq extraction passed: employer and monthly income matched. No fallback used.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
