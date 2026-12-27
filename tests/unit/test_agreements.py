"""TC011-TC020 agreement CRUD tests."""
import pytest

from backend.domain import ServiceError


def test_tc011_create_agreement(service, admin, agreement_factory):
    """Objective: create agreement | Preconditions: admin and Mutual NDA template | Input: complete dynamic values | Steps: create draft | Expected: Draft with reference and version 1"""
    agreement = agreement_factory()
    assert agreement["status"] == "Draft"
    assert agreement["version"]["version_number"] == 1
    assert agreement["reference_number"]


def test_tc012_read_agreement(service, admin, agreement_factory):
    """Objective: read agreement | Preconditions: draft exists | Input: agreement ID | Steps: get agreement | Expected: title, values, parties, version returned"""
    created = agreement_factory()
    loaded = service.get_agreement(admin, created["id"])
    assert loaded["title"] == created["title"]
    assert loaded["values"]
    assert loaded["parties"]


def test_tc013_update_draft_agreement(service, admin, agreement_factory):
    """Objective: update draft | Preconditions: draft exists | Input: new title and value | Steps: update agreement | Expected: saved title and rendered body"""
    created = agreement_factory()
    updated = service.update_agreement(admin, created["id"], "Updated NDA", {"purpose_of_agreement": "Updated purpose"})
    assert updated["title"] == "Updated NDA"
    assert "Updated purpose" in updated["version"]["body"]


def test_tc014_delete_authorized_draft(service, admin, agreement_factory):
    """Objective: delete authorized draft | Preconditions: owned draft | Input: agreement ID | Steps: delete, read | Expected: deleted and not readable"""
    created = agreement_factory()
    assert service.delete_agreement(admin, created["id"]) is True
    with pytest.raises(ServiceError):
        service.get_agreement(admin, created["id"])


def test_tc015_archive_agreement(service, admin, agreement_factory):
    """Objective: archive agreement | Preconditions: draft exists | Input: agreement ID | Steps: archive | Expected: status Archived"""
    created = agreement_factory()
    archived = service.archive_agreement(admin, created["id"])
    assert archived["status"] == "Archived"


def test_tc016_duplicate_agreement(service, admin, agreement_factory):
    """Objective: duplicate agreement | Preconditions: draft exists | Input: agreement ID | Steps: duplicate | Expected: new Draft copy with different ID"""
    created = agreement_factory()
    copy = service.duplicate_agreement(admin, created["id"])
    assert copy["id"] != created["id"]
    assert copy["status"] == "Draft"
    assert "Copy" in copy["title"]


def test_tc017_save_draft(service, admin, agreement_factory):
    """Objective: save draft persists | Preconditions: template selected | Input: partial values | Steps: create draft, list drafts | Expected: draft appears in list"""
    created = agreement_factory(title="Saved Draft Check")
    listed = service.list_agreements(admin, search="Saved Draft Check")
    assert any(item["id"] == created["id"] for item in listed["items"])


def test_tc018_restore_draft(service, admin, agreement_factory):
    """Objective: restore archived/deleted draft | Preconditions: archived agreement | Input: agreement ID | Steps: archive, restore | Expected: status Draft and readable"""
    created = agreement_factory()
    service.archive_agreement(admin, created["id"])
    restored = service.restore_agreement(admin, created["id"])
    assert restored["status"] == "Draft"


def test_tc019_search_agreement(service, admin, agreement_factory):
    """Objective: search agreement | Preconditions: two drafts | Input: unique title text | Steps: search list | Expected: only matching agreement returned"""
    agreement_factory(title="Alpha Vendor Agreement")
    agreement_factory(title="Beta Lease Agreement")
    result = service.list_agreements(admin, search="Alpha Vendor")
    assert result["total"] == 1
    assert result["items"][0]["title"] == "Alpha Vendor Agreement"


def test_tc020_filter_agreement_by_status(service, admin, agreement_factory):
    """Objective: filter by status | Preconditions: draft and archived agreements | Input: status Archived | Steps: list with filter | Expected: only archived returned"""
    agreement_factory(title="Draft One")
    archived = agreement_factory(title="Archived One")
    service.archive_agreement(admin, archived["id"])
    result = service.list_agreements(admin, status="Archived")
    assert result["total"] == 1
    assert result["items"][0]["status"] == "Archived"
