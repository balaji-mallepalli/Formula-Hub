from datetime import UTC, datetime, timedelta

import jwt
import pytest

from app import auth
from tests.conftest import TEST_SECRET, sign_up
from tests.jolpica_data import constructors_table, drivers_table

pytestmark = pytest.mark.usefixtures("database")


def test_register_then_sign_in_and_see_who_you_are(client):
    headers = sign_up(client, name="  Sai  ", email="Sai@Example.com")
    me = client.get("/api/auth/me", headers=headers).json()
    assert (me["name"], me["email"]) == ("Sai", "sai@example.com")  # trimmed, lower-cased
    assert "password_hash" not in me

    r = client.post("/api/auth/login", json={"email": "SAI@example.com ", "password": "password123"})
    assert r.status_code == 200
    assert r.json()["user"]["id"] == me["id"]
    assert r.json()["token_type"] == "bearer"


def test_register_rejects_bad_input(client):
    sign_up(client)
    duplicate = client.post("/api/auth/register", json={"name": "B", "email": "SAI@example.com", "password": "x" * 8})
    assert duplicate.status_code == 400
    assert "already exists" in duplicate.json()["detail"]
    short = client.post("/api/auth/register", json={"name": "B", "email": "b@example.com", "password": "short"})
    assert short.status_code == 422
    email = client.post("/api/auth/register", json={"name": "B", "email": "not-an-email", "password": "x" * 8})
    assert email.status_code == 422
    blank = client.post("/api/auth/register", json={"name": "   ", "email": "c@example.com", "password": "x" * 8})
    assert blank.status_code == 400


def test_wrong_password_and_unknown_email_get_the_same_answer(client):
    sign_up(client)
    wrong = client.post("/api/auth/login", json={"email": "sai@example.com", "password": "nope-nope"})
    unknown = client.post("/api/auth/login", json={"email": "who@example.com", "password": "password123"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_too_many_failed_sign_ins_are_refused(client):
    sign_up(client)
    for _ in range(auth.MAX_FAILURES):
        assert client.post("/api/auth/login", json={"email": "sai@example.com", "password": "wrong"}).status_code == 401
    # Now even the right password waits
    blocked = client.post("/api/auth/login", json={"email": "sai@example.com", "password": "password123"})
    assert blocked.status_code == 429


def test_passwords_are_hashed():
    hashed = auth.hash_password("password123")
    assert hashed != "password123" and hashed.startswith("$2b$")
    assert auth.check_password("password123", hashed)
    assert not auth.check_password("password124", hashed)


def test_guests_expired_and_forged_tokens_are_refused(client):
    sign_up(client)
    assert client.get("/api/auth/me").status_code == 401

    expired = jwt.encode({"sub": "1", "exp": datetime.now(UTC) - timedelta(minutes=1)}, TEST_SECRET, "HS256")
    r = client.get("/api/auth/me", headers={"Authorization": f"Bearer {expired}"})
    assert r.status_code == 401 and "expired" in r.json()["detail"]

    other_key = "someone-elses-signing-key-of-a-decent-length"
    forged = jwt.encode({"sub": "1", "exp": datetime.now(UTC) + timedelta(hours=1)}, other_key, "HS256")
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {forged}"}).status_code == 401


def test_a_deleted_account_signs_out(client):
    headers = sign_up(client)
    from app import db

    db.execute("DELETE FROM users")
    assert client.get("/api/auth/me", headers=headers).status_code == 401


def test_profile_favourites(client, fake_jolpica):
    year = datetime.now(UTC).year
    fake_jolpica[f"{year}/drivers"] = drivers_table(["VER", "ANT"])
    fake_jolpica[f"{year}/constructors"] = constructors_table(["VER", "ANT"])
    headers = sign_up(client)

    r = client.patch("/api/auth/me", headers=headers, json={"favourite_driver": "max_verstappen",
                                                             "favourite_team": "mercedes"})
    assert r.status_code == 200
    assert (r.json()["favourite_driver"], r.json()["favourite_team"]) == ("max_verstappen", "mercedes")
    assert r.json()["name"] == "Sai"  # fields not sent stay the same

    assert client.patch("/api/auth/me", headers=headers, json={"favourite_driver": "nobody"}).status_code == 400
    assert client.patch("/api/auth/me", headers=headers, json={"favourite_team": "nobody"}).status_code == 400

    cleared = client.patch("/api/auth/me", headers=headers, json={"favourite_driver": None, "name": "Sai M"}).json()
    assert cleared["favourite_driver"] is None and cleared["favourite_team"] == "mercedes"
    assert cleared["name"] == "Sai M"
