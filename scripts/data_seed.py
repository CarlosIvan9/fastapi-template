"""Run from the project root with `uv run python -m scripts.data_seed`.

Running this file by path puts `scripts/`, rather than the project root, on
Python's import path, so imports from the top-level `src` package can fail.
"""

import asyncio
import logging
import os

from dotenv import load_dotenv
from pwdlib import PasswordHash
from sqlalchemy import select

from src.db.engine import get_async_session_factory
from src.db.models import User

logger = logging.getLogger(__name__)

load_dotenv()

password_hash = PasswordHash.recommended()


async def seed_database() -> None:
    """Create the initial superuser if it does not already exist."""
    async_session_factory = get_async_session_factory()
    async with async_session_factory() as session:
        statement = select(User).where(User.email == "carlosivanmn9@gmail.com")
        result = await session.execute(
            statement
        )  # This gave an error in debug mode, but not when running it with uv

        if result.scalar_one_or_none() is None:
            carlos_password = os.getenv("CARLOS_PASSWORD")
            if not carlos_password:
                raise ValueError("CARLOS_PASSWORD environment variable is not set.")

            carlos = User(
                username="carlos",
                email="carlosivanmn9@gmail.com",
                hashed_password=password_hash.hash(carlos_password),
                is_active=True,
                is_superuser=True,
            )

            session.add(carlos)
            await session.commit()


if __name__ == "__main__":
    asyncio.run(seed_database())
    logger.info("Database seeded successfully.")
