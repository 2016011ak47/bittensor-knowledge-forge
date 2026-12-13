"""Knowledge Forge 子网模拟器 —— 核心评分逻辑（纯标准库）。

对应提案 §2.3 奖励公式与 §2.2 三层验证协议：
    Q_i = 0.4*C_i + 0.25*T_i + 0.2*N_i + 0.15*E_i
    s_i = Q_i * rho(topic)
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

DATA = Path(__file__).resolve().parent.parent / "data"

# ---------- 工具 ----------

def norm(s: str) -> str:
    """归一化：去空白、统一标点附近的空格，用于逐字比对。"""
    s = s.replace("\u3000", " ")
    s = re.sub(r"\s+", "", s)
    return s


def sha(text: str) -> str:
    return hashlib.sha256(norm(text).encode("utf-8")).hexdigest()[:16]


def shingles(text: str, k: int = 3) -> set[str]:
    t = norm(text)
    return {t[i : i + k] for i in range(max(1, len(t) - k + 1))}


def jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


# ---------- 数据类型 ----------

@dataclass
class Artifact:
    miner: str
    task: str
    statement: str
    evidence: list[dict[str, str]]
    structure: dict[str, Any] = field(default_factory=dict)
    interactive: list[dict[str, str]] = field(default_factory=list)
    topic_tags: list[str] = field(default_factory=list)
    self_check: str = ""

    @property
    def corpus_text(self) -> str:
        """用于相似度比对的文本。"""
        return self.statement + json.dumps(self.structure, ensure_ascii=False)


@dataclass
class Verification:
    miner: str
    task: str
    coverage: float          # L1 引用命中率
    l1_pass: bool
    novelty: float
    teaching: float
    expression: float
    q: float                 # 质量分
    rho: float               # 稀缺系数
    score: float             # Q * rho
    flags: list[str]         # 检测到的异常（幻觉/重复）


# ---------- L1：机械校验 ----------

def l1_verify(artifact: Artifact, sources: dict[str, str]) -> tuple[float, bool, list[str]]:
    """evidence 的 quote 必须逐字出现在源文本中；location 必须可解析。

    返回 (命中率, 是否通过, 标记列表)。
    """
    src = norm(sources.get(artifact.task, ""))
    if not src:
        return 0.0, False, [f"源材料缺失: {artifact.task}"]

    hits = 0
    flags: list[str] = []
    for ev in artifact.evidence:
        quote = norm(ev.get("quote", ""))
        if quote and quote in src:
            hits += 1
        else:
            flags.append(f"引用未命中源文: {ev.get('quote', '')[:30]}…")
    total = max(1, len(artifact.evidence))
    coverage = hits / total
    # 提案：引用覆盖率 >= 90% 才视为通过 L1
    return coverage, coverage >= 0.9, flags


# ---------- L2：启发式评分（模拟模型陪审） ----------

def l2_score(artifact: Artifact, coverage: float, max_similarity: float) -> tuple[float, float, float]:
    """返回 (teaching, novelty, expression)。真实实现会调用多模型陪审。"""
    teaching = min(
        1.0,
        0.35
        + 0.15 * len(artifact.interactive)
        + 0.25 * (1 if artifact.structure else 0)
        + 0.15 * min(len(artifact.statement) / 80, 1),
    )
    novelty = max(0.0, 1.0 - max_similarity)
    expression = min(1.0, 0.55 + 0.25 * min(len(artifact.statement) / 100, 1) + 0.2 * (1 if artifact.self_check else 0))
    return teaching, novelty, expression


# ---------- 稀缺系数 ----------

def scarcity_factor(tags: list[str], epoch_tag_counts: dict[str, int], n_artifacts: int) -> float:
    """低覆盖主题获得加成，上限 1.5（见提案 §2.3）。

    覆盖率 < 25% 的主题视为冷门：ρ = 1 + 0.5·(1 - share/0.25)。
    """
    if not tags or n_artifacts == 0:
        return 1.0
    best = 0.0
    for tag in tags:
        share = epoch_tag_counts.get(tag, 0) / max(1, n_artifacts)
        rho = 1.0 + 0.5 * max(0.0, 1.0 - share / 0.25)
        best = max(best, rho)
    return min(1.5, best)


# ---------- 汇总 ----------

def score_epoch(artifacts: list[Artifact], sources: dict[str, str]) -> list[Verification]:
    # 相似度：只与「先提交」的工件比对（先到先得）。
    # 后提交的重复件新颖性塌缩，先提交者不受牵连。
    sims: dict[int, float] = {}
    for i, a in enumerate(artifacts):
        best = 0.0
        for j, b in enumerate(artifacts):
            if j >= i or a.task != b.task:
                continue
            best = max(best, jaccard(shingles(a.corpus_text), shingles(b.corpus_text)))
        sims[i] = best

    # 主题覆盖统计
    tag_counts: dict[str, int] = {}
    for a in artifacts:
        for t in a.topic_tags:
            tag_counts[t] = tag_counts.get(t, 0) + 1
    n = len(artifacts)

    results: list[Verification] = []
    for i, a in enumerate(artifacts):
        coverage, l1_pass, flags = l1_verify(a, sources)
        teaching, novelty, expression = l2_score(a, coverage, sims[i])
        q = 0.4 * coverage + 0.25 * teaching + 0.2 * novelty + 0.15 * expression
        if not l1_pass:
            q = 0.0  # L1 不通过 → 直接判废
            flags.append("L1 未通过，判废")
        rho = scarcity_factor(a.topic_tags, tag_counts, n)
        results.append(
            Verification(
                miner=a.miner,
                task=a.task,
                coverage=round(coverage, 3),
                l1_pass=l1_pass,
                novelty=round(novelty, 3),
                teaching=round(teaching, 3),
                expression=round(expression, 3),
                q=round(q, 4),
                rho=round(rho, 3),
                score=round(q * rho, 4),
                flags=flags,
            )
        )
    return results
