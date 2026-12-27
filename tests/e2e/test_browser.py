"""Browser end-to-end smoke test.

Run with a live Streamlit server:
    streamlit run app.py --server.port 8501
    E2E_BASE_URL=http://localhost:8501 pytest tests/e2e -q
"""
import os

import pytest

BASE_URL = os.getenv("E2E_BASE_URL")

pytestmark = pytest.mark.skipif(not BASE_URL, reason="Set E2E_BASE_URL to a running Streamlit server for browser tests")


def test_login_page_loads():
    """Objective: login page loads in browser | Preconditions: Streamlit server running | Input: E2E_BASE_URL | Steps: open page, wait for app title | Expected: Agreement Management System visible"""
    playwright = pytest.importorskip("playwright.sync_api")
    with playwright.sync_playwright() as runner:
        browser = runner.chromium.launch()
        page = browser.new_page()
        page.goto(BASE_URL, wait_until="networkidle", timeout=60000)
        page.wait_for_timeout(3000)
        content = page.content()
        browser.close()
    assert "Agreement" in content
