<p align="center">
  <img src="https://capsule-render.vercel.app/api?type=waving&color=0:052E22,50:059669,100:D4A017&height=230&section=header&text=Agreement%20Management%20System&fontSize=42&fontColor=FFFFFF&animation=fadeIn&fontAlignY=36&desc=Create%20%7C%20Review%20%7C%20Approve%20%7C%20Sign%20%7C%20Seal&descAlignY=57&descSize=18" alt="Animated header" width="100%">
</p>
https://enterprise-agreement-and-e-signature-system--the-empowering-si.streamlit.app/
<p align="center">
  <img src="https://readme-typing-svg.demolab.com?font=Fira+Code&weight=700&size=22&pause=900&color=059669&center=true&vCenter=true&width=920&lines=Draft+fast.+Review+sharp.+Sign+clean.;100+templates.+209+fields.+Zero+Neon.;Local+storage.+Full+evidence.+No+compromise." alt="Animated typing lines">
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.11%2B-052E22?style=for-the-badge&logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/Streamlit-App-059669?style=for-the-badge&logo=streamlit&logoColor=white" alt="Streamlit">
  <img src="https://img.shields.io/badge/FastAPI-API-0F766E?style=for-the-badge&logo=fastapi&logoColor=white" alt="FastAPI">
  <img src="https://img.shields.io/badge/SQLite-Local%20Storage-D4A017?style=for-the-badge&logo=sqlite&logoColor=white" alt="SQLite local storage">
  <img src="https://img.shields.io/badge/Templates-100-064E3B?style=for-the-badge" alt="100 templates">
  <img src="https://img.shields.io/badge/Fields-209-14B8A6?style=for-the-badge" alt="209 fields">
  <img src="https://img.shields.io/badge/License-Proprietary-7A5200?style=for-the-badge" alt="Proprietary license">
</p>

---

## Segment 01: Animated Hero

<p align="center">
  <img src="assets/readme/hero-signing.gif" alt="Animated agreement signing and seal" width="920">
</p>

> **Paper waits. Signatures should not.**

**Agreement Generation and Electronic Signature Management System, Revised v2 Local Storage edition.** Create, customize, review, approve, send, sign, track, download, and archive agreements from one neat Streamlit app, with a FastAPI backend, local SQLite storage, and no Neon or external database setup.

| Item | Detail |
| --- | --- |
| **Theme** | Emerald Ledger: deep emerald, teal, gold, warm ivory |
| **Storage** | Local only, auto-created at `storage/app.db` |
| **Deploy** | GitHub upload, then Streamlit Cloud, main file `app.py` |
| **Database secret** | Not needed |
| **Compromise** | None: templates, fields, signing, evidence, reports, backup retained |

## Segment 02: Punchline Quotes

> **Draft fast. Review sharp. Sign clean. Seal it.**

| Punchline | What it means in this app |
| --- | --- |
| **Paper waits. Signatures should not.** | Signing links, reminders, expiry, and tracking keep work moving |
| **No template, no chaos.** | Start from 100 structured templates instead of blank pages |
| **Every field earns its place.** | 209 defined fields, grouped A to N, validated and reusable |
| **Trust, but record everything.** | Consent, time, location choice, checksum, and audit trail |
| **Local first. Drama last.** | SQLite local storage, no external database account needed |
| **Sign. Seal. Done.** | Signed PDF, DOCX, and completion certificate in one flow |

## Segment 03: At a Glance in Numbers

| Measure | Count | Note |
| --- | ---: | --- |
| **Agreement templates** | 100 | 10 categories, 10 templates each |
| **Dynamic fields** | 209 | Groups A to N |
| **Field groups** | 14 | A, B, C, D, E, F, G, H, I, J, K, L, M, N |
| **Agreement statuses** | 13 | Draft to Archived |
| **Roles** | 7 | Super Administrator to Viewer, including Approver |
| **Signature methods** | 3 | Draw, upload image, typed |
| **Signing workflows** | 2 | Sequential and parallel |
| **Test cases planned** | 100 | TC001 to TC100 |
| **README segments** | 30 | This file, Segment 01 to Segment 30 |
| **External database needed** | 0 | Local SQLite only |

