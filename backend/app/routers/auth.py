"""Accounts: register, sign in, and your profile (name, favourite driver and team)."""

from datetime import UTC, datetime

import psycopg
from fastapi import APIRouter, HTTPException
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, EmailStr, Field

from app import auth, config, db
from app.entrants import season_drivers, season_teams

router = APIRouter(prefix="/api/auth", tags=["auth"])


class Register(BaseModel):
    name: str = Field(min_length=1, max_length=50)
    email: EmailStr
    password: str = Field(min_length=8, max_length=200)


class Login(BaseModel):
    email: str
    password: str


class GoogleSignIn(BaseModel):
    access_token: str = Field(min_length=1, max_length=5000)  # from Google's sign-in popup


class Profile(BaseModel):
    """Only the fields sent are changed; send null to clear a favourite."""

    name: str | None = Field(default=None, min_length=1, max_length=50)
    favourite_driver: str | None = None
    favourite_team: str | None = None


def _signed_in(user: dict) -> dict:
    return {"access_token": auth.create_token(user["id"]), "token_type": "bearer", "user": user}


@router.post("/register", status_code=201)
def register(body: Register):
    name = body.name.strip()
    if not name:
        raise HTTPException(400, "Enter your name.")
    try:
        user = db.fetch_one(
            f"INSERT INTO users (email, name, password_hash) VALUES (%s, %s, %s) RETURNING {auth.USER_COLUMNS}",
            (body.email.lower(), name, auth.hash_password(body.password)),
        )
    except psycopg.errors.UniqueViolation as e:
        raise HTTPException(400, "An account with this email already exists.") from e
    return _signed_in(user)


@router.post("/login")
def login(body: Login):
    email = body.email.strip().lower()
    auth.check_attempts(email)
    row = db.fetch_one(f"SELECT {auth.USER_COLUMNS}, password_hash FROM users WHERE email = %s", (email,))
    # The same answer for an unknown email and a wrong password, so the
    # sign-in form can't be used to find out who has an account
    if not row or not auth.check_password(body.password, row.pop("password_hash")):
        auth.record_failure(email)
        raise HTTPException(401, "Wrong email or password.")
    auth.clear_failures(email)
    return _signed_in(row)


@router.get("/config")
def auth_config():
    """What the sign-in page needs: the Google client ID, or null when Google sign-in is off."""
    return {"google_client_id": config.GOOGLE_CLIENT_ID or None}


@router.post("/google")
def google(body: GoogleSignIn):
    """Sign in (or sign up) with Google. The first time, the Google account is linked to
    the Formula Hub account with the same email, or a new account is made for it."""
    if not config.GOOGLE_CLIENT_ID:
        raise HTTPException(503, "Google sign-in isn't set up on this server.")
    try:
        claims = auth.verify_google_token(body.access_token)
    except ValueError as e:
        raise HTTPException(401, "Google sign-in didn't work. Try again.") from e
    except auth.GoogleUnavailable as e:
        raise HTTPException(502, "Couldn't reach Google. Try again in a minute.") from e
    # Google has checked the person owns this email, which is what makes linking safe
    if not claims.get("email") or not claims.get("email_verified"):
        raise HTTPException(401, "Your Google account's email isn't verified.")
    email, sub = claims["email"].lower(), claims["sub"]

    user = db.fetch_one(f"SELECT {auth.USER_COLUMNS} FROM users WHERE google_sub = %s", (sub,))
    if not user:
        user = db.fetch_one(
            f"UPDATE users SET google_sub = %s WHERE email = %s AND google_sub IS NULL RETURNING {auth.USER_COLUMNS}",
            (sub, email),
        )
    if not user:
        name = (claims.get("name") or email.split("@")[0]).strip()[:50] or "F1 fan"
        try:
            user = db.fetch_one(
                f"INSERT INTO users (email, name, google_sub) VALUES (%s, %s, %s) RETURNING {auth.USER_COLUMNS}",
                (email, name, sub),
            )
        except psycopg.errors.UniqueViolation as e:
            # The email's account is already linked to a different Google account
            raise HTTPException(409, "This email's account is linked to another Google account.") from e
    return _signed_in(user)


@router.get("/me")
def me(user: auth.CurrentUser):
    return user


@router.patch("/me")
async def update_me(body: Profile, user: auth.CurrentUser):
    changes = body.model_dump(include=body.model_fields_set)
    if "name" in changes:
        if changes["name"] is None or not changes["name"].strip():
            raise HTTPException(400, "Enter your name.")
        changes["name"] = changes["name"].strip()

    year = datetime.now(UTC).year
    if changes.get("favourite_driver"):
        ids = {d["id"] for d in await season_drivers(year)}
        if changes["favourite_driver"] not in ids:
            raise HTTPException(400, "Unknown driver.")
    if changes.get("favourite_team"):
        ids = {t["id"] for t in await season_teams(year)}
        if changes["favourite_team"] not in ids:
            raise HTTPException(400, "Unknown team.")

    if not changes:
        return user
    # Column names come from the Profile model, never from the request
    columns = ", ".join(f"{column} = %({column})s" for column in changes)
    return await run_in_threadpool(
        db.fetch_one,
        f"UPDATE users SET {columns} WHERE id = %(id)s RETURNING {auth.USER_COLUMNS}",
        {**changes, "id": user["id"]},
    )
