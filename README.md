# refactor-playbook

大型代码库模块化重构作战手册。把"架构边界"从语义化文档约定，转成可复算判据 + 仓库内确定性守卫 + 工程纪律。

沉淀自一个真实大型 monorepo 的数十轮重构侦察、裁决与施工：拆包/抽包/立门面、拆空组合根、能力消费守卫、落点判断、并行写集冲突、快速迭代期的技术债纪律。

## 核心立场

> 先判据后动手，先合同后拆包，先门面后迁移，快速迭代靠登记债务而非临时局部最优；md 只承载意图，约束必须落到 guard / script / lint 并进 PR 必需门禁，否则只是会随上下文腐化的建议。

## 六步决策树

1. **判"是不是该拆"** — 拆包目标是可复用通用能力，不是挪代码；算 D/S/M + C/J/D/S
2. **判"通用能力 vs 消费特例"** — 能力一旦记住"谁在用"就越界，回拆消费侧
3. **定落点** — 单调能力→顶层包 / 状态机→业务域私有子包 / 装配→cmd 组合根 / 薄壳死代码→删
4. **立门面** — 跨包必过门面、越窄越好、业务语义互不透明
5. **上守卫** — architecture AST + capability 消费表 + baseline 只减不增 + app-shrink 棘轮
6. **排施工** — 横切合同前置；每批门面进生产→编排迁出→app 收缩；并行用隔离 worktree + 契约先行

## 目录结构

| 路径 | 内容 |
| --- | --- |
| `SKILL.md` | Skill 主干：触发词、决策树、七条铁律、P0–P7 速查、资源索引 |
| `references/01-philosophy.md` | 拆包哲学总纲 P0–P7 |
| `references/02-quantitative-criteria.md` | D/S/M 与 C/J/D/S 量化判据、阈值、侦察方法 |
| `references/03-facade-and-guard.md` | 门面三约束三手法、capability registry、三层守卫、棘轮、eslint |
| `references/04-placement.md` | 四去向判断标准、决策顺序、反模式清单 |
| `references/05-prerequisites-and-iteration.md` | 前置合同 F1–F6、软硬门禁、技术债登记、窄测试 |
| `references/06-write-set-and-parallel.md` | worktree 隔离、写域矩阵、契约先行、合并拓扑序 |
| `references/07-bulk-migration.md` | 大包掏空：编译器预言机、机械搬运、四阶段顺序、四条机械规则、依赖面棘轮、反模式 |
| `references/08-enforcement.md` | 约束执行学：文档约束为何漂移、L0–L5 门禁强度、可执行化四问、执行器选型、反漂移纪律 |
| `scripts/decide_split.py` | D/S/M + C/J/D/S 可复算判据计算器 |
| `assets/refactor-ledger-template.md` | 波次台账 + 技术债登记模板 |

## 判据计算器

```bash
# 要不要保留为独立层？D/S/M
python scripts/decide_split.py layer --D 1 --S true --M false

# 要不要二级拆公共包？C/J/D/S（自动算 Jaccard）
python scripts/decide_split.py split \
  --A app,canvas,handler \
  --B app,canvas,commands,snapshots,repository,task \
  --deps-removed true --shared-state false
```

脚本只给排序建议，不替代人工裁决；`S`（共享事务/状态机）永远是一票否决。

## 作为 Skill 使用

将本仓库放到 skills 目录（如 `~/.workbuddy/skills/refactor-playbook/`），其中包含 `SKILL.md` 与 `agent_created: true` frontmatter，即可被 WorkBuddy 识别。触发词见 `SKILL.md`：拆包、抽包、门面、组合根、拆空 app、依赖方向、包粒度、架构守卫、baseline、棘轮、worktree 并行、写集冲突、技术债登记等。

## 使用纪律

- 判据和守卫的具体文件名来自取证项目；换项目时保留**判据形状**，按目标仓库的守卫设施替换具体入口。
- 引用一手文档与数字时标注来源与日期；数字随分支漂移，动工前重测。
- 本手册是方法论，不替代目标项目的工程纪律；冲突时以目标项目当前裁决为准。
