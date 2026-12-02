from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from bidr_sanitizer.api import WebAPISettings
from bidr_sanitizer.api.local import create_local_app


ORIGIN = "http://127.0.0.1:49152"
TOKEN = "synthetic-local-launch-token-0000000"
SCRIPT_FETCH = {"Sec-Fetch-Site": "same-origin", "Sec-Fetch-Dest": "script"}


@pytest.fixture
def local_client(tmp_path: Path):
    (tmp_path / "index.html").write_text("<html>Built review page</html>", encoding="utf-8")
    assets = tmp_path / "assets"
    assets.mkdir()
    (assets / "main.js").write_text("// Built asset", encoding="utf-8")
    (tmp_path / "unrelated.txt").write_text("Private test file", encoding="utf-8")
    settings = WebAPISettings(api_token=TOKEN, allowed_origins=(ORIGIN,))
    with TestClient(create_local_app(tmp_path, settings=settings), base_url=ORIGIN) as client:
        yield client


def test_local_launcher_requires_a_built_client(tmp_path: Path):
    with pytest.raises(FileNotFoundError, match="Built review client is missing"):
        create_local_app(tmp_path, settings=WebAPISettings(api_token=TOKEN))


def test_local_client_and_api_share_the_origin(local_client):
    review = local_client.get("/")
    assert review.status_code == 200
    assert review.headers["content-security-policy"] == "frame-ancestors 'none'"
    assert TOKEN not in review.text
    assert local_client.get("/assets/main.js").status_code == 200
    assert local_client.get("/unrelated.txt").status_code == 404

    runtime = local_client.get("/runtime-config.js", headers=SCRIPT_FETCH)
    assert runtime.status_code == 200
    assert runtime.headers["cache-control"] == "no-store"
    assert runtime.headers["cross-origin-resource-policy"] == "same-origin"
    assert runtime.headers["content-type"].startswith("application/javascript")
    assert TOKEN in runtime.text

    assert local_client.get("/api/v1/auth-check").status_code == 401
    authenticated = local_client.get("/api/v1/auth-check", headers={"X-BIDR-API-Token": TOKEN})
    assert authenticated.status_code == 204
    assert authenticated.headers["content-security-policy"].startswith("default-src 'none'")


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Sec-Fetch-Site": "same-site", "Sec-Fetch-Dest": "script"},
        {"Sec-Fetch-Site": "cross-site", "Sec-Fetch-Dest": "script"},
        {"Sec-Fetch-Site": "same-origin", "Sec-Fetch-Dest": "document"},
        {**SCRIPT_FETCH, "Origin": "http://127.0.0.1:49153"},
        {**SCRIPT_FETCH, "Host": "other.example.invalid"},
    ],
)
def test_launch_token_is_only_served_to_the_local_script(local_client, headers):
    response = local_client.get("/runtime-config.js", headers=headers)
    assert response.status_code in {400, 403}
    assert TOKEN not in response.text
