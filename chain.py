"""最小 Yuma 共识模拟：验证者权重聚合 + 验证者一致性计算。

真实链上用 bittensor SDK 的 set_weights / Yuma Consensus；
这里用确定性数值模拟，展示「放水验证者拿不到 emission」的经济约束。

验证者通过「温度」改变打分分布：
  τ=1 诚实；τ>1 放水（分数被摊平，好坏差距消失）；τ<1 严苛（只认头部）。
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Validator:
    name: str
    stake: float
    temperature: float = 1.0   # >1 摊平(放水)，<1 锐化(严苛)


def softmax(xs: list[float], temperature: float = 1.0) -> list[float]:
    t = max(0.05, temperature)
    scaled = [x / t for x in xs]
    m = max(scaled) if scaled else 0.0
    exps = [2.718281828 ** (x - m) for x in scaled]
    s = sum(exps) or 1.0
    return [e / s for e in exps]


def validator_weights(scores: list[float], v: Validator) -> list[float]:
    """验证者对矿工的权重向量：温度化软最大化。"""
    return softmax(scores, v.temperature)


def aggregate(weights_by_validator: dict[str, list[float]], validators: list[Validator]) -> list[float]:
    """质押加权聚合（Yuma 的简化：权重按验证者 stake 加权平均）。"""
    n = len(next(iter(weights_by_validator.values())))
    total_stake = sum(v.stake for v in validators) or 1.0
    cons = [0.0] * n
    for v in validators:
        w = weights_by_validator[v.name]
        for i in range(n):
            cons[i] += w[i] * v.stake / total_stake
    s = sum(cons) or 1.0
    return [x / s for x in cons]


def agreement(v: Validator, weights: list[float], consensus: list[float]) -> float:
    """与共识的接近程度：1 - 半 L1 距离。放水/瞎打分会变低。"""
    dist = sum(abs(a - b) for a, b in zip(weights, consensus)) / 2.0
    return max(0.0, 1.0 - dist)


def distribute(scores: list[float], validators: list[Validator], emission_pool: float = 100.0) -> dict:
    """返回矿工/验证者的 emission 分配。"""
    wbv = {v.name: validator_weights(scores, v) for v in validators}
    consensus = aggregate(wbv, validators)

    agr = {v.name: agreement(v, wbv[v.name], consensus) for v in validators}
    v_raw = {v.name: v.stake * agr[v.name] for v in validators}
    v_sum = sum(v_raw.values()) or 1.0
    v_emission = {k: round(emission_pool * 0.3 * x / v_sum, 3) for k, x in v_raw.items()}

    m_emission = [round(emission_pool * 0.7 * w, 3) for w in consensus]
    return {
        "consensus_weights": [round(w, 4) for w in consensus],
        "validator_agreement": {k: round(a, 4) for k, a in agr.items()},
        "validator_emission": v_emission,
        "miner_emission": m_emission,
    }
