"""Integration tests for upload, EXIF orientation, preview, render, and download APIs."""

from __future__ import annotations

import io
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.config import settings
from app.db import init_db
from app.main import app


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(settings, "data_dir", tmp_path)
    settings.ensure_dirs()
    with TestClient(app) as c:
        yield c


def _make_jpeg_with_exif_orientation(width: int = 80, height: int = 40, orientation: int = 6) -> bytes:
    """Create a JPEG with EXIF Orientation=6 (90 deg CW -> transposed dimensions 40x80)."""
    im = Image.new("RGB", (width, height), color=(120, 180, 90))
    exif = Image.Exif()
    exif[0x0112] = orientation
    buf = io.BytesIO()
    im.save(buf, format="JPEG", exif=exif.tobytes())
    return buf.getvalue()


def test_upload_exif_preview_render_download(client: TestClient) -> None:
    jpg_bytes = _make_jpeg_with_exif_orientation(80, 40, orientation=6)
    resp = client.post(
        "/api/media/upload",
        files={"file": ("vintage_scan.jpg", jpg_bytes, "image/jpeg")},
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()["media"]
    media_id = data["media_id"]
    # EXIF orientation 6 swaps 80x40 -> 40x80
    assert data["width"] == 40
    assert data["height"] == 80
    assert data["media_type"] == "image"

    # Proxy fetch
    proxy_resp = client.get(f"/api/media/{media_id}/proxy")
    assert proxy_resp.status_code == 200
    assert proxy_resp.headers["content-type"] == "image/png"

    # Preview endpoint
    prev_resp = client.post(
        "/api/enhance/preview",
        json={"media_id": media_id},
    )
    assert prev_resp.status_code == 200
    assert "X-Process-Time-Ms" in prev_resp.headers
    assert prev_resp.headers["content-type"] == "image/png"

    # Full-res render & download
    render_resp = client.post(
        "/api/enhance/render",
        json={"media_id": media_id},
    )
    assert render_resp.status_code == 200
    render_data = render_resp.json()
    assert render_data["width"] == 40
    assert render_data["height"] == 80

    dl_resp = client.get(render_data["download_url"])
    assert dl_resp.status_code == 200
    assert len(dl_resp.content) > 0


def test_upload_rejects_invalid_magic_bytes(client: TestClient) -> None:
    resp = client.post(
        "/api/media/upload",
        files={"file": ("fake.jpg", b"not-a-real-jpeg-file", "image/jpeg")},
    )
    assert resp.status_code == 400
