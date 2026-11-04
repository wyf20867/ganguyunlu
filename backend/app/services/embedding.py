"""本地可运行的文本向量化与 BM25 检索。

未配置外部 Embedding 服务时，使用字符 n-gram 哈希向量（确定性、零依赖、
可离线运行），满足"向量化 + 相似度可检查"的验收要求；配置
EMBEDDING_PROVIDER=openai 后可替换为远程向量模型（见 services/llm.py 说明）。
"""
from __future__ import annotations

import hashlib
import math
import re
from collections import Counter

from app.core.config import settings

_CJK = re.compile(r"[\u4e00-\u9fff]")
_WORD = re.compile(r"[A-Za-z0-9_]+")


def tokenize(text: str) -> list[str]:
    """中文按二元组 + 英文/数字按词切分，适合条文短文本检索。"""
    text = (text or "").lower()
    tokens: list[str] = _WORD.findall(text)
    chars = _CJK.findall(text)
    tokens.extend(chars)
    tokens.extend("".join(chars[i : i + 2]) for i in range(len(chars) - 1))
    return tokens


def embed(text: str, dim: int | None = None) -> list[float]:
    dim = dim or settings.embedding_dim
    vector = [0.0] * dim
    tokens = tokenize(text)
    for token in tokens:
        digest = hashlib.md5(token.encode("utf-8")).digest()
        index = int.from_bytes(digest[:4], "little") % dim
        sign = 1.0 if digest[4] % 2 == 0 else -1.0
        vector[index] += sign
    norm = math.sqrt(sum(v * v for v in vector)) or 1.0
    return [round(v / norm, 6) for v in vector]


def cosine(a: list[float] | None, b: list[float] | None) -> float:
    if not a or not b:
        return 0.0
    if len(a) != len(b):
        return 0.0
    return sum(x * y for x, y in zip(a, b))


def bm25_scores(query_tokens: list[str], docs_tokens: list[list[str]], k1: float = 1.5, b: float = 0.75) -> list[float]:
    if not docs_tokens:
        return []
    n_docs = len(docs_tokens)
    avg_len = sum(len(d) for d in docs_tokens) / n_docs or 1.0
    df: Counter[str] = Counter()
    for tokens in docs_tokens:
        df.update(set(tokens))
    query_terms = list(dict.fromkeys(query_tokens))
    scores: list[float] = []
    for tokens in docs_tokens:
        tf = Counter(tokens)
        length = len(tokens) or 1
        score = 0.0
        for term in query_terms:
            freq = tf.get(term, 0)
            if not freq:
                continue
            idf = math.log(1 + (n_docs - df[term] + 0.5) / (df[term] + 0.5))
            score += idf * (freq * (k1 + 1)) / (freq + k1 * (1 - b + b * length / avg_len))
        scores.append(score)
    return scores


def normalize_scores(scores: list[float]) -> list[float]:
    if not scores:
        return []
    peak = max(scores) or 1.0
    return [round(s / peak, 4) for s in scores]
