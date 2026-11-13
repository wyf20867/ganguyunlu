"""初始化数据库：建表 + 账号 + 3 条县道 + 443 个模型节点 + 规范条文。

默认使用项目内 SQLite 单文件 data/gangu_road.db，无需安装或启动数据库服务。
用法（在项目根目录）：
    uv run python scripts/setup/init_db.py
"""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

# scripts/setup/init_db.py -> ROOT = 项目根目录
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
# seed_common 与本脚本不同目录（分属 setup / seed），显式挂到 sys.path
sys.path.insert(0, str(ROOT / "scripts" / "seed"))

from sqlalchemy import inspect, select, text  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.core.db import Base, SessionLocal, engine  # noqa: E402
from app.models.entities import KnowledgeDoc, KnowledgeFile, Route, RouteElement, User  # noqa: E402
from app.services import knowledge  # noqa: E402
from seed_common import KNOWLEDGE_DOCS, ROUTES, build_elements  # noqa: E402

USER_ROWS = [
    ("admin", "admin12345", "系统管理员", "admin", "0938-5621001"),
    ("tech01", "demo1234", "张建军", "technician", "0938-5621002"),
    ("tech02", "demo1234", "刘志强", "technician", "0938-5621003"),
    ("approver01", "demo1234", "李国栋", "approver", "0938-5621004"),
    ("approver02", "demo1234", "马文斌", "approver", "0938-5621005"),
    ("viewer01", "demo1234", "王敏", "viewer", "0938-5621006"),
]

# 预计算 bcrypt 哈希，避免每次初始化重复计算
HASH_ADMIN = "$2b$10$ZtozUKT9wSEMiSJi3KZm5eBScznU/InBQ0cp8yXFY3JRSysX5nsUW"
HASH_DEMO = "$2b$10$r81W7MtLjFbumtCMtBl1duTU1t/XCm4TmMIETPpXgnpKkLfj2k01S"


def ensure_database() -> None:
    """SQLite 单文件确保父目录存在；其它数据库需由使用方自行准备库。"""
    url = settings.database_url
    if url.startswith("sqlite"):
        raw = url.split("///", 1)[-1].lstrip("/")
        db_path = Path(raw) if Path(raw).is_absolute() else ROOT / raw
        db_path.parent.mkdir(parents=True, exist_ok=True)
        print(f"[init] SQLite 数据库文件：{db_path}")
        return
    print(f"[init] 外部数据库 {url.split('://')[0]}：请确认库已存在，ORM 只负责建表")


def seed_users(db) -> None:
    for username, password, real_name, role, phone in USER_ROWS:
        if db.scalar(select(User).where(User.username == username)):
            continue
        db.add(
            User(
                username=username,
                password_hash=HASH_ADMIN if username == "admin" else HASH_DEMO,
                real_name=real_name,
                role=role,
                station_code="甘谷县公路养护管理站",
                phone=phone,
                status=1,
            )
        )
    db.commit()
    print(f"[init] 账号 {len(USER_ROWS)} 个")


def seed_routes(db) -> None:
    for route in ROUTES:
        if db.scalar(select(Route).where(Route.route_code == route["route_code"])):
            continue
        db.add(
            Route(
                route_code=route["route_code"],
                route_name=route["route_name"],
                start_stk="K0+000",
                end_stk=f"K{int(route['length_km'])}+000",
                length_km=route["length_km"],
                pavement_type=route["pavement_type"],
                admin_unit=route["admin_unit"],
                status=1,
            )
        )
    db.commit()
    print(f"[init] 县道 {len(ROUTES)} 条")


def seed_elements(db) -> None:
    existing = int(db.query(RouteElement).count())
    if existing >= 443:
        print(f"[init] 模型节点已存在 {existing} 个，跳过")
        return
    elements = build_elements()
    for row in elements:
        if db.scalar(select(RouteElement).where(RouteElement.element_id == row["element_id"])):
            continue
        db.add(RouteElement(**row))
    db.commit()
    counts = {kind: 0 for kind in ("PAVEMENT", "BRIDGE", "CULVERT", "SLOPE")}
    for row in elements:
        counts[row["component_type"]] += 1
    print(f"[init] 模型节点 {len(elements)} 个 {counts}")


def seed_knowledge(db) -> None:
    for row in KNOWLEDGE_DOCS:
        exists = db.scalar(
            select(KnowledgeDoc).where(
                KnowledgeDoc.doc_code == row["doc_code"],
                KnowledgeDoc.clause_no == row["clause_no"],
                KnowledgeDoc.version == row["version"],
            )
        )
        if exists:
            continue
        db.add(
            KnowledgeDoc(
                doc_code=row["doc_code"],
                clause_no=row["clause_no"],
                title=row["title"],
                content=row["content"],
                distress_types=row["distress_types"],
                effective_date=date.fromisoformat(row["effective_date"]),
                version=row["version"],
                source_file="内置规范库",
            )
        )
    db.commit()
    db.flush()
    indexed = knowledge.seed_clause_chunks(db)
    print(f"[init] 规范条文 {len(KNOWLEDGE_DOCS)} 条，新增检索片段 {indexed} 个")


def seed_sample_upload(db) -> None:
    # 示例资料是随代码分发的固件资产（backend/app/resources/knowledge/），不是运行时上传件
    sample = ROOT / "backend" / "app" / "resources" / "knowledge" / "甘谷县农村公路养护管理办法.md"
    if not sample.exists():
        return
    exists = db.scalar(
        select(KnowledgeFile).where(
            KnowledgeFile.filename == sample.name, KnowledgeFile.is_deleted == 0
        )
    )
    if exists:
        print("[init] 示例资料已入库，跳过")
        return
    admin = db.scalar(select(User).where(User.username == "admin"))
    row = knowledge.create_file(db, sample.name, sample.read_bytes(), admin.id if admin else None)
    print(f"[init] 示例资料入库 {row.file_no}，分块 {row.chunk_count}")


def ensure_schema() -> None:
    """轻量迁移：create_all 只建新表，不补已有表的新列，这里按需 ALTER。"""
    inspector = inspect(engine)
    if "t_agent_run" not in inspector.get_table_names():
        return
    columns = {column["name"] for column in inspector.get_columns("t_agent_run")}
    if "stop_reason" not in columns:
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE t_agent_run ADD COLUMN stop_reason VARCHAR(120)"))
        print("[init] 已为 t_agent_run 补充 stop_reason 列")


def main() -> None:
    ensure_database()
    Base.metadata.create_all(bind=engine)
    ensure_schema()
    with SessionLocal() as db:
        seed_users(db)
        seed_routes(db)
        seed_elements(db)
        seed_knowledge(db)
        seed_sample_upload(db)
    print("[init] 基础数据完成")


if __name__ == "__main__":
    main()
