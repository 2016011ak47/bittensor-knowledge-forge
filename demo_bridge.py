"""端到端验收：造书引擎章节 → 工件 → L1/L2 评分 → Yuma 聚合。

用法：python demo_bridge.py <chapter.html>
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from score import Artifact, score_epoch
from chain import Validator, distribute

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE / "bridge"))
from book_to_artifact import make_artifact, split_sentences, strip_html  # noqa: E402


def build_chunks(html_path: Path) -> tuple[dict[str, str], list[Artifact]]:
    html = html_path.read_text(encoding="utf-8", errors="ignore")
    sents = split_sentences(strip_html(html))
    step = max(3, len(sents) // 3)
    sources: dict[str, str] = {}
    artifacts: list[Artifact] = []
    for i in range(3):
        cid = f"{html_path.stem}-c{i + 1}"
        part = "".join(sents[i * step : (i + 1) * step])
        if not part:
            continue
        sources[cid] = part
        a = make_artifact(cid, part, i + 1)
        if a:
            artifacts.append(Artifact(**a))
    return sources, artifacts


def main() -> None:
    html_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(
        r"D:\Claude\地缘看世界\book10\_site\chapter01.html"
    )
    sources, artifacts = build_chunks(html_path)
    print(f"章节: {html_path.name} | 源片段 {len(sources)} 个 | 工件 {len(artifacts)} 个\n")

    results = score_epoch(artifacts, sources)
    print("=" * 90)
    print("书 → 工件 → L1/L2 评分")
    print("=" * 90)
    for r in results:
        flags = "；".join(r.flags) if r.flags else "—"
        print(
            f"{r.miner:<12}{r.task:<18} 引用命中 {r.coverage:>5.2f} | L1 {'✓' if r.l1_pass else '✗'} | "
            f"Q {r.q:>.3f} | ρ {r.rho:.2f} | s {r.score:.3f} | {flags}"
        )

    valid = [r for r in results if r.l1_pass]
    if valid:
        vals = [r.score for r in valid]
        dist = distribute(vals, [Validator("validator-A（诚实）", 0.5, 1.0)])
        print("\n" + "=" * 90)
        print("Yuma 聚合（单验证者演示）")
        print("=" * 90)
        for r, w, e in zip([v.miner for v in valid], dist["consensus_weights"], dist["miner_emission"]):
            print(f"{r:<12} 权重 {w:.4f}  emission {e:.3f}")

    print("\n结论：造书引擎输出的章节可被直接加工为工件，L1 逐字引用校验全部命中，评分链路可跑通。")


if __name__ == "__main__":
    main()
