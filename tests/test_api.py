import importlib
import json
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="session")
def manifest_file(tmp_path_factory) -> Path:
    out = tmp_path_factory.mktemp("site") / "manifest.json"
    subprocess.run([sys.executable, str(ROOT / "scripts/build_manifest.py"), str(ROOT / "docs"), str(out)], check=True)
    return out


@pytest.fixture()
def client(tmp_path, manifest_file, monkeypatch):
    monkeypatch.setenv("WW_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("WW_SITE_DIR", str(manifest_file.parent))
    monkeypatch.setenv("WW_MANIFEST", str(manifest_file))
    monkeypatch.delenv("WW_TUTORIAL_AUTH", raising=False)
    import app.main as main
    importlib.reload(main)
    with TestClient(main.app) as c:
        yield c


def test_health_and_manifest(client):
    r = client.get("/healthz")
    assert r.status_code == 200 and r.json()["sessions"] == 24
    m = client.get("/api/manifest").json()
    assert m["totals"]["sessions"] == 24
    assert m["modules"][0]["sessions"][0]["id"] == "s01"


def test_step_and_session_roundtrip(client):
    assert client.put("/api/progress/alan/steps/s01-1", json={"done": True}).status_code == 200
    assert client.put("/api/progress/alan/sessions/s01", json={"done": True}).status_code == 200
    p = client.get("/api/progress/alan").json()
    assert "s01-1" in p["steps"] and "s01" in p["sessions"]
    client.put("/api/progress/alan/steps/s01-1", json={"done": False})
    assert "s01-1" not in client.get("/api/progress/alan").json()["steps"]
    # learner auto-created
    assert [l["name"] for l in client.get("/api/learners").json()] == ["alan"]


def test_rejects_unknown_ids_and_bad_names(client):
    assert client.put("/api/progress/alan/steps/s99-1", json={"done": True}).status_code == 404
    assert client.put("/api/progress/alan/sessions/nope", json={"done": True}).status_code == 404
    assert client.put("/api/progress/bad%20name/steps/s01-1", json={"done": True}).status_code == 422
    assert client.post("/api/learners", json={"name": "../etc"}).status_code == 422


def test_notes(client):
    assert client.get("/api/notes/alan/s03").json()["body"] == ""
    client.put("/api/notes/alan/s03", json={"body": "dhcpd needed configure"})
    client.put("/api/notes/alan/s03", json={"body": "updated"})
    assert client.get("/api/notes/alan/s03").json()["body"] == "updated"
    assert client.get("/api/progress/alan").json()["notes"] == ["s03"]


def test_breakfix(client):
    r = client.post("/api/breakfix", json={"learner": "kim", "case_no": 3, "minutes": 7.5,
                                           "stage": "TFTP", "root_cause": "iPXE file renamed"})
    assert r.status_code == 201
    rows = client.get("/api/breakfix").json()
    assert rows[0]["case_no"] == 3 and rows[0]["learner"] == "kim"
    assert client.post("/api/breakfix", json={"learner": "kim", "case_no": 3, "minutes": -1}).status_code == 422
    client.delete(f"/api/breakfix/{rows[0]['id']}")
    assert client.get("/api/breakfix").json() == []


def test_export_markdown(client):
    client.put("/api/progress/alan/steps/s04-1", json={"done": True})
    client.put("/api/notes/alan/s04", json={"body": "first boot worked"})
    client.post("/api/breakfix", json={"learner": "alan", "case_no": 1, "minutes": 4})
    md = client.get("/api/export/alan.md").text
    assert "# Warewulf tutorial: alan" in md
    assert "first boot worked" in md
    assert "## Break/fix scoreboard" in md
    assert "- [x] 4.1 Import the base image" in md


def test_backup_restore(client):
    client.put("/api/progress/alan/steps/s01-1", json={"done": True})
    client.put("/api/notes/alan/s01", json={"body": "hello"})
    client.post("/api/breakfix", json={"learner": "alan", "case_no": 2, "minutes": 3})
    backup = client.get("/api/backup").json()
    client.delete("/api/learners/alan")
    assert client.get("/api/progress/alan").json()["steps"] == {}
    r = client.post("/api/restore", content=json.dumps(backup))
    assert r.status_code == 200, r.text
    assert "s01-1" in client.get("/api/progress/alan").json()["steps"]
    assert client.get("/api/notes/alan/s01").json()["body"] == "hello"
    assert len(client.get("/api/breakfix").json()) == 1
    assert client.post("/api/restore", json={"version": 99}).status_code == 400


def test_basic_auth(tmp_path, manifest_file, monkeypatch):
    monkeypatch.setenv("WW_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("WW_SITE_DIR", str(manifest_file.parent))
    monkeypatch.setenv("WW_MANIFEST", str(manifest_file))
    monkeypatch.setenv("WW_TUTORIAL_AUTH", "team:s3cret")
    import app.main as main
    importlib.reload(main)
    with TestClient(main.app) as c:
        assert c.get("/healthz").status_code == 200  # health check stays open
        assert c.get("/api/learners").status_code == 401
        assert c.get("/api/learners", auth=("team", "s3cret")).status_code == 200
        assert c.get("/api/learners", auth=("team", "wrong")).status_code == 401
