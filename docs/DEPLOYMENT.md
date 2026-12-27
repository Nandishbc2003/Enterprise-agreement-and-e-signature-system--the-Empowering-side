# Deployment

Docker Compose (Streamlit + API + PostgreSQL + worker):

```bash
cp .env.example .env   # strong SECRET_KEY/JWT_SECRET, HTTPS FRONTEND_URL in production
docker compose up --build -d
docker compose exec api alembic upgrade head
```

Streamlit Community Cloud: deploy `app.py`, set secrets as environment variables, use an external PostgreSQL `DATABASE_URL` (local SQLite is ephemeral there). Render/Railway/Azure/AWS: run the Docker image or `uvicorn backend.main:app` + `streamlit run app.py` as separate services with managed PostgreSQL, HTTPS, and SMTP. Set `APP_ENV=production` and resolve every `validate_production()` problem before go-live.
