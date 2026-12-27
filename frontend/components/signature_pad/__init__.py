"""Reusable Streamlit signature drawing component."""
from __future__ import annotations
from pathlib import Path
import streamlit.components.v1 as components
_component = components.declare_component("signature_pad", path=str(Path(__file__).parent))
def signature_pad(key: str = "signature_pad", height: int = 260):
    return _component(height=height, key=key, default=None)
