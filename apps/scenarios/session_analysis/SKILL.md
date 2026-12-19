---
name: session-analysis
version: 1.1.5
author: Warwick
license: Apache-2.0
category: scenario
description: >
  盘前/午盘/盘后综合分析场景。按声明式时段配方编排现有 Skill，产出
  可追溯的 Markdown 报告 + 可分享的 PNG 卡片。随每次 Skill 更新自动迭代。
metadata:
  schema: session-analysis/1
  layer: orchestration
  recipes: recipes/session_map.yaml
---

# 盘前 / 午盘 / 盘后 综合分析（session_analysis）

> 版本 1.0.0 · 作者 Warwick · 隶属 `apps/scenarios/` 应用层场景。
> **定位：编排层，不是分析层。** 本场景不新增任何分析能力，只做一件事：
> 按 `recipes/session_map.yaml` 的时段配方，逐个调用上游 Skill，把结论汇总成
> 一份 Markdown 报告 + 一组 PNG 卡片。所有数值逐字段照抄上游，不改结论、不重算。

## 0. 何时触发

| 用户说法 | 时段 | 配方键 |
| --- | --- | --- |
| "盘前分析""开盘前瞻""今天怎么看""早报综合" | 盘前 | `pre_market` |
| "午盘速览""上午复盘""下午怎么看" | 午盘（实验性） | `midday` |
| "盘后分析""收盘复盘""今天总结""收盘怎么看" | 盘后 | `closing` |
| "盘后分析 + 重点验证 XX 策略""帮我验证下持仓重点股" | 盘后（含第 7 步） | `closing` |
| 未指明时段 | 按当前北京时间落在 `window` 的时段；跨时段则询问用户 | — |

> 第 7 步为**按需步**（`trigger: on_request`）：没点名「重点验证」就跳过，报告该节写「本节按需展开，本次未点名，未执行」；
> 第 6 步需你指明策略（`strategy_id`）才跑，没指明按缺口跳过，**不会自动替你挑策略**。
> 盘前第 2 步 `policy_interpret` 为**条件步**（`trigger: on_policy_news`）：只有当第 1 步隔夜复盘的「今日五件事」里出现「国内重大政策」条才展开；没有就跳过、不记缺口，该节写「本场未检出隔夜重大政策，政策解读未展开」。

## 1. 执行协议（严格按顺序）

### 1.1 读配方
读取 `recipes/session_map.yaml`，取目标时段的 `steps`（按 `order` 排序）、
`as_of_policy`、`report_sections`、`policies.<as_of_policy>` 口径，
并留意步骤的可选字段：`trigger`（按需触发）、`depends_on`（前置依赖）、`inputs`（从前置 step 取什么）、`mode`、`strategy_id`。
**不要凭记忆决定跑哪些 Skill——一切以配方为准。**

### 1.2 时点守卫（SOP 关键纪律）
按 `policies.<as_of_policy>` 锁定取数口径：
- `pre_open`：严格只用 09:25 前可得信息——K线截到**前一交易日**、新闻**剔除当日收评与盘后公告**；
- `intraday`：11:30 数据截面；
- `close`：15:10 后收盘口径。
> 违反时点纪律会让结论失真（SOP 实战：同一天盘前舆情指数 -0.808 看空、收盘后 +0.664 看多）。
> 步骤级 `as_of_policy` 覆盖时段级（如盘前的波动风险预警必须用 `pre_open`）。
> **午盘特例**：`intraday` 时段下，`market_hotspot` 与 `industry_brief` 按 `session: morning` 执行——实时字段（涨跌幅/成交额/资金流/涨停）取 11:30 快照，日线历史字段（近5日/20日、龙虎榜）只能取到上一交易日收盘并在句内注明；两类口径不得混写成「今天上午」。

### 1.3 逐个执行
对每个 step，按 `order`：
1. **按需步**：`trigger: on_request` 且用户未点名该步（如「重点验证」）→ 跳过，该节写「按需未触发」，**不记入数据缺口**；用户点名则照常执行；
2. **条件步**：`trigger: on_policy_news` 的步骤由 `condition` 决定——先看第 1 步 `overnight_review` 的「今日五件事」里有没有「国内重大政策」条：
   - 有 → **展开**：`keyWord` 照抄该条政策的主题词（不得自编「AI、半导体」），`dateRange` 固定 `上一交易日 15:00 → 今日 09:25`（只查隔夜这一夜，不得用默认的「近一个月」），再按 §1.3 第 5 条透传；
   - 没有 → 跳过，该节写「本场未检出隔夜重大政策，政策解读未展开」，**不记入数据缺口**；
