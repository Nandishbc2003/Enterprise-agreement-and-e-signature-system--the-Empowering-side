"""Background job runner for email, reminders, and expirations.

Run once: python -m backend.workers.jobs --once
Run loop: python -m backend.workers.jobs --interval 60
Production can run this as a separate worker process or scheduled job.
"""
from __future__ import annotations

import argparse
import time

from backend.factory import get_service


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--interval", type=int, default=60)
    args = parser.parse_args()
    service = get_service()
    while True:
        print(service.process_background_jobs())
        if args.once:
            break
        time.sleep(max(10, args.interval))


if __name__ == "__main__":
    main()
