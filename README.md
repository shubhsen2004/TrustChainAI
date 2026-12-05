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

To enable optional Gemini extraction, set `GEMINI_API_KEY` and `GEMINI_MODEL` in the API process environment. The API sends synthetic document text to Gemini only when the regex parser leaves evidence fields blank. Keep both values unset to run offline. KYC verification continues to use the document parser.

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
