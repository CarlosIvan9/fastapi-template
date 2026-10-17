"""Implement email-code authentication, signed tokens, and database sessions.

The service layer owns authentication persistence and email delivery. It uses
the existing SQLModel user, authorization-code, and session tables, while
requiring an application-managed JWT secret and SMTP configuration.
"""

import base64
import binascii
import hashlib
import hmac
import json
import os
import secrets
import smtplib
import ssl
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from email.message import EmailMessage
from typing import Any

from fastapi.concurrency import run_in_threadpool
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.models import AuthorizationCode, Session, User
from src.services.user_service import get_user_by_email, get_user_by_id

AUTH_CODE_LENGTH = 6
MAX_AUTH_CODE_ATTEMPTS = 5
DEFAULT_AUTH_CODE_TTL_MINUTES = 10
DEFAULT_ACCESS_TOKEN_TTL_MINUTES = 30


class AuthenticationCodeInvalid(Exception):
    """Signal an unknown, expired, exhausted, or incorrect authentication code."""


class EmailDeliveryError(Exception):
    """Signal that SMTP rejected or could not deliver an authentication code."""


class AuthenticationConfigurationError(RuntimeError):
    """Signal missing or invalid authentication-related environment settings."""


@dataclass(frozen=True)
class EmailSettings:
    """Hold the SMTP connection settings required to send one authentication email.

    Attributes:
        host: SMTP server hostname.
        port: SMTP server port; port 465 uses implicit TLS.
        username: SMTP login and default sender address.
        password: SMTP login password.
        sender: Optional sender address shown to the recipient.

    """

    host: str
    port: int
    username: str
    password: str
    sender: str


def _utc_now() -> datetime:
    """Return the current timezone-aware UTC time for all auth comparisons."""
    return datetime.now(UTC)


def _positive_environment_integer(name: str, default: int) -> int:
    """Read a positive integer setting or raise an actionable configuration error.

    Args:
        name: Environment variable containing the integer setting.
        default: Value used when the variable is not set.

    Returns:
        The positive integer setting.

    Raises:
        AuthenticationConfigurationError: If the setting is not a positive integer.

    """
    raw_value = os.getenv(name)
    if raw_value is None:
        return default
    try:
        value = int(raw_value)
    except ValueError as exc:
        raise AuthenticationConfigurationError(
            f"{name} must be a positive integer."
        ) from exc
    if value <= 0:
        raise AuthenticationConfigurationError(f"{name} must be a positive integer.")
    return value


def _jwt_secret() -> bytes:
    """Return the required application signing secret as bytes.

    Raises:
        AuthenticationConfigurationError: If no usable JWT secret is configured.

    """
    secret = os.getenv("JWT_SECRET_KEY")
    if secret is None or len(secret.encode("utf-8")) < 32:
        raise AuthenticationConfigurationError(
            "JWT_SECRET_KEY must be configured with at least 32 bytes."
        )
    return secret.encode("utf-8")


def _email_settings() -> EmailSettings:
    """Load and validate SMTP settings before creating an authorization code.

    Raises:
        AuthenticationConfigurationError: If required SMTP settings are missing
            or the configured port is invalid.

    """
    host = os.getenv("SMTP_HOST")
    username = os.getenv("SMTP_USERNAME")
    password = os.getenv("SMTP_PASSWORD")
    port = _positive_environment_integer("SMTP_PORT", 587)
    if not host or not username or not password:
        raise AuthenticationConfigurationError(
            "SMTP_HOST, SMTP_USERNAME, and SMTP_PASSWORD must be configured."
        )
    return EmailSettings(
        host=host,
        port=port,
        username=username,
        password=password,
        sender=os.getenv("SMTP_FROM_ADDRESS", username),
    )


def _code_digest(user_id: int, code: str) -> str:
    """Return a keyed digest so a database leak does not reveal live codes.

    Args:
        user_id: Account ID the code is bound to.
        code: Six-digit code to digest.

    Returns:
        A hexadecimal HMAC-SHA256 digest.

    """
    message = f"email-code:{user_id}:{code}".encode()
    return hmac.new(_jwt_secret(), message, hashlib.sha256).hexdigest()


