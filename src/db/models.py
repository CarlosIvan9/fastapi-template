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
    """Table to store authorization codes sent by email."""

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id")
    code: str
    expires_at: str | None = None


class Session(SQLModel, table=True):
    """Table to store user sessions."""

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id")
    session_token: str
    expires_at: str | None = None
