# Architecture

- `app.py`: Streamlit entry point, authentication screens, navigation.
- `frontend/pages/`: dashboard, templates, agreements, signing, admin, contacts.
- `frontend/components/`: dynamic form engine, signature pad, geolocation, document preview.
- `backend/services/core.py`: single service layer enforcing authorization, workflows, evidence, communications.
- `backend/services/documents.py`: PDF/DOCX/TXT and completion certificate generation.
- `backend/main.py`: FastAPI REST API with JWT/API-key auth, rate limiting, security headers.
- `backend/schema.py`: single source of truth for tables; SQLite DDL and SQLAlchemy models derive from it.
- `backend/repositories/`: SQLite repository (local/Streamlit) and SQLAlchemy repository (PostgreSQL).
- `templates/`: 100 template JSON files, manifest, 209 field definitions, email templates.

Data flow: Streamlit/API -> AppService -> repository -> SQLite/PostgreSQL. Signing evidence is hash-chained; document checksums are SHA-256.
