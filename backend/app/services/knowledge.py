"""知识库：文档解析、分块、向量入库、混合检索（BM25 + 向量）与 RAG 回答。"""
from __future__ import annotations

import hashlib
import io
import logging
import re
from datetime import date, datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import BizError
from app.models.entities import KnowledgeChunk, KnowledgeDoc, KnowledgeFile
from app.services import embedding, llm

logger = logging.getLogger("knowledge")

SUPPORTED_TYPES = {".txt", ".md", ".markdown", ".pdf", ".docx"}
TYPE_MAP = {"txt": "txt", "md": "md", "markdown": "md", "pdf": "pdf", "docx": "docx"}
DISTRESS_LIST = ["裂缝类", "坑槽", "车辙", "松散", "沉陷", "泛油", "修补不良", "其他"]


# ---------------- 文档解析 ----------------
def _decode(raw: bytes) -> str:
    for encoding in ("utf-8", "gbk", "utf-16"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="ignore")


def parse_document(filename: str, data: bytes) -> list[dict]:
    """返回 [{page_no, text}]，不支持的格式抛出业务错误。"""
    suffix = Path(filename).suffix.lower()
    if suffix not in SUPPORTED_TYPES:
        raise BizError(4000, f"不支持的文档格式 {suffix}，仅支持 txt/md/pdf/docx", 400)
    if not data:
        raise BizError(4000, "文件为空，无法入库", 400)
    if len(data) > settings.rag_max_file_mb * 1024 * 1024:
        raise BizError(4000, f"文件超过 {settings.rag_max_file_mb} MB 限制", 400)

    if suffix in {".txt", ".md", ".markdown"}:
        text = _decode(data).strip()
        if not text:
            raise BizError(4000, "解析后文本为空，无法入库", 400)
        return [{"page_no": None, "text": text}]

    if suffix == ".pdf":
        try:
            from pypdf import PdfReader
        except ImportError as exc:  # pragma: no cover
            raise BizError(5000, "服务器未安装 pypdf，无法解析 PDF", 500) from exc
        reader = PdfReader(io.BytesIO(data))
        pages = []
        for index, page in enumerate(reader.pages, start=1):
            text = (page.extract_text() or "").strip()
            if text:
                pages.append({"page_no": index, "text": text})
        if not pages:
            raise BizError(4000, "PDF 未提取到文本（可能是扫描件，本期不支持 OCR）", 400)
        return pages

    from docx import Document

    document = Document(io.BytesIO(data))
    text = "\n".join(p.text for p in document.paragraphs if p.text.strip()).strip()
    if not text:
        raise BizError(4000, "DOCX 未提取到文本", 400)
    return [{"page_no": None, "text": text}]


def chunk_text(pages: list[dict], size: int | None = None, overlap: int | None = None) -> list[dict]:
    """按字符长度切分，优先在句末切分；记录页码与字符偏移。"""
    size = size or settings.rag_chunk_size
    overlap = overlap or settings.rag_chunk_overlap
    chunks: list[dict] = []
    for page in pages:
        text = re.sub(r"\r\n?", "\n", page["text"])
        start = 0
        length = len(text)
        while start < length:
            end = min(start + size, length)
            if end < length:
                window = text[start:end]
                cut = max(window.rfind("。"), window.rfind("\n"), window.rfind("；"))
                if cut >= int(size * 0.5):
                    end = start + cut + 1
            body = text[start:end].strip()
            if body:
                chunks.append(
                    {
                        "content": body,
                        "page_no": page.get("page_no"),
                        "char_start": start,
                        "char_end": end,
                    }
                )
            if end >= length:
                break
            start = max(end - overlap, start + 1)
    return chunks


# ---------------- 索引 ----------------
def _new_file_no(db: Session) -> str:
    prefix = f"KF{datetime.now():%Y%m%d}"
    last = db.scalar(
        select(KnowledgeFile.file_no).where(KnowledgeFile.file_no.like(f"{prefix}%")).order_by(KnowledgeFile.file_no.desc()).limit(1)
    )
    seq = int(last[-3:]) + 1 if last else 1
    return f"{prefix}{seq:03d}"


