# fastapi-template
FastAPI template that follows good practices

## Email-code authentication

The API supports registered, active users signing in with a one-time code:

1. `POST /auth/request-code` with `{"email": "user@example.com"}` emails a
   six-digit code. The generic response does not reveal whether the account
   exists.
2. `POST /auth/verify-code` with the email and code returns an `access_token`
   and its `expires_at` timestamp.
3. Send the token as `Authorization: Bearer <access_token>` to protected routes.
   `GET /auth/me` demonstrates this dependency.
4. `POST /auth/logout` with the bearer token expires that token's database session.

Codes expire after ten minutes by default, allow five attempts, and are
single-use. The database stores a keyed code digest and a token fingerprint,
not the usable code or bearer token. Set a unique `JWT_SECRET_KEY` of at least
32 bytes, `AUTH_CODE_TTL_MINUTES`, and `ACCESS_TOKEN_TTL_MINUTES` in the
environment. For SMTP, configure `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`,
`SMTP_PASSWORD`, and optionally `SMTP_FROM_ADDRESS`; the example settings use
Ethereal, whose inbox is available through the Ethereal web interface.

Apply database schema changes before starting the app:

```powershell
uv run alembic upgrade head
uv run uvicorn src.main:app --reload
```

# To activate pre-commit hooks

You have to run the setup-git-hooks.sh script. 

For that, make it executable by running:

chmod +x scripts/setup-git-hooks.sh

And run it with

./scripts/setup-git-hooks.sh