| Segments 01 to 10 | Segments 11 to 20 | Segments 21 to 30 |
| --- | --- | --- |
| Hero, quotes, numbers, deploy, local run, Codespaces, features, templates, fields, wizard | Editor, approval, signing, signature, evidence, status, roles, isolation, documents, email | Reports, storage, architecture, concepts, libraries, API, structure, config, testing, license |

## Segment 04: Deploy in 10 Clicks

> **Upload. Deploy. Register. Sign.**

| Step | Action | Exact value |
| ---: | --- | --- |
| 1 | Unzip the project ZIP | Keep folder contents together |
| 2 | Create GitHub repository | Empty repo, no README tick |
| 3 | Upload folder contents | `app.py` at repository top level |
| 4 | Check top level | `requirements.txt` also at top level |
| 5 | Open Streamlit Cloud | `share.streamlit.io` |
| 6 | Login | Continue with GitHub |
| 7 | Click New app | Select your repository |
| 8 | Select branch | `main` |
| 9 | Main file path | `app.py` |
| 10 | Click Deploy | No database secret needed |

Optional secrets only: add `SECRET_KEY` and `JWT_SECRET` in Streamlit Advanced settings, Secrets, using your own long random values. Open the app link, click **Create account**, register, login. Tables, 100 templates, 209 fields, and roles are created automatically in `storage/app.db`.

## Segment 05: Run Locally

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Windows activation command:

```powershell
.venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

| Item | Value |
| --- | --- |
| **App URL** | `http://localhost:8501` |
| **First action** | Create account, register organization, login |
| **Database file** | `storage/app.db`, created automatically |
| **Email without SMTP** | Simulated and clearly labeled, never faked as sent |

## Segment 06: Run in GitHub Codespaces

> **No laptop setup. Browser only. Still full power.**

| Step | Action |
| ---: | --- |
| 1 | Create GitHub repo and upload the ZIP file, or push unzipped code |
| 2 | Click green **Code** button |
| 3 | Click **Codespaces** tab |
| 4 | Click **Create codespace on main** |
| 5 | Open **Terminal**, then **New Terminal** |
| 6 | If only ZIP is in repo, run the unzip commands below |
| 7 | Install requirements and start Streamlit |
| 8 | Open **Ports** tab, port `8501`, **Open in Browser** |

```bash
unzip -o agreement-management-system-v2-local.zip
cp -a agreement-management-system/. .
rm -rf agreement-management-system
rm agreement-management-system-v2-local.zip
ls -a
pip install -r requirements.txt
streamlit run app.py --server.address 0.0.0.0 --server.port 8501
```

After testing, press `Ctrl + C`, then commit and push:

```bash
git add .
git status
git commit -m "Add Agreement Management System v2"
git push
```

## Segment 07: Core Feature Map

| Area | What works |
| --- | --- |
| **Create** | Wizard, template picker, dynamic form, draft save |
| **Customize** | Sections, clauses, fields, ordering, preview |
| **Review** | Reviewer comments, changes requested, approval |
| **Send** | Recipients, workflow, expiry, reminders, invitation |
| **Sign** | Draw, upload, typed signature, consent, location choice |
| **Track** | Status lifecycle, viewed, partially signed, completed |
| **Download** | Final PDF, DOCX, completion certificate |
| **Administer** | Users, roles, organizations, settings, backup, restore |
| **Audit** | Audit log, communication history, evidence, checksum |
| **Report** | Dashboard counts, filters, exports, reports |

## Segment 08: Template Library, 100 Templates

> **100 doors. Pick one. Walk in ready.**

| No. | Category | Templates |
| ---: | --- | ---: |
| 1 | General agreements | 10 |
| 2 | Business agreements | 10 |
| 3 | Employment agreements | 10 |
| 4 | Services agreements | 10 |
| 5 | Freelance and creative agreements | 10 |
| 6 | Property and rental agreements | 10 |
| 7 | Financial agreements | 10 |
| 8 | Technology agreements | 10 |
| 9 | Confidentiality agreements | 10 |
| 10 | Vendor and procurement agreements | 10 |
|  | **Total** | **100** |

