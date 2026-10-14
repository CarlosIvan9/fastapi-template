"""Logic to update database with the latest alembic version."""

import logging

import alembic.config

from alembic import command

# Code to update postgresql database with latest alemic version (which was already calculated with the sqlmodel classes)


# needed if your application uses async postgresql, since alembic only works with synchronous postgresql
def map_async_url_to_sync(url: str) -> str:
    """Map an async database URL to a sync database URL.

    Args:
        url (str): The async database URL.

    Returns:
        str: The corresponding sync database URL.

    """
    if url.startswith("postgresql+asyncpg://"):
        return url.replace("postgresql+asyncpg://", "postgresql://")
    elif url.startswith("postgresql+psycopg2://"):
        return url.replace("postgresql+psycopg2://", "postgresql://")
    else:
        raise ValueError(f"Unsupported async database URL: {url}")


# function to run alembic migrations
def run_alembic_migrations(url: str):
    """Run Alembic migrations to update the database schema.

    Args:
        url (str): The database URL.

    """
    # Map async URL to sync URL if necessary
    sync_url = map_async_url_to_sync(url)

    # Configure Alembic
    alembic_cfg = alembic.config.Config("alembic.ini")
    alembic_cfg.set_main_option("sqlalchemy.url", sync_url)
    alembic_cfg.set_main_option("script_location", "src/db/migrations")
    alembic_cfg.set_main_option("verbose", "true")

    # Run migrations
    try:
        command.upgrade(alembic_cfg, "head")
        logging.info("Database migrations completed successfully.")
    except Exception as e:
        logging.error(f"Error running database migrations: {e}")
        raise