3. 读取上游 Skill 的 `SKILL.md`（路径：从 `skills/<category>/<skill_id>/SKILL.md` 定位），
   按其定义的流程执行；有 `scripts/` 的按其 CLI 取数/复算；
4. 若有 `mode`（如底部信号 `mode: C`），按该模式执行并遵守其适用范围守卫；
5. 参数与输入：`strategy_id` 只取用户触发时指明的值（配方 `null` = 未指定）；`inputs` 声明的输入必须按配方取（如第 7 步从 `from_step: 6` 的持仓池按 `pick: top_weight` 取 `count: 3` 只）——**标的不由 Agent 自行挑选、不用记忆或搜索补齐**；
6. **步骤参数透传**：step 带 `session: morning` / `params: {session: morning}` 的（午盘的热点、行业），调用上游时按其 `SKILL.md` 的午盘模式执行——实时字段截至 11:30，日线历史字段截至上一交易日收盘，报告里两者分别标注；带 `params: {dateRange: ...}` 的（盘前政策条件步）按其传入日期范围检索，不得改用上游默认的近一个月；无该字段的步骤按默认 `day` 口径。
7. **无追问**：编排模式不向用户提问。上游 Skill 流程中需要用户选择/确认的环节（如 `racing_quant_pick` 匹配到多条策略须用户选定），按前置未满足处理——记缺口（如「待用户指定策略」）并跳过，**不得自动默认**（遵守其红线 1）；
8. 收集结构化结果 + `data_as_of` + 来源版本，供组装使用。

### 1.4 依赖与失败隔离（SOP 实战纪律）
- `depends_on`：前置 step 无输出，或 `inputs` 输入不满足（持仓池为空、可取标的不足 2 只）→ 跳过本步，记入「数据缺口」，**不编造**；前置本身是按需步且未触发，同样视为无输出；
- 失败/凭据缺失/限流/未指明策略：如实记录，不让单点失败拖垮整场；
- 可选步（`required: false`）缺失 → 该节标「—（数据缺口：原因）」继续；
- 必需步（`required: true`）缺失或 `data_as_of` 过期 → 整场标注「数据未就绪」，其余节照常输出。

### 1.5 时效判定
每个结果核对 `data_as_of`（数据实际截止时间，上游报告/接口给的那一个，照抄不改），按两步判：

1. **基准日**：`data_as_of` 早于 `policies.<as_of_policy>.min_data_date` → 过期。
   - 盘前 `pre_open`：`min_data_date: previous_trading_day`——数据不得早于**上一交易日**；
   - 午盘 `intraday` / 盘后 `close`：`min_data_date: today`——数据须为**当日**。
2. **消息类小时阈值**：step 带 `max_age_hours: 24` 的（舆情、热点、政策），还须满足“距当前不超过 24 小时”，超时 → 过期。
3. **缺日期**：结果没有 `data_as_of` → 视为未通过，按过期处理，并标「未标注 data_as_of」。

过期按 1.4 的 required 规则处理（必需步整场标「数据未就绪」，可选步标 —）。
不同节数据截止日不统一时，**以每节标注为准，不跨节混用**。
> 基准日按交易日判，周末/长假不会误判；小时阈值只给消息类用，行情类不受它限制。

### 1.5b 预判对照位（盘前写 / 盘后回填）

- **盘前**（`review_slot_spec` 存在时）：读完**整份盘前报告**后总结 3–5 条**可验证判断**（指标能取到、方向或阈值明确、收盘能判对错），按 `recipes/review_slot_template.md` 写入 `review_slot/{REPORT_DATE}.md` 的「预判」段（「实际」段留空），状态记「待回填」；报告正文的 `{PREOPEN_REVIEW_SLOT}` 处放同一张表。
- **盘后**（`review_backfill: true`）：**第一步**读当日 `review_slot/{REPORT_DATE}.md`，逐条填「实际值 / 对错 / 备注（带 data_as_of 与来源）」，状态改为「已回填」+ 回填时间，**直接保存，不等用户确认**；随后把填好的对照表放进报告 `{PREOPEN_REVIEW_SLOT}` 处。
- **只增不改**：盘后只能写「实际」段，**不得改动「预判」段**（防止事后改答案）；重跑只覆盖「实际」段。
- **无盘前记录**：文件不存在 → 状态写「无盘前记录」，不编造预判，也不阻塞盘后其余步骤。
- **午盘**：无盘前/收盘对照语境，`{PREOPEN_REVIEW_SLOT}` 处写「—（午盘无对照位）」，不列缺口表。
- 对错判定：满足阈值 = ✓，否则 ✗；指标取不到 = 「不可验证」，不算对也不算错。

