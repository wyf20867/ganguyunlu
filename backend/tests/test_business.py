"""业务底座测试：路段/模型节点、巡查 CRUD、看板统计、工单闭环、系统管理、边界参数。"""
from __future__ import annotations

import pytest

from conftest import API


# ---------------- 路段与模型节点 ----------------
def test_routes_and_elements(client, tech_headers):
    routes = client.get(f"{API}/routes", headers=tech_headers).json()["data"]
    assert len(routes) >= 3
    code = routes[0]["route_code"]
    data = client.get(f"{API}/routes/{code}/elements", params={"page_size": 100}, headers=tech_headers).json()["data"]
    assert data["page_size"] <= 100
    assert data["total"] > 0


# ---------------- 巡查记录 ----------------
def test_inspection_create_read_delete(client, tech_headers):
    payload = {
        "route_code": "X101",
        "raw_text": "X101线K12+350处路面出现横向裂缝，缝宽约3毫米，属中等病害，需灌缝处理。",
        "stk_raw": "K12+350",
        "inspector": "自动化测试",
    }
    created = client.post(f"{API}/inspections", json=payload, headers=tech_headers).json()
    assert created["code"] == 0, created
    record_id = created["data"]["record_id"]
    detail = client.get(f"{API}/inspections/{record_id}", headers=tech_headers).json()["data"]
    assert detail["record"]["record_id"] == record_id
    deleted = client.delete(f"{API}/inspections/{record_id}", headers=tech_headers).json()
    assert deleted["data"]["deleted"] is True
    assert client.get(f"{API}/inspections/{record_id}", headers=tech_headers).status_code == 404


def test_inspection_create_is_idempotent(client, tech_headers):
    """C-06：同一幂等键重复提交不应产生两条巡查记录（响应体含 datetime 也要能入库）。"""
    import uuid

    key = f"pytest-{uuid.uuid4()}"
    payload = {
        "route_code": "X101",
        "raw_text": "X101线K12+390处沥青路面坑槽，深约30mm，面积约0.8平方米，用于幂等测试。",
        "stk_raw": "K12+390",
        "photo_count": 0,
    }
    headers = {**tech_headers, "Idempotency-Key": key}
    first = client.post(f"{API}/inspections", json=payload, headers=headers)
    second = client.post(f"{API}/inspections", json=payload, headers=headers)
    assert first.status_code == 200 and second.status_code == 200
    assert first.json()["data"]["record_id"] == second.json()["data"]["record_id"]
    client.delete(f"{API}/inspections/{first.json()['data']['record_id']}", headers=tech_headers)


# ---------------- 看板与分析 ----------------
def test_dashboard_and_analytics(client, tech_headers):
    overview = client.get(f"{API}/dashboard/overview", headers=tech_headers).json()["data"]
    assert overview["counts"]["records"] > 0
    pci = client.get(f"{API}/analytics/pci", headers=tech_headers).json()["data"]
    assert pci["pci_trend"]


# ---------------- 工单闭环 ----------------
def test_order_finish_requires_receipt(client, tech_headers):
    listing = client.get(f"{API}/work-orders", params={"status": 0, "page_size": 1}, headers=tech_headers).json()["data"]
    if not listing["list"]:
        pytest.skip("当前没有已派发工单，跳过回执校验")
    order_no = listing["list"][0]["order_no"]
    resp = client.put(
        f"{API}/work-orders/{order_no}/status",
        json={"action": "finish", "receipt_no": "  "},
        headers=tech_headers,
    )
    assert resp.status_code == 400
    assert resp.json()["code"] == 4001
    # 数据未被修改
    assert client.get(f"{API}/work-orders/{order_no}", headers=tech_headers).json()["data"]["status"] == 0


# ---------------- 系统管理 ----------------
def test_system_requires_admin(client, tech_headers):
    assert client.get(f"{API}/system/users", headers=tech_headers).status_code == 403


def test_admin_user_and_audit(client, admin_headers):
    users = client.get(f"{API}/system/users", headers=admin_headers).json()["data"]
    assert users["total"] >= 4
    logs = client.get(f"{API}/system/audit-logs", headers=admin_headers).json()["data"]
    assert logs["total"] > 0


# ---------------- 边界参数回归（2026-11-04 调试修复） ----------------
def test_invalid_date_filter_returns_400(client, tech_headers):
    """date_from/date_to 非法时必须是 400，而不是被 ValueError 冒成 500。"""
    resp = client.get(f"{API}/inspections", params={"date_from": "not-a-date"}, headers=tech_headers)
    assert resp.status_code == 400
    assert resp.json()["code"] == 4000


def test_invalid_plan_month_returns_400(client, tech_headers):
    """2026-13 这类不存在月份必须被业务校验拦下。"""
    resp = client.post(
        f"{API}/plans/suggest",
        json={"route_code": "X101", "plan_month": "2026-13"},
        headers=tech_headers,
    )
    assert resp.status_code == 400
    assert resp.json()["code"] == 4000
