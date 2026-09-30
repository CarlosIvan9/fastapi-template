# Features to be included

## Authentication

* Authentication via OTP
* Postgresql database to store logins, users, sessions
* Terminate sessions

## Databases
* Alembic to version control the database (uncomment alembic in the pre-push git hook)
* Definition of tables via SQLModel


## Hooks
* Ruff (linting) (DONE)
* Pyright (DONE)
* Preventing from pushing to main (DONE)
* Format of commit messages (DONE)
* Warning if configuration files (eg. pyproject.toml) change (so you do uv sync) (DONE)

## CI/CD
* Github workflows
    * Running of tests
    * Test you can build the app in a container and test its health
    * Include many of the hooks as part of the CI


## TOBEFILLED
* Try except blocks with HTTPException(status_code=500,...)
* Cache models, agents, clients, with the decorator "@lru_cache(maxsize=1)"
* process to run (e.g. queue processor) must be async