def create_file(db: Session, filename: str, data: bytes, uploaded_by: int, doc_code: str | None = None) -> KnowledgeFile:
    pages = parse_document(filename, data)
    chunks = chunk_text(pages)
    if not chunks:
        raise BizError(4000, "分块结果为空，文档内容过短", 400)
    suffix = Path(filename).suffix.lower().lstrip(".")
    file_no = _new_file_no(db)
    file_row = KnowledgeFile(
        file_no=file_no,
        filename=filename,
        file_type=TYPE_MAP.get(suffix, suffix),
        size_bytes=len(data),
        checksum=hashlib.md5(data).hexdigest(),
        storage_path=None,
        status=1,
        chunk_count=len(chunks),
        char_count=sum(len(c["content"]) for c in chunks),
        doc_code=doc_code,
        effective_date=date.today(),
        uploaded_by=uploaded_by,
    )
    db.add(file_row)
    db.flush()
    file_row.storage_path = str(settings.data_dir / "knowledge" / "uploads" / f"{file_no}{Path(filename).suffix}")
    assert file_row.storage_path is not None
    _write_storage(file_row.storage_path, data)
    _index_chunks(db, file_row, chunks)
    db.commit()
    db.refresh(file_row)
    logger.info("资料入库 %s -> %s chunks", file_no, len(chunks))
    return file_row


def _write_storage(path: str, data: bytes) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)


def _index_chunks(db: Session, file_row: KnowledgeFile, chunks: list[dict]) -> None:
    for index, chunk in enumerate(chunks):
        chunk_no = f"{file_row.file_no}-C{index + 1:03d}"
        tokens = embedding.tokenize(chunk["content"])
        db.add(
            KnowledgeChunk(
                chunk_no=chunk_no,
                file_id=file_row.id,
                doc_id=None,
                source_name=file_row.filename,
                doc_code=file_row.doc_code,
                clause_no=None,
                chunk_index=index,
                content=chunk["content"],
                char_start=chunk.get("char_start"),
                char_end=chunk.get("char_end"),
                page_no=chunk.get("page_no"),
                effective_date=file_row.effective_date,
                expire_date=None,
                tokens=tokens,
                embedding=embedding.embed(chunk["content"]),
                embedding_model=settings.embedding_provider,
            )
        )


def update_file(
    db: Session,
    file_row: KnowledgeFile,
    filename: str,
    data: bytes,
    doc_code: str | None = None,
) -> KnowledgeFile:
    """用新版本内容覆盖同一份资料：重写存储、清空旧分块、按新内容重建索引。

    删除旧分块是硬删除，保证「失效内容不再进入新检索结果」（R-08）；
    file_no 保持不变，便于历史引用与审计追溯同一份资料的版本变化。
    """
    pages = parse_document(filename, data)
    chunks = chunk_text(pages)
    if not chunks:
        raise BizError(4000, "分块结果为空，文档内容过短", 400)
    suffix = Path(filename).suffix.lower()
    old_path = Path(file_row.storage_path) if file_row.storage_path else None
    new_path = settings.data_dir / "knowledge" / "uploads" / f"{file_row.file_no}{suffix}"
    _write_storage(str(new_path), data)
    if old_path and old_path.exists() and old_path.resolve() != new_path.resolve():
        old_path.unlink(missing_ok=True)

    for old in db.scalars(select(KnowledgeChunk).where(KnowledgeChunk.file_id == file_row.id)):
        db.delete(old)
    db.flush()

    file_row.filename = filename
    file_row.file_type = TYPE_MAP.get(suffix.lstrip("."), suffix.lstrip("."))
    file_row.storage_path = str(new_path)
    file_row.size_bytes = len(data)
    file_row.checksum = hashlib.md5(data).hexdigest()
    file_row.chunk_count = len(chunks)
    file_row.char_count = sum(len(c["content"]) for c in chunks)
    file_row.effective_date = date.today()
    if doc_code is not None:
        file_row.doc_code = doc_code
    _index_chunks(db, file_row, chunks)
    db.commit()
    db.refresh(file_row)
    logger.info("资料更新 %s -> %s chunks", file_row.file_no, len(chunks))
    return file_row


