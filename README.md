# TrustChain

TrustChain is a self-auditing loan decision demo for SNH-AI-05. It combines a calibrated probability of default with document evidence, hard policy checks, and human referral. The included applicant data and reported metrics are synthetic.

## Run locally

Use Python 3.13. From the repository root in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:PYTHONPATH = 'src'
.\.venv\Scripts\python.exe -m uvicorn api.main:app --port 8000
```

In a second terminal:

```powershell
$env:PYTHONPATH = 'src'
.\.venv\Scripts\python.exe -m streamlit run app/app.py
```

Open the Streamlit address printed in the terminal and select a sample applicant. Set `API_URL` in the Streamlit process environment if the API runs elsewhere. The committed sample and model bundle are sufficient to run the demo.

The Apply page accepts a complete application JSON or up to five PDF, DOC, DOCX and image documents (PNG, JPG, WEBP, BMP, TIFF). In Upload documents, select each document type, extract and review its text, then enter the required applicant financial fields. PDF text is read directly; scanned PDF pages and photos use English Tesseract OCR. DOCX paragraphs and tables are supported; legacy DOC uses antiword. Image-only content inside Word documents must be exported as a PDF or photo first. Limits: 10 MB per file, 10 PDF pages, 12 megapixels per image and 100,000 extracted characters. Blurred or handwritten documents can produce inaccurate OCR; check amounts and KYC text before evaluation.

Render's Docker image installs OCR and DOC tools automatically. Local users need Tesseract OCR and antiword on PATH (the standard Windows Tesseract installation path is also detected). `POST /documents/extract` accepts a multipart `file` and returns extracted text plus `read_method`. It does not retain the original file; reviewed text becomes evidence in the existing decision audit flow.

For Groq extraction, set `GROQ_API_KEY` in the environment or project `.env`. `GROQ_MODEL` defaults to `openai/gpt-oss-120b`. Groq takes priority when its key is configured. Run `python scripts/test_groq.py` for a real synthetic extraction check with no regex fallback.

Alternatively, enable Hugging Face extraction with `HF_TOKEN` (Inference Providers permission). `HF_MODEL` defaults to `openai/gpt-oss-120b`. The API sends document text to the selected provider when regex leaves fields blank; use synthetic documents for the demo. Without a configured provider or on request failure, regex extraction continues. KYC verification uses the document parser. Availability, quotas and charges depend on the provider account.

You can also copy `.env.example` to `.env` and set `HF_TOKEN` there. The API loads this file without overriding existing environment variables; `.env` is excluded from Git. Restart the API after changing credentials. Run `python scripts/test_huggingface.py` for a real synthetic extraction check that fails explicitly instead of using regex fallback.

## Verify and reproduce

```powershell
$env:PYTHONPATH = 'src'
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe scripts/demo_cases.py
.\.venv\Scripts\python.exe scripts/generate_data.py --source synthetic
.\.venv\Scripts\python.exe scripts/train.py
.\.venv\Scripts\python.exe scripts/run_replay.py
```

The demo script exercises an approval, a conflict referral, a hard policy rejection, and detection of an edited audit record. The replay assumes a 90-day outcome delay and fits a new calibrator using only outcomes available at the start of each month.

Repayment outcomes recorded through the Audit page or `POST /outcome` now feed serving calibration. Once `feedback.min_samples` (default 100) distinct, eligible outcomes include both repaid and defaulted loans, subsequent decisions use a Platt calibrator fitted on their original raw scores. The base risk model stays fixed. Metrics shows the active calibration version and eligible sample count; its original test scores and historical replay remain separate from live calibration.

Each new decision records its raw score, model fingerprint and calibration version. Historical decisions are never rewritten. Repeated identical outcomes are idempotent; conflicting outcomes return HTTP 409. Old decisions without raw scores, outcomes for another model bundle, and conflicting legacy feedback are excluded. Calibration is rebuilt from the verified audit log after a process restart, so preserve that log using persistent storage. This updates calibration from observed outcomes; it does not establish improved accuracy on unseen loans.

The Metrics page displays error attribution for recorded outcomes using evidence-removal analyses captured at decision time. Existing decisions without these snapshots are counted as unavailable. Categories are diagnostic heuristics, not causal findings; repayment outcomes for rejected applications may not be observable and should not be assumed.

The [three-minute backup walkthrough](artifacts/reports/trustchain-demo.mp4) shows the demo script output and explains the calibration and review metrics with captions.

## Container

```sh
docker build -t trustchain .
docker volume create trustchain-audit
docker run --rm -p 8000:8000 -v trustchain-audit:/code/artifacts/audit_log trustchain
```

The image serves the API. Run Streamlit separately and point its `API_URL` to the API address. The volume preserves decision and outcome records across container restarts.

## Hosted demo

Create a Render Blueprint from this repository's `main` branch. The included `render.yaml` starts Streamlit on the public service port and runs FastAPI on loopback in the same container. Use the public Streamlit URL to exercise the bundled synthetic samples. The free service uses ephemeral storage, so hosted audit records can disappear after a restart. [Render Blueprint reference](https://render.com/docs/blueprint-spec)

See [architecture](docs/architecture.md), [limitations](docs/limitations.md), and the [demo script](docs/demo_script.md).

For a persistent Render deployment, use a paid service with a disk mounted at `/var/data` and set `AUDIT_CHAIN_PATH=/var/data/trustchain/chain.jsonl`. Existing records must be copied to that path before switching; changing the path alone starts a new log. Keep the service on one instance because the JSONL log uses a filesystem lock. The default free Blueprint remains ephemeral. Local Docker users can keep using the named volume shown above without any hosting charge.
