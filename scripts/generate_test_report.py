"""Generate docs/TEST_REPORT.md from pytest JUnit XML and test docstrings.

Usage:
    pytest tests --ignore=tests/e2e --junitxml=test-results/junit.xml
    python scripts/generate_test_report.py
"""
from __future__ import annotations

import ast
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def docstrings() -> dict[str, str]:
    result = {}
    for path in (ROOT / "tests").rglob("test_*.py"):
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name.startswith("test_tc"):
                result[node.name] = ast.get_docstring(node) or ""
    return result


def main() -> int:
    junit = ROOT / "test-results/junit.xml"
    if not junit.exists():
        print("Run pytest with --junitxml=test-results/junit.xml first")
        return 1
    docs = docstrings()
    root = ET.parse(junit).getroot()
    rows = []
    counts = {"passed": 0, "failed": 0, "skipped": 0, "error": 0}
    for case in root.iter("testcase"):
        name = case.get("name", "")
        if not name.startswith("test_tc"):
            continue
        status = "passed"
        detail = ""
        for child in case:
            if child.tag == "skipped":
                status = "skipped"
                detail = child.get("message", "")
            elif child.tag == "failure":
                status = "failed"
                detail = child.get("message", "")
            elif child.tag == "error":
                status = "error"
                detail = child.get("message", "")
        counts[status] += 1
        tc = name[5:10].upper()
        rows.append((tc, name, status, docs.get(name, ""), detail))
    rows.sort()
    lines = [
        "# Test Report",
        "",
        f"Total TC tests executed in this run: {len(rows)}",
        f"Passed: {counts['passed']} | Failed: {counts['failed']} | Errors: {counts['error']} | Skipped: {counts['skipped']}",
        "",
        "Skipped tests are reported honestly with the skip reason. API tests require FastAPI from requirements-dev.txt.",
        "",
        "| Test ID | Test | Status | Objective / Preconditions / Input / Steps / Expected | Detail |",
        "| --- | --- | --- | --- | --- |",
    ]
    for tc, name, status, doc, detail in rows:
        lines.append(f"| {tc} | {name} | {status} | {doc.replace('|', '/')} | {detail.replace('|', '/')} |")
    output = ROOT / "docs/TEST_REPORT.md"
    output.parent.mkdir(exist_ok=True)
    output.write_text("\n".join(lines) + "\n")
    print(f"Wrote {output} with {len(rows)} rows: {counts}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
