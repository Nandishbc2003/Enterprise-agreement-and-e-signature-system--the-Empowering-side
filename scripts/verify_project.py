"""Final verification: templates, fields, routes, screens, config, security defaults."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main() -> int:
    checks: list[tuple[str, bool, str]] = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        checks.append((name, bool(ok), detail))

    templates = json.loads((ROOT / "templates/template_manifest.json").read_text())
    fields = json.loads((ROOT / "templates/field_definitions.json").read_text())
    check("100 agreement templates", len(templates) == 100, str(len(templates)))
    check("Templates unique", len({t["slug"] for t in templates}) == 100)
    check("209 field definitions", len(fields) == 209, str(len(fields)))
    check("Fields unique", len({f["field_key"] for f in fields}) == 209)
    check("Template files", len(list((ROOT / "templates/agreements").glob("*.json"))) == 100)
    check("Email templates", len(list((ROOT / "templates/emails").glob("*.html"))) >= 14)

    from backend.schema import TABLES

    check("Database tables defined", len(TABLES) >= 40, str(len(TABLES)))
    duplicates = [t for t, cols in TABLES.items() if len({c[0] for c in cols}) != len(cols)]
    check("No duplicate columns", not duplicates, ",".join(duplicates))

    app_text = (ROOT / "app.py").read_text()
    for screen in ["Dashboard", "Template Library", "Agreements", "Signing Portal", "Notifications", "Reports", "Help Centre"]:
        check(f"Screen: {screen}", screen in app_text)

    api_text = (ROOT / "backend/main.py").read_text()
    for route in ["/health", "/ready", "/api/v1/auth/login", "/api/v1/templates", "/api/v1/agreements", "/api/v1/signing"]:
        check(f"API route: {route}", route in api_text)

    for path in ["Dockerfile", "docker-compose.yml", "requirements.txt", "requirements-dev.txt",
                 ".env.example", ".gitignore", ".github/workflows/ci.yml", "README.md",
                 "migrations/versions/0001_initial.py", "scripts/create_admin.py"]:
        check(f"File: {path}", (ROOT / path).exists())

    test_files = list((ROOT / "tests").rglob("test_*.py"))
    test_count = sum(p.read_text().count("def test_tc") for p in test_files)
    check("100 TC tests written", test_count == 100, str(test_count))

    from backend.config import Settings

    problems = Settings(app_env="production").validate_production()
    check("Production validation flags defaults", len(problems) >= 3, "; ".join(problems))

    failed = 0
    for name, ok, detail in checks:
        print(f"{'PASS' if ok else 'FAIL'}  {name}  {detail}")
        failed += 0 if ok else 1
    print(f"\n{len(checks) - failed}/{len(checks)} verification checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
