# Database and ERD

48 tables defined in `backend/schema.py`. Core relationships:

```text
organizations 1--n users 1--n user_roles n--1 roles 1--n role_permissions n--1 permissions
organizations 1--n agreement_templates 1--n template_versions / template_clauses / template_fields
field_definitions 1--n template_fields
agreements n--1 agreement_templates; agreements 1--n agreement_versions / parties / field_values / comments / attachments / permissions
agreements 1--n approval_workflows 1--n approval_steps / approval_events
agreements 1--n signing_requests 1--n signing_recipients 1--n signatures / signature_evidence / location_consents / signature_fields
organizations 1--n notifications / email_messages / communication_events / audit_logs / contacts / api_clients / backup_records
users 1--n user_sessions / refresh_tokens / email_verifications / password_reset_tokens / login_attempts
```

SQLite is used locally; PostgreSQL via SQLAlchemy + Alembic (`alembic upgrade head`) in production. Foreign keys use ON DELETE RESTRICT; soft-delete columns support archive/restore.