def _token_digest(token: str) -> str:
    """Return the database fingerprint used to revoke a bearer token.

    Args:
        token: Complete signed JWT.

    Returns:
        A hexadecimal SHA-256 digest of the token.

    """
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _encode_segment(value: dict[str, Any]) -> str:
    """Serialize a JWT JSON object into an unpadded base64url segment.

    Args:
        value: JSON-compatible object to encode.

    Returns:
        The compact base64url-encoded JSON object.

    """
    serialized = json.dumps(value, separators=(",", ":"), sort_keys=True).encode(
        "utf-8"
    )
    return base64.urlsafe_b64encode(serialized).rstrip(b"=").decode("ascii")


def _decode_segment(value: str) -> dict[str, Any]:
    """Decode one JWT JSON segment and reject malformed or non-object values.

    Args:
        value: Unpadded base64url JWT segment.

    Returns:
        The decoded JSON object.

    Raises:
        ValueError: If the segment is invalid or does not decode to an object.

    """
    padding = "=" * (-len(value) % 4)
    decoded = base64.b64decode(value + padding, altchars=b"-_", validate=True)
    result = json.loads(decoded)
    if not isinstance(result, dict):
        raise ValueError("JWT segments must be JSON objects.")
    return result


def _create_access_token(user_id: int) -> tuple[str, datetime]:
    """Create an HS256 JWT with issuer-independent identity and expiration claims.

    Args:
        user_id: Positive database user ID to place in the subject claim.

    Returns:
        A tuple containing the compact JWT and its UTC expiration time.

    Raises:
        AuthenticationConfigurationError: If JWT settings are invalid.
        ValueError: If the configured token lifetime is invalid.

    """
    expires_at = (
        _utc_now()
        + timedelta(
            minutes=_positive_environment_integer(
                "ACCESS_TOKEN_TTL_MINUTES", DEFAULT_ACCESS_TOKEN_TTL_MINUTES
            )
        )
    ).replace(microsecond=0)
    issued_at = _utc_now()
    header = _encode_segment({"alg": "HS256", "typ": "JWT"})
    payload = _encode_segment(
        {
            "exp": int(expires_at.timestamp()),
            "iat": int(issued_at.timestamp()),
            "jti": secrets.token_urlsafe(16),
            "sub": str(user_id),
        }
    )
    unsigned_token = f"{header}.{payload}"
    signature = hmac.new(
        _jwt_secret(), unsigned_token.encode("ascii"), hashlib.sha256
    ).digest()
    encoded_signature = base64.urlsafe_b64encode(signature).rstrip(b"=").decode("ascii")
    return f"{unsigned_token}.{encoded_signature}", expires_at


def _decode_access_token(token: str) -> tuple[int, datetime]:
    """Verify an HS256 JWT and return its user ID and UTC expiration.

    Args:
        token: Compact JWT supplied by the client.

    Returns:
        A tuple containing the subject user ID and expiration time.

    Raises:
        ValueError: If the token is malformed, has an invalid signature, or expired.
        AuthenticationConfigurationError: If the signing secret is unavailable.

    """
    try:
        header_segment, payload_segment, signature_segment = token.split(".")
        header = _decode_segment(header_segment)
        payload = _decode_segment(payload_segment)
        supplied_signature = base64.b64decode(
            signature_segment + "=" * (-len(signature_segment) % 4),
            altchars=b"-_",
            validate=True,
        )
        subject = payload["sub"]
        expiration = payload["exp"]
        token_id = payload["jti"]
        if (
            header.get("alg") != "HS256"
            or header.get("typ") != "JWT"
            or not isinstance(subject, str)
            or not subject.isdecimal()
            or int(subject) <= 0
            or isinstance(expiration, bool)
            or not isinstance(expiration, int)
            or not isinstance(token_id, str)
            or not token_id
        ):
            raise ValueError("JWT claims are invalid.")
        expected_signature = hmac.new(
            _jwt_secret(),
            f"{header_segment}.{payload_segment}".encode("ascii"),
            hashlib.sha256,
        ).digest()
        if not hmac.compare_digest(supplied_signature, expected_signature):
            raise ValueError("JWT signature is invalid.")
        expires_at = datetime.fromtimestamp(expiration, UTC)
        if expires_at <= _utc_now():
            raise ValueError("JWT has expired.")
        return int(subject), expires_at
    except AuthenticationConfigurationError:
        raise
    except (
        binascii.Error,
        KeyError,
        OverflowError,
        TypeError,
        UnicodeDecodeError,
        ValueError,
        json.JSONDecodeError,
    ) as exc:
        raise ValueError("JWT is invalid or expired.") from exc


