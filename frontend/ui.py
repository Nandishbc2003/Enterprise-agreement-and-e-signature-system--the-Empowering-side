"""Shared Streamlit UI helpers and design tokens."""
from __future__ import annotations

import html
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
STATUS_CLASS = {
    "Completed": "badge-completed",
    "Draft": "badge-draft",
    "Sent": "badge-sent",
    "Viewed": "badge-viewed",
    "Partially Signed": "badge-partially-signed",
    "Declined": "badge-declined",
    "Expired": "badge-expired",
    "Cancelled": "badge-cancelled",
}


def apply_theme() -> None:
    css_path = ROOT / "frontend" / "assets" / "css" / "app.css"
    if css_path.exists():
        st.markdown(f"<style>{css_path.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


def hero(title: str, subtitle: str) -> None:
    st.markdown(f"<div class='hero'><h1>{html.escape(title)}</h1><p>{html.escape(subtitle)}</p></div>", unsafe_allow_html=True)


def status_badge(status: str) -> str:
    css = STATUS_CLASS.get(status, "")
    return f"<span class='badge {css}'>{html.escape(status or 'Unknown')}</span>"


def empty_state(title: str, message: str) -> None:
    st.markdown(f"<div class='empty'><h3>{html.escape(title)}</h3><p>{html.escape(message)}</p></div>", unsafe_allow_html=True)


def card(title: str, body: str) -> None:
    st.markdown(f"<div class='card'><h3>{html.escape(title)}</h3><p>{html.escape(body)}</p></div>", unsafe_allow_html=True)


def error_box(exc: Exception) -> None:
    st.error(str(exc))


def success_box(message: str) -> None:
    st.success(message)
