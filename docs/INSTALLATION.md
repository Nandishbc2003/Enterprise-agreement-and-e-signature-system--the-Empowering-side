# Installation

Requirements: Python 3.11+ (3.12 recommended), pip, optional PostgreSQL 15+, optional Docker.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
streamlit run app.py
```

API: `uvicorn backend.main:app --port 8000`. Seed data (100 templates, 209 fields, roles, permissions) is created automatically on first startup. `python scripts/seed.py` initializes without starting a server.