Templates are drafting aids. Obtain appropriate legal review before use for a real transaction.

## Segment 09: Dynamic Fields, 209 Fields A to N

| Code | Field group | Fields |
| --- | --- | ---: |
| A | Agreement information | 15 |
| B | First party information | 20 |
| C | Second party information | 20 |
| D | Third party information | 10 |
| E | Financial information | 20 |
| F | Property and asset information | 15 |
| G | Agreement terms | 20 |
| H | Employment and service information | 15 |
| I | Witness information | 10 |
| J | Signature information | 15 |
| K | Location and device information | 15 |
| L | Approval and workflow information | 10 |
| M | Communication information | 10 |
| N | Additional document information | 14 |
|  | **Total** | **209** |

| Field property | Purpose |
| --- | --- |
| **Field key and label** | Stable code name plus human label |
| **Type and validation** | Text, date, number, choice, required, length, format |
| **Default and options** | Faster, cleaner data entry |
| **Visibility by role** | Right fields for right people |
| **Sensitive flag** | Extra care for private data |
| **Sort order** | Neat form flow, every time |

## Segment 10: Agreement Creation Wizard Flow

```mermaid
flowchart LR
    A[Template Library] --> B[Preview Template]
    B --> C[Use Template]
    C --> D[Dynamic Form A to N]
    D --> E[Save Draft]
    E --> F[Preview Agreement]
    F --> G[Review and Approval]
    G --> H[Send for Signing]
    H --> I[Sign and Seal]
    I --> J[PDF DOCX Certificate]
```

| Wizard stage | User action | System action |
| --- | --- | --- |
| **Select** | Pick template | Load sections, clauses, fields |
| **Fill** | Enter party, money, terms data | Validate and save draft |
| **Preview** | Read full agreement | Render placeholders into text |
| **Approve** | Reviewer or approver decides | Record decision and comments |
| **Send** | Add recipients and workflow | Create signing invitations |
| **Complete** | All signatories finish | Lock evidence, generate final files |

## Segment 11: Editor, Clauses and Versions

| Capability | Detail |
| --- | --- |
| **Section editor** | Add, edit, reorder, remove sections |
| **Clause editor** | Edit clause text with dynamic placeholders |
| **Field editor** | Configure fields used by the agreement |
| **Preview** | See rendered agreement before sending |
| **Drafts** | Save work, return later, no data loss in local storage |
| **Versions** | Version history for agreement changes |
| **Sanitized content** | Unsafe markup is cleaned before display |
| **Completed record** | Signed agreements and evidence are not silently edited |

## Segment 12: Review and Approval Workflow

> **Fast is good. Checked is better.**

| Stage | Who acts | Result |
| --- | --- | --- |
| **Draft** | Agreement Creator | Agreement prepared |
| **Pending review** | Reviewer | Comments or approval path starts |
| **Changes requested** | Creator | Fix and resubmit |
| **Approved** | Reviewer or Approver | Ready to send |
| **Ready to send** | Creator | Recipients and workflow confirmed |
| **Sent** | Signatories | Signing begins |

## Segment 13: Signing Workflow, Sequential vs Parallel

| Point | Sequential | Parallel |
| --- | --- | --- |
| **Order** | One signer after another | All signers at same time |
| **Best for** | Approval chain, ordered signing | Fast multi-party signing |
| **Invitation** | Next signer invited after previous | All invited together |
| **Status example** | Partially signed while waiting | Partially signed until all finish |
| **Expiry** | Same expiry rule for the request | Same expiry rule for the request |
| **Reminders** | Reminder frequency configurable | Reminder frequency configurable |

## Segment 14: Signature Capture, Draw Upload Type

