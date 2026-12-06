FROM python:3.13-slim
WORKDIR /code
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-eng antiword && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV PYTHONPATH=/code/src:/code PYTHONDONTWRITEBYTECODE=1
EXPOSE 8000
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
