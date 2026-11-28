FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends build-essential libpq-dev && rm -rf /var/lib/apt/lists/*
COPY services/payment-service/requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt
COPY shared ./shared
COPY services/payment-service/app ./app
COPY services/payment-service/tests ./tests
EXPOSE 8004
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8004"]
