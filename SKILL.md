---
name: refactor-playbook
description: 大型代码库模块化重构的作战手册——决定"要不要拆、拆成什么、落在哪、怎么守住、怎么在并行迭代中不打架"。当用户提出拆包/抽包/立门面/拆空组合根(app)、模块边界与依赖方向、包粒度、消费侧还是基础能力侧、能力消费守卫与打洞、baseline/棘轮门禁、多 agent 并行施工的写集冲突、快速迭代期技术债登记、大包掏空/机械搬运等重构决策时，使用本 skill。触发词：拆包、抽包、模块拆分、门面、facade、组合根、composition root、拆空 app、掏空 app、能力下沉、依赖方向、包粒度、架构守卫、打洞、baseline、棘轮、app-shrink、依赖面棘轮、worktree 并行、写集冲突、技术债登记、局部最优、窄测试、编译器预言机、机械搬运、service 别名、域包迁移。
agent_created: true
---

# Refactor Playbook（大型代码库重构作战手册）

## Overview

沉淀自一个真实大型 monorepo 的数十轮重构侦察、裁决与施工。它把"架构边界"从**语义化文档约定**转成**可复算判据 + 仓库内确定性守卫 + 工程纪律**，回答重构中反复出现的六个问题：

1. 这块代码要不要拆？拆的终局判据是什么？
2. 拆出来的东西落在哪——独立基础能力包、业务域私有子包、组合根、还是删掉？
3. 门面怎么设计才不会把消费者语义漏进底层？
4. 边界靠什么守，才能防止新代码绕过门面重新打洞？
5. 横切合同与拆包的先后顺序是什么？
6. 多 agent 并行快速迭代时，怎么避免写集冲突，又不靠"跑全量测试"兜底？

核心立场：**先判据后动手，先合同后拆包，先门面后迁移，边界靠守卫不靠文档，快速迭代靠登记债务而非临时局部最优。**

一个特定场景的补充立场（见 `references/07`）：**已经决定拆空一个大包之后，用高频小步机械搬运 + 编译器收敛，而不是先设计完整目标架构再动手**——但组合根必须保持唯一，掏空 app ≠ 取消组合根。

## When to Use

| 场景 | 入口 |
| --- | --- |
| 有人提"把这个大包/大文件拆了" | §决策树第 1 步 + `references/02-quantitative-criteria.md` |
| 争论某段逻辑该放基础层还是业务侧 | `references/04-placement.md` |
| 设计门面 / 收口 SDK / 消除直连 | `references/03-facade-and-guard.md` |
| 建/改架构守卫、baseline、棘轮、eslint 约束 | `references/03-facade-and-guard.md` |
| 规划拆空 app / 组合根 / 分层依赖 | `references/01-philosophy.md` + `references/05-prerequisites-and-iteration.md` |
| **大包掏空 / 机械搬运 / 编译器收敛 / 迁移顺序** | `references/07-bulk-migration.md` |
| **依赖面棘轮 / 防止"边删代码边加 import"** | `references/07-bulk-migration.md` §6 + `references/03-facade-and-guard.md` |
| 多 agent 并行施工、worktree 编排、合并顺序 | `references/06-write-set-and-parallel.md` |
| 决定是否跑全量测试、技术债怎么记 | `references/05-prerequisites-and-iteration.md` |

## 决策树（每次重构从这六步走，按顺序不可跳）

```
第 1 步 判"是不是该拆"
  → 拆包目标是"可复用通用能力"，不是"把代码挪个地方"（P0）
  → 算 D/S/M 三问 + C/J/D/S 四信号（scripts/decide_split.py）
  → 不达标就别拆：同包多文件 / 私有子包 即可

第 2 步 判"通用能力 vs 消费特例"（P1）
  → 能力一旦记住"谁在用、用来干嘛"，就越界，必须回拆到消费侧
  → 通用部分下沉基础能力包；特例部分归业务域私有子包

第 3 步 定落点（四选一，见 references/04）
  ① 单调通用能力   → internal 顶层能力包（单一入口/单一真相/契约测试）
  ② 跨能力状态机+消费特例 → 业务域私有子包/适配器（不设顶层包）
  ③ 装配与接线     → cmd/server 真组合根（app 只做薄壳并被拆空）
  ④ 薄壳/死代码    → 删除（但确认存量写回链是否仍活）

第 4 步 立门面（P5，先于迁移）
  → 跨包必过门面 / 门面越窄越好 / 业务语义互不透明
  → 判别口诀：把消费者换成另一个模块，门面签名还成立吗？

第 5 步 上守卫（P4/P6，与迁移同 commit）
  → architecture AST + capability 消费表 + baseline 只减不增 + app-shrink 棘轮
  → codegraph 只用于"发现候选"，不进门禁；规则即代码

第 6 步 排施工（references/05 + 06）
  → 横切合同前置（1 个真实消费者过负例即可，不等全量）
  → 每批：门面进生产 → 业务编排迁出 → app 收缩
  → 并行用隔离 worktree + 文件级零写集重叠；契约/DTO 先串行立
```

