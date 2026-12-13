"""端到端演示：加载语料与工件 → L1/L2 评分 → Yuma 聚合 → emission 分配。

运行：python run_demo.py
"""
from __future__ import annotations

import json
from pathlib import Path

from chain import Validator, distribute
from score import Artifact, score_epoch

BASE = Path(__file__).resolve().parent


def _load(name: str) -> dict:
    """兼容两种布局：data/ 子目录（仓库）或同目录（Gist 扁平结构）。"""
    for p in (BASE / "data" / name, BASE / name):
        if p.exists():
            return json.loads(p.read_text(encoding="utf-8"))
    raise FileNotFoundError(name)


def load_sources() -> dict[str, str]:
    data = _load("source_corpus.json")
    return {c["id"]: c["text"] for c in data["chunks"]}


def load_artifacts() -> list[Artifact]:
    data = _load("artifacts.json")
    return [Artifact(**a) for a in data["artifacts"]]


def main() -> None:
    sources = load_sources()
    artifacts = load_artifacts()
    print(f"源材料 {len(sources)} 段 | 工件 {len(artifacts)} 个\n")

    results = score_epoch(artifacts, sources)
    results.sort(key=lambda r: r.score, reverse=True)

    print("=" * 96)
    print("L1/L2 评分（Q = 0.4C + 0.25T + 0.2N + 0.15E，s = Q × ρ）")
    print("=" * 96)
    header = f"{'miner':<8}{'任务':<12}{'引用命中':>8}{'L1':>4}{'新颖':>7}{'教学':>7}{'表达':>7}{'Q':>8}{'ρ':>6}{'s':>8}  异常"
    print(header)
    for r in results:
        flags = "；".join(r.flags) if r.flags else "—"
        print(
            f"{r.miner:<8}{r.task:<12}{r.coverage:>8.2f}{'✓' if r.l1_pass else '✗':>4}"
            f"{r.novelty:>7.2f}{r.teaching:>7.2f}{r.expression:>7.2f}{r.q:>8.3f}{r.rho:>6.2f}{r.score:>8.3f}  {flags}"
        )

    # 只把 L1 通过的工件交给验证者打分（链上等价于 W 矩阵）
    valid = [r for r in results if r.l1_pass]

    validators = [
        Validator("validator-A（诚实）", stake=0.50, temperature=1.0),
        Validator("validator-B（放水）", stake=0.30, temperature=3.0),
        Validator("validator-C（严苛）", stake=0.20, temperature=0.3),
    ]
    dist = distribute([r.score for r in valid], validators, emission_pool=100.0)

    print("\n" + "=" * 96)
    print("Yuma 聚合 → 权重与 emission（放水验证者如何被经济约束）")
    print("=" * 96)
    print(f"{'miner':<10}{'s':>8}{'共识权重':>10}{'emission':>10}")
    for r, w, e in zip([v.miner for v in valid], dist["consensus_weights"], dist["miner_emission"]):
        print(f"{r:<10}{'':>8}{w:>10.4f}{e:>10.3f}")

    print("\n验证者：")
    for name, agr in dist["validator_agreement"].items():
        em = dist["validator_emission"][name]
        print(f"  {name:<24} 一致性 {agr:>6.3f}   获得 emission {em:>7.3f}")

    print("\n验证者合计:", round(sum(dist["validator_emission"].values()), 3))
    print("矿工合计:", round(sum(dist["miner_emission"]), 3))

    # 机制结论
    print("\n" + "-" * 96)
    print("机制结论：")
    print("  1) min-02 的引用未命中源文（幻觉）→ L1 判废 → Q=0，不进入评分池")
    print("  2) min-03 与 min-01 同任务且高度相似 → 新颖性≈0 → 分数塌缩（女巫/抄袭无效）")
    print("  3) validator-B 放水 → 与共识偏离 → 一致性低 → emission 被削减")
    print("  4) 冷门主题（如「地缘」）获得 ρ>1 加成 → 鼓励填补空白")


if __name__ == "__main__":
    main()

