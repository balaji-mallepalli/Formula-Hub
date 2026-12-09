"""Sign in with Google. Google's token check is replaced: a "credential" here is just
the name of one of the fake Google accounts below."""

import pytest

from app import auth, config
from tests.conftest import sign_up

pytestmark = pytest.mark.usefixtures("database")

ACCOUNTS = {
    "sai": {"sub": "google-1", "email": "Sai@Example.com", "email_verified": True, "name": "Sai Kumar"},
    "sai-other-google": {"sub": "google-9", "email": "sai@example.com", "email_verified": True, "name": "Sai"},
    "new": {"sub": "google-2", "email": "new@example.com", "email_verified": True, "name": "New Fan"},
    "unverified": {"sub": "google-3", "email": "x@example.com", "email_verified": False, "name": "X"},
}


@pytest.fixture(autouse=True)
def fake_google(monkeypatch):
    monkeypatch.setattr(config, "GOOGLE_CLIENT_ID", "test-client.apps.googleusercontent.com")

    def verify(credential):
        if credential not in ACCOUNTS:
            raise ValueError("Wrong number of segments in token")
        return ACCOUNTS[credential]

    monkeypatch.setattr(auth, "verify_google_token", verify)


def google(client, credential):
    return client.post("/api/auth/google", json={"credential": credential})


def test_config_tells_the_page_whether_google_is_on(client, monkeypatch):
    assert client.get("/api/auth/config").json() == {"google_client_id": "test-client.apps.googleusercontent.com"}
    monkeypatch.setattr(config, "GOOGLE_CLIENT_ID", "")
    assert client.get("/api/auth/config").json() == {"google_client_id": None}
    assert google(client, "new").status_code == 503


def test_first_google_sign_in_makes_an_account(client):
    r = google(client, "new")
    assert r.status_code == 200
    user = r.json()["user"]
    assert (user["name"], user["email"]) == ("New Fan", "new@example.com")
    headers = {"Authorization": f"Bearer {r.json()['access_token']}"}
    assert client.get("/api/auth/me", headers=headers).json()["id"] == user["id"]
    # The next time is the same account, not a new one
    assert google(client, "new").json()["user"]["id"] == user["id"]


def test_google_links_to_the_account_with_the_same_email(client):
    headers = sign_up(client, email="sai@example.com", password="password123")
    me = client.get("/api/auth/me", headers=headers).json()
    r = google(client, "sai")  # Google gives the email with capitals: still the same account
    assert r.json()["user"]["id"] == me["id"]
    assert r.json()["user"]["name"] == "Sai"  # their own name is kept
    # The password still works too
    r = client.post("/api/auth/login", json={"email": "sai@example.com", "password": "password123"})
    assert r.status_code == 200


def test_a_second_google_account_cannot_take_over_a_linked_account(client):
    sign_up(client, email="sai@example.com")
    google(client, "sai")
    r = google(client, "sai-other-google")
    assert r.status_code == 409


def test_google_only_accounts_have_no_password(client):
    google(client, "new")
    r = client.post("/api/auth/login", json={"email": "new@example.com", "password": "anything123"})
    assert r.status_code == 401
    assert r.json()["detail"] == "Wrong email or password."
    # Registering the same email with a password is refused like any duplicate
    r = client.post("/api/auth/register", json={"name": "N", "email": "new@example.com", "password": "password123"})
    assert r.status_code == 400


def test_bad_or_unverified_google_tokens_are_refused(client):
    assert google(client, "forged").status_code == 401
    r = google(client, "unverified")
    assert r.status_code == 401
    assert "isn't verified" in r.json()["detail"]
