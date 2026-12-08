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

# Signs sign-in tokens. Optional: without it, app/auth.py makes one and keeps it in cache/
SECRET_KEY = os.getenv("SECRET_KEY", "").strip()

REGULATIONS_DIR = BACKEND_DIR / "data" / "regulations"
