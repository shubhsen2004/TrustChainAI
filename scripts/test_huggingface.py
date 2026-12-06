"""Run a real provider request using synthetic text, without regex fallback."""
import json
from pathlib import Path
import sys

from dotenv import load_dotenv
import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from trustchain.evidence.huggingface import configured_huggingface


def main() -> int:
    load_dotenv(ROOT / ".env", override=False)
    extract = configured_huggingface()
    if extract is None:
        print("HF_TOKEN missing. Set it in the environment or project .env file.")
        return 1
    try:
        result = json.loads(extract(
            "salary_slip",
            "Synthetic test document. Employer: Apex Ltd. The employee earns INR 50,000 per month.",
        ))
        if result.get("monthly_income") != 50000 or result.get("employer") != "Apex Ltd":
            print("Provider responded, but the synthetic extraction check failed.")
            return 1
    except requests.HTTPError as exc:
        print(f"Provider request failed: HTTP {exc.response.status_code}. Check token permissions, credits and model availability.")
        return 1
    except requests.RequestException:
        print("Provider request failed: connection or timeout error.")
        return 1
    except (ValueError, KeyError, IndexError, TypeError, AttributeError):
        print("Provider response did not contain the expected JSON fields.")
        return 1
    print("Real Hugging Face extraction passed: employer and monthly income matched. No fallback used.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
