"""Create the FastAPI application and register its HTTP routers.

Local environment values are loaded from ``.env`` when present; deployed
environments can provide the same settings directly through environment vars.
Database schema changes are managed by Alembic rather than app startup.
"""

from dotenv import load_dotenv
from fastapi import FastAPI

from src.api.authentication_routes import router as authentication_router

load_dotenv()

app = FastAPI(title="FastAPI Template")
app.include_router(authentication_router)
