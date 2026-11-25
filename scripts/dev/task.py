#!/usr/bin/env python
"""统一任务入口：把散落在 README 里的十余条命令收敛成一个跨平台入口。

用法（项目根目录）：
    python scripts/dev/task.py <命令> [参数...]

    python scripts/dev/task.py setup        # 建库 + 灌演示数据（等价 init_db + seed_demo）
    python scripts/dev/task.py test         # pytest 全量
    python scripts/dev/task.py build        # 前端生产构建
    python scripts/dev/task.py dev-api      # 本地起后端（8011）
    python scripts/dev/task.py dev-web      # 本地起前端 dev server（5174）
    python scripts/dev/task.py smoke        # 端到端冒烟（需后端已启动）
    python scripts/dev/task.py eval-rag     # RAG 固定评估集
    python scripts/dev/task.py eval-metrics # 11 项指标复算
    python scripts/dev/task.py tree         # 打印当前目录结构（不含依赖与运行时产物）

说明：命令一律用当前解释器（sys.executable）执行，不依赖 make / uv 是否安装。
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"

# 与其它项目并存时使用的端口（避开 5173 / 8010 / 8000）
API_PORT = "8011"
WEB_PORT = "5174"


def run(args: list[str], cwd: Path = ROOT) -> int:
    print(f"$ {' '.join(args)}")
    return subprocess.call(args, cwd=str(cwd))


def py(script: str, *args: str) -> int:
    """用当前解释器执行项目内脚本。"""
    return run([sys.executable, str(Path("scripts") / script), *args])


def npm(*args: str) -> int:
    npm_bin = shutil.which("npm")
    if not npm_bin:
        print("✗ 未找到 npm，请先安装 Node.js 20+")
        return 1
    return run([npm_bin, *args], cwd=FRONTEND)


# ---------------- 各任务 ----------------
def cmd_install() -> int:
    code = run([sys.executable, "-m", "pip", "install", "-r", "backend/requirements.txt"])
    if code:
        return code
    return npm("install")


def cmd_db_init() -> int:
    return py("setup/init_db.py")


def cmd_db_seed() -> int:
    return py("seed/seed_demo.py")


def cmd_setup() -> int:
    print("== 1/2 建表与基础数据 ==")
    if cmd_db_init():
        return 1
    print("== 2/2 演示数据 ==")
    return cmd_db_seed()


def cmd_test() -> int:
    return run([sys.executable, "-m", "pytest", "backend/tests", "-q"])


def cmd_build() -> int:
    return npm("run", "build")


def cmd_dev_api() -> int:
    env = {"PYTHONPATH": str(BACKEND)}
    print(f"后端监听 127.0.0.1:{API_PORT}")
    return run(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--app-dir", "backend",
         "--host", "127.0.0.1", "--port", API_PORT],
    )


def cmd_dev_web() -> int:
    return npm("run", "dev")


def cmd_smoke() -> int:
    return py("quality/smoke_test.py")


def cmd_eval_rag() -> int:
    return py("quality/rag_eval.py")


def cmd_eval_metrics() -> int:
    return py("quality/eval.py", "--split", "test", "--metrics", "all", "--n", "20")


def cmd_eval_agent() -> int:
    return py("quality/agent_model_evidence.py")


def cmd_degrade_check() -> int:
    return py("quality/dual_chain_degrade_check.py")


def cmd_docker_build() -> int:
    return run(["docker", "compose", "build"])


def cmd_docker_up() -> int:
    return run(["docker", "compose", "up", "-d", "--build"])


def cmd_docker_down() -> int:
    return run(["docker", "compose", "down"])


def cmd_clean() -> int:
    """清理运行时产物（不碰数据目录，避免误删数据库）。"""
    for target in (ROOT / "logs" / "archive", ROOT / "tmp"):
        if target.exists():
            shutil.rmtree(target, ignore_errors=True)
            print(f"  已清理 {target.relative_to(ROOT)}")
    print("✓ 运行时临时产物已清理（data/ 未动）")
    return 0


def cmd_tree() -> int:
    """打印目录结构（跳过依赖、运行时产物与版本控制目录）。"""
    skip = {".git", ".venv", "node_modules", "dist", "__pycache__", ".pytest_cache",
            ".workbuddy", ".idea", ".vscode", "logs", "tmp", "data"}
    for path in sorted(ROOT.rglob("*")):
        rel = path.relative_to(ROOT)
        if any(part in skip for part in rel.parts):
            continue
        depth = len(rel.parts) - 1
        if path.is_dir():
            print(f"{'  ' * depth}{path.name}/")
        else:
            print(f"{'  ' * depth}{path.name}")
    return 0


COMMANDS = {
    "install": cmd_install,
    "db-init": cmd_db_init,
    "db-seed": cmd_db_seed,
    "setup": cmd_setup,
    "test": cmd_test,
    "build": cmd_build,
    "dev-api": cmd_dev_api,
    "dev-web": cmd_dev_web,
    "smoke": cmd_smoke,
    "eval-rag": cmd_eval_rag,
    "eval-metrics": cmd_eval_metrics,
    "eval-agent": cmd_eval_agent,
    "degrade-check": cmd_degrade_check,
    "docker-build": cmd_docker_build,
    "docker-up": cmd_docker_up,
    "docker-down": cmd_docker_down,
    "clean": cmd_clean,
    "tree": cmd_tree,
}


def main() -> int:
    if len(sys.argv) < 2 or sys.argv[1] in {"-h", "--help", "help"}:
        print(__doc__)
        print("可用命令：" + "、".join(sorted(COMMANDS)))
        return 0
    name = sys.argv[1]
    handler = COMMANDS.get(name)
    if not handler:
        print(f"✗ 未知命令：{name}")
        print("可用命令：" + "、".join(sorted(COMMANDS)))
        return 2
    return handler()


if __name__ == "__main__":
    raise SystemExit(main())