def delete_file(db: Session, file_row: KnowledgeFile) -> None:
    file_row.is_deleted = 1
    for chunk in db.scalars(select(KnowledgeChunk).where(KnowledgeChunk.file_id == file_row.id)):
        chunk.is_deleted = 1
    db.commit()


def reindex_file(db: Session, file_row: KnowledgeFile) -> KnowledgeFile:
    path = Path(file_row.storage_path) if file_row.storage_path else None
    if not path or not path.exists():
        raise BizError(4004, "原始文件缺失，无法重建索引", 404)
    pages = parse_document(file_row.filename, path.read_bytes())
    chunks = chunk_text(pages)
    for old in db.scalars(select(KnowledgeChunk).where(KnowledgeChunk.file_id == file_row.id)):
        db.delete(old)
    db.flush()
    file_row.chunk_count = len(chunks)
    file_row.char_count = sum(len(c["content"]) for c in chunks)
    _index_chunks(db, file_row, chunks)
    db.commit()
    db.refresh(file_row)
    return file_row


def seed_clause_chunks(db: Session) -> int:
    """把规范条文也切成检索片段，保证条文检索与上传资料共用同一检索链路。"""
    docs = list(db.scalars(select(KnowledgeDoc).where(KnowledgeDoc.is_deleted == 0)))
    indexed = 0
    existing = set(db.scalars(select(KnowledgeChunk.chunk_no).where(KnowledgeChunk.file_id.is_(None))))
    for doc in docs:
        chunk_no = f"CL-{doc.doc_code.replace(' ', '_')}-{doc.clause_no}-{doc.version}"
        if chunk_no in existing:
            continue
        content = f"{doc.title or ''}\n{doc.content}".strip()
        doc.indexed_at = datetime.now()
        db.add(
            KnowledgeChunk(
                chunk_no=chunk_no,
                file_id=None,
                doc_id=doc.id,
                source_name=f"{doc.doc_code} {doc.clause_no}",
                doc_code=doc.doc_code,
                clause_no=doc.clause_no,
                chunk_index=0,
                content=content,
                char_start=0,
                char_end=len(content),
                page_no=None,
                effective_date=doc.effective_date,
                expire_date=doc.expire_date,
                tokens=embedding.tokenize(content),
                embedding=embedding.embed(content),
                embedding_model=settings.embedding_provider,
            )
        )
        indexed += 1
    db.commit()
    return indexed


def count_chunks(db: Session) -> dict:
    total = db.query(KnowledgeChunk).filter(KnowledgeChunk.is_deleted == 0).count()
    uploaded = db.query(KnowledgeChunk).filter(KnowledgeChunk.is_deleted == 0, KnowledgeChunk.file_id.isnot(None)).count()
    return {"total": total, "clause": total - uploaded, "uploaded": uploaded}


# ---------------- 检索 ----------------
def _active_chunks(db: Session) -> list[KnowledgeChunk]:
    today = date.today()
    rows = list(
        db.scalars(
            select(KnowledgeChunk).where(
                KnowledgeChunk.is_deleted == 0,
                (KnowledgeChunk.effective_date.is_(None)) | (KnowledgeChunk.effective_date <= today),
                (KnowledgeChunk.expire_date.is_(None)) | (KnowledgeChunk.expire_date > today),
            )
        )
    )
    return rows


# 领域同义词扩展：用于"换一种说法"的召回，弥补字面向量对近义词不敏感的问题
SYNONYMS = {
    "坑洞": "坑槽",
    "坑洼": "坑槽",
    "挖补": "修补",
    "开裂": "裂缝",
    "龟裂": "裂缝",
    "灌缝": "裂缝",
    "拥包": "车辙",
    "搓板": "车辙",
    "露骨": "松散",
    "掉粒": "松散",
}


