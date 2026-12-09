"""In production FastAPI also serves the built React site (see app.main.serve_site)."""

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.main import serve_site


def site_app(tmp_path) -> TestClient:
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<div id=root></div>")
    (tmp_path / "assets" / "app.js").write_text("console.log('hi')")
    (tmp_path / "favicon.svg").write_text("<svg/>")
    (tmp_path.parent / "secret.txt").write_text("not for the web")

    app = FastAPI()

    @app.get("/api/health")
    def health():
        return {"status": "ok"}

    serve_site(app, tmp_path)
    return TestClient(app)


def test_pages_get_the_react_app(tmp_path):
    client = site_app(tmp_path)
    for path in ["/", "/predict/2026/23", "/results/2026/5?view=replay"]:
        r = client.get(path)
        assert r.status_code == 200
        assert r.text == "<div id=root></div>"


def test_files_are_served_as_they_are(tmp_path):
    client = site_app(tmp_path)
    assert client.get("/assets/app.js").text == "console.log('hi')"
    assert client.get("/favicon.svg").text == "<svg/>"


def test_api_routes_win_and_unknown_api_paths_stay_404(tmp_path):
    client = site_app(tmp_path)
    assert client.get("/api/health").json() == {"status": "ok"}
    assert client.get("/api/nope").status_code == 404


def test_no_files_from_outside_the_site(tmp_path):
    client = site_app(tmp_path)
    r = client.get("/..%2Fsecret.txt")
    assert "not for the web" not in r.text


def test_no_site_built_means_no_extra_routes(tmp_path):
    app = FastAPI()
    serve_site(app, tmp_path / "missing")
    assert TestClient(app).get("/").status_code == 404
