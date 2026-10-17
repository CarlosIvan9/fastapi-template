"""Expose email-code login, JWT verification, logout, and authenticated-user APIs."""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.engine import get_async_session
from src.db.models import User
from src.services.auth_service import (
    AuthenticationCodeInvalid,
    AuthenticationConfigurationError,
    EmailDeliveryError,
    get_user_for_access_token,
    request_authentication_code,
    revoke_access_token,
    verify_authentication_code,
)

router = APIRouter(prefix="/auth", tags=["authentication"])
bearer_scheme = HTTPBearer(auto_error=False)


class EmailCodeRequest(BaseModel):
    """Represent an email address requesting a one-time sign-in code."""

    email: str = Field(
        min_length=6,
        max_length=320,
        pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$",
    )


class EmailCodeVerification(EmailCodeRequest):
    """Represent the registered email and six-digit code to verify."""

    code: str = Field(pattern=r"^\d{6}$")


class AccessTokenResponse(BaseModel):
    """Return the bearer token and its declared lifetime to a verified user."""

    access_token: str
    token_type: str = "bearer"
    expires_at: datetime


class MessageResponse(BaseModel):
    """Return a concise status message for auth actions without token data."""

    message: str


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    session: Annotated[AsyncSession, Depends(get_async_session)],
) -> User:
    """Resolve a bearer token to its active user and enforce DB-backed revocation.

    Args:
        credentials: Optional bearer credentials supplied in the Authorization
            header.
        session: Request-scoped asynchronous database session.

    Returns:
        The active database user represented by the token.

    Raises:
        HTTPException: With 401 when the token is invalid, expired, or revoked.
        HTTPException: With 503 when required authentication configuration is
            unavailable.

    """
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="A bearer authentication token is required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        user = await get_user_for_access_token(session, credentials.credentials)
    except AuthenticationConfigurationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


@router.post(
    "/request-code",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=MessageResponse,
)
async def request_code(
    request: EmailCodeRequest,
    session: Annotated[AsyncSession, Depends(get_async_session)],
) -> MessageResponse:
    """Email a temporary login code without disclosing whether the account exists.

    Args:
        request: Request body containing the account email address.
        session: Request-scoped asynchronous database session.

    Returns:
        A generic 202 response for both known and unknown email addresses.

    Raises:
        HTTPException: With 502 if SMTP cannot deliver a code, or 503 if auth
            configuration is invalid.

    """
    try:
        await request_authentication_code(session, request.email)
    except EmailDeliveryError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc
    except AuthenticationConfigurationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    return MessageResponse(
        message="If that account exists, an authentication code has been sent."
    )


@router.post("/verify-code", response_model=AccessTokenResponse)
async def verify_code(
    request: EmailCodeVerification,
    session: Annotated[AsyncSession, Depends(get_async_session)],
) -> AccessTokenResponse:
    """Validate and consume an email code, then issue a persisted access JWT.

    Args:
        request: Body containing the account email and six-digit code.
        session: Request-scoped asynchronous database session.

    Returns:
        A bearer JWT and its expiration timestamp.

    Raises:
        HTTPException: With 401 for invalid, expired, or exhausted codes and 503
            when required signing configuration is invalid.

    """
    try:
        token, expires_at = await verify_authentication_code(
            session, request.email, request.code
        )
    except AuthenticationCodeInvalid as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="The email or authentication code is invalid or expired.",
        ) from exc
    except AuthenticationConfigurationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    return AccessTokenResponse(access_token=token, expires_at=expires_at)


@router.post("/logout", response_model=MessageResponse)
async def logout(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    session: Annotated[AsyncSession, Depends(get_async_session)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> MessageResponse:
    """Revoke the current bearer token by expiring its persisted session.

    Args:
        credentials: Bearer credentials supplied in the Authorization header.
        session: Request-scoped asynchronous database session.
        current_user: User resolved by the authentication dependency.

    Returns:
        Confirmation that the token has been revoked.

    """
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="A bearer authentication token is required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if current_user.id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="The authenticated user is invalid.",
        )
    await revoke_access_token(session, credentials.credentials)
    return MessageResponse(message="You have been logged out.")


@router.get("/me")
async def read_current_user(
    current_user: Annotated[User, Depends(get_current_user)],
) -> dict[str, str | int]:
    """Provide a small protected endpoint demonstrating token-based access.

    Args:
        current_user: Active account resolved from the bearer JWT and DB session.

    Returns:
        The authenticated user's numeric ID and email address.

    """
    if current_user.id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="The authenticated user is invalid.",
        )
    return {"id": current_user.id, "email": current_user.email}
