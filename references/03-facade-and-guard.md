# 03 · 门面设计与架构守卫

> 来源：`capability-facade-guard-and-module-discovery.md`（2026-12-05）、`special-case-layer-cutover-implementation.md` P4/P5、`architecture-overview-facade-narrow-testing-roadmap.md`、`assets-access-facade-and-migration.md`。核心立场：**边界靠守卫不靠文档**；所有守卫必须接进 **PR 必需检查（L4+）**——只在本地跑、可被跳过的检查不算约束。约束分级与反漂移纪律见 `08-enforcement.md`。代码块中的 Go / Go AST 是取证案例，换生态保留判据形状、替换实现。

## 一、门面三约束 + 三手法

详见 `01-philosophy.md` P5。速查：

- 三约束：**跨包必过门面 / 越窄越好 / 业务语义互不透明**
- 三手法：**去场景化 / 窄 Port 定义在消费侧 / 纯规则与状态分离**
- 判别口诀：把消费者换成另一个模块，门面签名还成立吗？

落地范式（原项目实测）：

| 反例签名（带消费者语义） | 正解（无消费者语义） |
| --- | --- |
| `BillingFailureRequiresReview(taskID, ...)` | 订单级 `ValidateOrderForRetry(FailureFacts)`，taskID 判定留消费侧 |
| `CheckRetryEligibility(ctx, taskID)` | 订单级重试事实判定 |
| 搬整个 `commands.Service` 给 agent | 单方法缝 `ExecuteMutator(Document→Document)` |
| 门面返回里带 `task_result` 白名单 | 去掉白名单，能力签名只描述能力本身 |

## 二、为什么不用 codegraph / 临时脚本当守卫

| 维度 | codegraph / 临时查询 | 仓库内 AST 守卫（推荐） | 一次性 Python 脚本 |
| --- | --- | --- | --- |
| 运行位置 | 本地索引，依赖索引新鲜度 | `go test ./internal/architecture`，CI 已有分区 | 需新接线 CI |
| 确定性 | 查询结果受索引版本、写法影响 | 同一棵树同一结果，规则即代码 | 正则易误报/漏报 |
| 增量成本 | 每次提问重建上下文 | 零上下文，失败只报违规行 | 每次跑都要维护 |
| 存量债务 | 无"冻结/收紧"语义 | baseline 机制，只减不增 | 要自己造白名单 |
| 语义深度 | 强（跨文件追踪） | 中（AST 无类型检查，靠显式约定） | 弱 |
| 适合场景 | **一次性发现候选规则** | **长期防回归** | 一次性盘点报表 |

结论：**codegraph 用一次找出"哪些符号被谁直调"，写成规则表；之后只跑守卫。** 发现脚本与守卫职责分离，脚本输出报表，不进门禁。

## 三、打洞分三层，守卫要覆盖到调用点

1. **import 级**：越层 import 直接失败（如 domain 回头 import app/service/handler）——通常已有
2. **声明级**：门面文件只做直接再导出（单 return 透传）——通常已有
3. **调用点级**：import 合法但绕过门面直调底座符号——**最常缺失，是核心补法**

缺口特征：`s.repo.TaskForUser(...)`、`s.repo.CanvasProjectForUser(...)` 这类调用在 import 级完全合法（组合层可 import repository），在声明级也不属于门面文件，因此完全不设防。

## 四、能力消费表（capability registry）：补调用点级守卫

在架构守卫包里加一张**显式登记表**（不做文件名猜测）：

```go
type CapabilityRule struct {
    Name            string
    Owner           string                // 拥有该能力的大门面包
    FacadeSymbols   []string              // 允许消费的导出符号
    Forbidden       map[string][]string   // 模块内路径 -> 禁止直调的符号
    Receivers       []string              // 允许识别的接收者约定：s.repo / repo
    BaselineID      string                // 存量冻结条目 ID；新代码零容忍
}
```

检测形态（AST 遍历 CallExpr → SelectorExpr，匹配"约定接收者 + 符号名"）：

```go
func (s *scanner) capabilityFindings(src *source) []Finding {
    ast.Inspect(src.file, func(n ast.Node) bool {
        call, ok := n.(*ast.CallExpr); if !ok { return true }
        sel, ok := call.Fun.(*ast.SelectorExpr); if !ok { return true }
        for _, rule := range capabilityRules {
            if rule.forbidden(sel, src) { finding(src, sel, rule) }
        }
        return true
    })
    return nil
}
```

**ID 用「文件 + 能力 + 符号」而不是行号**，避免每次改代码都要重排 baseline。

### 接收者识别的低成本做法

