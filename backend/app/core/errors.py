"""业务异常与统一响应封装。"""
from __future__ import annotations

from typing import Any


class BizError(Exception):
    """业务错误：code 为业务码，http_status 为 HTTP 状态码。"""

    def __init__(self, code: int, message: str, http_status: int = 400, data: Any = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.http_status = http_status
        self.data = data


def ok(data: Any = None, message: str = "ok") -> dict[str, Any]:
    return {"code": 0, "message": message, "data": data}


def fail(code: int, message: str, data: Any = None) -> dict[str, Any]:
    return {"code": code, "message": message, "data": data}


# 常用业务码
CODE_BAD_REQUEST = 4000
CODE_NOT_FOUND = 4004
CODE_UNAUTHORIZED = 4010
CODE_FORBIDDEN = 4030
CODE_CONFLICT = 4090
CODE_VALIDATION = 4220
CODE_RECEIPT_REQUIRED = 4001
CODE_NEED_APPROVER = 4002
CODE_LLM_UNAVAILABLE = 5001
