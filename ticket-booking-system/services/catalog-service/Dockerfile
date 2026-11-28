FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends build-essential libpq-dev && rm -rf /var/lib/apt/lists/*
COPY services/catalog-service/requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt
COPY shared ./shared
COPY services/catalog-service/app ./app
RUN mkdir -p /app/uploads/events /app/uploads/venues
EXPOSE 8002
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8002"]
