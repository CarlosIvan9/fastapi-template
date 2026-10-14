"""Yes. This is a small but very important piece of code for connecting a Python application to a database using SQLAlchemy asynchronously.

The main idea is:

Create a database connection → create database sessions → provide a session whenever the application needs to talk to the database.
"""

# Code to connect to the database

import os

from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker


# Function to create an async database engine
def get_async_engine():
    """Create an asynchronous SQLAlchemy engine for the database.

    Returns:
        AsyncEngine: An asynchronous SQLAlchemy engine.

    """
    # Get the database URL from environment variables
    database_url = os.getenv("DB_URL")
    if not database_url:
        raise ValueError("DB_URL environment variable is not set.")

    url = make_url(database_url)
    if url.drivername == "postgresql":
        url = url.set(drivername="postgresql+asyncpg")

    # Create and return the async engine
    return create_async_engine(url, echo=True)


# Function to create an async session factory
def get_async_session_factory():
    """Create an asynchronous session factory for the database.

    Returns:
        sessionmaker: An asynchronous session factory.

    """
    # Create the async engine
    async_engine = get_async_engine()

    # Create and return the async session factory
    return sessionmaker(  # sessionmaker is basically a factory for creating sessions.
        bind=async_engine,
        class_=AsyncSession,  # make the session async. That allows you to do things like "result = await session.execute(...)" instead of blocking the application while the database operation happens.
        expire_on_commit=False,  # Don't automatically expire the objects after committing." Their are present after await session.commit()
    )


# Function to get an async session
async def get_async_session():
    """Create and returns an asynchronous database session.

    Returns:
        AsyncSession: An asynchronous database session.

    """
    # Create the async session factory
    async_session_factory = get_async_session_factory()

    # Create and return an async session
    async with async_session_factory() as session:
        yield session