### 1.6 组装双产出
**① Markdown 报告**（可追溯）：
- 用 `recipes/report_template.md` 作骨架，按 `report_sections` 逐节填充；
- 每节含：来源 Skill + 版本 + `data_as_of` + 结构化结论 + 关键证据；
- **按需步未触发**（如盘后第 7 步未点名）→ 该节写「本节按需展开，本次未点名，未执行」，**不列入数据缺口表**；
- **条件步未触发**（如盘前第 2 步隔夜无重大政策）→ 该节写「本场未检出隔夜重大政策，政策解读未展开」，**不列入数据缺口表**；
- **第 6 步未指明策略** → 该节写「—（待指定策略：触发时指明策略名后可重跑）」，缺口表状态列写「待指定策略」；
- 盘前段保留「预判 vs 实际收盘对照」位（SOP 亮点，盘后回填）；
- 末尾「数据缺口与降级说明」表 + 统一免责（模板已内置，照抄）。

**② PNG 卡片**（可分享）：
- 把各 step 结果按 `order` 组装成 NoviceCard JSON 数组（schema `invest-novice-card/1`，
  字段定义见 `presentation/SKILL.md` 第 1 节），`card_type` 用配方指定值；
- `source.skill` / `data_as_of` 逐卡保留；未触发的按需步不出卡；
- 调用渲染：
  ```bash
  python3.11 -X utf8 presentation/scripts/render_cards.py CARDS.json -o cards.html
  python3.11 -X utf8 presentation/scripts/render_cards.py CARDS.json --check cards.html   # 数字回比，须 0 missing
  python3.11 -X utf8 presentation/scripts/render_cards.py CARDS.json --png cards.png       # 整页长图
  ```
  Linux/root 环境 PNG 导出需 `CHROME=/usr/bin/chromium`（脚本已内置该候选）。

## 2. 合规红线（与 presentation 八条同源，违反即废）

1. **数字零加工**：数值逐字段照抄上游，注明来源与 `data_as_of`，不重算、不臆测；
2. **事实/观点分离**：模型或报告的观点必须标注「（报告观点）」，不得伪装成事实；
3. **缺失如实**：数据缺口、凭据缺失、依赖未满足一律如实标注，不用搜索结果或记忆补数；
4. **不给买卖指令**：只输出状态、风险、条件，不给「买入/卖出/目标价」指令；
5. **小样本必警**：上游统计 n<10 必须附小样本句；
6. **时点不混用**：盘前口径不得混入当日收盘/盘后信息；
7. **免责固定**：报告末尾免责用模板内置版本，不改写、不删减；
8. **成品化交付**：输出是成品报告，不出现内部纪律短语、调试行、`None`/`True/False` 等技术痕迹。

## 3. 迭代指南（随 Skill 更新）

| 变化 | 操作 |
| --- | --- |
| 某 Skill 升级 | 不改任何文件——执行时自动读该 Skill 最新 `SKILL.md` |
| 新增 Skill | 在 `session_map.yaml` 对应时段加一行 step + `card_type`；新卡型先在 `presentation/SKILL.md` 补映射 |
| 调整组合/时效/依赖 | 只改 `session_map.yaml` 对应字段 |
| 报告模板变化 | 只改 `recipes/report_template.md` |

**改完配方必跑**（改一行也可跑，0 错才提交）：

```bash
python3.11 -X utf8 apps/scenarios/session_analysis/scripts/lint_recipe.py
# 链路：R1 skill_id 在 skills/ 真实存在 → R2 card_type 有 presentation 映射 → R3 order 连续 → R4 depends_on/inputs/condition 指向真实步骤
```

## 4. 资源索引

- `recipes/session_map.yaml`：时段编排配方（可迭代核心）
- `scripts/lint_recipe.py`：配方静态校验（skill 存在 / 卡型有映射 / 序号连续 / 依赖指向）
- `recipes/report_template.md`：MD 报告骨架
- `examples/`：真实历史数据样例（MD + PNG）
- `DESIGN.md`：设计方案与 SOP 采纳判断
- `presentation/`：卡型映射与渲染器（呈现出口，复用）

---

> **历史回测 ≠ 未来收益，不构成投资建议。**
>
> 本服务内容来源于公开及第三方数据源，仅自动化加工展示，不构成投资建议或承诺，不能替代独立判断。受数据源、传输、解析等因素影响，内容可能存在偏差，不保证内容真实准确完整。服务方不对据此决策产生的后果负责。市场有风险，投资需谨慎。
