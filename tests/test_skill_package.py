"""The console's skill download: what is in the zip and who may fetch it."""

import io
import stat
import zipfile
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.api import admin
from src.services import skill_package


def _names(archive: bytes) -> list:
    with zipfile.ZipFile(io.BytesIO(archive)) as zf:
        return zf.namelist()


def test_the_client_skill_unzips_into_one_folder_with_runnable_scripts():
    archive = skill_package.build_skill_zip("media2api")
    names = _names(archive)
    assert "media2api/SKILL.md" in names
    assert {"media2api/scripts/media2api.py", "media2api/references/contract.json"} <= set(names)
    assert all(name.startswith("media2api/") for name in names)
    with zipfile.ZipFile(io.BytesIO(archive)) as zf:
        mode = zf.getinfo("media2api/scripts/media2api.py").external_attr >> 16
        assert mode & stat.S_IXUSR
        assert zf.read("media2api/SKILL.md").startswith(b"---\nname: media2api\n")


def test_caches_and_eval_data_are_left_out(tmp_path: Path):
    skill = tmp_path / "media2api"
    (skill / "scripts" / "__pycache__").mkdir(parents=True)
    (skill / "evals").mkdir()
    (skill / "SKILL.md").write_text("---\nname: media2api\n---\n", encoding="utf-8")
    (skill / "scripts" / "run.py").write_text("print(1)\n", encoding="utf-8")
    (skill / "scripts" / "__pycache__" / "run.cpython-311.pyc").write_bytes(b"\0")
    (skill / "evals" / "evals.json").write_text("{}", encoding="utf-8")
    assert _names(skill_package.build_skill_zip("media2api", root=tmp_path)) == ["media2api/SKILL.md", "media2api/scripts/run.py"]


@pytest.mark.parametrize("name", ["media2api-gateway-ops", "flow2api", "../media2api", "nope", ""])
def test_only_the_client_skill_can_be_packaged(name):
    assert skill_package.build_skill_zip(name) is None


@pytest.fixture
def client():
    app = FastAPI()
    app.include_router(admin.router)
    return app, TestClient(app)


def test_download_needs_an_admin_session(client):
    _, http = client
    assert http.get("/api/admin/skills/media2api/download").status_code == 401


def test_admin_downloads_the_zip_and_unknown_names_are_404(client):
    app, http = client
    app.dependency_overrides[admin.verify_admin_token] = lambda: "admin"
    response = http.get("/api/admin/skills/media2api/download")
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/zip"
    assert 'filename="media2api-skill.zip"' in response.headers["content-disposition"]
    assert "media2api/SKILL.md" in _names(response.content)
    assert http.get("/api/admin/skills/media2api-gateway-ops/download").status_code == 404
