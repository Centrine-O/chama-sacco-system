"""Create a system admin from the terminal.

Run from the backend folder: .venv/bin/python -m app.modules.auth.create_admin
"""

import sys
from getpass import getpass

from app.core.database import SessionLocal
from app.modules.auth.service import create_user


def main() -> None:
    full_name = input("Full name: ")
    phone = input("Phone number: ")
    password = getpass("Password (hidden while you type): ")
    if getpass("Same password again: ") != password:
        sys.exit("The passwords do not match. Nothing was saved.")

    with SessionLocal() as db:
        try:
            user = create_user(db, full_name, phone, password, is_system_admin=True)
        except ValueError as error:
            sys.exit(f"{error}. Nothing was saved.")
        db.commit()
        print(f"System admin created: {user.full_name}, {user.phone}")


if __name__ == "__main__":
    main()
