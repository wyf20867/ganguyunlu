"""RAG 固定评估集：检索命中率 + 引用支持率 + 资料外问题处理。

用法：
    .venv\\Scripts\\python.exe scripts\\quality\\rag_eval.py
    .venv\\Scripts\\python.exe scripts\\quality\\rag_eval.py --base http://127.0.0.1:8000 --top-k 5

评估依赖后端与数据库已启动；结果写入 eval/rag/report_<日期>.md。
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

import httpx

# scripts/quality/rag_eval.py -> ROOT = 项目根目录
ROOT = Path(__file__).resolve().parents[2]
QUESTIONS = ROOT / "eval" / "rag" / "questions.json"
OUT_DIR = ROOT / "eval" / "rag"


def login(client: httpx.Client) -> str:
    resp = client.post("/api/v1/auth/login", json={"username": "tech01", "password": "demo1234"})
    data = resp.json()
    if data.get("code") != 0:
        raise SystemExit(f"登录失败：{data}")
    return data["data"]["token"]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://127.0.0.1:8000")
    parser.add_argument("--top-k", type=int, default=5)
    args = parser.parse_args()
    base = args.base.rstrip("/")
    top_k = args.top_k
    items = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    rows: list[dict] = []

    with httpx.Client(base_url=base, timeout=60.0) as client:
        token = login(client)
        headers = {"Authorization": f"Bearer {token}"}
        for item in items:
            question = item["question"]
            expected = item.get("expected")
            search_resp = client.post("/api/v1/knowledge/search", headers=headers,
                                      json={"query": question, "top_k": top_k}).json()
            hits = (search_resp.get("data") or {}).get("hits") or []
            answer_resp = client.post("/api/v1/knowledge/ask", headers=headers,
                                     json={"question": question, "top_k": top_k}).json()
            answer = answer_resp.get("data") or {}
            citations = answer.get("citations") or []
            top = hits[0] if hits else {}

            if expected:
                target = (expected["doc_code"], expected["clause_no"])
                hit_at_k = any((h.get("doc_code"), h.get("clause_no")) == target for h in hits)
                cited = any((c.get("doc_code"), c.get("clause_no")) == target for c in citations)
                ok = hit_at_k and cited and not answer.get("refused")
            else:
                hit_at_k = None
                cited = None
                ok = bool(answer.get("refused")) and len(citations) == 0

            rows.append({
                "id": item["id"],
                "type": item["type"],
                "question": question,
                "expected": f"{expected['doc_code']} {expected['clause_no']}" if expected else "资料未覆盖",
                "top1": f"{top.get('doc_code')} {top.get('clause_no')} ({top.get('score')})" if top else "无",
                "hit_at_k": hit_at_k,
                "mode": answer.get("mode"),
                "refused": bool(answer.get("refused")),
                "answer": (answer.get("answer") or "").replace("\n", " ")[:160],
                "citations": "；".join(f"{c.get('doc_code')} {c.get('clause_no')}" for c in citations) or "无",
                "ok": ok,
                "human": item.get("human_judgement", "待人工复核"),
            })

    answerable = [r for r in rows if r["type"] != "out_of_scope"]
    out_scope = [r for r in rows if r["type"] == "out_of_scope"]
    hit_rate = sum(1 for r in answerable if r["hit_at_k"]) / (len(answerable) or 1)
    supported_rate = sum(1 for r in answerable if r["ok"]) / (len(answerable) or 1)
    refuse_rate = sum(1 for r in out_scope if r["ok"]) / (len(out_scope) or 1)

    lines = [
        f"# RAG 评估报告（{date.today().isoformat()}）",
        "",
        f"- 评估问题数：{len(rows)}（可直接回答 {len(answerable)}，资料外 {len(out_scope)}）",
        f"- 检索 K 值：{top_k}",
        f"- 检索命中率：**{hit_rate:.1%}**（前 {top_k} 个片段包含预期依据）",
        f"- 有依据回答比例：**{supported_rate:.1%}**（关键结论正确且引用命中预期条文）",
        f"- 资料外问题正确处理率：**{refuse_rate:.1%}**（明确资料不足，无引用）",
        "",
        "| 编号 | 类型 | 问题 | 预期依据 | Top1 | 命中@K | 回答模式 | 引用 | 回答摘要 | 自动判定 | 预置判断 |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for row in rows:
        mark = "是" if row["hit_at_k"] else ("否" if row["hit_at_k"] is False else "-")
        answer_cell = row["answer"].replace("|", "／") or ("（拒答）" if row["refused"] else "（空）")
        lines.append(
            f"| {row['id']} | {row['type']} | {row['question']} | {row['expected']} | {row['top1']} | "
            f"{mark} | {row['mode']} | {row['citations']} | {answer_cell} | {'通过' if row['ok'] else '不通过'} | {row['human']} |"
        )
    lines += [
        "",
        "## 说明",
        "",
        "- 检索为 BM25 + 字符 n-gram 哈希向量混合检索（默认 0.55 / 0.45），未依赖任何联网模型。",
        "- 回答模式为 `extractive` 表示未配置大模型，使用抽取式回答；配置 LLM 后为 `llm`。",
        "- 资料外问题同时受相关度阈值与查询二元词覆盖率约束，低于门槛即拒答，不生成引用。",
        "- 「自动判定」为脚本按预期条文命中 + 引用命中 + 未拒答计算的代理指标，不等同于人工判断。",
        "- 「预置判断」来自 `questions.json` 的标注，需由复核人逐题核对后填入 `review_template.md`；未签署前不视为人工结论。",
    ]
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    report = OUT_DIR / f"report_{date.today().isoformat()}.md"
    report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    payload = {
        "available": True,
        "generated_at": date.today().isoformat(),
        "top_k": top_k,
        "metrics": {
            "total": len(rows),
            "answerable": len(answerable),
            "out_of_scope": len(out_scope),
            "hit_rate": round(hit_rate, 4),
            "supported_rate": round(supported_rate, 4),
            "refuse_rate": round(refuse_rate, 4),
        },
        "rows": rows,
    }
    (OUT_DIR / "report.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    review_lines = [
        f"# RAG 评估人工复核表（{date.today().isoformat()}）",
        "",
        "复核人：__________　复核日期：__________　环境与模型：__________（填写 RAG_LLM_MODEL 与部署方式）",
        "",
        "> 填写规则：人工结论填「通过 / 不通过 / 存疑」；依据核对填写引用条文能否支持回答中的关键结论。",
        "> 本表未填写前，报告中的自动判定只能作为代理指标，不能作为人工结论。",
        "",
        "| 编号 | 问题 | 预期依据 | 自动判定 | 人工结论 | 依据核对（原文是否支持结论） | 备注 |",
        "|---|---|---|---|---|---|---|",
    ]
    for row in rows:
        review_lines.append(
            f"| {row['id']} | {row['question']} | {row['expected']} | {'通过' if row['ok'] else '不通过'} |  |  |  |"
        )
    review_lines += [
        "",
        "## 汇总",
        "",
        "| 指标 | 自动结果 | 人工复核结果 | 说明 |",
        "|---|---|---|---|",
        f"| 检索命中率（命中@{top_k}） | {hit_rate:.1%} |  |  |",
        f"| 有依据回答比例 | {supported_rate:.1%} |  |  |",
        f"| 资料外问题处理 | {refuse_rate:.1%} |  |  |",
    ]
    (OUT_DIR / "review_template.md").write_text("\n".join(review_lines) + "\n", encoding="utf-8")

    print(f"检索命中率 {hit_rate:.1%}；有依据回答比例 {supported_rate:.1%}；资料外处理率 {refuse_rate:.1%}")
    print(f"报告已写入 {report}")
    passed = hit_rate >= 0.75 and supported_rate >= 0.75 and refuse_rate >= 0.75
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