## 六条铁律（违反即停）

1. **拆包不是搬家**：拆完门面仍带"谁在用"语义 = 假收口。转型 = 可复用的单调能力。
2. **不设第三类中间层**：只有基础功能包（不记消费者）+ 业务领域包（持状态机）。特例层按 D/S/M 判别，多数应拆解归位。
3. **边界靠守卫，不靠文档**：文档里的约定会被绕过。用 architecture AST / capability registry / baseline / eslint，让"越界"在 PR 上失败。
4. **快速迭代 ≠ 跑全量兜底**：窄检查过 + 硬门禁不放行 + 软门禁登记技术债。宁可留带 ID 的债务，也不做临时局部最优去"撞绿"。
5. **合并顺序由依赖与写集决定**：契约/DTO 先串行立，再按文件级零重叠切并行波次；共享文件只归调度方。
6. **掏空大包 ≠ 取消组合根**：组合根唯一（装配集中、替身可注入）；大包用小步机械搬运 + 编译器收敛搬空，但别拆掉唯一的装配点，也别在原地建 `app2`/子包。

## 核心原则速查（P0–P7，详见 references/01）

| 编号 | 原则 | 一句话 |
| --- | --- | --- |
| P0 | 目标是可复用能力 | 先问通用能力/消费特例/单调门面三件事 |
| P1 | 两层包 | 能力记住消费者即越界，回拆消费侧 |
| P2 | 特例分类拆解 | 下沉/归位/删薄壳/冻死代码，禁止整体平移 |
| P3 | D/S/M 可执行 | 保留为层 ⟺ D≥2 ∧ S ∧ !M |
| P4 | 组合根拆空 | cmd/server 唯一组合根，禁反转守卫，打洞冻结 |
| P5 | 门面即窄边界 | 跨包必过 / 越窄越好 / 语义不透明 |
| P6 | 收口=窄测试 | 拆包与 `policy.packages` 映射同 commit |
| P7 | HOW 取上游 | 上游同型不修；例外仅安全/数据损坏/阻塞交付 |

## Resources

| 文件 | 用途 | 何时加载 |
| --- | --- | --- |
| `references/01-philosophy.md` | P0–P7 拆包哲学总纲 + 特例层四分类 + 依赖方向 | 讨论要不要拆、分层、组合根时 |
| `references/02-quantitative-criteria.md` | D/S/M 与 C/J/D/S 四信号的完整定义、阈值、盲区、侦察方法 | 需要量化判据或核定包粒度时 |
| `references/03-facade-and-guard.md` | 门面三约束三手法、capability registry、三层守卫、baseline/棘轮/eslint | 设计门面或建守卫时 |
| `references/04-placement.md` | 四去向判断标准（消费侧 vs 基础能力侧 vs 组合根 vs 删）+ 反模式 | 决定每段代码落点时 |
| `references/05-prerequisites-and-iteration.md` | 前置合同 F1–F6、前置到什么程度、0→1 与软硬门禁、技术债登记、窄测试 | 排施工顺序、决定是否跑全量、登记债务时 |
| `references/06-write-set-and-parallel.md` | worktree 隔离、写集矩阵、契约先行、波次合并顺序、红灯对照 | 多 agent 并行施工时 |
| `references/07-bulk-migration.md` | 大包掏空：Go 包可见性根因、编译器预言机、机械搬运、四阶段迁移顺序、四条机械规则、依赖面棘轮、三个反模式 | 拆空大包 / 批量搬运 / 定迁移顺序时 |
| `scripts/decide_split.py` | D/S/M + C/J/D/S 可复算判据计算器 | 需要把判据算成结论时直接运行 |
| `assets/refactor-ledger-template.md` | 技术债登记表 + 波次报告模板 | 施工期登记债务、写每波报告时 |

## 使用纪律

- 判据和守卫的项目特定命名（如 `architecture/check.go`、`app_shrink.go`、`package_roles.go`）来自取证项目；换项目时保留**判据形状**，按目标仓库的守卫设施替换具体入口。
- 引用一手文档与数字时标注来源与日期；数字随分支漂移，动工前重测。
- 本文是方法论，不替代目标项目的 `AGENTS.md` / 工程纪律；冲突时以目标项目当前裁决为准。
