import truststore

# Use the Windows certificate store for HTTPS (needed when antivirus such as
# Avast scans HTTPS traffic). Must run before any HTTP client is created.
truststore.inject_into_ssl()

import logging  # noqa: E402
from contextlib import asynccontextmanager  # noqa: E402

import psycopg  # noqa: E402
from fastapi import FastAPI  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402

from app.db import init_db  # noqa: E402
from app.routers import calendar, chat, home, replay, results, standings, strategy, telemetry  # noqa: E402

log = logging.getLogger("uvicorn.error")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create DB tables if needed. If Postgres is down, only the chatbot is
    # affected, so log it instead of crashing the whole API.
    try:
        init_db()
    except psycopg.OperationalError:
        log.warning("Database not reachable; chat is disabled. Run: docker compose up -d")
    yield


app = FastAPI(title="F1 Hub API", version="0.2.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],  # Vite dev server
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(calendar.router)
app.include_router(home.router)
app.include_router(standings.router)
app.include_router(results.router)
app.include_router(strategy.router)
app.include_router(replay.router)
app.include_router(telemetry.router)
app.include_router(chat.router)


@app.get("/api/health")
def health():
    return {"status": "ok"}
