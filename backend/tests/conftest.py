"""pytest 全局夹具：TestClient 与各角色鉴权头。

原先全部内联在单个 test_api.py 里，拆分后统一放这里复用。
运行（项目根目录）：
    uv run pytest backend/tests
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# backend/tests/conftest.py -> backend/ 加入 sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.main import app  # noqa: E402

API = "/api/v1"

# 各角色的演示账号密码（与 scripts/setup/init_db.py 的 USER_ROWS 一致）
DEFAULT_PASSWORD = "demo1234"
ADMIN_PASSWORD = "admin12345"


@pytest.fixture(scope="session")
def client():
    """会话级 TestClient：整个测试跑在一个应用实例上（保证运行记录可累积）。"""
    with TestClient(app) as test_client:
        yield test_client


def login(client: TestClient, username: str, password: str = DEFAULT_PASSWORD) -> dict:
    """登录并返回 Authorization 头。"""
    resp = client.post(f"{API}/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["code"] == 0, body
    return {"Authorization": f"Bearer {body['data']['token']}"}


@pytest.fixture(scope="session")
def tech_headers(client):
    return login(client, "tech01")


@pytest.fixture(scope="session")
def approver_headers(client):
    return login(client, "approver01")


@pytest.fixture(scope="session")
def admin_headers(client):
    return login(client, "admin", ADMIN_PASSWORD)


@pytest.fixture(scope="session")
def viewer_headers(client):
    return login(client, "viewer01")
