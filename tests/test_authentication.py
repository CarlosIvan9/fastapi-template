"""Test authentication code handling, JWT integrity, and persisted session flow."""

from __future__ import annotations

import asyncio
import hashlib
import hmac
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from src.db.models import AuthorizationCode, Session
from src.services import auth_service


class FakeScalarResult:
    """Expose SQLAlchemy-like scalar results for isolated service behavior tests.

    Attributes:
        item: Scalar result returned from ``scalar_one_or_none``.
        items: Collection returned from ``scalars().all()`` or ``first()``.

    """

    def __init__(self, item: object = None, items: list[object] | None = None) -> None:
        """Initialize a scalar or collection result used by a fake DB session.

        Args:
            item: Optional scalar row.
            items: Optional collection of rows.

        """
        self.item = item
        self.items = items or ([] if item is None else [item])

    def scalar_one_or_none(self) -> object:
        """Return the scalar result in SQLAlchemy's single-or-none style."""
        return self.item

    def scalars(self) -> FakeScalarResult:
        """Return this result as a scalar collection for chained result APIs."""
        return self

    def all(self) -> list[object]:
        """Return all rows in this fake result."""
        return self.items

    def first(self) -> object:
        """Return the first row, or ``None`` for an empty result."""
        return self.items[0] if self.items else None


class FakeAsyncSession:
    """Record async database operations and return configured query results.

    Attributes:
        results: Ordered query results returned by ``execute``.
        added: Objects passed to ``add``.
        deleted: Objects passed to ``delete``.
        commits: Number of commits performed.

    """

    def __init__(self, results: list[FakeScalarResult]) -> None:
        """Create a fake session with a predetermined sequence of query results.

        Args:
            results: Results to return for successive ``execute`` calls.

        """
        self.results = results
        self.added: list[object] = []
        self.deleted: list[object] = []
        self.commits = 0

    async def execute(self, _statement: object) -> FakeScalarResult:
        """Return the next configured database query result."""
        return self.results.pop(0)

    def add(self, item: object) -> None:
        """Record a newly persisted ORM object."""
        self.added.append(item)

    async def delete(self, item: object) -> None:
        """Record an ORM object marked for deletion."""
        self.deleted.append(item)

    async def commit(self) -> None:
        """Record the completion of a fake transaction."""
        self.commits += 1


