"""Reusable Streamlit browser geolocation consent component."""
from __future__ import annotations
from pathlib import Path
import streamlit.components.v1 as components
_component = components.declare_component("geolocation", path=str(Path(__file__).parent))
def geolocation(key: str = "geolocation"):
    return _component(key=key, default=None)
