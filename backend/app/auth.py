"""Accounts: password hashing, sign-in tokens and the "who is signed in" dependency.

Same approach as SpendWise: bcrypt password hashes, and a JWT that lasts 24 h,
sent by the browser as "Authorization: Bearer <token>". The token only holds
the user id; the user is looked up on every request, so a deleted account
stops working at once.

The signing key comes from SECRET_KEY in .env. Without one, a random key is
made once and kept in backend/cache/secret_key (never committed). There is no
built-in fallback key: anyone who knew it could sign tokens for any account.
"""

import logging
import secrets
import time
from datetime import UTC, datetime, timedelta
from typing import Annotated

import bcrypt
import httpx
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app import config, db

log = logging.getLogger("uvicorn.error")

TOKEN_HOURS = 24
BCRYPT_ROUNDS = 12
SECRET_FILE = config.BACKEND_DIR / "cache" / "secret_key"
# Failed sign-ins: at most MAX_FAILURES per email in FAILURE_WINDOW seconds
MAX_FAILURES = 10
FAILURE_WINDOW = 15 * 60
# Checking the token from Google's sign-in popup
GOOGLE_TOKENINFO_URL = "https://oauth2.googleapis.com/tokeninfo"
GOOGLE_USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"

_bearer = HTTPBearer(auto_error=False)
Bearer = Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)]
_secret: str | None = None
_failures: dict[str, list[float]] = {}

USER_COLUMNS = "id, email, name, favourite_driver, favourite_team, created_at"


def secret_key() -> str:
    global _secret
    if _secret is None:
        if config.SECRET_KEY:
            _secret = config.SECRET_KEY
        elif SECRET_FILE.exists():
            _secret = SECRET_FILE.read_text(encoding="utf-8").strip()
        else:
            _secret = secrets.token_urlsafe(32)
            SECRET_FILE.parent.mkdir(parents=True, exist_ok=True)
            SECRET_FILE.write_text(_secret, encoding="utf-8")
            log.info("No SECRET_KEY in .env: made one and saved it in %s", SECRET_FILE)
    return _secret


# bcrypt only looks at the first 72 bytes of a password
def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode()[:72], bcrypt.gensalt(BCRYPT_ROUNDS)).decode()


def check_password(password: str, password_hash: str | None) -> bool:
    if not password_hash:  # an account that only signs in with Google
        return False
    return bcrypt.checkpw(password.encode()[:72], password_hash.encode())


def create_token(user_id: int) -> str:
    expires = datetime.now(UTC) + timedelta(hours=TOKEN_HOURS)
    return jwt.encode({"sub": str(user_id), "exp": expires}, secret_key(), algorithm="HS256")


def _user_from_token(token: str) -> dict:
    try:
        payload = jwt.decode(token, secret_key(), algorithms=["HS256"])
    except jwt.ExpiredSignatureError as e:
        raise HTTPException(401, "Your session expired. Sign in again.") from e
    except jwt.InvalidTokenError as e:
        raise HTTPException(401, "Not signed in.") from e
    user = db.fetch_one(f"SELECT {USER_COLUMNS} FROM users WHERE id = %s", (int(payload["sub"]),))
    if not user:
        raise HTTPException(401, "This account no longer exists.")
    return user


def current_user(credentials: Bearer) -> dict:
    """The signed-in user; 401 for guests."""
    if not credentials:
        raise HTTPException(401, "Sign in first.")
    return _user_from_token(credentials.credentials)


def optional_user(credentials: Bearer) -> dict | None:
    """The signed-in user, or None for guests (and for an expired sign-in)."""
    if not credentials:
        return None
    try:
        return _user_from_token(credentials.credentials)
    except HTTPException:
        return None


# For endpoints: `user: CurrentUser` (signed in only) or `user: OptionalUser` (guests too)
CurrentUser = Annotated[dict, Depends(current_user)]
OptionalUser = Annotated[dict | None, Depends(optional_user)]


def check_attempts(email: str) -> None:
    """Slow down password guessing: too many failed sign-ins for one email gives 429."""
    now = time.monotonic()
    recent = [t for t in _failures.get(email, []) if now - t < FAILURE_WINDOW]
    _failures[email] = recent
    if len(recent) >= MAX_FAILURES:
        raise HTTPException(429, "Too many failed sign-ins. Try again in 15 minutes.")


def record_failure(email: str) -> None:
    _failures.setdefault(email, []).append(time.monotonic())


def clear_failures(email: str) -> None:
    _failures.pop(email, None)


class GoogleUnavailable(Exception):
    """Google's servers couldn't be reached, so a token couldn't be checked."""


def _google_client() -> httpx.Client:
    return httpx.Client(timeout=10)


def verify_google_token(access_token: str) -> dict:
    """Check an access token from Google's sign-in popup and return who it belongs to:
    sub, email, email_verified and name.

    Google's tokeninfo says which app the token was issued to. It must be ours: a token
    issued to another site would otherwise let that site sign in here as its users.
    Raises ValueError for a token that isn't valid or isn't ours."""
    try:
        with _google_client() as client:
            info = client.post(GOOGLE_TOKENINFO_URL, data={"access_token": access_token})
            if info.status_code != 200:
                raise ValueError("Google doesn't recognise this token")
            info = info.json()
            if info.get("aud") != config.GOOGLE_CLIENT_ID:
                raise ValueError("The token was issued to another app")
            profile = client.get(GOOGLE_USERINFO_URL, headers={"Authorization": f"Bearer {access_token}"})
            if profile.status_code != 200:
                raise ValueError("Google wouldn't give this token's profile")
            profile = profile.json()
    except httpx.HTTPError as e:
        raise GoogleUnavailable from e
    if profile.get("sub") != info.get("sub"):
        raise ValueError("The token and the profile are for different accounts")
    return {
        "sub": profile["sub"],
        "email": profile.get("email"),
        "email_verified": profile.get("email_verified") is True,
        "name": profile.get("name"),
    }