def _parse_expiration(value: str | None) -> datetime | None:
    """Parse a database ISO timestamp as timezone-aware UTC.

    Args:
        value: ISO-formatted timestamp from an existing auth-table column.

    Returns:
        The parsed UTC timestamp, or ``None`` when the column is empty or invalid.

    """
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def _send_authentication_email(
    recipient: str, code: str, settings: EmailSettings
) -> None:
    """Deliver the one-time code over SMTP using TLS.

    Args:
        recipient: Registered user's email address.
        code: Six-digit authentication code.
        settings: Validated SMTP connection settings.

    Raises:
        OSError: If the SMTP server cannot be reached.
        smtplib.SMTPException: If SMTP rejects the connection or message.

    """
    message = EmailMessage()
    message["Subject"] = "Your sign-in code"
    message["From"] = settings.sender
    message["To"] = recipient
    message.set_content(
        f"Your sign-in code is {code}. It expires in "
        f"{_positive_environment_integer('AUTH_CODE_TTL_MINUTES', DEFAULT_AUTH_CODE_TTL_MINUTES)} "
        "minutes. If you did not request this code, you can ignore this email."
    )
    context = ssl.create_default_context()
    if settings.port == 465:
        with smtplib.SMTP_SSL(
            settings.host, settings.port, context=context, timeout=10
        ) as smtp:
            smtp.login(settings.username, settings.password)
            smtp.send_message(message)
    else:
        with smtplib.SMTP(settings.host, settings.port, timeout=10) as smtp:
            smtp.starttls(context=context)
            smtp.login(settings.username, settings.password)
            smtp.send_message(message)


async def request_authentication_code(session: AsyncSession, email: str) -> bool:
    """Create, persist, and email a short-lived code for an active registered user.

    Previous codes for the account are removed when a new code is issued. The
    database stores a keyed digest rather than the usable six-digit code.

    Args:
        session: Active asynchronous SQLModel database session.
        email: User email address; matching is case-insensitive.

    Returns:
        ``True`` when a code was sent, or ``False`` when the account is unknown
        or inactive so the API can avoid disclosing account existence.

    Raises:
        AuthenticationConfigurationError: If secret, SMTP, or TTL settings are
            absent or invalid.
        EmailDeliveryError: If the generated code could not be delivered.

    """
    normalized_email = email.strip().lower()
    user = await get_user_by_email(session, normalized_email)
    if user is None or user.id is None or not user.is_active:
        return False

    settings = _email_settings()
    code_ttl = _positive_environment_integer(
        "AUTH_CODE_TTL_MINUTES", DEFAULT_AUTH_CODE_TTL_MINUTES
    )
    _jwt_secret()
    previous_codes_result = await session.execute(
        select(AuthorizationCode).filter_by(user_id=user.id)
    )
    for previous_code in previous_codes_result.scalars().all():
        await session.delete(previous_code)

    code = f"{secrets.randbelow(10**AUTH_CODE_LENGTH):0{AUTH_CODE_LENGTH}d}"
    authorization_code = AuthorizationCode(
        user_id=user.id,
        code=_code_digest(user.id, code),
        expires_at=(_utc_now() + timedelta(minutes=code_ttl)).isoformat(),
        failed_attempts=0,
    )
    session.add(authorization_code)
    await session.commit()
    try:
        await run_in_threadpool(
            _send_authentication_email, normalized_email, code, settings
        )
    except (OSError, smtplib.SMTPException) as exc:
        await session.delete(authorization_code)
        await session.commit()
        raise EmailDeliveryError(
            "The authentication email could not be delivered."
        ) from exc
    return True


