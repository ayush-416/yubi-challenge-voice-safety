FROM python:3.12.8-slim
WORKDIR /app
COPY requirements-test.txt .
RUN pip install --no-cache-dir -r requirements-test.txt
COPY . .
ENV PYTHONPATH=/app/src PYTHONUNBUFFERED=1
CMD ["sh", "-c", "python -m pytest -q && python -m voiceaudit evaluate data/holdout.jsonl && python -m voiceaudit demo -n 5000 --out out"]
