# Changelog

本项目所有 notable 变更记录在此。格式参考 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)，
版本号遵循 [Semantic Versioning](https://semver.org/lang/zh-CN/)。

## [Unreleased]

### Added
- `session_analysis/scripts/lint_recipe.py`：时段配方静态校验——R1 `skill_id` 在 `skills/` 真实存在（含 manifest）、R2 `card_type` 有 `presentation` 卡型总表映射与第 4 节枚举（`bottom_signal` 为已知特例）、R3 `order` 1..N 连续、R4 `depends_on`/`inputs.from_step`/`condition.from_step` 指向同段真实步骤；W1 `report_sections` 非空、W3 `params` 参数名在 skill manifest 入参声明中。支持 `--recipe`/`--json`，退出码 0/1。
- `session_analysis` 午盘实跑样例：`examples/midday_20261218.md` / `_cards.json` / `_cards.html` / `.png`（2026-12-18 真实行情，11:30 时点由全市场 5222 只个股 30 分钟 K 线还原：2698 家上涨 / 成交额约 8292 亿 / 科创50 +0.75%；行业速报按 morning 模式取数，因接口仅提供「当前」快照而在收盘后取数为收盘口径，已在报告中标注时点偏差）。

- `apps/scenarios/session_analysis`（盘前/午盘/盘后综合分析）：新增应用层场景（作者 Warwick），以声明式时段配方 `recipes/session_map.yaml` 编排现有 Skill，产出可追溯 MD 报告 + 可分享 PNG 卡片。盘前 6 步、盘后 7 步采纳投研作业流程 SOP 实战，午盘 3 步为实验性建议组合；含时点纪律、失败隔离、依赖跳过三条 SOP 实战纪律；随每次 Skill 更新自动迭代。**直接取代**旧三空壳场景 `pre_market`/`intraday`/`closing`（场景数 6→4、能力总数 25→23）；附真实历史数据样例 MD + PNG（`--check` 0 missing）。
- `presentation/`（小白卡可视化输出层）：新增横切输出层（layer: output，不计入 15 个 Skill），把 15 个分析 Skill 的报告翻译成小白卡片 PNG。含 `SKILL.md` v2.0.0（场景触发协议 + 一问一卡一图 + data_as_of 新鲜度 + 15 卡型映射 + 8 条红线）、`scripts/render_cards.py`（确定性渲染 + `--check` 数字回比）、`scripts/html2png.py`（整页 PNG）、4 张真实数据样例卡；署名刘宇恒。入库时补价值投资卡型（第 15 卡型）、把原宿主概念改成本库口径，并修复 `html2png.py` 缺 `import sys` 与 Chrome root 环境缺 `--no-sandbox` 两处缺陷。
- `value_investing`（价值投资分析）：新增标的分析类 Skill，自上而下基本面五步框架 + Step 0 取数校验 + 可选四层打分卡，作者姜青、Warwick；附中际旭创（300308.SZ）完整样例报告。已登记 `ASSETS.md`、标的分析类 README、脚手架注册表与速览表（已入库 14 → 15）。
- `SYNC.md`：Gitee 主仓库与 GitHub 公开镜像的双平台版本对应关系、同步 SOP 与安全红线；
  `README.md`「版本」一节挂上入口。

### Changed
- `session_analysis`：`recipes/report_template.md` 加 3 处关键占位符注释（`{data_as_of}` 须照抄上游、非报告日；`{SECTIONS}` 三分支——正常/可选缺失/必需缺失，禁止补写编造；`{PREOPEN_REVIEW_SLOT}` 盘前写待回填、盘后第一步回填后放全文、无记录写「无盘前记录」），午盘段注明「—（午盘无对照位）」；`SKILL.md` §1.5b 补午盘口径一条。仅注释，不改业务逻辑。
- `session_analysis` v1.1.5：盘前第 2 步 `policy_interpret` 改为**条件步**（`trigger: on_policy_news`）——只有第 1 步隔夜复盘「今日五件事」里出现「国内重大政策」条才展开；展开时 `keyWord` 照抄该条主题词、`dateRange` 固定「上一交易日 15:00 → 今日 09:25」（上游不传则默认近一个月，会把旧政策当隔夜消息）；未检出则跳过且不记缺口，该节写「本场未检出隔夜重大政策，政策解读未展开」；`discipline` 加「条件步」一条；`SKILL.md` §0/§1.3/§1.6 与 `report_template.md` 缺口表说明同步。
- `session_analysis` v1.1.4：午盘配方删去第 3 步 `sentiment_risk_warning`（其目标是「下一交易日波动率」、T-1 日频特征，11:30 跑口径对不上；盘前第 3 步与盘后第 4 步已有该 Skill 不重复）；午盘改为 2 步（`market_hotspot` + `industry_brief`，均 `session: morning`），`report_sections` 改为 `[上午热点, 行业强弱, 下午关注]`；`examples/midday_20261218.*` 同步为 2 步 2 卡（重渲染 PNG 820×1461，`--check` 0 missing）。
- 午盘口径落地（`industry_brief` v1.1.0、`market_hotspot` v1.1.0、`session_analysis` v1.1.3）：两上游 Skill 新增 `session=morning` 模式——实时字段（涨跌幅/成交额/资金流/涨停）取 11:30 快照，日线历史字段（近5日/20日等）截至上一交易日收盘且报告头标注、不混写；`industry_flash.py` 新增 `--session day|morning`；`session_map.yaml` 午盘两步传 `params: {session: morning}` 并加午盘口径纪律。
- `session_analysis` v1.1.2：预判对照位落地——盘前读完整个盘前报告后总结 3–5 条可验证判断，写入 `<报告目录>/review_slot/{日期}.md`；盘后第一步读同日文件逐条回填「实际/对错」并直接保存（不改「预判」段、无记录不编造）；新增 `recipes/review_slot_template.md` 与演示样例 `examples/review_slot/2026-11-13.md`。
- `session_analysis` v1.1.1：补可执行的时效判定——`policies` 增 `min_data_date`（盘前=上一交易日、午盘/盘后=当日），消息类步骤（舆情/热点/政策）增 `max_age_hours: 24`，缺 `data_as_of` 视为未通过按过期处理；`SKILL.md` §1.5 写死判定顺序（基准日→小时阈值→缺日期）。
- `session_analysis` v1.1.0：修通盘后「重点公司验证」依赖链——第 6 步 `strategy_id` 需触发时指明（未指明记「待指定策略」跳过，不自动挑策略）；第 7 步改为按需步（`trigger: on_request`，用户点名「重点验证」才执行）+ `inputs` 从⑥持仓池按权重取前 3 只（不足 2 只不产出）；配方 `discipline` 增「无追问」「按需步」两条；`SKILL.md` §1.3/§1.4/§1.6 与 `report_template.md` 同步（缺口表加「待指定策略」状态）。
- `presentation/scripts/render_cards.py`：修 `fig_bars` 负值数值标签被裁切——标签原画在条形左侧外（`150 - max(w,34) - 4` 可为负，出 viewBox 左边），改为画在条形内部右端（白字、贴零轴）；固定左右槽宽（`LABEL_W=92`/`VAL_W=56`），条形只在两者间伸缩；`--check` 0 missing。

---

## [0.1.0] - 2026-11-07 — 首个开源版本

开源就绪整改：**定位诚实化、可跑通、可合规使用、可参与贡献**。

### Security
- 移除 `racing_quant_pick` 中硬编码的数据库地址/账号/密码：连接参数改为**必须由使用者
  通过环境变量或 CLI 注入，缺失即明确报错**，仓库不再内置任何默认数据源；
  同步清理 `SKILL.md`、`manifest.yaml`、`strategy-schema.md` 中的明文凭据与示例库名。

### Added
- `LICENSE`（Apache License 2.0 全文）与 `NOTICE`（版权与第三方说明）。
- `CONTRIBUTING.md`：新增 Skill 完整流程、内容纪律、凭据零硬编码要求、
  免责声明模板、PR 检查清单，以及 4 个基金分析占位的 **good first issue** 认领入口。
- `README.md` 重写：一句话定位、状态徽章、顶层免责声明、14 个 Skill 速览表、
  **真实可跑的 Quickstart**、能力总览图与真实报告截图、防幻觉护栏、Roadmap。
- `docs/images/`：能力总览图 + 隔夜外围市场复盘真实报告截图。
- `CHANGELOG.md` 本文件。

### Changed
- **项目定位纠偏**：从"已实现的多源可降级数据网关架构"改为
  "**14 个开箱即用的金融投研 Skill 资产库**"；明确标注数据网关目前**仅为设计规范
  （未实现）**、14/14 个 Skill 均为直连取数（`calls_gateway: false`），
  知识图谱/运营后台/对话入口为规划中。不再做未落地的架构承诺。
- Quickstart 改为 Gitee 仓库地址与真实 CLI（`python -m apps.entry.cli --list` /
  `--scene`），并如实说明当前场景编排返回空骨架结果、不产出完整报告。
- 文档数字对账：`GATEWAY_REFERENCE.md` 8→14 个 Skill、
  `apps/README.md` 19→24 个能力、`skills/README.md` 四大类→五大类及取数表述。
- 清理临时环境痕迹：早期回测数据不再硬编码环境特定绝对路径，改为可选环境变量
  `POLICY_EARLY_DATA_DIR`（未配置则跳过并标注样本区间）。

---

## [0.0.1] - 2026-10 ~ 2026-11 — 内部建设期

按提交历史摘录的主要里程碑（未发版）：

- **初始化**：项目 README 与架构草案、应用层与组件层骨架、打通 Skill 编排链路。
- **Skill 陆续入库**（按时间）：政策解读、舆情风险预警、A股底部信号监控、
  宏观经济分析、股票市场热点解读、行业速报、股票五维深度分析、主题产业链深度分析、
  赛马量化策略选股、股市每日收评、股票对比分析、激进成长策略、
  底部政策信号助手、隔夜外围市场复盘 —— 共 **14 个**。
- **规范建设**：新增数据网关参考规范（四级降级链 + 防幻觉护栏）；
  统一所有 Skill 产出内容的标准免责声明；作者署名匿名化（周琳燕 → 周周）。
- **结构调整**：新建 `subjective_strategy` 分类并将激进成长策略移入；
  补齐激进成长策略「道·法·术·器」方法论；多次 `.gitignore` 与资产清单维护。
- **资产清单**：`ASSETS.md` 持续维护，最终统计为 已入库 14 / 骨架占位 4 / 共 18。
