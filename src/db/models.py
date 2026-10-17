"""All tables needed for fastapi, as SQLModel classes."""

from sqlmodel import Field, SQLModel


class User(SQLModel, table=True):
    """Table to store user information."""

    id: int | None = Field(default=None, primary_key=True)
    username: str = Field(index=True, unique=True)
    email: str = Field(index=True, unique=True)
    hashed_password: str
    is_active: bool = Field(default=True)
    is_superuser: bool = Field(default=False)


class AuthorizationCode(SQLModel, table=True):
    """Persist one-time email authentication-code digests and expiry state.

    The ``code`` column stores a keyed digest rather than the plaintext code.
    ``failed_attempts`` limits guesses against each issued code.
    """

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id")
    code: str
    expires_at: str | None = None
    failed_attempts: int = Field(default=0)


class Session(SQLModel, table=True):
    """Persist revocable JWT sessions using a one-way token fingerprint."""

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id")
    session_token: str
    expires_at: str | None = None