def rewrite_query(query: str) -> str:
    extras = [target for source, target in SYNONYMS.items() if source in query]
    return query + (" " + " ".join(extras) if extras else "")


def resolve_weights(bm25_weight: float | None = None) -> tuple[float, float]:
    """返回 (bm25 权重, 向量权重)，入参越界按 0~1 收敛。"""
    weight = settings.rag_bm25_weight if bm25_weight is None else bm25_weight
    weight = min(max(float(weight), 0.0), 1.0)
    return round(weight, 4), round(1.0 - weight, 4)


def search(
    db: Session,
    query: str,
    top_k: int = 5,
    distress_type: str | None = None,
    bm25_weight: float | None = None,
) -> list[dict]:
    chunks = _active_chunks(db)
    if not chunks:
        return []
    weight, vector_weight = resolve_weights(bm25_weight)
    expanded_query = rewrite_query(query)
    query_tokens = embedding.tokenize(expanded_query)
    if distress_type:
        query_tokens += embedding.tokenize(distress_type) * 2
    q_vec = embedding.embed(expanded_query)
    docs_tokens = [chunk.tokens or embedding.tokenize(chunk.content) for chunk in chunks]
    bm25_raw = embedding.bm25_scores(query_tokens, docs_tokens)
    bm25_norm = embedding.normalize_scores(bm25_raw)
    hits: list[dict] = []
    for index, chunk in enumerate(chunks):
        vector_score = max(embedding.cosine(q_vec, chunk.embedding), 0.0)
        bm25_score = bm25_norm[index]
        score = round(weight * bm25_score + vector_weight * vector_score, 4)
        if distress_type and chunk.doc_code:
            boost = 0.06
            if chunk.doc_id:
                doc = db.get(KnowledgeDoc, chunk.doc_id)
                if doc and distress_type in (doc.distress_types or ""):
                    score = round(score + boost, 4)
        # 明确提到"路面/沥青"时，优先沥青路面养护规范，避免被桥面铺装等条文抢占
        if any(term in query for term in ("路面", "沥青")) and chunk.doc_code == "JTG 5142-2019":
            score = round(score + 0.08, 4)
        hits.append(
            {
                "chunk_no": chunk.chunk_no,
                "content": chunk.content,
                "source_name": chunk.source_name,
                "doc_code": chunk.doc_code,
                "clause_no": chunk.clause_no,
                "page_no": chunk.page_no,
                "score": score,
                "bm25_score": round(bm25_score, 4),
                "vector_score": round(vector_score, 4),
                "effective_date": chunk.effective_date,
                "source_type": "clause" if chunk.file_id is None else "upload",
            }
        )
    hits.sort(key=lambda item: item["score"], reverse=True)
    return hits[:top_k]


def find_clause(db: Session, distress_type: str, extra_text: str = "") -> KnowledgeDoc | None:
    """根据病害类型匹配现行条文（用于抽取 spec_ref 与建议引用）。"""
    today = date.today()
    docs = list(
        db.scalars(
            select(KnowledgeDoc).where(
                KnowledgeDoc.is_deleted == 0,
                KnowledgeDoc.effective_date <= today,
                (KnowledgeDoc.expire_date.is_(None)) | (KnowledgeDoc.expire_date > today),
            )
        )
    )
    best, best_score = None, -1.0
    query_tokens = set(embedding.tokenize(distress_type + " " + extra_text))
    for doc in docs:
        types = [item.strip() for item in (doc.distress_types or "").split(",") if item.strip()]
        if distress_type not in types:
            continue
        doc_tokens = set(embedding.tokenize((doc.title or "") + doc.content))
        overlap = len(query_tokens & doc_tokens) / (len(query_tokens) or 1)
        # 越"专条"（列出的病害类型越少）优先，避免用总分类条文替代具体处治条文
        specificity = 0.3 / max(len(types), 1)
        score = min(overlap, 1.0) + specificity
        if score > best_score:
            best, best_score = doc, score
    return best


