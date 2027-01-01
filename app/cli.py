"""Operator commands: python -m app.cli {create-admin|disable-user|enable-user} EMAIL"""

import argparse
import asyncio
import getpass
import sys

from pydantic import ValidationError

from app.core.errors import DomainError
from app.db.session import SessionFactory, engine
from app.models.models import UserRole
from app.schemas.user import UserCreate
from app.services.auth_service import AuthService


async def create_admin(data: UserCreate) -> None:
    try:
        async with SessionFactory() as session:
            await AuthService(session).register(data.email, data.password, UserRole.ADMIN)
    finally:
        await engine.dispose()


async def set_active(email: str, active: bool) -> None:
    try:
        async with SessionFactory() as session:
            await AuthService(session).set_active(email, active)
    finally:
        await engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["create-admin", "disable-user", "enable-user"])
    parser.add_argument("email")
    args = parser.parse_args()
    try:
        if args.command == "create-admin":
            data = UserCreate(email=args.email, password=getpass.getpass())
            asyncio.run(create_admin(data))
        else:
            asyncio.run(set_active(args.email, args.command == "enable-user"))
    except (ValidationError, DomainError) as exc:
        sys.exit(str(exc))
    print("Done")


if __name__ == "__main__":
    main()