async def verify_authentication_code(
    session: AsyncSession, email: str, code: str
) -> tuple[str, datetime]:
    """Consume a valid email code and create a persisted JWT session.

    The code is bound to its account, expires after the configured lifetime,
    and is accepted at most once. Incorrect attempts increment a database
    counter and exhaust the code after five failures.

    Args:
        session: Active asynchronous SQLModel database session.
        email: Email address associated with the requested code.
        code: Six-digit code submitted by the user.

    Returns:
        The signed JWT and its UTC expiration time.

    Raises:
        AuthenticationCodeInvalid: If the user or latest code is unavailable,
            expired, exhausted, or does not match.
        AuthenticationConfigurationError: If JWT settings are absent or invalid.

    """
    normalized_email = email.strip().lower()
    user = await get_user_by_email(session, normalized_email)
    if user is None or user.id is None or not user.is_active:
        raise AuthenticationCodeInvalid

    code_result = await session.execute(
        select(AuthorizationCode)
        .filter_by(user_id=user.id)
        .order_by(text("id DESC"))
    )
    authorization_code = code_result.scalars().first()
    if authorization_code is None:
        raise AuthenticationCodeInvalid

    expiration = _parse_expiration(authorization_code.expires_at)
    if (
        expiration is None
        or expiration <= _utc_now()
        or authorization_code.failed_attempts >= MAX_AUTH_CODE_ATTEMPTS
    ):
        await session.delete(authorization_code)
        await session.commit()
        raise AuthenticationCodeInvalid

    supplied_digest = _code_digest(user.id, code)
    if not hmac.compare_digest(authorization_code.code, supplied_digest):
        authorization_code.failed_attempts += 1
        await session.commit()
        raise AuthenticationCodeInvalid

    token, token_expires_at = _create_access_token(user.id)
    session.add(
        Session(
            user_id=user.id,
            session_token=_token_digest(token),
            expires_at=token_expires_at.isoformat(),
        )
    )
    await session.delete(authorization_code)
    await session.commit()
    return token, token_expires_at


async def get_user_for_access_token(session: AsyncSession, token: str) -> User | None:
    """Return the active user only when the JWT and its database session are valid.

    Args:
        session: Active asynchronous SQLModel database session.
        token: Bearer token presented by the client.

    Returns:
        The active user, or ``None`` for invalid, expired, revoked, or inactive
        credentials.

    Raises:
        AuthenticationConfigurationError: If the JWT signing key is missing.

    """
    try:
        user_id, token_expires_at = _decode_access_token(token)
    except ValueError:
        return None

    session_result = await session.execute(
        select(Session).filter_by(
            user_id=user_id,
            session_token=_token_digest(token),
        )
    )
    stored_session = session_result.scalar_one_or_none()
    if stored_session is None:
        return None
    session_expires_at = _parse_expiration(stored_session.expires_at)
    if (
        session_expires_at is None
        or session_expires_at <= _utc_now()
        or session_expires_at != token_expires_at
    ):
        return None

    user = await get_user_by_id(session, user_id)
    if user is None or user.id is None or not user.is_active:
        return None
    return user


async def revoke_access_token(session: AsyncSession, token: str) -> None:
    """Expire a previously validated bearer-token session in the database.

    Args:
        session: Active asynchronous SQLModel database session.
        token: Validated JWT to revoke.

    Raises:
        LookupError: If no persisted session matches the supplied token.

    """
    result = await session.execute(
        select(Session).filter_by(session_token=_token_digest(token))
    )
    stored_session = result.scalar_one_or_none()
    if stored_session is None:
        raise LookupError("The active token session could not be found.")
    stored_session.expires_at = _utc_now().isoformat()
    await session.commit()