| Method | How it works | Controls |
| --- | --- | --- |
| **Draw** | Mouse, stylus, or touch on canvas | Clear, Undo, Save |
| **Upload** | Upload signature image | File type and image validation |
| **Typed** | Type name, rendered as signature image | Font style rendering, preview |
| **Consent** | Signer confirms intent before submit | Consent recorded with evidence |
| **Mobile** | Touch friendly signing screen | Responsive layout |

A handwritten signature image alone is not a certificate-backed digital signature and is not Aadhaar eSign.

## Segment 15: Signing Evidence and Audit Trail

> **Trust, but record everything.**

| Evidence item | Recorded detail |
| --- | --- |
| **Signer identity** | Recipient, name, email, role in workflow |
| **Consent** | Consent given before signing |
| **Signature method** | Draw, upload, or typed |
| **UTC time** | Audit timestamp in UTC |
| **Local time** | Local timezone display, including `Asia/Kolkata` |
| **Example format** | 27 December 2026, Sunday, 4:34 PM |
| **Location** | Only with signer consent, browser location |
| **Document checksum** | Hash to detect document change |
| **Audit log** | Who did what, and when |
| **Completion certificate** | Summary proof after completion |

## Segment 16: Status Lifecycle

| No. | Status | Meaning |
| ---: | --- | --- |
| 1 | Draft | Being prepared |
| 2 | Pending review | Waiting for reviewer |
| 3 | Changes requested | Creator must fix |
| 4 | Approved | Review passed |
| 5 | Ready to send | Recipients can be confirmed |
| 6 | Sent | Invitation delivered or simulated |
| 7 | Viewed | Signer opened agreement |
| 8 | Partially signed | Some signers finished |
| 9 | Completed | All signers finished |
| 10 | Declined | Signer refused |
| 11 | Expired | Signing window ended |
| 12 | Cancelled | Sender stopped the request |
| 13 | Archived | Closed and stored |

## Segment 17: Roles and Permissions, RBAC

| Role | Main power |
| --- | --- |
| **Super Administrator** | Full system control |
| **Organization Administrator** | Organization users, roles, settings |
| **Agreement Creator** | Create, edit, send agreements |
| **Reviewer** | Review, comment, request changes |
| **Approver** | Approve agreements for sending |
| **Signatory** | View assigned agreement and sign |
| **Viewer** | Read only access where allowed |

Permissions are enforced in backend and database queries, not only hidden in the UI.

## Segment 18: Organizations and Data Isolation

| Protection | How it helps |
| --- | --- |
| **Organization isolation** | One organization cannot see another organization data |
| **IDOR prevention** | Changing an ID in a request does not unlock other records |
| **Role checks** | Every sensitive action checks permission |
| **Soft deletion** | Records are archived or soft deleted, not silently vanished |
| **Private documents** | No public links for private agreement files |
| **Rate limiting** | Login and sensitive actions are throttled |
| **Account lockout** | Repeated failed login attempts are blocked |
| **Expiring tokens** | Verification and reset tokens are single use and expire |

## Segment 19: Documents, PDF DOCX Certificate

| Output | Generated by | Use |
| --- | --- | --- |
| **Agreement PDF** | ReportLab | Final shareable signed document |
| **Agreement DOCX** | python-docx | Editable Word copy |
| **Completion certificate** | ReportLab | Signing summary and evidence |
| **Signature image** | Pillow processing | Clean placed signature |
| **Backup ZIP** | Python zipfile | Export and restore local data |

## Segment 20: Notifications and Email

| Message | Trigger |
| --- | --- |
| **Email verification** | New account registration |
| **Password reset** | Forgot password request |
| **Signing invitation** | Agreement sent to recipient |
| **Reminder** | Signing pending and reminder due |
| **Changes requested** | Reviewer sends agreement back |
| **Completed notice** | All signatories finished |
| **Declined or expired notice** | Workflow ends without completion |

Without SMTP configured, email is simulated and clearly labeled. Add real SMTP values in secrets or `.env` for live email. Never commit real SMTP passwords to GitHub.

## Segment 21: Dashboard, Reports and Search

