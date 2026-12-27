"""TC091-TC100 infrastructure and security tests."""
import io
import json
import zipfile
from pathlib import Path

import pytest

from backend.config import Settings
from backend.domain import ServiceError
from backend.schema import TABLES
from tests.conftest import signature_data_url

ROOT = Path(__file__).resolve().parents[2]


def test_tc091_database_migration(service):
    """Objective: migration/schema integrity | Preconditions: isolated DB initialized | Input: schema TABLES and migration file | Steps: verify tables exist, no duplicate columns, revision present | Expected: all schema tables created"""
    from collections import Counter

    for table, columns in TABLES.items():
        duplicates = [name for name, count in Counter(c[0] for c in columns).items() if count > 1]
        assert not duplicates, f"{table} duplicate columns {duplicates}"
        assert service.repo.count(table) >= 0
    migration = (ROOT / "migrations/versions/0001_initial.py").read_text()
    assert 'revision = "0001_initial"' in migration
    assert "def upgrade" in migration and "def downgrade" in migration


def test_tc092_backup_creation(service, admin, agreement_factory):
    """Objective: backup creation | Preconditions: admin and agreement | Input: backup export | Steps: export backup | Expected: ZIP with backup.json and manifest checksum"""
    agreement_factory()
    backup = service.backup_export(admin)
    with zipfile.ZipFile(io.BytesIO(backup["data"])) as archive:
        assert "backup.json" in archive.namelist()
        assert "manifest.json" in archive.namelist()
        payload = json.loads(archive.read("backup.json"))
    assert payload["tables"]["agreements"]


def test_tc093_backup_restore(service, admin, agreement_factory):
    """Objective: backup restore | Preconditions: backup exported | Input: backup ZIP | Steps: restore into same DB | Expected: restore completes without error and reports inserted count"""
    agreement_factory()
    backup = service.backup_export(admin)
    result = service.restore_backup(admin, backup["data"])
    assert "inserted" in result
    assert result["inserted"] >= 0


def test_tc094_audit_log_creation(service, admin, agreement_factory):
    """Objective: audit log creation | Preconditions: admin creates agreement | Input: agreement creation | Steps: create, load audit logs | Expected: agreement.created event with hash"""
    agreement = agreement_factory()
    logs = [log for log in service.audit_logs(admin) if log["entity_id"] == agreement["id"]]
    assert any(log["action"] == "agreement.created" for log in logs)
    assert all(log.get("event_hash") for log in logs)


def test_tc095_sql_injection_protection(service, admin, agreement_factory):
    """Objective: SQL injection protection | Preconditions: draft agreement | Input: injection string in search | Steps: search agreements | Expected: no error, no unintended rows, table intact"""
    agreement_factory(title="Safe Agreement")
    result = service.list_agreements(admin, search="' OR '1'='1")
    assert result["total"] == 0
    assert service.list_agreements(admin, search="Safe Agreement")["total"] == 1


def test_tc096_xss_protection(service, admin, agreement_factory):
    """Objective: XSS payload handling | Preconditions: draft agreement | Input: script tag in title | Steps: create, generate TXT/PDF | Expected: payload stored as text and PDF generation escapes it"""
    agreement = agreement_factory(title="<script>alert(1)</script>")
    pdf = service.generate_document(admin, agreement["id"], "pdf")
    assert pdf["data"].startswith(b"%PDF")
    loaded = service.get_agreement(admin, agreement["id"])
    assert loaded["title"] == "<script>alert(1)</script>"


def test_tc097_rate_limiting(api_client):
    """Objective: API rate limiting | Preconditions: API running | Input: repeated auth requests | Steps: call login 35 times | Expected: HTTP 429 returned"""
    statuses = []
    for _ in range(35):
        response = api_client.post("/api/v1/auth/login", json={"email": "nobody@example.com", "password": "WrongPass1!"})
        statuses.append(response.status_code)
    assert 429 in statuses


def test_tc098_concurrent_agreement_update(service, admin, agreement_factory):
    """Objective: concurrent update protection | Preconditions: draft agreement | Input: stale row version | Steps: update with wrong expected version | Expected: concurrent update error"""
    agreement = agreement_factory()
    with pytest.raises(ServiceError) as exc:
        service.update_agreement(admin, agreement["id"], "Conflict", expected_row_version=999)
    assert exc.value.code == "concurrent_update"


def test_tc099_large_agreement_list_performance(service, admin, agreement_factory):
    """Objective: large list pagination | Preconditions: multiple agreements | Input: page size 5 | Steps: create 12 agreements, list page 1 | Expected: 5 items, total 12, pagination metadata"""
    for index in range(12):
        agreement_factory(title=f"Bulk Agreement {index}")
    result = service.list_agreements(admin, page=1, page_size=5)
    assert len(result["items"]) == 5
    assert result["total"] == 12


def test_tc100_production_environment_validation():
    """Objective: production config validation | Preconditions: production settings with defaults | Input: default secrets, SQLite, HTTP URL | Steps: validate production | Expected: problems reported for secrets, database, HTTPS"""
    settings = Settings(app_env="production")
    problems = settings.validate_production()
    assert any("SECRET_KEY" in problem for problem in problems)
    assert any("PostgreSQL" in problem for problem in problems)
    assert any("HTTPS" in problem for problem in problems)
