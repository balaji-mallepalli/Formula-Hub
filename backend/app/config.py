"""Settings from backend/.env (see .env.example)."""

import os
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BACKEND_DIR / ".env")

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://f1hub:f1hub@localhost:5433/f1hub")
CHAT_MODEL = os.getenv("CHAT_MODEL", "gemini-3.5-flash")
EMBED_MODEL = os.getenv("EMBED_MODEL", "gemini-embedding-001")
EMBED_DIM = 768  # gemini-embedding-001 supports 768/1536/3072; 768 is plenty and smaller

# Ask AI questions the whole site may ask per day (UTC), to protect the Gemini quota
CHAT_DAILY_LIMIT = int(os.getenv("CHAT_DAILY_LIMIT", "300"))

# New race recaps the site may write per day (UTC); each is written once and saved
RECAP_DAILY_LIMIT = int(os.getenv("RECAP_DAILY_LIMIT", "40"))

# Ask AI and race recaps try CHAT_MODEL, then this lighter Gemini model (same key, often
# free when the main one is busy or out of quota); recaps then try OpenRouter. Empty: no backup.
GEMINI_BACKUP_MODEL = os.getenv("GEMINI_BACKUP_MODEL", "gemini-3.5-flash-lite").strip()

# Last-resort writer when Gemini is busy: a key from openrouter.ai. Empty: no OpenRouter backup.
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "").strip()
OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "nvidia/nemotron-3-ultra-550b-a55b:free").strip()

# Signs sign-in tokens. Optional: without it, app/auth.py makes one and keeps it in cache/
SECRET_KEY = os.getenv("SECRET_KEY", "").strip()

# The OAuth client ID from Google Cloud ("Sign in with Google"). Empty: the button is hidden.
GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "").strip()

# "production" on the server (see render.yaml). There a made-up key would live on a
# temporary disk and sign everyone out at each deploy, so a real one is required.
APP_ENV = os.getenv("APP_ENV", "development").strip().lower()
if APP_ENV == "production" and len(SECRET_KEY) < 32:
    raise RuntimeError("Set SECRET_KEY (at least 32 characters) in the server's environment.")

# The built React site (npm run build). When it exists, FastAPI serves it too, so
# one server runs the whole app. In development Vite serves the site instead.
STATIC_DIR = Path(os.getenv("STATIC_DIR", BACKEND_DIR.parent / "frontend" / "dist"))

REGULATIONS_DIR = BACKEND_DIR / "data" / "regulations"
