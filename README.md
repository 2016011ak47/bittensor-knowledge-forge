# Knowledge Forge（KNOW）—— Bittensor 知识产品质量验证子网

> 参赛：Proof of Intelligence: AI 创新设计挑战赛 @muShenZhen 2026-12-13（赛道一：构建子网）
> 提案全文：[docs/proposal.md](docs/proposal.md)
> 团队：赖衡（单人）

## W1 模拟器（本仓库代码）

把「AI 知识产品的生产与质量验证」做成 Bittensor 子网激励市场的最小可运行原型。

对应提案：[Knowledge Forge（KNOW）子网设计](../docs/knowledge-forge-subnet-proposal-v2.md)

## 跑起来

```bash
cd knowledge-forge-sim
python run_demo.py
```

纯标准库，无需安装依赖（Python 3.10+）。

## 它演示什么

| 机制 | 演示内容 | 对应提案 |
|---|---|---|
| **L1 机械校验** | 工件 evidence 的引用必须**逐字命中**源文；命中率 <90% 直接判废 | §2.2 |
| **L2 启发式评分** | 教学价值 / 新颖性 / 表达三维打分（真实实现为多模型陪审） | §2.2 |
| **质量分 Q** | `Q = 0.4·C + 0.25·T + 0.2·N + 0.15·E` | §2.3 |
| **稀缺系数 ρ** | 冷门主题（覆盖率 <25%）获得最高 +50% 加成，上限 1.5 | §2.3 |
| **先到先得去重** | 后提交的重复工件新颖性塌缩；先提交者不受牵连 | §2.4 |
| **Yuma 聚合** | 质押加权聚合验证者权重 → 矿工 emission | §3 |
| **验证者经济约束** | 放水/严苛的验证者偏离共识 → 一致性下降 → emission 削减 | §2.4 |

## 演示输出示例

```
miner   任务           引用命中  L1    新颖   教学   表达      Q     ρ      s
min-04  geo-ch02-01    1.00   ✓   1.00  0.94  0.81  0.956 1.10  1.052   ← 冷门主题加成
min-01  sz-ch02-03     1.00   ✓   1.00  0.97  0.85  0.970 1.00  0.970
min-03  sz-ch02-03     1.00   ✓   0.00  0.82  0.85  0.733 1.00  0.733   ← 重复提交，新颖性塌缩
min-02  sz-ch03-01     0.50   ✗   1.00  0.79  0.81  0.000 1.10  0.000   ← 幻觉引用，L1 判废

验证者：
  validator-A（诚实）  一致性 0.993   emission 15.295
  validator-B（放水）  一致性 0.968   emission 8.947   ← 偏离共识被削减
  validator-C（严苛）  一致性 0.935   emission 5.759
```

## 目录结构

```
knowledge-forge-sim/
├── run_demo.py          # 端到端演示入口
├── kf/
│   ├── score.py         # L1 校验 + L2 评分 + Q/ρ 公式
│   └── chain.py         # Yuma 式权重聚合 + emission 分配
└── data/
    ├── source_corpus.json   # 源材料（逐字比对基准，带 sha256 可核验）
    └── artifacts.json       # 5 个工件（含 1 个幻觉样本、1 个重复样本）
```

## 已知边界（诚实说明）

- 链上交互为**本地模拟**，未连接 Subtensor 测试网（W2 计划：btcli 注册 hotkey + set_weights）
- L2 为**启发式**打分，未接多模型陪审（W3 计划）
- 无 R3 人类抽检（W3 计划，目标 Kendall τ ≥ 0.8）

## Roadmap

- [x] W1 本地模拟器：5 工件 / L1-L2 / Yuma 聚合 / emission
- [ ] W2 接 Bittensor 测试网：btcli 注册 + 1 个 epoch 的 set_weights
- [ ] W3 3 个种子验证者 + 人类抽检 5% 校准
- [ ] W4 上线 3 类任务（拆解 / 互证 / 图谱）+ 100 工件


## 桥接：造书引擎（书）→ 工件

```bash
python demo_bridge.py <chapter.html>
```

用真实章节（伊比利亚第 1 章）跑通「书 → 工件 → L1/L2 → Yuma」全链路：

```
book-engine chapter01-c1  引用命中 1.00 | L1 ✓ | Q 0.960 | s 0.960
book-engine chapter01-c2  引用命中 1.00 | L1 ✓ | Q 0.925 | s 0.925
book-engine chapter01-c3  引用命中 1.00 | L1 ✓ | Q 0.937 | s 0.937
```

- `bridge/book_to_artifact.py`：章节 HTML → 工件 JSON（启发式演示；生产版由 LLM 生成）
- `demo_bridge.py`：端到端验收脚本
- 详见提案 §2.5「与造书引擎的接口」
