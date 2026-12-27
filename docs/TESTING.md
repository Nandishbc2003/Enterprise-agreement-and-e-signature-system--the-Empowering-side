# Testing

100 numbered tests TC001-TC100 in `tests/unit`, `tests/integration`, `tests/security`, each with objective, preconditions, input, steps, and expected result in its docstring. Isolated temporary SQLite per test. Run:

```bash
pip install -r requirements-dev.txt
pytest tests --ignore=tests/e2e -q --junitxml=test-results/junit.xml
python scripts/generate_test_report.py
python scripts/verify_project.py
```

Browser E2E in `tests/e2e` requires `E2E_BASE_URL` pointing at a running Streamlit server. See `docs/TEST_REPORT.md` for the latest executed results, including honest skip reasons.
