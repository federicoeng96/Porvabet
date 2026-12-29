"""The API has no login, so it must only be reachable from this PC."""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("host", ["127.0.0.1:8000", "localhost:8000"])
def test_local_host_names_are_accepted(host):
    assert TestClient(app, base_url=f"http://{host}").get("/health").status_code == 200


@pytest.mark.parametrize("host", ["192.168.1.20:8000", "0.0.0.0:8000", "attacker.example"])
def test_any_other_host_name_is_rejected(host):
    assert TestClient(app, base_url=f"http://{host}").get("/health").status_code == 400


def test_startup_commands_bind_to_loopback():
    for script in ("start.ps1", "start.sh"):
        lines = (ROOT / script).read_text(encoding="utf-8").splitlines()
        uvicorn = [line for line in lines if "uvicorn" in line and "app.main:app" in line]
        assert uvicorn and all("--host 127.0.0.1" in line for line in uvicorn), script

    scripts = json.loads((ROOT / "frontend/package.json").read_text(encoding="utf-8"))["scripts"]
    assert "-H 127.0.0.1" in scripts["dev"]
    assert "-H 127.0.0.1" in scripts["start"]
