"""Seed roles, 209 fields, 100 templates, categories, and settings."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.factory import get_service


def main() -> None:
    service = get_service()
    print("Templates:", service.repo.count("agreement_templates"))
    print("Field definitions:", service.repo.count("field_definitions"))
    print("Roles:", service.repo.count("roles"))


if __name__ == "__main__":
    main()
