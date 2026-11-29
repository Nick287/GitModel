"""Tests for showing which GitHub account the hub is signed in as.

GitHub is replaced by a fake HTTP client on ``hub.copilot_client``, so these
check the hub's own behaviour: the endpoint is admin-only, it returns the
fields the portal shows, it caches per token, and failures stay quiet.
"""
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("HUB_DATA_DIR", tempfile.mkdtemp(prefix="hub-test-"))

import httpx
import pytest
from fastapi.testclient import TestClient

from hub import copilot_client as cc
from hub import server, store

store.init_db()

USER = {
    "login": "octocat", "id": 583231, "name": "The Octocat",
    "avatar_url": "https://avatars.githubusercontent.com/u/583231",
    "html_url": "https://github.com/octocat", "email": "private@example.com",
}


class FakeClient:
    def __init__(self):
        self.calls = []
        self.status = 200
        self.raise_exc = None

    async def get(self, url, headers=None):
        self.calls.append((url, headers))
        if self.raise_exc:
            raise self.raise_exc
        return httpx.Response(self.status, json=USER if self.status == 200 else {"message": "Bad credentials"})


@pytest.fixture()
def gh(monkeypatch):
    fake = FakeClient()
    token = {"value": "gho_first"}
    monkeypatch.setattr(cc, "_client", lambda: fake)
    monkeypatch.setattr(cc, "get_oauth_token", lambda: token["value"])
    cc._account_cache.clear()
    server._SESSIONS["admin-test"] = time.time() + 3600
    fake.token = token
    fake.client = TestClient(server.app)
    return fake


def get(gh, admin=True):
    headers = {"x-admin-token": "admin-test"} if admin else {}
    return gh.client.get("/api/copilot/account", headers=headers)


def test_requires_admin(gh):
    assert get(gh, admin=False).status_code == 401
    assert gh.calls == []


def test_returns_login_and_id_only(gh):
    r = get(gh)
    assert r.status_code == 200
    acct = r.json()["account"]
    assert acct["login"] == "octocat"
    assert acct["id"] == 583231
    assert acct["html_url"] == "https://github.com/octocat"
    assert "email" not in acct  # only what the portal shows leaves the hub
    url, headers = gh.calls[0]
    assert url == "https://api.github.com/user"
    assert headers["Authorization"] == "token gho_first"


def test_cached_per_token(gh):
    get(gh); get(gh); get(gh)
    assert len(gh.calls) == 1
    gh.token["value"] = "gho_second"  # signed in as someone else
    get(gh)
    assert len(gh.calls) == 2


def test_github_rejection_returns_null_and_is_retried(gh):
    gh.status = 401
    assert get(gh).json() == {"account": None}
    gh.status = 200
    assert get(gh).json()["account"]["login"] == "octocat"
    assert len(gh.calls) == 2


def test_network_error_returns_null(gh):
    gh.raise_exc = httpx.ConnectError("down")
    r = get(gh)
    assert r.status_code == 200
    assert r.json() == {"account": None}


def test_not_signed_in_returns_null(gh, monkeypatch):
    def none():
        raise cc.NotAuthenticatedError("no token")

    monkeypatch.setattr(cc, "get_oauth_token", none)
    assert get(gh).json() == {"account": None}
    assert gh.calls == []


def test_logout_clears_cache(gh, monkeypatch):
    monkeypatch.setattr(store, "clear_oauth_token", lambda: None)
    get(gh)
    cc.logout()
    assert cc._account_cache == {}