def get_clause(db: Session, doc_code: str, clause_no: str, version: str) -> KnowledgeDoc | None:
    return db.scalar(
        select(KnowledgeDoc).where(
            KnowledgeDoc.doc_code == doc_code,
            KnowledgeDoc.clause_no == clause_no,
            KnowledgeDoc.version == version,
            KnowledgeDoc.is_deleted == 0,
        )
    )


# ---------------- RAG 问答 ----------------
SYSTEM_PROMPT = """你是甘谷县公路养护管理站的技术助手。只能依据【检索到的资料】回答，必须逐条给出引用编号（如 [1]）。
规则：
1. 资料中能找到依据时，直接给出结论、处置措施与条文编号，不要再声明“资料不足”。
2. 只有完全找不到可用依据时，才回答“现有资料不足以回答”，且此时不得给出引用编号。
3. 不得编造条文号、数值或结论；资料只覆盖问题的一部分时，说明已覆盖部分并指出缺哪项信息。
回答简明、分点，涉及处置建议时给出条文编号。"""

# 模型在小参数下容易在给出引用后又追加一句“资料不足”，导致自相矛盾；
# 有引用且已有实体回答时删除这类纯拒答句（不含引用编号的整句）。
REFUSAL_PREFIXES = ("现有资料不足", "资料不足", "无法根据现有资料", "以上资料不足")


def _strip_contradictory_refusal(answer: str) -> str:
    """删除“已给出引用却同时声明资料不足”的整句，保留其余内容。"""
    if not answer:
        return answer
    kept: list[str] = []
    for piece in re.split(r"(?<=[。！？；\n])", answer):
        sentence = piece.strip()
        if sentence and any(sentence.startswith(prefix) for prefix in REFUSAL_PREFIXES) and not re.search(r"\[\d+\]", sentence):
            continue
        kept.append(piece)
    cleaned = "".join(kept).strip()
    return cleaned or answer


def _is_pure_refusal(answer: str) -> bool:
    """整段回答是否只有拒答句：所有非空句子都是“资料不足”类声明且不带引用编号。

    检索过了门槛但模型判定资料确实不足以支撑回答时，整个回复就是拒答——
    此时必须按拒答处理（refused=True、不带引用），不能既说“资料不足”又挂引用。
    """
    if not answer:
        return False
    has_content = False
    for piece in re.split(r"(?<=[。！？；\n])", answer):
        sentence = piece.strip()
        if not sentence:
            continue
        if any(sentence.startswith(prefix) for prefix in REFUSAL_PREFIXES) and not re.search(r"\[\d+\]", sentence):
            continue
        has_content = True
    return not has_content


def build_context(hits: list[dict]) -> str:
    lines = []
    for index, hit in enumerate(hits, start=1):
        source = hit["source_name"]
        lines.append(f"[{index}] 来源：{source} | 相关度 {hit['score']}\n{hit['content']}")
    return "\n\n".join(lines)


def _lexical_coverage(question: str, content: str) -> float:
    """查询二元词在片段中的覆盖率，用于过滤"分数尚可但语义无关"的片段。

    只统计长度 >= 2 的词，避免"办/理/续"等单字巧合命中抬高覆盖率。
    """
    query_tokens = {token for token in embedding.tokenize(question) if len(token) >= 2}
    if not query_tokens:
        return 1.0
    content_tokens = {token for token in embedding.tokenize(content) if len(token) >= 2}
    return len(query_tokens & content_tokens) / len(query_tokens)


