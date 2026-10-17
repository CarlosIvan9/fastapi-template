"""Add a failed-attempt counter to authorization codes.

Revision ID: 20261017_auth_attempts
Revises: 888732cb4873
Create Date: 2026-10-17
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "20261017_auth_attempts"
down_revision: str | Sequence[str] | None = "888732cb4873"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add the attempt counter, initializing existing records to zero."""
    op.add_column(
        "authorizationcode",
        sa.Column("failed_attempts", sa.Integer(), server_default="0", nullable=False),
    )
    op.alter_column("authorizationcode", "failed_attempts", server_default=None)


def downgrade() -> None:
    """Remove the authentication-code attempt counter."""
    op.drop_column("authorizationcode", "failed_attempts")
