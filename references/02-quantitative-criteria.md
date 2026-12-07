# 02 · 量化判据：什么时候值得拆

> 来源：`capability-granularity-and-consumer-driven-splitting.md`（2026-12-06 实测）。核心立场：包粒度不按文件数或行数决定，按"消费者集合是否分离、依赖闭包是否真的变小"决定。

## 一句话

先找"消费者集合分离且依赖闭包不同"的两个能力，再拆成两个真正的公共包；消费者仍会同时使用两边时，只做内部子包，不做公共拆分。

**依赖的单位决定拆分的收益。** 在 Go 里 import 是包级的，拆文件不等于拆依赖；其他语言按各自的导入/可见性单位重算。若根模块继续 re-export A/B，它仍依赖两边，拆分没有编译和依赖收益。

## A. 要不要保留一个"层"：D / S / M

```
保留为独立层  ⟺  D ≥ 2  且  S  且  !M
```

| 信号 | 定义 | 说明 |
| --- | --- | --- |
| **D** | 生产 import 它的不同顶层域数 | 唯一硬指标。D=1 → 没有"层"的正当性，拆解归位 |
| **S** | 是否持有跨能力状态机 | 持有 → 随业务域归位（私有适配器/子包） |
| **M** | 能否被单一单调能力吸收而不记"谁在用" | 能 → 拆散并入基础能力或删薄壳 |

判定分支：
- `S ∧ !M` → 随业务域归位（不设顶层包）
- `!S ∨ M` → 拆散进单调基础能力 / 直接删薄委托

## B. 一个基础能力包要不要再二级拆：C / J / D / S 四信号

对候选能力 A、B，分别计算：

| 信号 | 定义 | 用途 |
| --- | --- | --- |
| `C(A)` | 直接消费 A 的生产包集合（app 未拆开时可用文件主题簇做代理） | 判断消费者是否分离 |
| `J(A,B)` | 交集大小 / 并集大小 = `overlap(C(A),C(B)) / union(C(A),C(B))`（Jaccard） | 重叠越低，越像两个能力 |
| `D(A,B)` | 拆开后能从消费者依赖闭包中消失的包/依赖 | 判断 import 是否真的变干净 |
| `S(A,B)` | 是否共享事务、锁、状态机或规范化类型 | **一票否决项** |

### 建议阈值（用于排序，不是自动裁决）

```text
拆公共包  ≈  |C(A)| ≥ 2  ∧  |C(B)| ≥ 2
          ∧  J(A,B) ≤ 0.33
          ∧  D(A,B) 非空
          ∧  !S(A,B)

保留一包  ≈  J(A,B) ≥ 0.6
          ∨  S(A,B)
          ∨  两边共享同一套 canonical 类型
          ∨  其中一边只有 1 个消费者或少量薄函数
```

`J` 和 `D` 都不满足时，不应为了"看起来更模块化"拆包。

### 真实案例：assets 拆出 access（Jaccard = 0.25）

- 能力一「访问/分发策略」消费者 `{app, canvas, handler}`，依赖 `storage`
- 能力二「引用/ID 解析」消费者 `{app, canvas, commands, snapshots, repository, task, canvasbinding}`，纯本地
- 交集 2 / 并集 8 = **0.25** → 拆公共包成立；拆掉后者对 `storage/outbound` 的传递依赖是实收益

### 反例：generation 的传递依赖

`generation` 只用了 `platform.FirstJSONString`，却因 `platform/host.go` import `repository` 而把整个 repository 拖进依赖闭包。正确做法是把 JSON helper 移到纯包（如 `kernel`），**不要为一个 helper 把 platform 大卸八块**。

## C. 三条硬约束

1. **不能靠根包 re-export 维持兼容**：根包 `type = access.X` 会继续 import `access` → `storage`，只 import 根包的消费者仍拿到旧依赖闭包。拆分必须同时迁移消费者 import，旧别名只能短暂存在。
2. **不能拆开一个事务/状态机**：同一数据库事务里读写的表、同一把锁保护的状态、同一终态机的 CAS，必须留在一个包或同一私有子域。
3. **公共包名描述能力，不描述消费者**：可以有 `assets/access`、`generation/capability`；不能有 `assets-for-canvas`、`task-for-agent`——后者把"谁在用"写回签名，违反单调性。

## D. 包级拆分 vs 内部拆分（四种形态）

| 形态 | 适用场景 | 对 import 的影响 |
| --- | --- | --- |
| 公共子包 | 两个能力都有外部消费者，且消费者集合分离 | 消费者直接 import 子包，依赖闭包变小 |
| 同包多文件 | 一个能力面，只是文件太长 | 无 import 收益，只改善可读性 |
| 私有子包 | 业务模块内部的适配器/状态机，不应被外部消费 | 外部 import 不变，内部边界更清楚 |
| 根门面 + 子包 | 只有一个稳定公共入口，子包只是实现 | 根门面 import 全部子包，消费者依赖不下降（除非根包只含 interface/纯类型） |

明确**不拆**的包（拆会制造事务句柄穿透和类型循环）：`repository`（跨实体事务）、`model`（共享词汇）、`kernel`（通用错误）、`canvas/commands`（CAS/回滚状态机）；以及 `task`、`billing`（一个模块一个公共门面，内部可私有子包但不让业务模块分别 import）。

## E. 侦察方法：结构信号发现，依赖图 + 源码定案

以下为取证项目的 Go 案例命令，换生态时替换为等价的依赖图工具，判据形状不变。可复算步骤（原项目实测顺序）：

1. `codegraph sync` — 同步变更，确认新目录进索引
2. `codegraph status` + `nodes + edges(kind='calls'|'references'|'instantiates')` 聚合"消费者簇 → 目标包/文件"
3. `go list -f '{{.ImportPath}} {{join .Imports " "}}' ./...` — 生成精确直接 import 图（不受符号消歧影响）
4. `go list -deps <pkg>` — 看消费者真正编译进来的传递依赖 = "import 是否变干净"的硬证据
5. `rg` + 源码 — 核对事务、锁、导出类型和实际调用点，所有候选回到这层复核

### codegraph 已知盲区

- 同名类型（`Event`/`Presence`）会产生大量模糊边，虚增消费者数
- 通过 receiver/字段转发的方法容易漏边或误连
- 大包未拆开时，按文件名前缀做的"域簇"是代理，不是真实包，拆空后必须重算

**铁律：发现工具只负责提出候选；依赖图与源码负责裁决（Go 案例：`go list -deps`）。单一来源的调用图数字不能写进施工结论。**

## F. 用脚本算判据

`scripts/decide_split.py` 把 A/B 两套判据固化成可复算结论：

```bash
# 保留为层？D/S/M
python scripts/decide_split.py layer --D 1 --S true --M false

# 二级拆分？C/J/D/S（消费者集合直接给出，自动算 Jaccard）
python scripts/decide_split.py split \
  --A app,canvas,handler \
  --B app,canvas,commands,snapshots,repository,task,canvasbinding \
  --deps-removed true --shared-state false
```

脚本只给排序建议，不替代人工裁决；`S`（共享事务/状态机）永远是一票否决。
