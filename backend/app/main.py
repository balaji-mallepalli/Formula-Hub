import truststore

# Use the Windows certificate store for HTTPS (needed when antivirus such as
# Avast scans HTTPS traffic). Must run before any HTTP client is created.
truststore.inject_into_ssl()

import logging  # noqa: E402
from contextlib import asynccontextmanager  # noqa: E402

import psycopg  # noqa: E402
from fastapi import FastAPI, HTTPException, Request  # noqa: E402
from fastapi.responses import FileResponse, JSONResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402
from psycopg_pool import PoolTimeout  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402

from app.config import STATIC_DIR  # noqa: E402
from app import jolpica  # noqa: E402
from app.db import init_db  # noqa: E402
from app.routers import (  # noqa: E402
    auth, calendar, chat, chats, drivers, events, home, media, predictions, recap, replay, results, standings,
    strategy, teams,
    telemetry,
)

log = logging.getLogger("uvicorn.error")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create DB tables if needed. If Postgres is down, only the chatbot is
    # affected, so log it instead of crashing the whole API.
    try:
        init_db()
    except psycopg.OperationalError:
        jolpica.STORE_ENABLED = False
        recap.STORE_ENABLED = False
        log.warning("Database not reachable; chat and accounts are disabled. Run: docker compose up -d")
    yield


app = FastAPI(title="Formula Hub API", version="0.2.0", lifespan=lifespan)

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
app.include_router(auth.router)
app.include_router(predictions.router)
app.include_router(chats.router)
app.include_router(drivers.router)
app.include_router(teams.router)
app.include_router(events.router)
app.include_router(media.router)
app.include_router(recap.router)


# Accounts, predictions and saved chats live in Postgres. If it isn't running,
# say so plainly instead of a bare 500.
@app.exception_handler(psycopg.OperationalError)
@app.exception_handler(PoolTimeout)
async def database_down(request: Request, exc: Exception):
    return JSONResponse(
        status_code=503,
        content={"detail": "Accounts need the database, which isn't running (docker compose up -d)."},
    )


@app.get("/api/health")
def health():
    return {"status": "ok"}


# --- the built site (production) ----------------------------------------------------------
# Registered last, so every /api route above wins. Any other path gets its file from
# dist/ if there is one, otherwise index.html, and React Router shows the page
# (so a link or refresh on e.g. /predict/2026/23 works).
def serve_site(app: FastAPI, site) -> None:
    index = site / "index.html"
    if not index.is_file():
        return
    app.mount("/assets", StaticFiles(directory=site / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def site_page(path: str):
        if path == "api" or path.startswith("api/"):
            raise HTTPException(404, "Not Found")
        file = (site / path).resolve()
        if path and file.is_file() and file.is_relative_to(site.resolve()):
            return FileResponse(file)
        return FileResponse(index)


serve_site(app, STATIC_DIR)