| Screen or tool | What you see |
| --- | --- |
| **Main dashboard** | Counts, recent agreements, pending actions |
| **Agreement list** | Search, filter by status, open details |
| **Pending approvals** | Agreements waiting for review or approval |
| **Reports** | Status, workflow, and activity summaries |
| **Notification center** | System and workflow notifications |
| **Communication history** | Email and invitation record |
| **Audit log** | Admin view of important actions |
| **Help center** | Guidance inside the app |

## Segment 22: Local Storage Database, No Neon

> **Local first. Drama last.**

| Point | Detail |
| --- | --- |
| **Database engine** | SQLite, built into Python |
| **Database file** | `storage/app.db` |
| **Created when** | Automatically on first run |
| **Seeded automatically** | Tables, 100 templates, 209 fields, roles |
| **Neon needed** | No |
| **PostgreSQL needed** | No for Streamlit local mode |
| **Database secret needed** | No |
| **On your computer** | Permanent local file |
| **On Streamlit Cloud** | Local files can reset on reboot or redeploy |
| **Safety habit** | Export backup regularly from Backup administration |

## Segment 23: Architecture

```mermaid
flowchart TB
    U[User Browser] --> S[Streamlit UI app.py]
    S --> SVC[Service Layer backend/services]
    A[FastAPI REST API backend/main.py] --> SVC
    SVC --> REPO[Repository Layer]
    REPO --> DB[(SQLite storage/app.db)]
    SVC --> DOC[PDF DOCX Certificate]
    SVC --> MAIL[SMTP or Simulated Email]
    SVC --> AUDIT[Audit and Evidence]
```

| Layer | Folder or file | Job |
| --- | --- | --- |
| **UI** | `app.py`, `frontend/` | Screens, theme, forms, signing portal |
| **API** | `backend/main.py` | FastAPI REST API, OpenAPI docs |
| **Services** | `backend/services/` | Business rules, workflow, documents, email |
| **Repositories** | `backend/repositories/` | Database access |
| **Domain** | `backend/domain.py` | Roles, permissions, validation, helpers |
| **Security** | `backend/security.py` | Password hashing, tokens, JWT |
| **Templates** | `templates/` | 100 templates, 209 field definitions |
| **Tests** | `tests/` | Unit, integration, security, browser tests |

## Segment 24: Concepts Used

| Concept | Where it is used |
| --- | --- |
| **RBAC** | Role based access control for 7 roles |
| **Organization isolation** | Multi-organization data separation |
| **IDOR prevention** | Record ownership checked on every access |
| **Argon2 hashing** | Passwords never stored in plain text |
| **JWT** | API authentication tokens |
| **Single-use tokens** | Email verification and password reset |
| **Rate limiting and lockout** | Login abuse protection |
| **Dynamic form schema** | 209 fields rendered from definitions |
| **Template placeholders** | Agreement text filled from field values |
| **Sequential workflow** | Ordered signing chain |
| **Parallel workflow** | Simultaneous signing |
| **Consent evidence** | Signer intent recorded |
| **Checksum hashing** | Document integrity proof |
| **Soft delete and archive** | Safe record lifecycle |
| **Versioning** | Agreement and API version discipline |
| **REST and OpenAPI** | FastAPI endpoints with Swagger UI |
| **Local-first storage** | SQLite file with backup and restore |
| **Responsive UI** | Desktop and mobile signing screens |
| **Audit trail** | Action history for accountability |
| **Simulated email mode** | Honest no-SMTP behavior, clearly labeled |

## Segment 25: Libraries Used

