"""集中配置：全部从环境变量读取，未配置时使用本地可运行的默认值。

数据库默认使用项目内 SQLite 单文件 data/gangu_road.db（无需安装或启动数据库服务，
PyCharm 的 Database 工具可直接打开该文件查看全部表）；
可通过 DATABASE_URL 切换到其它 SQLAlchemy 支持的数据库。

模型配置拆成两条独立链路：
- RAG_LLM_*：知识库问答生成（默认本地 Ollama）
- AGENT_LLM_*：Agent 工具规划（默认 DashScope qwen-plus，OpenAI 兼容）
- AGENT_FALLBACK_*：Agent 主模型失败后的本地 Ollama 兜底
两条链路的配置、自检、降级互不影响。
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(PROJECT_ROOT / ".env")


def _bool(key: str, default: bool = False) -> bool:
    return os.getenv(key, str(default)).strip().lower() in {"1", "true", "yes", "on"}


def _int(key: str, default: int) -> int:
    try:
        return int(os.getenv(key, default))
    except (TypeError, ValueError):
        return default


def _float(key: str, default: float) -> float:
    try:
        return float(os.getenv(key, default))
    except (TypeError, ValueError):
        return default


@dataclass(frozen=True)
class LLMConfig:
    """一条模型链路的完整配置（provider / 地址 / 鉴权 / 模型 / 超时）。"""

    label: str
    provider: str
    base_url: str
    model: str
    api_key: str = ""
    timeout: int = 30

    @property
    def enabled(self) -> bool:
        return bool(self.base_url and self.model)

    @property
    def key_set(self) -> bool:
        return bool(self.api_key)

    @property
    def key_tail(self) -> str:
        return self.api_key[-4:] if self.api_key else ""


class Settings:
    # ---- 基础 ----
    app_name: str = os.getenv("APP_NAME", "甘谷云路 · 道路智慧运维平台")
    app_env: str = os.getenv("APP_ENV", "dev")
    api_prefix: str = "/api/v1"
    project_root: Path = PROJECT_ROOT
    # 运行时数据目录：数据库、上传件、导出件，全部可由环境变量重定向（容器内指向命名卷）
    data_dir: Path = Path(os.getenv("DATA_DIR", str(PROJECT_ROOT / "data")))
    log_dir: Path = Path(os.getenv("LOG_DIR", str(PROJECT_ROOT / "logs")))
    web_dist: Path = PROJECT_ROOT / "frontend" / "dist"
    # 随代码走的静态资源（固件数据）：检测 CSV、演示轨迹 GPX。
    # 按模块路径定位而非 data_dir —— 这些是代码资产，改 DATA_DIR 不应让它们"消失"。
    resources_dir: Path = Path(__file__).resolve().parents[1] / "resources"
    # 评测资产与证据（题集、报告、实测 JSON）：随仓库分发，页面「评估报告」直接读取
    eval_dir: Path = Path(os.getenv("EVAL_DIR", str(PROJECT_ROOT / "eval")))

    # ---- 数据库 ----
    database_url: str = os.getenv(
        "DATABASE_URL",
        "sqlite:///./data/gangu_road.db",
    )
    db_echo: bool = _bool("DB_ECHO", False)

    # ---- 认证 ----
    jwt_secret: str = os.getenv("JWT_SECRET", "gangu-road-ops-dev-secret-change-me")
    jwt_algorithm: str = "HS256"
    token_expire_minutes: int = _int("TOKEN_EXPIRE_MINUTES", 480)
    login_max_fail: int = _int("LOGIN_MAX_FAIL", 5)
    login_lock_minutes: int = _int("LOGIN_LOCK_MINUTES", 15)

    # ---- 链路 1：RAG 问答生成（默认本地 Ollama）----
    rag_llm_provider: str = os.getenv("RAG_LLM_PROVIDER", "ollama").strip().lower()
    rag_llm_base_url: str = os.getenv("RAG_LLM_BASE_URL", "http://127.0.0.1:11434").strip()
    rag_llm_api_key: str = os.getenv("RAG_LLM_API_KEY", "").strip()
    rag_llm_model: str = os.getenv("RAG_LLM_MODEL", "qwen3:1.7b").strip()
    rag_llm_timeout: int = _int("RAG_LLM_TIMEOUT_SECONDS", 30)

    # ---- 链路 2：Agent 工具规划（默认 DashScope qwen-plus）----
    agent_llm_provider: str = os.getenv("AGENT_LLM_PROVIDER", "openai_compatible").strip().lower()
    agent_llm_base_url: str = os.getenv(
        "AGENT_LLM_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1"
    ).strip()
    # 优先读专用变量；缺省时兼容本机已有的 DASHSCOPE_API_KEY（不把 key 写进 .env）
    agent_llm_api_key: str = (
        os.getenv("AGENT_LLM_API_KEY", "").strip() or os.getenv("DASHSCOPE_API_KEY", "").strip()
    )
    agent_llm_model: str = os.getenv("AGENT_LLM_MODEL", "qwen-plus").strip()
    agent_llm_timeout: int = _int("AGENT_LLM_TIMEOUT_SECONDS", 30)

    # ---- Agent 外部工具 ----
    # 联网搜索工具供应商（按配置了哪个 Key 自动选择；国内推荐博查/智谱，Tavily 官网被墙但 API 可用）
    bocha_api_key: str = os.getenv("BOCHA_API_KEY", "").strip()
    zhipu_api_key: str = os.getenv("ZHIPU_API_KEY", "").strip()
    tavily_api_key: str = os.getenv("TAVILY_API_KEY", "").strip()
    # APISpace 统一 Token（注册 apispace.com 后在「控制台-访问控制」获取，全部接口通用）；
    # 用于天气预警 + 分钟级降水预报工具，未配置时这两个工具对模型自动隐藏
    apispace_token: str = os.getenv("APISPACE_TOKEN", "").strip()

    # ---- Agent 降级链路：本地 Ollama ----
    agent_fallback_enabled: bool = _bool("AGENT_FALLBACK_ENABLED", True)
    agent_fallback_provider: str = os.getenv("AGENT_FALLBACK_PROVIDER", "ollama").strip().lower()
    agent_fallback_base_url: str = os.getenv(
        "AGENT_FALLBACK_BASE_URL", "http://127.0.0.1:11434"
    ).strip()
    agent_fallback_model: str = os.getenv("AGENT_FALLBACK_MODEL", "qwen3:1.7b").strip()
    agent_fallback_timeout: int = _int("AGENT_FALLBACK_TIMEOUT_SECONDS", 30)

    # ---- 检索 / RAG ----
    embedding_dim: int = _int("EMBEDDING_DIM", 512)
    embedding_provider: str = os.getenv("EMBEDDING_PROVIDER", "local-hash").strip()
    rag_chunk_size: int = _int("RAG_CHUNK_SIZE", 400)
    rag_chunk_overlap: int = _int("RAG_CHUNK_OVERLAP", 80)
    rag_top_k: int = _int("RAG_TOP_K", 5)
    rag_min_score: float = _float("RAG_MIN_SCORE", 0.12)
    # 拒答辅助线：召回质量 poor 且 top1 分数低于该值时判定为资料外问题（0.62 取资料内 ok 档 0.645+ 与
    # 常见资料外虚高命中 0.607- 之间的分界，可按语料调整）
    rag_refuse_score: float = _float("RAG_REFUSE_SCORE", 0.62)
    rag_max_file_mb: int = _int("RAG_MAX_FILE_MB", 20)
    # 混合检索融合权重：BM25 占 rag_bm25_weight，向量占 1 - rag_bm25_weight
    rag_bm25_weight: float = _float("RAG_BM25_WEIGHT", 0.55)

    # ---- Agent 执行约束 ----
    agent_max_steps: int = _int("AGENT_MAX_STEPS", 5)
    agent_total_timeout: int = _int("AGENT_TOTAL_TIMEOUT_SECONDS", 30)
    agent_tool_timeout: int = _int("AGENT_TOOL_TIMEOUT_SECONDS", 10)
    # 模型规划路径的整体预算（含多轮模型调用）；单次模型调用仍受各自 *_TIMEOUT_SECONDS 限制
    agent_llm_total_timeout: int = _int("AGENT_LLM_TOTAL_TIMEOUT_SECONDS", 90)

    # ---- Agentic RAG ----
    agentic_rag_max_steps: int = _int("AGENTIC_RAG_MAX_STEPS", 4)
    agentic_rag_default_mode: str = os.getenv("AGENTIC_RAG_DEFAULT_MODE", "none").strip().lower()

    # ---- 导出 ----
    export_dir: Path = Path(os.getenv("EXPORT_DIR", str(PROJECT_ROOT / "data" / "exports")))

    @property
    def rag_llm(self) -> LLMConfig:
        return LLMConfig(
            label="rag",
            provider=self.rag_llm_provider,
            base_url=self.rag_llm_base_url,
            model=self.rag_llm_model,
            api_key=self.rag_llm_api_key,
            timeout=self.rag_llm_timeout,
        )

    @property
    def agent_llm(self) -> LLMConfig:
        return LLMConfig(
            label="agent",
            provider=self.agent_llm_provider,
            base_url=self.agent_llm_base_url,
            model=self.agent_llm_model,
            api_key=self.agent_llm_api_key,
            timeout=self.agent_llm_timeout,
        )

    @property
    def agent_fallback_llm(self) -> LLMConfig:
        return LLMConfig(
            label="agent-fallback",
            provider=self.agent_fallback_provider if self.agent_fallback_enabled else "",
            base_url=self.agent_fallback_base_url if self.agent_fallback_enabled else "",
            model=self.agent_fallback_model if self.agent_fallback_enabled else "",
            timeout=self.agent_fallback_timeout,
        )

    def ensure_dirs(self) -> None:
        for path in (self.data_dir, self.log_dir, self.export_dir):
            path.mkdir(parents=True, exist_ok=True)


settings = Settings()
settings.ensure_dirs()