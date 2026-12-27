# Configuration

All configuration is via environment variables; see `.env.example`. Never commit `.env`.

Key settings: `DATABASE_URL` (SQLite local, PostgreSQL production), `SECRET_KEY`, `JWT_SECRET` (32+ random characters, different values), `FRONTEND_URL`, `BACKEND_URL`, `CORS_ORIGINS`, `DEFAULT_TIMEZONE`, `LOCATION_POLICY` (`disabled|optional|required`), `MAX_UPLOAD_MB`, SMTP settings, and object-storage settings. Production validation flags default secrets, SQLite, and non-HTTPS frontend URLs.
