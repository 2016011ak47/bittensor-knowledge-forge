"""桥接脚本：造书引擎产物 → KNOW 子网工件。

真实流程里矿工用 LLM 生成工件；本脚本用确定性启发式演示「书 → 工件」的字段映射，
证明 L1（逐字引用校验）能通过、评分链路能跑通。

用法：python bridge/book_to_artifact.py <chapter.html> [输出json]
"""
from __future__ import annotations

import hashlib
import html as html_lib
import json
import re
import sys
from pathlib import Path

BRIDGE_DIR = Path(__file__).resolve().parent


def strip_html(html: str) -> str:
    t = re.sub(r"<script[\s\S]*?</script>", " ", html)
    t = re.sub(r"<style[\s\S]*?</style>", " ", t)
    t = re.sub(r"<[^>]+>", " ", t)
    t = html_lib.unescape(t)
    t = re.sub(r"\s+", " ", t)
    return t


def split_sentences(text: str, min_len: int = 20) -> list[str]:
    parts = re.split(r"(?<=[。！？])", text)
    junk = ("加载中", "重新加载", "点击文中", "地图加载")
    out: list[str] = []
    for p in parts:
        s = p.strip()
        if len(s) < min_len:
            continue
        if any(j in s for j in junk):
            continue
        out.append(s)
    return out


def make_artifact(chunk_id: str, chunk_text: str, idx: int) -> dict:
    """确定性启发式：首句作论点，含数字/地名的句子作证据，生成结构+互动题。"""
    sents = split_sentences(chunk_text)
    if not sents:
        return {}
    statement = sents[0][:120]
    evidence = []
    for s in sents[:6]:
        # 证据 = 含数字/专名/引号的句子，逐字摘引
        if re.search(r"[0-9一二三四五六七八九十百千万亿]", s) or re.search(r"[「」“”]", s):
            evidence.append({"quote": s[:90], "locator": f"chunk-{idx}", "hash": "sha256:" + hashlib.sha256(s[:90].encode()).hexdigest()[:12]})
    if not evidence:
        evidence = [{"quote": sents[0][:90], "locator": f"chunk-{idx}", "hash": "sha256:" + hashlib.sha256(sents[0][:90].encode()).hexdigest()[:12]}]

    # 结构树：从含数字的句子抽关键实体
    structure = {}
    for s in sents:
        m = re.search(r"([\u4e00-\u9fa5]{2,8})[^。]{0,20}?海拔[^。]{0,12}?(\d+[^\s。，]{0,6})", s)
        if m:
            structure.setdefault(m.group(1), {})["海拔"] = m.group(2)
        m2 = re.search(r"面积约?(\d+[^\s。，]{0,6})", s)
        if m2:
            structure.setdefault("面积", {})["数值"] = m2.group(1)
    if not structure:
        structure = {statement[:20]: {"要点": "（启发式未抽取到结构化字段）"}}

    # 互动题：从含数字的句子出题
    interactive = []
    for s in sents:
        m = re.search(r"海拔(\d+)[^\d]{0,4}(\d+)米", s)
        if m:
            interactive.append({"q": "文中的海拔范围是多少？", "a": f"{m.group(1)}到{m.group(2)}米", "rationale": "源文明确记载"})
            break
    if not interactive:
        interactive = [{"q": "本段的核心论点是什么？", "a": statement, "rationale": "源文首句"}]

    return {
        "miner": "book-engine",
        "task": chunk_id,
        "statement": statement,
        "evidence": evidence,
        "structure": structure,
        "interactive": interactive,
        "topic_tags": ["地缘", "伊比利亚"],
        "self_check": "论点取自源文首句；结构字段由数字启发式抽取；互动题答案可在源文命中。",
    }


def main() -> None:
    if len(sys.argv) < 2:
        print("用法: python bridge/book_to_artifact.py <chapter.html> [输出json]")
        sys.exit(1)
    src = Path(sys.argv[1])
    html = src.read_text(encoding="utf-8", errors="ignore")
    text = strip_html(html)
    sents = split_sentences(text)
    # 切成 3 个 chunk（每 chunk ~4 句），模拟子网任务片段
    chunks: list[tuple[str, str]] = []
    step = max(3, len(sents) // 3)
    for i in range(3):
        part = "".join(sents[i * step : (i + 1) * step])
        if part:
            chunks.append((f"{src.stem}-c{i + 1}", part))

    artifacts = [make_artifact(cid, ctext, i + 1) for i, (cid, ctext) in enumerate(chunks)]
    artifacts = [a for a in artifacts if a]
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else BRIDGE_DIR / "artifacts_from_book.json"
    out.write_text(json.dumps({"artifacts": artifacts}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"已生成 {len(artifacts)} 个工件 -> {out}")
    for a in artifacts:
        print(f"  {a['task']}: 论点={a['statement'][:40]}… 证据={len(a['evidence'])} 条 结构={len(a['structure'])} 节点 互动={len(a['interactive'])} 题")


if __name__ == "__main__":
    main()

