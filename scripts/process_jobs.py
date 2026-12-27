"""Run email, reminder, and expiration jobs once."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.factory import get_service

if __name__ == "__main__":
    print(get_service().process_background_jobs())