| Library | Version rule | Purpose |
| --- | --- | --- |
| **Streamlit** | `>=1.37,<2.0` | Web app UI and deployment |
| **FastAPI** | `>=0.111,<1.0` | REST API backend |
| **Uvicorn** | `>=0.30,<1.0` | ASGI server for FastAPI |
| **Pydantic** | `>=2.7,<3.0` | API data validation |
| **SQLAlchemy** | `>=2.0,<3.0` | ORM layer for relational models |
| **Alembic** | `>=1.13,<2.0` | Database migrations |
| **psycopg** | `>=3.2,<4.0` | PostgreSQL driver if ever configured |
| **ReportLab** | `>=4.2,<5.0` | PDF and certificate generation |
| **python-docx** | `>=1.1,<2.0` | DOCX generation |
| **Pillow** | `>=10.4,<12.0` | Signature image processing |
| **python-multipart** | `>=0.0.9,<1.0` | File upload parsing for API |
| **httpx** | `>=0.27,<1.0` | HTTP client and API testing support |
| **argon2-cffi** | `>=23.1,<24.0` | Argon2 password hashing |
| **PyJWT** | `>=2.8,<3.0` | JWT creation and verification |
| **pytest** | `>=8.2,<9.0` | Test runner, dev only |
| **pytest-cov** | `>=5.0,<7.0` | Coverage reporting, dev only |
| **Playwright** | `>=1.45,<2.0` | Browser tests, dev only |
| **Ruff** | `>=0.5,<1.0` | Linting, dev only |
| **sqlite3** | Python built-in | Local database |
| **hashlib, secrets, hmac** | Python built-in | Hashing, tokens, secure compare |
| **smtplib, email** | Python built-in | Email sending |
| **zoneinfo, datetime** | Python built-in | UTC and local timezone handling |
| **zipfile, csv, json** | Python built-in | Backup, export, template data |

## Segment 26: API Reference Snapshot

Run the API locally:

```bash
uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

| Item | Value |
| --- | --- |
| **API base path** | `/api/v1` |
| **Swagger UI** | `http://localhost:8000/docs` |
| **Health** | `http://localhost:8000/health` |
| **Readiness** | `http://localhost:8000/ready` |
| **Auth** | JWT based API access |

| API group | Covers |
| --- | --- |
| **Auth** | Register, login, logout, verification, reset |
| **Organizations and users** | Organization, users, roles |
| **Templates and fields** | Template library, field definitions |
| **Agreements** | Create, edit, preview, versions, status |
| **Recipients and signing** | Send, sign, decline, evidence |
| **Documents** | PDF, DOCX, certificate download |
| **Notifications** | Invitations, reminders, history |
| **Admin and reports** | Audit, reports, backup, settings |

Full detail: see `docs/API.md` and Swagger UI.

## Segment 27: Project Structure

```text
agreement-management-system/
  app.py
  requirements.txt
  requirements-dev.txt
  README.md
  LICENSE.md
  assets/readme/hero-signing.gif
  backend/
    main.py
    config.py
    domain.py
    security.py
    factory.py
    models/
    repositories/
    services/
  frontend/
    ui.py
    pages/
    components/
    assets/css/app.css
  templates/
    agreements/
    emails/
    field_definitions.json
  docs/
  migrations/
  scripts/
  storage/
    app.db
  tests/
```

| Folder | Contains |
| --- | --- |
| **backend** | API, services, security, repositories |
| **frontend** | Streamlit pages, components, Emerald Ledger CSS |
| **templates** | 100 agreement templates and field definitions |
| **docs** | Architecture, API, security, deployment, user guide |
| **scripts** | Admin creation, seed, verify, test report tools |
| **storage** | Local SQLite database and stored files |
| **tests** | TC001 to TC100 test coverage areas |

## Segment 28: Configuration and Secrets

| Variable | Needed | Purpose |
| --- | --- | --- |
| `SECRET_KEY` | Recommended | App secret, long random value |
| `JWT_SECRET` | Recommended | JWT signing secret, different from `SECRET_KEY` |
| `DATABASE_URL` | No | Default is `sqlite:///./storage/app.db` |
| `APP_ENV` | Optional | `development` or `production` |
| `FRONTEND_URL` | Optional | Public app URL for links |
| `LOCATION_POLICY` | Optional | `disabled`, `optional`, or `required` |
| `DEFAULT_TIMEZONE` | Optional | Example `Asia/Kolkata` |
| `SMTP_HOST` | For live email | Mail server host |
| `SMTP_PORT` | For live email | Usually `587` |
| `SMTP_USERNAME` | For live email | Mail login |
| `SMTP_PASSWORD` | For live email | Mail password or app password |
| `EMAIL_FROM` | For live email | Sender email address |

