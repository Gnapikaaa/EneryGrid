import argparse
from getpass import getpass
import os
import sys
from typing import Sequence

from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core.database import get_session_factory
from app.core.security import validate_password_policy
from app.services.auth import DuplicateEmailError, create_initial_admin


def prompt_admin_details(
    email: str | None = None,
    full_name: str | None = None,
    *,
    from_env: bool = False,
) -> tuple[str, str, str]:
    if from_env:
        resolved_email = (email or os.getenv("ENERGYGRID_ADMIN_EMAIL", "")).strip()
        resolved_name = (full_name or os.getenv("ENERGYGRID_ADMIN_FULL_NAME", "")).strip()
        password = os.getenv("ENERGYGRID_ADMIN_PASSWORD", "")
        if not resolved_email:
            raise ValueError("Admin email is required via --email or ENERGYGRID_ADMIN_EMAIL.")
        if not resolved_name:
            raise ValueError("Full name is required via --full-name or ENERGYGRID_ADMIN_FULL_NAME.")
        if not password:
            raise ValueError("ENERGYGRID_ADMIN_PASSWORD must be set when using --from-env.")
        confirm_password = os.getenv("ENERGYGRID_ADMIN_PASSWORD_CONFIRM")
        if confirm_password is not None and password != confirm_password:
            raise ValueError("Passwords do not match.")
        validate_password_policy(password)
        return resolved_email, resolved_name, password

    resolved_email = (email or input("Admin email: ")).strip()
    resolved_name = (full_name or input("Full name: ")).strip()

    password = getpass("Password: ")
    confirm_password = getpass("Confirm password: ")
    if password != confirm_password:
        raise ValueError("Passwords do not match.")

    validate_password_policy(password)
    return resolved_email, resolved_name, password


def run_create_admin(
    *,
    db: Session,
    email: str | None = None,
    full_name: str | None = None,
    from_env: bool = False,
) -> int:
    try:
        resolved_email, resolved_name, password = prompt_admin_details(
            email=email,
            full_name=full_name,
            from_env=from_env,
        )
        admin = create_initial_admin(
            db,
            email=resolved_email,
            full_name=resolved_name,
            password=password,
        )
    except (ValueError, ValidationError, DuplicateEmailError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print(f"Created administrator account for {admin.email} (id={admin.id}).")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m app.cli.create_admin",
        description="Bootstrap the initial EnergyGrid administrator account interactively.",
    )
    parser.add_argument("--email", help="Administrator email address")
    parser.add_argument("--full-name", help="Administrator full name")
    parser.add_argument(
        "--from-env",
        action="store_true",
        help="Read ENERGYGRID_ADMIN_EMAIL, ENERGYGRID_ADMIN_FULL_NAME, and ENERGYGRID_ADMIN_PASSWORD from environment variables for non-interactive CI bootstrap.",
    )
    args = parser.parse_args(argv)

    session_factory = get_session_factory()
    with session_factory() as db:
        return run_create_admin(
            db=db,
            email=args.email,
            full_name=args.full_name,
            from_env=args.from_env,
        )


if __name__ == "__main__":
    raise SystemExit(main())
