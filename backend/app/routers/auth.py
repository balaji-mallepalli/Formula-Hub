"""Accounts: register, sign in, and your profile (name, favourite driver and team)."""

from datetime import UTC, datetime

import psycopg
from fastapi import APIRouter, HTTPException
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, EmailStr, Field

from app import auth, db
from app.entrants import season_drivers, season_teams

router = APIRouter(prefix="/api/auth", tags=["auth"])


class Register(BaseModel):
    name: str = Field(min_length=1, max_length=50)
    email: EmailStr
    password: str = Field(min_length=8, max_length=200)


class Login(BaseModel):
    email: str
    password: str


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
