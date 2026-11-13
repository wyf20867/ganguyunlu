"""基础设施与鉴权边界测试：健康检查、OpenAPI、登录失败、未带 token 访问。"""
from __future__ import annotations

from conftest import API


def test_health(client):
    body = client.get("/healthz").json()
    assert body["code"] == 0
    assert body["data"]["database"] == "up"


def test_openapi_docs(client):
    assert client.get("/docs").status_code == 200
    schema = client.get("/openapi.json").json()
    assert any(path.startswith(f"{API}/knowledge") for path in schema["paths"])


def test_bad_password(client):
    resp = client.post(f"{API}/auth/login", json={"username": "tech01", "password": "wrongpass"})
    assert resp.status_code == 401
    assert resp.json()["code"] == 4010


def test_protected_requires_token(client):
    assert client.get(f"{API}/inspections").status_code == 401
