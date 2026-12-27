# Agreement Generation and Electronic Signature Management System — Revised v2 (Local Storage)

Revised version: new Emerald Ledger theme, **local storage only**. No Neon, no external database setup.
Database file is created automatically at `storage/app.db` (SQLite) on first run.
100 templates, 209 fields, signing, approvals, documents, evidence, notifications, reports, backup: all retained, no feature compromise.

## Deploy point by point (GitHub + Streamlit Cloud)

1. Unzip this file.
2. Upload the folder contents to a GitHub repository. `app.py` must be at repository top level.
3. Go to share.streamlit.io and login with GitHub.
4. Click **New app**.
5. Select your repository.
6. Branch: `main`.
7. Main file path: `app.py`.
8. Click **Deploy**. No database secret is needed.
9. Optional: in Advanced settings → Secrets, add only `SECRET_KEY` and `JWT_SECRET` with your own long random values.
10. Open the app link, click **Create account**, register, login. Tables, 100 templates, 209 fields and roles are created automatically in `storage/app.db`.

## Run locally

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Important local-storage note

Local storage means the SQLite file lives with the app. On your own computer it is permanent.
On Streamlit Cloud, local files can reset when the app reboots or redeploys, so use **Backup administration → Export backup** regularly and keep the backup ZIP safe. Restore from the same screen when needed.

---
# Agreement Generation and Electronic Signature Management System

A Streamlit + FastAPI platform with **100 agreement templates**, **209 dynamic fields**, electronic signatures (draw / upload / typed), sequential and parallel signing workflows, reviewer/approver workflows, location and consent evidence, PDF/DOCX generation, completion certificates, notifications, audit logs, backup/restore, and role-based access control.

> Templates are drafting aids. Obtain appropriate legal review before use. Electronic signature evidence in this system is not, by itself, a certificate-backed digital signature or Aadhaar eSign.

## Quick start (local, SQLite)

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # edit SECRET_KEY and JWT_SECRET
streamlit run app.py
```

Open http://localhost:8501, choose **Create account**, register your organization, then verify email. Without SMTP configured, email is **simulated and clearly labeled**; the development verification token is shown in the UI/API response only outside production.

## Create an administrator from CLI

```bash
python scripts/create_admin.py --organization "Acme Legal" --name "Admin User" --email admin@example.com --password "StrongPass1!"
```

## Run the API

```bash
uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

Swagger UI: http://localhost:8000/docs · Health: http://localhost:8000/health · Readiness: http://localhost:8000/ready

## Generate and send an agreement

1. Log in and open **Template Library**.
2. Preview a template, then **Use template**.
3. Complete the dynamic form sections and save the draft.
4. Open the agreement, choose **Send for signing**, add recipients, workflow (Sequential/Parallel), expiry, and reminder frequency.
5. Recipients sign from the signing link or the **Signing Portal** after login: review, consent, draw/upload/type signature, optionally share location, submit.
6. Download the final PDF/DOCX and completion certificate from agreement details.

## Tests

```bash
pip install -r requirements-dev.txt
pytest tests --ignore=tests/e2e -q --junitxml=test-results/junit.xml
python scripts/generate_test_report.py
python scripts/verify_project.py
```

Browser test (requires a running server):

```bash
streamlit run app.py --server.port 8501
E2E_BASE_URL=http://localhost:8501 pytest tests/e2e -q
```

## Docker

```bash
cp .env.example .env   # set strong secrets; for compose use the PostgreSQL DATABASE_URL in docker-compose.yml
docker compose up --build
```

Streamlit: http://localhost:8501 · API: http://localhost:8000/docs

## Documentation

See `docs/` for architecture, installation, configuration, user guide, administration, templates, signatures, communications, database/ERD, API, deployment, security, testing, backup/recovery, and troubleshooting. See `PROJECT_MANIFEST.md` for file-by-file status.