def test_jwt_signature_and_expiration_are_validated(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Accept a correct token and reject a tampered signature."""
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key-with-at-least-32-bytes")
    token, expires_at = auth_service._create_access_token(42)

    user_id, decoded_expiration = auth_service._decode_access_token(token)

    assert user_id == 42
    assert decoded_expiration == expires_at
    header, payload, signature = token.split(".")
    replacement = "A" if signature[0] != "A" else "B"
    tampered_token = f"{header}.{payload}.{replacement}{signature[1:]}"
    with pytest.raises(ValueError, match="invalid or expired"):
        auth_service._decode_access_token(tampered_token)


def test_expired_jwt_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    """Reject a cryptographically valid token after its expiration time."""
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key-with-at-least-32-bytes")
    monkeypatch.setenv("ACCESS_TOKEN_TTL_MINUTES", "1")
    expired_at = datetime.now(UTC) - timedelta(minutes=1)
    header = auth_service._encode_segment({"alg": "HS256", "typ": "JWT"})
    payload = auth_service._encode_segment(
        {"exp": int(expired_at.timestamp()), "jti": "test", "sub": "42"}
    )
    unsigned = f"{header}.{payload}"
    signature = hmac.new(
        b"test-secret-key-with-at-least-32-bytes",
        unsigned.encode("ascii"),
        hashlib.sha256,
    ).digest()
    encoded_signature = auth_service.base64.urlsafe_b64encode(signature).rstrip(b"=")
    token = f"{unsigned}.{encoded_signature.decode('ascii')}"

    with pytest.raises(ValueError, match="invalid or expired"):
        auth_service._decode_access_token(token)


def test_wrong_code_increments_attempts(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Persist a failed attempt and do not issue a token for an incorrect code."""
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key-with-at-least-32-bytes")
    user = SimpleNamespace(id=8, email="person@example.com", is_active=True)
    issued_code = AuthorizationCode(
        id=2,
        user_id=8,
        code=auth_service._code_digest(8, "123456"),
        expires_at=(datetime.now(UTC) + timedelta(minutes=5)).isoformat(),
        failed_attempts=0,
    )
    session = FakeAsyncSession(
        [FakeScalarResult(item=user), FakeScalarResult(items=[issued_code])]
    )

    with pytest.raises(auth_service.AuthenticationCodeInvalid):
        asyncio.run(
            auth_service.verify_authentication_code(
                session, "PERSON@example.com", "654321"
            )
        )

    assert issued_code.failed_attempts == 1
    assert session.commits == 1
    assert session.added == []


def test_correct_code_is_consumed_and_creates_a_session(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Consume a correct unexpired code and save only the JWT fingerprint."""
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key-with-at-least-32-bytes")
    user = SimpleNamespace(id=9, email="person@example.com", is_active=True)
    issued_code = AuthorizationCode(
        id=3,
        user_id=9,
        code=auth_service._code_digest(9, "789012"),
        expires_at=(datetime.now(UTC) + timedelta(minutes=5)).isoformat(),
        failed_attempts=0,
    )
    session = FakeAsyncSession(
        [FakeScalarResult(item=user), FakeScalarResult(items=[issued_code])]
    )

    token, token_expires_at = asyncio.run(
        auth_service.verify_authentication_code(
            session, "person@example.com", "789012"
        )
    )

    saved_session = next(item for item in session.added if isinstance(item, Session))
    assert token.startswith("ey")
    assert token_expires_at > datetime.now(UTC)
    assert saved_session.user_id == user.id
    assert saved_session.session_token == auth_service._token_digest(token)
    assert saved_session.session_token != token
    assert issued_code in session.deleted
    assert session.commits == 1


def test_code_request_never_persists_plaintext(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Store an HMAC digest and deliver a generated code only via mocked SMTP."""
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key-with-at-least-32-bytes")
    monkeypatch.setenv("SMTP_HOST", "smtp.example.com")
    monkeypatch.setenv("SMTP_USERNAME", "test@example.com")
    monkeypatch.setenv("SMTP_PASSWORD", "smtp-password")
    user = SimpleNamespace(id=12, email="person@example.com", is_active=True)
    session = FakeAsyncSession(
        [FakeScalarResult(item=user), FakeScalarResult(items=[])]
    )
    send_email = AsyncMock()
    monkeypatch.setattr(auth_service, "run_in_threadpool", send_email)

    delivered = asyncio.run(
        auth_service.request_authentication_code(
            session, " PERSON@example.com "
        )
    )

    stored_code = next(
        item for item in session.added if isinstance(item, AuthorizationCode)
    )
    assert delivered is True
    assert send_email.await_args.args[0] == auth_service._send_authentication_email
    assert send_email.await_args.args[1] == "person@example.com"
    assert send_email.await_args.args[2].isdigit()
    assert len(send_email.await_args.args[2]) == auth_service.AUTH_CODE_LENGTH
    assert stored_code.code == auth_service._code_digest(
        user.id, send_email.await_args.args[2]
    )
    assert stored_code.code != send_email.await_args.args[2]
    assert stored_code.failed_attempts == 0
    assert session.commits == 1


def test_unregistered_email_does_not_send_code(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Avoid sending email or requiring SMTP configuration for unknown users."""
    session = FakeAsyncSession([FakeScalarResult()])
    send_email = Mock()
    monkeypatch.setattr(auth_service, "_send_authentication_email", send_email)

    delivered = asyncio.run(
        auth_service.request_authentication_code(
            session, "unknown@example.com"
        )
    )

    assert delivered is False
    assert send_email.call_count == 0
    assert session.added == []


def test_expired_authentication_code_is_removed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Reject and delete an email code whose database expiry has passed."""
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key-with-at-least-32-bytes")
    user = SimpleNamespace(id=13, email="person@example.com", is_active=True)
    expired_code = AuthorizationCode(
        id=4,
        user_id=13,
        code=auth_service._code_digest(13, "234567"),
        expires_at=(datetime.now(UTC) - timedelta(seconds=1)).isoformat(),
        failed_attempts=0,
    )
    session = FakeAsyncSession(
        [FakeScalarResult(item=user), FakeScalarResult(items=[expired_code])]
    )

    with pytest.raises(auth_service.AuthenticationCodeInvalid):
        asyncio.run(
            auth_service.verify_authentication_code(
                session, "person@example.com", "234567"
            )
        )

    assert expired_code in session.deleted
    assert session.added == []
    assert session.commits == 1


def test_revoked_access_token_cannot_authenticate(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Reject a validly signed JWT after its persisted session is revoked."""
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key-with-at-least-32-bytes")
    token, expires_at = auth_service._create_access_token(14)
    stored_session = SimpleNamespace(
        user_id=14,
        session_token=auth_service._token_digest(token),
        expires_at=expires_at.isoformat(),
    )
    revoke_session = FakeAsyncSession([FakeScalarResult(item=stored_session)])
    asyncio.run(auth_service.revoke_access_token(revoke_session, token))

    authentication_session = FakeAsyncSession(
        [FakeScalarResult(item=stored_session)]
    )
    current_user = asyncio.run(
        auth_service.get_user_for_access_token(authentication_session, token)
    )

    assert auth_service._parse_expiration(stored_session.expires_at) <= datetime.now(
        UTC
    )
    assert current_user is None
    assert revoke_session.commits == 1
