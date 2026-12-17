FROM python:3.12-slim
WORKDIR /srv/backend
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home ops
COPY backend/app app
COPY backend/migrations migrations
COPY backend/alembic.ini .
COPY demo/scenarios.json /srv/demo/scenarios.json
USER ops
CMD ["sh","-c","alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0"]