Rules: never commit `.env`, never commit real secrets, never hardcode production credentials. `.env.example` is safe to commit because it contains placeholders only.

Create an administrator from CLI:

```bash
python scripts/create_admin.py --organization "Acme Legal" --name "Admin User" --email admin@example.com --password "StrongPass1!"
```

## Segment 29: Testing, Quality and Troubleshooting

```bash
pip install -r requirements-dev.txt
pytest tests --ignore=tests/e2e -q --junitxml=test-results/junit.xml
python scripts/generate_test_report.py
python scripts/verify_project.py
```

Browser test, with server running:

```bash
streamlit run app.py --server.port 8501
E2E_BASE_URL=http://localhost:8501 pytest tests/e2e -q
```

| Test area | Covers |
| --- | --- |
| **Authentication** | Register, login, logout, lockout, tokens |
| **CRUD** | Organizations, users, contacts, agreements |
| **Templates and fields** | 100 templates, 209 fields, rendering |
| **Documents** | PDF, DOCX, certificate, checksum |
| **Signatures** | Draw, upload, typed, consent, evidence |
| **Workflow** | Review, approval, sequential, parallel, expiry |
| **Permissions** | RBAC, isolation, IDOR checks |
| **Communications** | Invitation, reminder, simulated email |
| **Infrastructure** | Startup, health, backup, restore |

| Problem | Fix |
| --- | --- |
| **app.py not found on Streamlit** | Upload contents, not nested folder, `app.py` at top level |
| **Module not found** | `requirements.txt` at top level, then reboot app |
| **Data reset on Streamlit Cloud** | Local storage limit, restore from exported backup |
| **Email not arriving** | SMTP not configured, email is simulated until SMTP is added |
| **Port already in use locally** | Stop old server or run with another `--server.port` |
| **GIF not showing in README** | Upload `assets/readme/hero-signing.gif` with the repo |

Docker option for local full stack:

```bash
docker compose up --build
```

Streamlit: `http://localhost:8501` and API docs: `http://localhost:8000/docs`. For simple Streamlit Cloud deploy, Docker and Neon are not needed.

## Segment 30: Backup, Security Notes, License and Final Punchline

| Topic | Neat standard |
| --- | --- |
| **Backup** | Export backup regularly, keep ZIP safe, restore from same admin screen |
| **Passwords** | Argon2 hashed, never plain text |
| **Secrets** | Environment or Streamlit Secrets only, never GitHub code |
| **Signed records** | Completed agreements and evidence must not be silently deleted or modified |
| **Legal review** | Templates are drafting aids, take legal advice before real use |
| **Signature limit** | Signature image is not certificate-backed digital signature or Aadhaar eSign |
| **Documentation** | See `docs/` and `PROJECT_MANIFEST.md` |

### License

| Item | Detail |
| --- | --- |
| **License type** | Proprietary |
| **Copyright** | Copyright (c) 2026 Agreement Management System project owner |
| **Rights** | All rights reserved |
| **Use permission** | No permission to copy, modify, distribute, or use commercially without written permission from the owner |
| **License file** | See `LICENSE.md` |
| **Project metadata** | `pyproject.toml` also declares `license = { text = "Proprietary" }` |

> **Final punchline: Draft fast. Review sharp. Sign clean. Seal it. Done.**

<p align="center">
  <img src="https://readme-typing-svg.demolab.com?font=Fira+Code&weight=700&size=20&pause=900&color=D4A017&center=true&vCenter=true&width=920&lines=Sign.+Seal.+Done.;100+templates.+209+fields.+Local+storage." alt="Animated closing lines">
</p>

<p align="center">
  <img src="https://capsule-render.vercel.app/api?type=waving&color=0:D4A017,50:059669,100:052E22&height=130&section=footer&text=Sign.%20Seal.%20Done.&fontSize=30&fontColor=FFFFFF&animation=fadeIn&fontAlignY=70" alt="Animated footer" width="100%">
</p>
