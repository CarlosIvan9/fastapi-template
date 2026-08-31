# Features to be included

## Authentication

* Authentication via OTP
* Postgresql database to store logins, users, sessions
* Terminate sessions
* Alembic to version control the database
* Definition of tables via SQLModel


## TOBEFILLED
* Ruff (linting)
* Other hooks?

## CI/CD
* Github workflows
    * Running of tests
    * Test you can build the app in a container and test its health


## TOBEFILLED
* Try except blocks with HTTPException(status_code=500,...)
* Cache models, agents, clients, with the decorator "@lru_cache(maxsize=1)"
* process to run (e.g. queue processor) must be async