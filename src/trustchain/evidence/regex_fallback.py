import re


LABELS = {
    "application_form": {
        "City": "city", "Employer": "employer",
        "Stated Monthly Income": "monthly_income",
    },
    "salary_slip": {"Employer": "employer", "Net Monthly Salary": "monthly_income"},
    "bank_statement": {"Registered City": "city", "Average Monthly Credit": "monthly_income"},
    "itr": {"Total Annual Income": "monthly_income"},
    "kyc": {"KYC Status": "kyc_verified"},
}

LINE = re.compile(r"^\s*([^:\r\n]+):[ \t]*([^\r\n]+)", re.MULTILINE)
AMOUNT = re.compile(r"(?:INR\s*|₹\s*)?(\d[\d,]*(?:\.\d+)?)", re.IGNORECASE)


def extract_fields(source: str, text: str) -> dict:
    fields = {}
    labels = LABELS.get(source, {})
    for label, raw in LINE.findall(text):
        field = labels.get(label.strip())
        if field is None:
            continue
        value = raw.strip()
        if field == "monthly_income":
            match = AMOUNT.fullmatch(value)
            if match:
                amount = float(match[1].replace(",", ""))
                fields[field] = amount / 12 if source == "itr" else amount
        elif field == "kyc_verified":
            if value.upper() in {"VERIFIED", "NOT VERIFIED"}:
                fields[field] = value.upper() == "VERIFIED"
        elif value:
            fields[field] = value
    return fields
