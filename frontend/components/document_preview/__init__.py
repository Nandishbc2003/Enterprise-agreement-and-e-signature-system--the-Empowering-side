"""Document preview renderer for Streamlit."""
from __future__ import annotations
import html
import streamlit as st

def document_preview(title: str, body: str, height: int = 620) -> None:
    paragraphs = []
    for block in (body or "").split("\n"):
        text = block.strip()
        if not text:
            paragraphs.append("<div class='spacer'></div>")
        elif len(text) < 100 and (text[:2].rstrip(".").isdigit() or text in ("Agreement details", "Signatures")):
            paragraphs.append(f"<h3>{html.escape(text)}</h3>")
        else:
            paragraphs.append(f"<p>{html.escape(text)}</p>")
    page = f"""
    <style>
      .doc {{ background:white; color:#172033; border:1px solid #d8e0f3; border-radius:18px; padding:34px; box-shadow:0 18px 45px rgba(31,45,90,.12); font-family: Georgia, serif; line-height:1.65; max-height:{height}px; overflow:auto; }}
      .doc h1 {{ font-family: Inter, Arial, sans-serif; font-size:28px; line-height:1.2; }}
      .doc h3 {{ font-family: Inter, Arial, sans-serif; margin-top:24px; }}
      .spacer {{ height:10px; }}
    </style>
    <div class="doc"><h1>{html.escape(title or 'Agreement')}</h1>{''.join(paragraphs)}</div>
    """
    st.markdown(page, unsafe_allow_html=True)