纯 AST 不做类型检查，无法推导 `s.repo` 的类型。低成本方案：规则里显式声明接收者约定（`s.repo`、`repo`），匹配选择器链末端标识符 + 符号名。
- 代价：约定写进规则表，重命名接收者要同步改
- 收益：零新依赖，守卫不加载业务包 / 不绑构建环境
- 高成本方案（`go/types` 全类型解析）不推荐：显著拖慢守卫，绑构建环境

## 五、baseline 语义：冻结存量，只减不增

复用现有 baseline 机制：`Value` = 该 `(文件, 符号)` 的调用数，`Max` 冻结当前值。

- 新增调用或数字增长 → 失败
- 下降 → `stale_baseline` 强制下调冻结值
- 效果：51→40→20→0 单调下降，不会出现"改善后又被悄悄改回去"

三类规则区别对待：

| 规则类别 | 是否可 baseline |
| --- | --- |
| 越层 import / 新包未分类 / model 写 | 不可豁免 |
| 能力消费（绕过门面直调） | 可 baseline，冻结后只减不增 |
| 关键写出口（如画布写） | 当前干净则**零容忍，不给额度** |

**守卫只能防增量，不能替代接线**：门面还没进生产组合根时，守卫无法强制消费一个不存在的入口——先把门面接进组合根，再开规则。

## 六、app-shrink 棘轮：从 git HEAD 归档扫描，冻结 app 只准缩小

针对"拆空 app"这类工程，加一条棘轮守卫：

- 从 **git HEAD 归档**（不是工作区）扫描 `internal/app`，按 `app_shrink_baseline.json` 冻结每个文件的行数与导出声明数
- 只允许下降；变暖（增长）即失败
- 配套落点规则：禁止在 `internal/app` 下新增子目录；app 不得新增对外能力 API；新增包必须登记 `package_roles.go`，未知包不得以 app 为默认父级

实证：基础能力线把接线塞进 app（30 文件 / +485 行）撞上棘轮，`TestAppShrinkBaselineMatchesHEAD` 新增 24 条失败，登记为债务 `D-ARCH-1`。正确解法是把接线移到 `cmd/server` 或对应域包。**这是架构硬门禁，不能靠登记债务绕过**——软债务机制只适用于软门禁。

### 棘轮盲区：体积在缩 ≠ 边界在收

`app_shrink.go` 只冻结**行数**和**导出声明数**——它防增长，但**不防依赖面扩张**。一个文件可以一边删代码一边新增对一个新域包的 import，体积门禁全绿，边界其实在变宽。

补法：用同款语法（与 `package_roles.go`、`baseline.json` 一套）登记 `internal/app` 的 **internal 依赖集合**，只许减不许增：

```text
app_internal_imports_baseline.json
{
  "<app 文件>": ["internal/model", "internal/repository", "internal/task", ...]
}
# 新增 import → 失败；减少 → stale_baseline 强制下调
```

这条才是真正对准"掏空 app"目标的尺子。详见 `07-bulk-migration.md` §6。

## 七、脚本报表 vs 守卫门禁

守卫是 pass/fail，不适合盘点。另加一个**只读审计命令**调用同一个架构包，输出 CSV/JSON 报表（能力、符号、文件、行号、是否已入 baseline）：
- 用途：造规则前盘点 + 迁移进度跟踪
- **不进 CI 门禁**
- 与守卫共用同一 AST 事实源，避免口径漂移

## 八、换生态不要照搬守卫实现

照搬的是判据形状与门禁级别（L4+），不是某种语言的实现。以 TS/React 生态为例，用 eslint 按子项目配置：
- `no-restricted-imports`：禁止业务页面直接 import 内部模块
- `no-restricted-syntax`：禁止特定调用形态

这些规则同样必须进 PR 必需检查；只在本机跑的 lint 属于 L2 盘点，不算约束。

## 九、新模块机会的脚本化发现（信号 → 候选 → 人工裁决）

不靠"读代码感觉哪里乱"，靠可复算结构信号产出候选表：

1. **跨层触点密度**：某底座符号被多少个业务文件直调（如 `TaskForUser` 51 处/31 文件 = task 模块候选）
2. **主题文件簇**：文件名前缀聚出的大簇
3. **跨包相同函数体**：Go AST 打印函数体 → 压空白 → SHA-256 前 12 位，按跨包分组（排除 <4 语句或 <300 字符的片段）；原项目命中 3 组重复校验实现，误报率低
4. **权限/领域词无属主包**：领域词汇散落在多个包、无归属 = 候选

⚠️ 过滤 pass-through：逐层单 return 透传的"同名函数"是合法门面链，不是重复实现，必须从"重复函数"信号里剔除。