def answer_question(
    db: Session,
    question: str,
    top_k: int | None = None,
    bm25_weight: float | None = None,
) -> dict:
    from app.services import platform  # 局部导入避免循环依赖

    cfg = platform.resolve_llm(db, "rag")
    orch = platform.get_orchestration(db)
    if top_k is None:
        top_k = orch.top_k if orch and orch.top_k else settings.rag_top_k
    if orch and orch.system_prompt and orch.system_prompt.strip():
        system_prompt = orch.system_prompt.strip()
    else:
        system_prompt = SYSTEM_PROMPT
    temperature = float(orch.temperature) if orch and orch.temperature is not None else 0.1
    # qwen3.8-max 等带 RAG 长上下文的生成常需 30~40s；沿用 cfg.timeout(默认 30s)
    # 会每次超时降级为抽取式回答，既慢又拿不到模型结果。此处显式放宽。
    answer_timeout = 120.0

    # 编排关闭知识检索节点：模型凭自身知识直接作答，不给出引用
    if orch is not None and not orch.retrieval_enabled:
        if llm.available(cfg):
            response = llm.chat(
                cfg,
                [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": question},
                ],
                temperature=temperature,
                timeout=answer_timeout,
                enable_thinking=False,
            )
            content = ((response.get("choices") or [{}])[0].get("message", {}).get("content") or "").strip()
            if content:
                return {
                    "answer": _strip_contradictory_refusal(content),
                    "citations": [],
                    "mode": "no_retrieval",
                    "refused": False,
                    "planner_note": f"知识检索节点已关闭，{cfg.model} 凭自身知识直接作答（无引用，请人工核对）。",
                    "llm_enabled": True,
                    "llm_provider": llm.provider(cfg),
                    "llm_model": cfg.model,
                }
        return {
            "answer": "知识检索节点已在「智能体编排」中关闭，且当前未配置可用模型，无法回答。请在编排页开启知识检索或配置模型服务。",
            "citations": [],
            "mode": "no_retrieval",
            "refused": True,
            "planner_note": "检索关闭 + 模型不可用，拒绝回答以避免编造。",
            "llm_enabled": llm.available(cfg),
            "llm_provider": llm.provider(cfg) if cfg.enabled else None,
            "llm_model": cfg.model or None,
        }

    # bm25_weight 与检索测试页 / 评估页的 hybrid / vector / keyword 模式一致；
    # 不传时保持原有默认融合权重，避免影响普通问答接口。
    hits = search(db, question, top_k, bm25_weight=bm25_weight)
    expanded_question = rewrite_query(question)
    # 三重门槛：相关度分数 + 查询词覆盖率 + 召回质量。资料外问题（如新导入语料带来的
    # 虚高弱命中）即使分数不低，只要召回质量 poor 且 top1 低于拒答辅助线也拒答，避免伪造引用。
    good_hits = [
        hit
        for hit in hits
        if hit["score"] >= settings.rag_min_score
        and _lexical_coverage(expanded_question, hit["content"]) >= 0.15
    ]
    recall_eval = evaluate_recall(question, hits)
    weak_top1 = not hits or hits[0]["score"] < settings.rag_refuse_score
    if not good_hits or (recall_eval["quality"] == "poor" and weak_top1):
        return {
            "answer": "现有资料不足以回答该问题。检索未命中相关片段，请补充资料或换一种表述。",
            "citations": [],
            "mode": "no_evidence",
            "refused": True,
            "planner_note": "检索结果未达到相关度、关键词覆盖或召回质量门槛，未调用生成模型，避免伪造出处。",
            "llm_enabled": llm.available(cfg),
            "llm_provider": llm.provider(cfg) if cfg.enabled else None,
            "llm_model": cfg.model or None,
        }

    citations = [
        {
            "index": index,
            "chunk_no": hit["chunk_no"],
            "source": hit["source_name"],
            "doc_code": hit["doc_code"],
            "clause_no": hit["clause_no"],
            "page_no": hit["page_no"],
            "score": hit["score"],
            "quote": hit["content"][:160],
            # 全文供前端「展开原文」核对，避免只看到截断片段
            "content": hit["content"],
        }
        for index, hit in enumerate(good_hits, start=1)
    ]
    context = build_context(good_hits)

    if llm.available(cfg):
        response = llm.chat(
            cfg,
            [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": f"资料：\n{context}\n\n问题：{question}"},
            ],
            temperature=temperature,
            timeout=answer_timeout,
            enable_thinking=False,
        )
        content = ""
        if response:
            content = (response.get("choices") or [{}])[0].get("message", {}).get("content") or ""
        if content.strip():
            if _is_pure_refusal(content.strip()):
                # 检索虽过门槛，但模型判定资料确实不足以支撑回答：
                # 按拒答返回（无引用），避免“说资料不足却挂引用”的自相矛盾
                return {
                    "answer": content.strip(),
                    "citations": [],
                    "mode": "llm",
                    "refused": True,
                    "planner_note": f"已调用 RAG 模型 {cfg.model}，模型判定检索资料不足以支撑回答，按拒答处理。",
                    "llm_enabled": True,
                    "llm_provider": llm.provider(cfg),
                    "llm_model": cfg.model,
                }
            answer_text = _strip_contradictory_refusal(content.strip())
            return {
                "answer": answer_text,
                "citations": citations,
                "mode": "llm",
                "refused": False,
                "planner_note": f"已调用 RAG 模型 {cfg.model}（{llm.provider(cfg)}）。",
                "llm_enabled": True,
                "llm_provider": llm.provider(cfg),
                "llm_model": cfg.model,
            }
        degraded_note = f"RAG 模型 {cfg.model} 调用失败，已降级为抽取式回答。"
    else:
        degraded_note = "RAG 模型链路未配置（RAG_LLM_BASE_URL/RAG_LLM_MODEL 为空），当前为抽取式回答，仅复述检索到的原文。"

    answer_lines = ["根据知识库检索结果："]
    for index, hit in enumerate(good_hits[:3], start=1):
        snippet = re.sub(r"\s+", " ", hit["content"])[:220]
        answer_lines.append(f"{index}. {snippet}（来源：{hit['source_name']}）")
    return {
        "answer": "\n".join(answer_lines),
        "citations": citations,
        "mode": "extractive",
        "refused": False,
        "planner_note": degraded_note,
        "llm_enabled": llm.available(cfg),
        "llm_provider": llm.provider(cfg) if cfg.enabled else None,
        "llm_model": cfg.model or None,
    }


