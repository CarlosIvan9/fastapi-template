"""Provide reusable database lookups for user accounts.

Authentication and other API services use these helpers to retrieve account
records consistently while keeping account queries separate from token logic.
"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.models import User


async def get_user_by_email(session: AsyncSession, email: str) -> User | None:
    """Return the account matching an email address, ignoring letter case.

    Args:
        session: Active asynchronous SQLModel database session.
        email: Email address to search for; surrounding whitespace is ignored.

    Returns:
        The matching user row, or ``None`` when no account has that email.

    """
    result = await session.execute(
        select(User).filter_by(email=email.strip().lower())
    )
    return result.scalar_one_or_none()


async def get_user_by_id(session: AsyncSession, user_id: int) -> User | None:
    """Return the account with the specified primary key, if it exists.

    Args:
        session: Active asynchronous SQLModel database session.
        user_id: Positive primary key of the account to retrieve.

    Returns:
        The matching user row, or ``None`` when no account has that ID.

    """
    result = await session.execute(select(User).filter_by(id=user_id))
    return result.scalar_one_or_none()
