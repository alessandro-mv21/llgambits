"""Tests of the project images: their names, their bytes and their routes."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.studio.assets import content_type_of
from src.studio.errors import StudioError
from tests.studio.helpers import open_sampler

PNG = b"\x89PNG\r\n\x1a\n" + b"data"
JPEG = b"\xff\xd8\xff\xe0" + b"data"
WEBP = b"RIFF\x04\x00\x00\x00WEBP" + b"data"
LIMIT = 2 * 1024 * 1024


def put(
    client: TestClient,
    name: str,
    body: bytes,
    *,
    content_type: str = "image/png",
    replace: bool | None = None,
    project: str | None = None,
):
    """Sends an image to the open project; the project is its folder."""
    params: dict[str, str] = {
        "project": project or client.get("/api/project").json()["path"]
    }
    if replace is not None:
        params["replace"] = str(replace).lower()
    return client.put(
        f"/api/assets/{name}",
        params=params,
        content=body,
        headers={"Content-Type": content_type},
    )


def test_an_image_round_trips(client: TestClient) -> None:
    folder = open_sampler(client)
    for name, body, content_type in (
        ("knight.png", PNG, "image/png"),
        ("mage.jpg", JPEG, "image/jpeg"),
        ("cleric.jpeg", JPEG, "image/jpeg"),
        ("rogue.webp", WEBP, "image/webp"),
    ):
        response = put(client, name, body, content_type=content_type)
        assert response.status_code == 200, response.text
        assert response.json()["name"] == name
        assert response.json()["size"] == len(body)
        assert (folder / "assets" / name).read_bytes() == body
        got = client.get(f"/api/assets/{name}")
        assert got.status_code == 200
        assert got.content == body
        assert got.headers["content-type"] == content_type
        assert got.headers["x-content-type-options"] == "nosniff"
        assert got.headers["cache-control"] == "no-cache"
    listing = client.get("/api/assets")
    assert listing.json() == [
        {"name": "cleric.jpeg", "size": len(JPEG)},
        {"name": "knight.png", "size": len(PNG)},
        {"name": "mage.jpg", "size": len(JPEG)},
        {"name": "rogue.webp", "size": len(WEBP)},
    ]
    assert list((folder / "assets").glob(".*")) == []


def test_a_project_without_images_lists_none(client: TestClient) -> None:
    open_sampler(client)
    assert client.get("/api/assets").json() == []
    assert client.get("/api/assets/knight.png").status_code == 404


@pytest.mark.parametrize(
    ("name", "body", "content_type"),
    [
        ("a.png", b"not an image", "image/png"),
        ("a.png", b"", "image/png"),
        ("a.png", PNG, "image/jpeg"),
        ("a.jpg", PNG, "image/jpeg"),
        ("a.png", JPEG, "image/png"),
        ("a.webp", b"RIFF\x04\x00\x00\x00WAVE", "image/webp"),
        ("a.png", PNG, "text/plain"),
        ("a.png", PNG, "application/json"),
        ("a.png", PNG, "application/x-www-form-urlencoded"),
        ("a.png", PNG, "image/svg+xml"),
    ],
)
def test_an_image_that_is_not_an_image_is_refused(
    client: TestClient, name: str, body: bytes, content_type: str
) -> None:
    folder = open_sampler(client)
    response = put(client, name, body, content_type=content_type)
    assert response.status_code == 400, response.text
    assert not (folder / "assets").exists()


def test_a_request_without_a_content_type_is_refused(client: TestClient) -> None:
    folder = open_sampler(client)
    response = client.put(
        "/api/assets/a.png",
        params={"project": str(folder)},
        content=PNG,
        headers={"Content-Type": ""},
    )
    assert response.status_code == 400
    assert not (folder / "assets").exists()


@pytest.mark.parametrize(
    "name",
    [
        "..%2Fx.png",
        "x.svg",
        "X.png",
        "a b.png",
        "x.png.png",
        "x",
        ".png",
    ],
)
def test_a_name_outside_the_rule_is_refused(client: TestClient, name: str) -> None:
    folder = open_sampler(client)
    (folder / "x.png").write_bytes(b"secret")
    for response in (
        put(client, name, PNG),
        client.get(f"/api/assets/{name}"),
    ):
        assert response.status_code == 400, response.text
        assert response.content != b"secret"
    assert (folder / "x.png").read_bytes() == b"secret"
    assert not (folder / "assets").exists()


def test_a_path_that_climbs_out_is_not_an_image_name(client: TestClient) -> None:
    """The client folds `../x.png` into `/api/x.png`, which no route answers."""
    folder = open_sampler(client)
    (folder / "x.png").write_bytes(b"secret")
    assert put(client, "../x.png", PNG).status_code == 404
    assert client.get("/api/assets/../x.png").status_code == 404
    assert (folder / "x.png").read_bytes() == b"secret"
    assert not (folder / "assets").exists()


def test_a_trailing_newline_is_not_part_of_a_valid_name() -> None:
    with pytest.raises(StudioError):
        content_type_of("a.png\n")


def test_a_name_of_the_wrong_shape_says_the_rule(client: TestClient) -> None:
    open_sampler(client)
    response = put(client, "X.png", PNG)
    assert response.status_code == 400
    assert "lowercase letters, digits, - and _" in response.json()["error"]["message"]
    assert client.get("/api/assets/X.png").status_code == 400
    assert put(client, "a" * 65 + ".png", PNG).status_code == 400
    assert put(client, "a" * 64 + ".png", PNG).status_code == 200


def test_a_large_image_is_refused(client: TestClient) -> None:
    folder = open_sampler(client)
    too_big = PNG + bytes(LIMIT)
    response = put(client, "big.png", too_big)
    assert response.status_code == 413
    assert not (folder / "assets").exists()
    exact = PNG + bytes(LIMIT - len(PNG))
    assert put(client, "exact.png", exact).status_code == 200


def test_a_body_is_cut_off_at_the_limit_whatever_it_declares(
    client: TestClient,
) -> None:
    """A chunked body has no length to check up front: it is counted as it is read."""
    folder = open_sampler(client)

    def chunks():
        yield PNG
        for _ in range(3):
            yield bytes(LIMIT // 2)

    response = client.put(
        "/api/assets/big.png",
        params={"project": str(folder)},
        content=chunks(),
        headers={"Content-Type": "image/png"},
    )
    assert response.status_code == 413
    assert not (folder / "assets").exists()


def test_an_existing_image_needs_replace(client: TestClient) -> None:
    folder = open_sampler(client)
    assert put(client, "a.png", PNG).status_code == 200
    other = PNG + b"more"
    for replace in (None, False):
        response = put(client, "a.png", other, replace=replace)
        assert response.status_code == 409
        assert response.json()["error"]["message"] == "An image named a.png exists"
    assert (folder / "assets/a.png").read_bytes() == PNG
    response = put(client, "a.png", other, replace=True)
    assert response.status_code == 200
    assert response.json()["size"] == len(other)
    assert (folder / "assets/a.png").read_bytes() == other


def test_a_new_image_bumps_the_revision(client: TestClient) -> None:
    open_sampler(client)
    before = client.get("/api/project").json()["revision"]
    response = put(client, "a.png", PNG)
    assert response.json()["revision"] == before + 1
    assert client.get("/api/project").json()["revision"] == before + 1
    replaced = put(client, "a.png", PNG + b"more", replace=True)
    assert replaced.json()["revision"] == before + 2


def test_an_image_added_on_disk_is_a_change(client: TestClient) -> None:
    folder = open_sampler(client)
    before = client.get("/api/project").json()["revision"]
    (folder / "assets").mkdir()
    (folder / "assets/a.png").write_bytes(PNG)
    assert client.get("/api/project").json()["revision"] == before + 1
    (folder / "assets/.a.png.tmp").write_bytes(PNG)
    assert client.get("/api/project").json()["revision"] == before + 1


def test_an_image_for_another_project_is_refused(client: TestClient) -> None:
    folder = open_sampler(client)
    response = put(client, "a.png", PNG, project=str(folder.parent / "other"))
    assert response.status_code == 409
    assert response.json()["error"]["message"] == "Another project is open: Copy"
    assert not (folder / "assets").exists()


def test_the_project_is_checked_before_the_image(client: TestClient) -> None:
    folder = open_sampler(client)
    response = put(client, "X.png", b"nothing", project=str(folder.parent / "other"))
    assert response.status_code == 409


def test_an_image_is_sent_only_as_an_image_and_gets_no_cors_headers(
    client: TestClient,
) -> None:
    """A page of another site can send a form or `text/plain` without a
    preflight, and an image type needs one that the server does not grant."""
    folder = open_sampler(client)
    for content_type in ("text/plain", "application/x-www-form-urlencoded"):
        response = put(client, "a.png", PNG, content_type=content_type)
        assert response.status_code == 400
    preflight = client.options(
        "/api/assets/a.png",
        headers={
            "Origin": "http://evil.example",
            "Access-Control-Request-Method": "PUT",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert "access-control-allow-origin" not in preflight.headers
    done = put(client, "a.png", PNG)
    assert "access-control-allow-origin" not in done.headers
    assert not any(key.startswith("access-control") for key in done.headers)
    assert (folder / "assets/a.png").read_bytes() == PNG


def test_a_symlink_out_of_the_assets_folder_is_not_served(
    client: TestClient, tmp_path: Path
) -> None:
    folder = open_sampler(client)
    outside = tmp_path / "outside.png"
    outside.write_bytes(PNG)
    (folder / "assets").mkdir()
    (folder / "assets/link.png").symlink_to(outside)
    assert client.get("/api/assets/link.png").status_code == 404
    assert client.get("/api/assets").json() == []
