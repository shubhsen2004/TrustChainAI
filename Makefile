.PHONY: setup data train api app test replay

setup:
	pip install -r requirements.txt

data:
	PYTHONPATH=src python scripts/generate_data.py

train:
	PYTHONPATH=src python scripts/train.py

replay:
	PYTHONPATH=src python scripts/run_replay.py

api:
	PYTHONPATH=src uvicorn api.main:app --reload --port 8000

app:
	PYTHONPATH=src python -m streamlit run app/app.py

test:
	PYTHONPATH=src python -m pytest -q
