from fastapi import APIRouter

from app.api import (
    agent_api,
    agent_flow_api,
    analytics,
    auth,
    dashboard,
    exports,
    inspections,
    knowledge_api,
    mcp_api,
    multi_agent_api,
    plans_api,
    platform_api,
    roads,
    system,
    work_orders,
)

api_router = APIRouter()
for module in (
    auth,
    inspections,
    roads,
    analytics,
    knowledge_api,
    mcp_api,
    multi_agent_api,
    plans_api,
    work_orders,
    dashboard,
    exports,
    system,
    agent_api,
    agent_flow_api,
    platform_api,
):
    api_router.include_router(module.router)