# ---------------- Agentic RAG 细粒度能力 ----------------

def decompose_query(question: str) -> list[str]:
    sub_queries = [question]
    markers = ["，", "。", "和", "与", "及", "以及", "同时", "并且"]
    for marker in markers:
        if marker in question:
            parts = [p.strip() for p in question.split(marker) if p.strip()]
            if 1 < len(parts) <= 4:
                sub_queries = parts
                break
    deduped: list[str] = []
    for q in sub_queries:
        if q and q not in deduped and not any(q in existing for existing in deduped):
            deduped.append(q)
    return deduped[:4]


def multi_retrieve(db: Session, question: str, top_k: int = 5, distress_type: str | None = None) -> list[dict]:
    sub_queries = decompose_query(question)
    merged: dict[str, dict] = {}
    for sq in sub_queries:
        hits = search(db, sq, top_k=max(2, top_k // len(sub_queries) + 1), distress_type=distress_type)
        for hit in hits:
            key = hit["chunk_no"]
            existing = merged.get(key)
            if not existing or hit["score"] > existing["score"]:
                merged[key] = hit
    results = sorted(merged.values(), key=lambda h: h["score"], reverse=True)
    return results[:top_k]


RERANK_PROMPT = (
    "你是道路养护领域的检索评估者。下面有一个问题和若干编号资料片段，请逐个判断片段对回答是否有帮助。\n"
    '只输出 JSON：{"scores":[{"index":1,"relevant":true,"score":0.8},...]}，index 与片段编号一致。\n'
    "score 含义：0=完全无关，0.3=有点相关但无实质帮助，0.7=有实质帮助，1.0=直接命中。"
)


def llm_rerank(
    db: Session,
    question: str,
    hits: list[dict],
    cfg=None,
    top_n: int | None = None,
    timeout: float = 15.0,
) -> list[dict]:
    """一次批量重排。

    旧实现是「每条片段调一次模型」，5 条片段 = 5 次串行调用，在 Agent 工具 10s 超时下必然失败。
    现在改为一次调用对全部片段打分：单次失败/超时则保留原始分数，绝不拖垮整条 Agent 链路。
    """
    cfg = cfg or settings.rag_llm
    if not hits:
        return []
    if not llm.available(cfg):
        sorted_hits = sorted(hits, key=lambda h: h.get("score", 0), reverse=True)
        return sorted_hits[: top_n or len(sorted_hits)]

    numbered = "\n\n".join(
        f"[{index}] {(hit.get('content') or '')[:300]}" for index, hit in enumerate(hits, start=1)
    )
    response = llm.chat(
        cfg,
        [
            {"role": "system", "content": RERANK_PROMPT},
            {"role": "user", "content": f"问题：{question}\n\n资料片段：\n{numbered}"},
        ],
        temperature=0,
        timeout=min(float(cfg.timeout), timeout),
    )
    judge: dict = {}
    if response:
        content = ((response.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
        judge = llm.extract_json(content) or {}
    score_map: dict[int, dict] = {}
    for item in judge.get("scores") or []:
        if not isinstance(item, dict):
            continue
        try:
            index = int(item.get("index"))
        except (TypeError, ValueError):
            continue
        score_map[index] = item

    scored: list[dict] = []
    for index, hit in enumerate(hits, start=1):
        item = score_map.get(index)
        original = float(hit.get("score", 0) or 0)
        if not item:
            # 模型没给该片段打分：保留原始检索分数，不丢结果
            scored.append({**hit, "rerank_score": original})
            continue
        relevance = item.get("relevant", True)
        if isinstance(relevance, str):
            relevance = relevance.strip().lower() not in {"false", "0", "no", "无关"}
        try:
            llm_score = float(item.get("score", original) or 0)
        except (TypeError, ValueError):
            llm_score = original
        final_score = round(0.4 * original + 0.6 * llm_score, 4)
        enriched = {**hit, "llm_relevant": bool(relevance), "llm_score": llm_score, "rerank_score": final_score}
        if relevance is False and llm_score < 0.4:
            enriched["score"] = round(final_score * 0.3, 4)
            enriched["below_threshold"] = True
        scored.append(enriched)
    sorted_hits = sorted(scored, key=lambda h: h.get("rerank_score", h.get("score", 0)), reverse=True)
    return sorted_hits[: top_n or len(sorted_hits)]


def evaluate_recall(question: str, hits: list[dict]) -> dict:
    if not hits:
        return {
            "quality": "poor",
            "need_more": True,
            "suggestion": "检索未命中任何片段，建议换关键词或检查知识库内容",
            "rule_metrics": {"hit_count": 0, "avg_score": 0, "above_threshold": 0, "lexical_coverage": 0},
        }
    above_threshold = sum(1 for h in hits if h.get("score", 0) >= settings.rag_min_score)
    avg_score = sum(h.get("score", 0) for h in hits) / len(hits)
    exp_q = rewrite_query(question)
    avg_coverage = sum(_lexical_coverage(exp_q, h.get("content", "")) for h in hits) / len(hits)
    rule = {
        "hit_count": len(hits),
        "avg_score": round(avg_score, 4),
        "above_threshold": above_threshold,
        "lexical_coverage": round(avg_coverage, 4),
    }
    if above_threshold >= 3 and avg_coverage >= 0.3:
        return {"quality": "good", "need_more": False, "suggestion": "召回充足，可直接进入重排生成", "rule_metrics": rule}
    if above_threshold >= 1 and avg_coverage >= 0.15:
        return {
            "quality": "ok",
            "need_more": False,
            "suggestion": "有部分相关片段，但可能不够全面；可考虑改写关键词再次检索",
            "rule_metrics": rule,
        }
    return {
        "quality": "poor",
        "need_more": True,
        "suggestion": "召回质量较差，建议改写关键词（如补充病害类型、规范名称）再次检索",
        "rule_metrics": rule,
    }