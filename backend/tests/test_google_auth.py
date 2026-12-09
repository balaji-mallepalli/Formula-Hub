"""Sign in with Google. In the endpoint tests Google's token check is replaced: a token
there is just the name of one of the fake Google accounts below. The last tests check
the real token check against a fake Google server."""

import httpx
import pytest

from app import auth, config
from tests.conftest import sign_up

CLIENT_ID = "test-client.apps.googleusercontent.com"
real_verify = auth.verify_google_token

ACCOUNTS = {
    "sai": {"sub": "google-1", "email": "Sai@Example.com", "email_verified": True, "name": "Sai Kumar"},
    "sai-other-google": {"sub": "google-9", "email": "sai@example.com", "email_verified": True, "name": "Sai"},
    "new": {"sub": "google-2", "email": "new@example.com", "email_verified": True, "name": "New Fan"},
    "unverified": {"sub": "google-3", "email": "x@example.com", "email_verified": False, "name": "X"},
}


@pytest.fixture
def fake_google(monkeypatch, database):
    monkeypatch.setattr(config, "GOOGLE_CLIENT_ID", CLIENT_ID)

    def verify(credential):
        if credential not in ACCOUNTS:
            raise ValueError("Wrong number of segments in token")
        return ACCOUNTS[credential]

    monkeypatch.setattr(auth, "verify_google_token", verify)


def google(client, token):
    return client.post("/api/auth/google", json={"access_token": token})


@pytest.mark.usefixtures("fake_google")
def test_config_tells_the_page_whether_google_is_on(client, monkeypatch):
    assert client.get("/api/auth/config").json() == {"google_client_id": CLIENT_ID}
    monkeypatch.setattr(config, "GOOGLE_CLIENT_ID", "")
    assert client.get("/api/auth/config").json() == {"google_client_id": None}
    assert google(client, "new").status_code == 503


@pytest.mark.usefixtures("fake_google")
def test_first_google_sign_in_makes_an_account(client):
    r = google(client, "new")
    assert r.status_code == 200
    user = r.json()["user"]
    assert (user["name"], user["email"]) == ("New Fan", "new@example.com")
    headers = {"Authorization": f"Bearer {r.json()['access_token']}"}
    assert client.get("/api/auth/me", headers=headers).json()["id"] == user["id"]
    # The next time is the same account, not a new one
    assert google(client, "new").json()["user"]["id"] == user["id"]


@pytest.mark.usefixtures("fake_google")
def test_google_links_to_the_account_with_the_same_email(client):
    headers = sign_up(client, email="sai@example.com", password="password123")
    me = client.get("/api/auth/me", headers=headers).json()
    r = google(client, "sai")  # Google gives the email with capitals: still the same account
    assert r.json()["user"]["id"] == me["id"]
    assert r.json()["user"]["name"] == "Sai"  # their own name is kept
    # The password still works too
    r = client.post("/api/auth/login", json={"email": "sai@example.com", "password": "password123"})
    assert r.status_code == 200


@pytest.mark.usefixtures("fake_google")
def test_a_second_google_account_cannot_take_over_a_linked_account(client):
    sign_up(client, email="sai@example.com")
    google(client, "sai")
    r = google(client, "sai-other-google")
    assert r.status_code == 409


@pytest.mark.usefixtures("fake_google")
def test_google_only_accounts_have_no_password(client):
    google(client, "new")
    r = client.post("/api/auth/login", json={"email": "new@example.com", "password": "anything123"})
    assert r.status_code == 401
    assert r.json()["detail"] == "Wrong email or password."
    # Registering the same email with a password is refused like any duplicate
    r = client.post("/api/auth/register", json={"name": "N", "email": "new@example.com", "password": "password123"})
    assert r.status_code == 400


@pytest.mark.usefixtures("fake_google")
def test_bad_or_unverified_google_tokens_are_refused(client):
    assert google(client, "forged").status_code == 401
    r = google(client, "unverified")
    assert r.status_code == 401
    assert "isn't verified" in r.json()["detail"]


# The real check, against a fake Google: tokeninfo says who the token was issued to,
# userinfo says whose it is
def fake_server(monkeypatch, aud=CLIENT_ID, token_ok=True, profile_sub="google-1", down=False):
    monkeypatch.setattr(config, "GOOGLE_CLIENT_ID", CLIENT_ID)

    def handle(request):
        if down:
            raise httpx.ConnectError("no route to Google")
        if request.url.path == "/tokeninfo":
            assert request.method == "POST"  # the token never goes in a URL
            if not token_ok:
                return httpx.Response(400, json={"error": "invalid_token"})
            return httpx.Response(200, json={"aud": aud, "sub": "google-1", "email": "sai@example.com"})
        assert request.headers["Authorization"] == "Bearer good-token"
        return httpx.Response(
            200, json={"sub": profile_sub, "email": "sai@example.com", "email_verified": True, "name": "Sai"}
        )

    monkeypatch.setattr(auth, "_google_client", lambda: httpx.Client(transport=httpx.MockTransport(handle)))


def test_a_token_for_our_app_gives_the_google_account(monkeypatch):
    fake_server(monkeypatch)
    assert real_verify("good-token") == {
        "sub": "google-1",
        "email": "sai@example.com",
        "email_verified": True,
        "name": "Sai",
    }


def test_a_token_issued_to_another_app_is_refused(monkeypatch):
    fake_server(monkeypatch, aud="someone-else.apps.googleusercontent.com")
    with pytest.raises(ValueError, match="another app"):
        real_verify("good-token")


def test_tokens_google_rejects_are_refused(monkeypatch):
    fake_server(monkeypatch, token_ok=False)
    with pytest.raises(ValueError):
        real_verify("good-token")
    fake_server(monkeypatch, profile_sub="google-2")
    with pytest.raises(ValueError, match="different accounts"):
        real_verify("good-token")


def test_google_being_down_is_not_a_bad_token(monkeypatch):
    fake_server(monkeypatch, down=True)
    with pytest.raises(auth.GoogleUnavailable):
        real_verify("good-token")


def test_google_being_down_gives_a_try_again_message(client, monkeypatch, database):
    monkeypatch.setattr(config, "GOOGLE_CLIENT_ID", CLIENT_ID)

    def down(token):
        raise auth.GoogleUnavailable

    monkeypatch.setattr(auth, "verify_google_token", down)
    r = google(client, "anything")
    assert r.status_code == 502
    assert r.json()["detail"] == "Couldn't reach Google. Try again in a minute."
