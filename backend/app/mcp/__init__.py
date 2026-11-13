"""MCP（Model Context Protocol）能力包：协议核心 / Server / Client / 传输。

与甘谷云路工具层的关系：
- `app/services/agent.py` 的 `TOOLS` / `execute_tool()` 仍是唯一真实执行入口
  （角色权限、参数校验、结构化返回、失败处理全部沿用主链路）
- 本包只在其外面补一层标准 MCP 协议，让同一批道路运维工具可被任意兼容客户端
  通过 `tools/list` 发现、通过 `tools/call` 调用，而不会出现两套口径漂移
- 会话表（SessionStore）与协议追踪（trace）全部放内存，不新增数据库表
"""
from app.mcp.server import MCPContext, MCPServer, server

__all__ = ["MCPContext", "MCPServer", "server"]
