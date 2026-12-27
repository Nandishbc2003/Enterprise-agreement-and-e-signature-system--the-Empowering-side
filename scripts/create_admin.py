"""Create the first Super Administrator from environment variables or prompts."""
from __future__ import annotations

import getpass
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.factory import get_service


def main() -> None:
    service = get_service()
    organization = os.getenv("ADMIN_ORGANIZATION") or input("Organization name: ")
    name = os.getenv("ADMIN_NAME") or input("Administrator full name: ")
    email = os.getenv("ADMIN_EMAIL") or input("Administrator email: ")
    password = os.getenv("ADMIN_PASSWORD") or getpass.getpass("Administrator password: ")
    result = service.register_organization(organization, name, email, password, role_name="Super Administrator")
    print(f"Created Super Administrator {result['user']['email']} for {result['organization']['name']}")
    if result["email_simulated"]:
        print("Email is simulated. Verification token:", result["verification_token"])


if __name__ == "__main__":
    main()
