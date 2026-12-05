> **Draft historical record.** Preserved from the delivered IE source. Dates, approval notes and execution counts below describe that increment, not current subsystem acceptance. See [current verification summary](../input-evaluation-verification.md).

# Input Evaluation — Requirements → Test Design Matrix (IE1–IE11)

**项目：** Cornell SYSEN 5900 · Bugs26 · Input Evaluation Subsystem  
**日期：** 2026-11-17  
**状态：** **Draft v3 / Team cross-review pending / Not Run / Not Implemented**（已根据第二轮审阅意见修订；未获双人签字批准）  
**范围：** IE1–IE11 Requirement → Test Design（48 个拟议案例）、Gate 2 P0 范围、测试报告入选规则及**首批测试数据文件结构**。本文件不发布人工金标准、不做 C1–C7 评分标注、不实现 evaluator；starter 目录只放接口示例、派生合成 fixture 和空表头。  
**v3 变化：** `IE6-T01` 降为 P1 Contract Smoke Test；`IE6-T03` 升为 P0 **真实 IE→Integration 边界测试**；`IE9-T01` 升为 P0；IE1 使用 pinned criteria 的动态 ID 集合；IE5 采用 exact Unicode substring 规则；新增实际 `test-data/` starter 文件。**仍为 Draft，不代表已运行或通过。**

## 0. 依据与边界

- **IE 原始需求：** [`Input-evaluation` 分支 IE1–IE11](https://github.com/invisible-work-initiative/bug-report-evaluator/blob/56c1515db1ffbcc1326b9bcbf8ef6aa8af8aa3dd/documentation/System%20Requirement/input_system-requirements_final_Version.md)；本次核实分支 SHA `56c1515db1ffbcc1326b9bcbf8ef6aa8af8aa3dd`，文件 blob `0d9f379d0bffdb186b5dd21af540d66c0f2e5cf7`。
- **接口参考：** IE↔Integration 草稿 `documentation/Interface Agreemtn/input-evaluation-integration.md`（**非已批准合同**）；Integration 原型 [PR #17](https://github.com/invisible-work-initiative/bug-report-evaluator/pull/17)，核实时仍 Open；原型采用 `InputEvaluator.evaluate(IEReportRecord) -> IEResult`。
- **输入/输出参考样例：** Meshaal 提供的 `02_Integration_to_Input_Evaluation_INPUT_SAMPLE.json` 和 `04_Input_Evaluation_to_Integration_OUTPUT_SAMPLE.json`。它们是 **结构示例**，不是被验证的评分 gold labels；两个 `*_TEMPLATE.json` 使用 `null` 占位，**不是可运行的有效输入**。
- **原则：** 原有 `Requirement / Method / Verification / Pass` **保持不变**；下列 Test Case 属于可审核的**建议测试设计**。一个要求的验证方法包含 Inspection/Analysis 时，不能仅用自动 Test 代替。

### 本轮交付边界

本轮只回答：**“对于每条 requirement，需要设计哪些测试、输入条件是什么、预期应观察到什么、怎样判定通过？”** 此版还给出**报告数据集纳入标准、字段设计与空白 starter 文件**，但不先判断某份 report 的 C1–C7 具体应评为 P/M/U/N/A；相关语义 oracle 留到下一轮。

## 1. TDD 的先后顺序与每阶段自检

| 顺序 | 阶段 | 产出 | 过关自检 |
|---|---|---|---|
| 1 | Requirement Review | IE1–IE11 及原有 Verification/Pass 基线 | 每项能追溯原文；没有自行更改需求或把设计当需求 |
| **2（当前）** | **Test Design** | 48 个 proposed Test Cases + P0/P1 + 适配 fixture 条件 + Pass 条件 | 每项需求有测试；测试目的不混淆；Fixture Eligibility 可判定；依赖标记清楚 |
| 3 | Test Oracle Review | 将测试场景绑定经审核的 fixture，必要时形成人工 expected result | Julian/Lurui 独立标注并交叉审核（如需要）；未批准的契约规则不擅自写死 |
| 4 | RED | 先写测试并真实运行失败 | 失败是缺功能，不是 import、环境、fixture 错误 |
| 5 | GREEN | 实现最小行为使测试通过 | 目标 + 适用回归测试确实通过；不硬编码 sample 输出 |
| 6 | REFACTOR | 清理实现并保留行为 | 相关测试依然全绿；改动可审核 |
| 7 | Formal Verification & Interface Tests | 自动测试 + 必要的 Inspection/Analysis + 实际 IE/Integration 交接证据 | 对照原文 Pass Criteria 出具 Pass/Fail/Blocked/Not Run；有 commit/命令/结果 |

> 可以**先完成全部 Test Design，再逐项开发**；不必等被 E10/E11 阻塞的案例解决，才开始其他已确认案例的 RED。

## 2. Bug Report Test Eligibility、数据库结构与 Fixture Catalog

### 2.1 “Is report valid to test?” — 按测试目的判断

**适合当测试材料（eligible）≠ Bug Report 质量高。** 缺失、矛盾、结构混乱的 in-scope bug reports 恰恰是测试 IE3、IE2 和评分鲁棒性的重要材料。每一份测试报告须**针对具体 Test Case**记录适用性，不做“万能合法报告”的误判。

| 审核项 | 纳入原则 | 不满足时怎么做 |
|---|---|---|
| 范围 | 是项目范围内的疑似软件缺陷；feature request、安全漏洞披露、纯支持请求原则上不作为常规质量标注样本 | 标记 `Out of scope`；例外测试需独立批准；真实安全敏感内容不得直接纳入 |
| 来源 | 真实历史评估报告须有可验证的 `repository`、`issue_url`；**synthetic / paste / upload 合同测试可以没有 GitHub URL** | 记录 `source_type` 与具体限制，禁止伪造 URL |
| 快照 | 保存不可变测试正文、标题、`snapshot_id`（如适用）及 `snapshot_hash`；可重现曾被评估的版本 | 未固定版本前标记 `Pending` |
| 测试目的 | 至少关联一个 `test_case_id`，并说明为什么能验证该 Case | 不能关联时不应进入该测试集合 |
| Oracle 可判断性 | 对需要语义真值的测试，能给出人工可复核答案；结构类测试只需合同预期，不强制双人评分 | 语义 Oracle 未审核时 `Pending Review` |
| 合规与隐私 | 仅使用允许复用的公共项目数据或明确标注的合成数据；不收集不必要的个人身份信息 | 隐私风险报告排除或脱敏 |
| 适配性 | 历史 recall/匹配只能使用批准的 E10/E11；非法 JSON 用专门的 **payload** fixture，非普通 bug-report 记录 | 不适用时改选 fixture，不要修改 expected result 迁就报告 |

**关键区别：** `missing`、`unclear` 是报告的**内容特征**；`invalid_input` 是**接口 payload 不合合同**。`unevaluated` 可能依赖模拟故障/环境条件，不应仅凭一份质量差的报告来预期。

### 2.2 数据结构（CSV starter 已创建，但没有人工金标准或正式历史样本）

为避免一张超宽表把所有金标准塞在同一格，建议使用下列逻辑表。可先用 CSV 文件实现，未来换 SQLite 不影响概念。

| 逻辑表 / 建议文件 | 关键字段 | 用途及约束 |
|---|---|---|
| `report_catalog.csv` | `report_id`, `source_type`, `repository`, `issue_url`, `title`, `snapshot_id`, `snapshot_hash`, `snapshot_path`, `body_source`, `report_category`, `scope_decision`, `eligibility_reason`, `approval_status` | **一报告快照一行**；synthetic/paste 元数据允许空；`report_category` 如 `complete`, `missing`, `contradictory`, `unclear`（**不要把 invalid JSON 归为质量类别**） |
| `gold_criteria.csv` | `report_id`, `criterion_id`, `criteria_version`, `expected_rating`, `expected_evaluation_status`, `expected_evidence`, `rationale`, `reviewer_1`, `reviewer_2`, `resolution`, `approval_status` | 一份报告每条 criterion 一行；`expected_evidence` 引用可定位的报告片段或单独 evidence 文件；**未标注时不填猜测答案** |
| `gold_claims.csv` | `report_id`, `reference_claim_id`, `claim_text`, `source_locator`, `named_project_versions`, `relevant_context`, `reviewer_1`, `reviewer_2`, `resolution`, `approval_status` | 一条人工确认 claim 一行；另需显式表示“人工确认无 claim”，不能以缺少行自动推断 |
| `test_cases.csv` | `test_id`, `requirement_id`, `test_type`, `priority`, `purpose`, `expected_behavior`, `pass_condition`, `design_status`, `execution_status`, `reviewer`, `blocker_id` | 测试定义；独立于特定报告，可复用同一 Test Case 检查多个 fixtures |
| `test_case_fixtures.csv` | `test_id`, `fixture_id`, `report_id`, `fixture_type`, `setup`, `eligibility_decision`, `oracle_type`, `oracle_review_status`, `notes` | 多对多关联：哪份报告/故障注入/无效 JSON 用于哪个测试；**报告不适合某测试时不能强行复用** |
| `verification_runs.csv`（执行后） | `test_id`, `fixture_id`, `commit_sha`, `run_at`, `actual_result_ref`, `status`, `reviewer`, `evidence_ref` | 运行证据与结果；现阶段均未执行 |

- `source_type` 建议枚举：`historical_github`, `synthetic`, `paste`, `upload`, `mutated_payload`, `fault_injection`；后两者通常是**非报告数据**，可只在 `test_case_fixtures` 中登记。
- `snapshot_hash` 的生成规则必须统一写入测试工具说明；若与 Integration 对齐，可用 UTF-8 `title + "\n" + raw_body` 的 SHA-256，但**不要在未经确认前把此实现格式规定为需求**。
- E10/E11 的正式历史集必须另行批准；本地 pilot 数据不能冒充正式统计样本。
- 人工标注采用**独立审阅 → 分歧记录 → adjudicated gold**，审阅者身份记录是内部评审信息，不是 bug reporter 身份。

### 2.3 Fixture Catalog（部分合成样例已放入 starter；非正式历史数据集）

| Fixture ID | 测试输入类型 | 当前可用性 / 说明 |
|---|---|---|
| `F-01` | 有效 structured 报告 | **已打包接口样例**：`test-data/fixtures/F-01_INTEGRATION_INPUT_SAMPLE.json`（原始 `02_Integration_to_Input_Evaluation_INPUT_SAMPLE.json`）；虚构项目 `example/editor`、`body_source=current`。可做**结构**测试，不是历史金标准。 |
| `F-02` | 合法 free-form 输入 | **已提供合成示例**：`test-data/fixtures/F-02_SYNTHETIC_FREE_FORM.json`，`sections=[]`、`extraction.mode=free_form`；尚未获接口方确认，不能用于正式 pass。 |
| `F-03` | 合法但质量信息缺失 | **待创建/人工审核**：用于缺失信息、`M` 的 oracle（不可仅靠空 section 推导整个报告缺失）。 |
| `F-04` | Unicode、LF/CRLF 多行引用 | **待创建**：证据定位。 |
| `F-05` | 矛盾/证据不可访问 | **待创建/人工审核**：语义结果以已批准 rubric 为准。 |
| `F-06/F-07` | 合法报告 + 模拟非可评估/单项失败 | **待创建**：需要可控依赖故障 / failure injection，单靠缺信息不足以触发。 |
| `F-08/F-09/F-10` | 多 claim、具名版本、重复句式 | **待创建/独立标注**；仅在 gold 审批后验证 claim 语义。 |
| `F-OUT-01` | IE 输出格式 | **已打包结构示例**：`test-data/fixtures/F-OUT-01_INTEGRATION_OUTPUT_SAMPLE.json`（原始 `04_Input_Evaluation_to_Integration_OUTPUT_SAMPLE.json`）；`synthetic-example/1`，不是 evaluator 实测结果。 |
| `F-IE-REAL-01` | 真实 IE 在固定 F-01 上生成的结果 | **尚不存在**：只有真实 IE evaluator 接入 Integration 并产生结果后才能捕获，不能用 `04_OUTPUT_SAMPLE.json` 代替。作为 IE6-T03 的 P0 fixture/evidence。 |
| `F-OUT-02 / F-OUT-MUT` | Partial / mutated IE 输出 | **待创建**：仅合同负例或 test-harness 自测，不应冒充真实 evaluator 验证。 |
| `F-BAD-*` | 非法 JSON / 缺字段 / 类型变异 | **已提供一个示例**：`test-data/fixtures/F-BAD-01_MISSING_RAW_BODY.json`（删除单个必填字段）；其他待创建；**D-03 责任归属未决，不可据此宣称 IE8 Pass**。 |
| `F-PRIV-*` | 多份匿名报告 + 仅在 harness 保存的合成来源关联 | **待创建**：**不得给 IE payload 新增 reporter 身份字段**，审核实际输出/状态/日志/缓存。 |
| `F-HIST-*` | 历史数据、人工 reference units | **Blocked**：E10/E11 尚未批准。 |
| `F-METRIC-*` | 人工构造 matched / total 计数 | **待创建**：仅验证 metric/harness，不证明真实 extractor 的 recall。 |
| `F-PROV-*` | 固定版本 / 可控外部模型调用 | **待创建**：用于 IE11。 |
| `F-MUT-*` | 缺项/错引 evidence 的变异输出 | **待创建**：作为 harness 负例检查。 |

### 2.4 数据有效性审核的结果字段

每份 fixture 的用途先给出一个明确结论：`Eligible`, `Eligible with restrictions`, `Pending Review`, `Excluded`；记录 `reason_selected`、`target_test_ids`、`scope_evidence`、`reviewer`。**没有通过用途适配性审核的 report 不进入对应 Test Case 的正式执行**。

## 3. Requirement Test Coverage + Gate 2 P0/P1 计划

**优先级定义：** `P0` = Gate 2 Alpha MVP **首轮开发候选**，不代表已经可运行或所有 dependency 已解决；`P1` = 完整后续验证/增强回归；`Blocked` = 已设计但当前不能给出正式 Pass。**全部 48 个仍是 Proposed / Not Run**。某些 `P0` 需先过接口批准才能 RED；P0 集合只是范围建议，不是 Gate 2 官方评分清单。

| Requirement | 原始 Method | P0 测试 ID | 其他案例（P1 / Formal Blocked） | 设计状态 | 执行状态 | Owner / Cross-review |
|---|---|---|---|---|---|---|
| **IE1** | Test | IE1-T01 | T02,T03,T04 | Proposed | Not Run | Lurui / Julian |
| **IE2** | Test; Inspection | IE2-T01 | T02,T03,T04 **(E11 Inspection Blocked)** | Proposed | Not Run | Julian / Lurui |
| **IE3** | Test | IE3-T01,T03,T04 | T02,T05 | Proposed | Not Run | Lurui / Julian |
| **IE4** | Test; Analysis | — | T01,T02,T03 **(Harness)**; T04 **(E10/E11 Blocked)** | Proposed | Not Run | Lurui / Julian |
| **IE5** | Test; Inspection | IE5-T01,T02,T03 | T04,T05 | Proposed | Not Run | Lurui / Julian |
| **IE6** | Test (interface) | IE6-T03 **(real IE + INT)** | T01 **(P1 Contract Smoke)**,T02,T04 | Proposed | Not Run | Julian / Integration |
| **IE7** | Test (interface) | IE7-T01,T02,T04 | T03 **(OI-7 Blocked)**,T05 | Proposed | Not Run | Julian / Integration+CI |
| **IE8** | Test (interface) | IE8-T01,T03 **(D-03 Blocked)** | T02,T04,T05,T06 **(contract conditional)** | Proposed | Not Run | Julian / Integration |
| **IE9** | Inspection; Test | IE9-T01,T02 | T03 | Proposed | Not Run | Julian / Lurui |
| **IE10** | Test; Analysis | — | T01,T02,T03 **(provisional/harness)**; T04 **(E10/E11 Blocked)** | Proposed | Not Run | Julian / Lurui |
| **IE11** | Inspection; Test | IE11-T01,T02 | T03,T04 | Proposed | Not Run | Julian / Lurui |
| **合计** | | **18 P0 candidate cases** | **30 其他案例** | **全部待审核** | **0 已执行** | |

**测试级别标记（避免把 verifier 自测冒充需求验证）：**

- `Subsystem Test`：真实 IE 功能受测，检查 IE1/IE3/IE5/IE11 等。
- `Interface / Joint Test`：IE 与 Integration（必要时 CI）在真实边界交互，检查 IE6/IE7/IE8；不能只测 mock transport。
- `Test-harness Test`：有意向 reference matcher、recall calculator 或 evidence checker 注入错误/计数，确认测试工具会正确识别；**不是** IE Requirement 最终通过证据。典型案例：**IE1-T04、IE2-T03、IE4-T01/T02/T03、IE10-T03**。IE6-T04 主要是 Integration 的响应拒绝测试，需联合验证。
- `Inspection / Analysis`：IE2、IE4、IE5、IE9、IE10、IE11 的原始 Method 中要求人工检查或统计分析时，按原文保留证据。

**说明：** IE6 是 **criterion findings handoff**，与 `no_checkable_claims` 不属于同一需求；无 claim 的边界行为放在 **IE7-T04**（IE 报告状态 + Integration 没有发起 CI 请求的联合测试）。IE7 的“恰好一次”应拆成：**IE 输出的每个 identified claim 有且只有一条记录（IE 责任）**，以及 **Integration 是否恰好转发一次（联合接口责任）**；不要求 IE 直接调用 CI。

## 4. 每条 Requirement 的详细 Test Design

### IE1 — Complete Criterion Evaluation

- **原文 Method：** Test
- **原文 Verification（中文忠实概括）：** 运行经批准的 criterion test set (E11)，输出与版本化 criterion list (E4) 比较。
- **原文 Pass（中文忠实概括）：** 每份可处理报告对每个已发布 criterion 恰好一个 finding，ID 与 criteria_version 正确。
- **审核重点：** 只检查 finding 的覆盖和版本；**不**把具体 rating 是否与人工一致当成 IE1 的通过条件。

| Test ID | 测试目的 | 输入 / 测试场景 | Expected Result（需求层面） | Pass Condition | 依赖 / 阻塞 |
|---|---|---|---|---|---|
| **`IE1-T01`** **[P0]** | 可处理的 structured 输入覆盖全部标准 | F-01：Meshaal 的 02_INPUT_SAMPLE.json；读取运行时 pinned criteria version 中的 criterion ID 列表 | Finding IDs exactly equal the IDs in the pinned criteria version, with no missing or duplicate findings；当前版本为 C1–C7，预期 7 条；各 finding 记录正确 criteria_version。 | `set(finding_ids) == set(pinned_criterion_ids)`，且 `len(findings) == len(pinned_criterion_ids)`；所有 criteria_version 正确。 | E4 标准版本需固定；02 为接口样例，不是人工评分 gold；**不能硬编码永远等于 7**。 |
| **`IE1-T02`** | 无 section 的合法 free-form 输入仍完整评分 | F-02：sections=[]、extraction.mode=free_form 的报告 | 同样生成每个 published criterion 的唯一 finding，不依赖结构化 heading。 | finding 集合与版本标准列表完全一致。 | F-02 待建立；接口允许 free-form 需双方确认。 |
| **`IE1-T03`** | 有缺失/空白字段的可处理报告不漏评 | F-03：raw_body 合法但某些报告信息缺失 | 缺失质量信息可能影响 rating，但不能导致对应 criterion finding 缺席。 | 每个 published criterion 恰好一个 finding。 | 不在此处固定具体 rating；评分 oracle 后续审。 |
| **`IE1-T04`** (Harness) | 防止重复或缺失 finding 的假阳性 | F-MUT-01：人为构造少一项、重复一项的 IE 输出 | Requirement 检查/接口校验识别覆盖错误；不能判定 IE1 已通过。 | 两类错误都被测试断言捕获。 | 这是测试测试本身的负例，不替代真实 evaluator 的正向 IE1 测试。 |

**本需求结束自检：** 每个 Test ID 都追溯本需求；至少一个正向/边界或负向场景（适用时）；Expected Result 不超出原 Requirement 的 Pass Criteria；不能执行的标记依赖而非假装已通过。

### IE2 — Inspectable Evidence

- **原文 Method：** Test; Inspection
- **原文 Verification（中文忠实概括）：** 自动测试证据项、逐字引文和来源定位；再按 E11 抽样人工检查证据是否支持 finding。
- **原文 Pass（中文忠实概括）：** 全部受测引文匹配、引用可解析，且人工检查的 evidence 支持对应结论。
- **审核重点：** 先确认 traceability 的机械正确性；评分是否合理留给人工审核/独立评分测试。

| Test ID | 测试目的 | 输入 / 测试场景 | Expected Result（需求层面） | Pass Condition | 依赖 / 阻塞 |
|---|---|---|---|---|---|
| **`IE2-T01`** **[P0]** | 逐字证据和 source span 准确 | F-01；再增加含 LF/CRLF 的 F-04 | 每个 finding 至少有可检查的 evidence/source；quotation 必须逐字包含于原 title/raw_body 指定位置。 | 所有 quotation 精确匹配且引用 section/lines 合法。 | F-01 可用于结构测试；F-04 待建立。 |
| **`IE2-T02`** | 缺失信息的 evidence 不是编造引文 | F-03：确实缺少某项信息的报告 | 与缺失结论对应的 evidence 应可检查，并说明检查范围；不能以假引文证明“缺失”。 | absence_check 或等效已约定的可检查依据可追溯。 | 引用类型的精确格式须与双方确认的 output contract 一致。 |
| **`IE2-T03`** (Harness) | 错误证据被检测出来 | F-MUT-02：注入伪造 quote、错误 section_id、越界 lines、串用别的 snapshot | 证据检查不将错误 source 引用判成有效；指出不匹配。 | 每类变异触发对应失败断言。 | 是 verification guard 的负例，不意味着 IE 必须提供独立 validator API。 |
| **`IE2-T04`** | 人工确认 evidence 实际支持判断 | F-INSPECT-01：E11 批准的抽检样本 | 审阅者能够从引用回到原文，判定引用是否支持对应 finding（包括缺失结论）。 | E11 定义的每个抽检 finding 均通过人工 Inspection 并有记录。 | **Blocked**：E11 抽检样本和审核流程尚未批准；不能只靠字符串匹配通过 IE2。 |

**本需求结束自检：** 每个 Test ID 都追溯本需求；至少一个正向/边界或负向场景（适用时）；Expected Result 不超出原 Requirement 的 Pass Criteria；不能执行的标记依赖而非假装已通过。

### IE3 — Unevaluated Criteria

- **原文 Method：** Test
- **原文 Verification（中文忠实概括）：** 使用三组报告：明确不可评估、仅缺信息、全部可评估的控制组。
- **原文 Pass（中文忠实概括）：** 每个不可评估项有原因；缺失是结论而非 unevaluated；控制组显式没有 unevaluated 项。
- **审核重点：** 不在本阶段为任何具体报告人工决定 C1–C7 rating。

| Test ID | 测试目的 | 输入 / 测试场景 | Expected Result（需求层面） | Pass Condition | 依赖 / 阻塞 |
|---|---|---|---|---|---|
| **`IE3-T01`** **[P0]** | 缺失信息与 unable-to-evaluate 分开 | F-03：报告缺少某项本应包含的信息 | 对可判断的信息缺失形成 `concluded`；相应的 rated missing 不应进入 `unevaluated_criteria`。 | 缺失不被错报为 IE 自身无法评估；无虚构评价。 | 具体某项为 M 的内容 oracle 后续按 rubric 审核。 |
| **`IE3-T02`** | 矛盾/不可访问证据不自动等于运行失败 | F-05：内容矛盾或已知证据不可访问的报告 | 依据批准 rubric 能作出 U 等结论时应为 `concluded`，而不是无原因 `unevaluated`。 | 状态与已批准的 rubric / contract 一致。 | 具体 rating oracle 后续审核；不在本轮擅定某准则必须 U。 |
| **`IE3-T03`** **[P0]** | 真实的非可评估情况必须有 reason | F-06：合法报告 + 注入 dependency_unavailable/unsupported_content | 受影响 criterion 为 `unevaluated`，rating=null，unevaluated_reason 有效，完整结果不得假报 completed。 | `unevaluated_criteria` 与 finding 状态一致，且包含原因。 | 模拟故障方式待约定；合法业务缺失不可当成此类故障。 |
| **`IE3-T04`** **[P0]** | 所有准则被正常判断时显式空数组 | F-01：所有准则可得出结论的 control | `unevaluated_criteria=[]`；仅当其他完成条件也满足时 processing_status 可为 completed。 | 显式存在空数组；各 finding 状态为 concluded。 | 测试运行时是否真正能完整结论，依 evaluator 能力决定。 |
| **`IE3-T05`** | 部分无法评估不污染其余结论 | F-07：单项 evaluator 故障，其他准则正常 | 仅受影响 criterion unevaluated 且有 reason，其他 findings 不丢失、不被替换为无根据 M/U。 | 结果中恰好列出实际 unevaluated IDs，未完成时 non-completed 状态。 | 结果 `partial` 的格式以审批后的接口合同为准。 |

**本需求结束自检：** 每个 Test ID 都追溯本需求；至少一个正向/边界或负向场景（适用时）；Expected Result 不超出原 Requirement 的 Pass Criteria；不能执行的标记依赖而非假装已通过。

### IE4 — Checkable-Claim Recall

- **原文 Method：** Test; Analysis
- **原文 Verification（中文忠实概括）：** 运行批准的 E10 历史 claim set；按 E11 与人工标签匹配，计算 matched/total。
- **原文 Pass（中文忠实概括）：** 历史参考 claims 的 recall ≥80%。
- **审核重点：** 不能用 3–5 个 pilot reports 或假 extractor 冒充正式 80% 结果。

| Test ID | 测试目的 | 输入 / 测试场景 | Expected Result（需求层面） | Pass Condition | 依赖 / 阻塞 |
|---|---|---|---|---|---|
| **`IE4-T01`** (Harness) | 核对 recall 计算公式 | F-METRIC-01：分别人为提供 100 条 reference claims / 80 条 matched，以及 100 / 79 两组计数 | `recall = matched_reference_claims / total_reference_claims`；分别为 **0.80** 和 **0.79**。 | 100/80 应达到阈值；100/79 应未达到阈值；**仅确认阈值计算器**。 | **Test-harness Test**；两个计数是合成数字，不是 IE4 在历史评估上的通过证据。 |
| **`IE4-T02`** (Harness) | 重复预测不能虚增 recall | F-METRIC-02：两个 predictions 指向同一 reference claim | 暂按“一条人工参考 claim 最多计入一次”的防重复原则验证**计算工具**；最终匹配定义须经 E11 审批。 | 重复预测不会使 matched reference count 增加。 | E11 claim matching 规则待批准；具体 tie-breaker 不自行假设。 |
| **`IE4-T03`** (Harness) | 异常分母不会伪造成功 | F-METRIC-03：没有参考 claims 的测试子集 | 显式报告不可用于计算该子集 recall 或按 E11 规定处理；不得除以零或宣称 100%。 | 零分母被明确处理，汇总逻辑可审核。 | E11 需明确无 reference claims 的统计政策。 |
| **`IE4-T04`** | 在批准历史标注集上满足 80% | F-HIST-E10：历史 bug reports + 逐条参考 claims | matched reference claims / total reference claims ≥ 0.80，使用 E11 规则给出逐例匹配和总体数值。 | 经批准的 E10/E11 上 recall ≥80%，保存运行版本及计算证据。 | **Blocked**：E10 数据集和 E11 匹配方法尚未批准。 |

**本需求结束自检：** 每个 Test ID 都追溯本需求；至少一个正向/边界或负向场景（适用时）；Expected Result 不超出原 Requirement 的 Pass Criteria；不能执行的标记依赖而非假装已通过。

### IE5 — Claim Identification and Traceability

- **原文 Method：** Test; Inspection
- **原文 Verification（中文忠实概括）：** 处理多 claim、具名版本报告；仅利用 IE 暴露的信息定位原文、项目、上下文；检查唯一性。
- **原文 Pass（中文忠实概括）：** 每个 identified claim 唯一且 source/text/context/version 可定位。
- **审核重点：** IE5 不负责证明 claims 为真；是否完全识别所有 claims 属于 IE4 相关评估。

| Test ID | 测试目的 | 输入 / 测试场景 | Expected Result（需求层面） | Pass Condition | 依赖 / 阻塞 |
|---|---|---|---|---|---|
| **`IE5-T01`** **[P0]** | 多条 identified claims 具有可区分 ID | F-08：至少两个已确认的 checkable claims | 每个已识别 claim 都有非空 ID，且在批准的唯一性范围内不重复。 | ID 无碰撞；每条 claim 可单独定位。 | **接口待确认**：OI-8 唯一性范围（草稿为 request_id + claim_id）。 |
| **`IE5-T02`** **[P0]** | claim 原文不被改写 | F-08：正文和标题均有可检查 claim；Unicode/标点/重复用词 | `claim_text` must be an exact Unicode text substring of the immutable title or raw body；source evidence 的 quote / location 必须指向该处原文。 | 不允许 paraphrasing、whitespace normalization、punctuation replacement 或推断文本；原文与定位一致。 | F-08 待建立；原文 fixture 必须不可变。除非**批准的接口协议**明确允许 normalization，否则不得自动规范化。 |
| **`IE5-T03`** **[P0]** | source report、project 和上下文可追溯 | F-08：含 repository、snapshot_id、title、raw_body | 从 IE 对外提供的信息能够定位 report/project、相关原始 passage 与上下文。 | 独立审阅者仅使用可见输出及约定 snapshot 可追溯。 | pasted/uploaded 报告的 nullable metadata 仍需双方定义。 |
| **`IE5-T04`** | 保留报告明确提及的版本 | F-09：报告中显式提到两个版本；对照未提版本的报告 | named_project_versions 仅含报告实际明确提及的版本；缺失时为 `[]`，不猜测。 | 保留全部相关已命名版本且无推断项。 | 版本关联到哪条 claim 需由报告 fixture 明确。 |
| **`IE5-T05`** | 相同措辞的不同 claims 仍可追溯 | F-10：重复措辞但出处/上下文不同 | 每个已识别 claim 的证据引用及 context 都定位到正确 occurrence。 | 没有跨段误引；人工 Inspection 可复核。 | F-10 待建立；属于 traceability 检查而非 recall 指标。 |

**本需求结束自检：** 每个 Test ID 都追溯本需求；至少一个正向/边界或负向场景（适用时）；Expected Result 不超出原 Requirement 的 Pass Criteria；不能执行的标记依赖而非假装已通过。

### IE6 — Criterion-Finding Handoff

> **v3 审核决定：** `IE6-T03` 是 P0 requirement-facing interface verification（真实 IE 对真实 Integration）；`IE6-T01` 仅为 P1 Contract Smoke / supporting test。**只验证 Integration 能读 `04_OUTPUT_SAMPLE.json` 不能宣称 IE6 Pass。**

- **原文 Method：** Test (interface)
- **原文 Verification（中文忠实概括）：** 对比 IE 实际生成 findings 与 Integration 接口边界可见记录。
- **原文 Pass（中文忠实概括）：** 全部 findings、evidence basis 和 unevaluated reasons 都可被 Integration 获取。
- **审核重点：** 真正的边界测试要跑真实 IE 适配器，不能只跑 Integration placeholder。

| Test ID | 测试目的 | 输入 / 测试场景 | Expected Result（需求层面） | Pass Condition | 依赖 / 阻塞 |
|---|---|---|---|---|---|
| **`IE6-T01`** **[P1 Contract Smoke Test]** | Integration 能解析合成格式样例（非 IE6 正式通过证据） | F-OUT-01：Meshaal 的 `04_OUTPUT_SAMPLE.json`，人工准备的结构样例 | Integration 能读取该样例并保持字段结构；不要求真实 IE 在此案例中运行。 | 样例解析及字段保持通过；**只记录 Contract Smoke 结果，不能记为 IE6 Requirement Verified**。 | 04 是 synthetic example，**不代表真实 IE handoff**；合同字段待双方批准。 |
| **`IE6-T02`** | partial findings 的 reason 未丢失 | F-OUT-02：一项 unevaluated 的部分结果 | Integration 可看到该 finding、unevaluated_reason、整体非完成状态。 | 所有原因和原始字段均保留。 | 部分结果格式以双方批准契约为准。 |
| **`IE6-T03`** **[P0]** | **真实 IE→Integration criterion-finding handoff**，所有 findings 及 evidence/unevaluated reasons 不变 | F-01 等经过审核的有效 report → **实际 IE 实现**输出 `F-IE-REAL-01`（不得使用 placeholder 或 `04_OUTPUT_SAMPLE.json`）→ Integration 真实边界 | 从 IE 实际生成的每条 finding，在 Integration 接口边界都能找到对应记录；ID、version、evidence basis、reason 及数量保持一致。 | 记录 IE 输出与 Integration 接收结果（同一次 request/snapshot），逐条比较字段；无丢失、无修改、无重复，并保存真实执行证据。 | 依赖 IE evaluator 实现、Integration 联合测试、双方批准/临时确认的字段合同与 transport；没有真实边界运行时 **Blocked / Not Run**。 |
| **`IE6-T04`** | 畸形或不匹配结果不得被当成功交接 | F-OUT-MUT：缺 finding、错 request_id、错 snapshot_id | Integration 能明确拒绝或标记错误；不得静默报告成功。 | 每个畸形响应都产生可见失败。 | 错误责任与接口响应处理以 Integration 合约为准。 |

**本需求结束自检：** 每个 Test ID 都追溯本需求；至少一个正向/边界或负向场景（适用时）；Expected Result 不超出原 Requirement 的 Pass Criteria；不能执行的标记依赖而非假装已通过。

### IE7 — Investigation-Request Handoff

- **原文 Method：** Test (interface)
- **原文 Verification（中文忠实概括）：** 处理多 claims 并按批准的下游接口检查可用交接记录。
- **原文 Pass（中文忠实概括）：** 每个 identified claim 在下游交接边界恰好一次，context 符合批准合同。
- **审核重点：** IE 只把 claims 给 Integration；CI 的真实性核查不属于 IE7。

| Test ID | 测试目的 | 输入 / 测试场景 | Expected Result（需求层面） | Pass Condition | 依赖 / 阻塞 |
|---|---|---|---|---|---|
| **`IE7-T01`** **[P0]** | 单 claim 产生一份可用的 handoff 数据 | F-CLAIM-01：一个已识别 claim | IE 向 Integration 提供 claim + context，支持下游一次转发。 | IE→Integration 输出中该 claim 的 ID、原文、source、context 齐全且只出现一次；Integration→CI 转发次数为独立联合接口断言。 | **接口待确认**：OI-7 Integration–CI 下游合同。 |
| **`IE7-T02`** **[P0]** | 多个 claims 不丢不重 | F-08：报告包含两个独立 claims | Integration 能获得每条已识别 claim 的独立记录及上下文。 | IE 输出的 identified_claims 中每个 ID 恰好一条；Integration 下游实际请求数与其匹配作为联合接口断言。 | OI-7 待确认。 |
| **`IE7-T03`** | 具名版本和来源可供 CI 调查 | F-09：有 named_project_versions 的 claim | Integration 向 CI 转发的字段保留合同要求的 version、report passage、context。 | 每个下游必需字段都在，并与 IE 输出关联。 | **Blocked**：下游最低必要字段以最终 Integration–CI 合同为准。 |
| **`IE7-T04`** **[P0]** | 确认无 claim 不启动虚假调查 | F-NOCLAIM：合法报告、claim extraction 完成且没有 checkable claims | IE 明确 `identified_claims=[]` 和 no-claims 语义；Integration 不构造 CI 请求。 | IE 明确无 claim 且非 extraction failure；联合测试中 Integration→CI 请求数为零。 | “无 claim”必须被人工标注确认后才能做语义 oracle。 |
| **`IE7-T05`** | 抽取未完成不能冒充无 claim | F-CLAIM-FAIL：claim extraction 中途失败 | 保留未完成状态和 reason；不能断言 no_checkable_claims=true。 | Integration 可辨识失败和真实无 claims。 | `no_checkable_claims=null` 取自接口草稿，需确认。 |

**本需求结束自检：** 每个 Test ID 都追溯本需求；至少一个正向/边界或负向场景（适用时）；Expected Result 不超出原 Requirement 的 Pass Criteria；不能执行的标记依赖而非假装已通过。

### IE8 — Unprocessable Input

- **原文 Method：** Test (interface)
- **原文 Verification（中文忠实概括）：** 逐一提交违反 Integration→IE 输入合同必需条件的记录。
- **原文 Pass（中文忠实概括）：** 每个 contract-invalid 输入返回显式错误或 unevaluated 理由，且绝不显示为正常完成。
- **审核重点：** IE8 的 Test (interface) 需要定义测试是从原始 JSON、解析前还是 evaluate() 边界注入。

| Test ID | 测试目的 | 输入 / 测试场景 | Expected Result（需求层面） | Pass Condition | 依赖 / 阻塞 |
|---|---|---|---|---|---|
| **`IE8-T01`** **[P0]** | 合法 structured 输入作对照 | F-01：02_INPUT_SAMPLE.json | 按批准的输入合同被接受并进入评估，不返回 invalid_input。 | 正常输入不被错误拒绝。 | F-01 的 current body_source 是否可用需明确用途。 |
| **`IE8-T02`** | 合法 free-form、空字符串 raw_body 作对照 | F-02 与 F-EMPTY：`raw_body=""` 且字段存在 | 若批准合同允许则正常接收；缺少质量信息是评分问题，不是 contract-invalid。 | 允许的输入不得被当成非法记录。 | IE 草稿允许空 body；metadata null 争议需要确认。 |
| **`IE8-T03`** **[P0]** | 遗漏必填字段有明确失败响应 | F-BAD-01：从合法输入删除 raw_body / request_id 等单个字段 | 非正常结果，包含对应字段及原因；不能出现 completed。 | 每个缺失条件都有显式拒绝/失败标志。 | **D-03**：Pydantic 可能在 IE.evaluate 之前拒绝；需确定责任。 |
| **`IE8-T04`** | 错误类型/版本/未知字段拒绝 | F-BAD-02：每次只改一个字段为错误类型、schema_version=2.0、添加 unknown field | 每个错误产生原因明确的非正常处理结果。 | 参数化变异均能确定为失败且不正常完成。 | 允许字段/版本以最终合同为准；D-03。 |
| **`IE8-T05`** | 畸形 JSON 或重复键在入口被正确识别 | F-BAD-03：无效 JSON 字符串、重复 JSON key | 不会被当作已验证的合法 report；输出可追踪错误原因。 | 入口测试确实覆盖原始字节/JSON 边界。 | **D-03**：当前 evaluate(record: IEReportRecord) 不接收原始 JSON；需 Integration 共同测试。 |
| **`IE8-T06`** | 不一致的 section 引用与重复关联不得误收 | F-BAD-04：`section.value` 不存在于 raw_body 相应行；ID 与 snapshot 冲突 | 依已确认合同拒绝对应非法记录或标记非正常 outcome，说明原因。 | 已批准的每种违规均有可见原因。 | source_mismatch/correlation_conflict 的检测归属和历史状态需确认。 |

**本需求结束自检：** 每个 Test ID 都追溯本需求；至少一个正向/边界或负向场景（适用时）；Expected Result 不超出原 Requirement 的 Pass Criteria；不能执行的标记依赖而非假装已通过。

### IE9 — No Cross-Report Reporter Record

> **v3 审核决定：** `IE9-T01` 与 `IE9-T02` 均为 P0。必须运行**多报告**情形，同时审查实际 IE 输出、内存状态、日志、缓存与持久化记录；synthetic reporter 映射只存于隔离 harness。

- **原文 Method：** Inspection; Test
- **原文 Verification（中文忠实概括）：** 多次提交报告，包括相同 reporter 的多个报告；检查 IE 输出和所有存储记录。
- **原文 Pass（中文忠实概括）：** 无 IE 输出或储存记录把同一 reporter 与多次提交关联。
- **审核重点：** 只靠模型 schema 没有 reporter 字段不足以证明 IE9；运行后的实际记录也需审查。

| Test ID | 测试目的 | 输入 / 测试场景 | Expected Result（需求层面） | Pass Condition | 依赖 / 阻塞 |
|---|---|---|---|---|---|
| **`IE9-T01`** **[P0]** | 同一 reporter 多份报告不产生关联 | F-PRIV-01：多个 snapshots；合成 reporter→report 对照只在隔离 test harness 中持有，不进入 IE 的接口 payload | IE 输出、内部状态和存储未创建 reporter→多份 submission 关联；不能以“输入没有 reporter 字段”单独证明合规。 | 测试的所有输出/状态检查都未发现关联。 | 测试标识仅保存在隔离 fixture；不要把真实身份数据带进产品。 |
| **`IE9-T02`** **[P0]** | 持久存储/日志/缓存不包含跨报告身份索引 | F-PRIV-02：多份不同 report/snapshot 的输出与运行记录（不向 IE 新增 reporter 字段） | 查阅 IE 产生的记录、日志、缓存与落盘文件；没有跨报告 reporter key 或关联表。 | 自动搜索与人工 Inspection 均没有发现禁止的记录。 | 必须先列出实际存在的日志/缓存/存储位置。 |
| **`IE9-T03`** | 重试、批量评估也不形成关联 | F-PRIV-03：连续重试与多报告批处理 | IE 可以跟踪每次 request/snapshot，但不能形成 reporter 维度历史档案。 | 多轮运行后的输出与存储审核仍合规。 | 如存在第三方 telemetry，需明确是否属于 IE 责任边界。 |

**本需求结束自检：** 每个 Test ID 都追溯本需求；至少一个正向/边界或负向场景（适用时）；Expected Result 不超出原 Requirement 的 Pass Criteria；不能执行的标记依赖而非假装已通过。

### IE10 — Historical-Evaluation Comparability

- **原文 Method：** Test; Analysis
- **原文 Verification（中文忠实概括）：** 在 E10 历史集上运行并执行批准的 reference-unit matching procedure。
- **原文 Pass（中文忠实概括）：** 每个可处理历史 finding 都匹配正确的人工参考单位。
- **审核重点：** IE10 验证**可比性/匹配**，不是系统准确率，也不是 claim recall。

| Test ID | 测试目的 | 输入 / 测试场景 | Expected Result（需求层面） | Pass Condition | 依赖 / 阻塞 |
|---|---|---|---|---|---|
| **`IE10-T01`** | 每个 finding 可关联人工参考单位 | F-HIST-01：含稳定 report/snapshot/criterion IDs 的标注记录 | 能确定输出 finding 对应哪个 human reference unit。 | 每个可处理历史 finding 正确匹配一个预期参考单位。 | E10/E11 中 reference-unit key 的定义待确认。 |
| **`IE10-T02`** | 多报告相同 criterion 不串号 | F-HIST-02：不同 report 具有相同 C1–C7 IDs | 匹配必须同时考虑报告身份与 criterion，不能跨报告错误合并。 | 跨报告无误匹配。 | 要确认历史报告身份 key（snapshot/report ID 等）。 |
| **`IE10-T03`** (Harness) | 缺失或重复 reference 不得静默成功 | F-HIST-MUT：刻意删除/重复 reference row | 对无法正确匹配的 finding 明确标记失败/阻塞，而不是随机配对。 | 负例引发可见 mapping error。 | E11 matching procedure 待批准。 |
| **`IE10-T04`** | 正式历史评估可完成整批 reference 匹配 | F-HIST-E10：批准的 E10 数据集 | 每个可处理历史 finding 均按批准 E11 procedure 匹配对应 reference unit，并输出可审核映射表。 | 全部要求的 reference mapping 成功且记录 analysis。 | **Blocked**：E10/E11 未批准。IE10 不验证 rating accuracy。 |

**本需求结束自检：** 每个 Test ID 都追溯本需求；至少一个正向/边界或负向场景（适用时）；Expected Result 不超出原 Requirement 的 Pass Criteria；不能执行的标记依赖而非假装已通过。

### IE11 — Result Provenance

- **原文 Method：** Inspection; Test
- **原文 Verification（中文忠实概括）：** 检查每个 completed 输出能否识别 criteria 版本和所有实际使用的外部模型版本。
- **原文 Pass（中文忠实概括）：** 所有 completed 测试结果都包含实际 criteria 版本和全部外部模型版本。
- **审核重点：** schema 上有字段 ≠ 版本真实；需要与实际运行依赖清单交叉检查。

| Test ID | 测试目的 | 输入 / 测试场景 | Expected Result（需求层面） | Pass Condition | 依赖 / 阻塞 |
|---|---|---|---|---|---|
| **`IE11-T01`** **[P0]** | completed result 包含实际 criteria 版本 | F-PROV-01：使用固定 criteria revision 的完整评估 | provenance.criteria_version 存在且指向实际使用版本；各 findings 的版本与它一致。 | 不存在缺失/虚假/不一致版本。 | 标准 E4 版本需固定。 |
| **`IE11-T02`** **[P0]** | 使用外部模型时记录所有版本 | F-PROV-02：可控 fake/recording external-model adapter | 实际调用的每个外部模型均出现在 external_models 中，并含可取得的 provider/model/version。 | 记录集合与真实调用集合一致。 | 具体 provider 版本语义需要在实现选择后定义。 |
| **`IE11-T03`** | 无外部模型时不伪造模型 | F-PROV-03：不调用外部模型的完整评估 | external_models=[]，而非猜测或填充未使用模型。 | 实际无调用，结果为空数组。 | 适用结果必须真正 completed。 |
| **`IE11-T04`** | 版本信息不可解析时不能伪装精确 | F-PROV-04：model provider 仅报告可变 alias | 保留实际可获得的标识并按已批准接口规则显式说明局限，不伪造具体模型版本。 | 审阅者可识别模型身份及版本追溯的限制。 | 草稿拟议 warning=model_version_unresolved，需与双方合同确认。 |

**本需求结束自检：** 每个 Test ID 都追溯本需求；至少一个正向/边界或负向场景（适用时）；Expected Result 不超出原 Requirement 的 Pass Criteria；不能执行的标记依赖而非假装已通过。

### 4.1 跨团队审核时对 Test Oracle 的特别注意

- **IE1**：C1–C7 评分具体是否与人工标签一致，属于系统评估/其他相关 requirement，**不能变成 IE1-T01 的额外 Pass 条件**；IE1 只需要每项恰好一个、版本正确的 finding。
- **IE3**：`M` 与 `U` 属于评估已经作出结论时的 rating；`unevaluated` 是不能作出结论。`dependency_unavailable` 等情形需要可控执行条件（fault injection）。
- **IE4**：数学边界 0.79 的测试应使用**100/79** 或直接比较数值。若 reference claims 只有 5 条，不可能得到 0.79；这些仅证明指标计算与比较函数，不证明实际 recall。
- **IE6 vs IE7**：IE6 只检查 findings 的 handoff；IE7 只负责 IE 向 Integration **提供** claim 与必要上下文，Integration 真正转交 CI 的 exactly-once 是**双方共同测试**。
- **IE8**：合法输入对照（T01、T02）辅助测试非法输入拒绝，但**不能只凭它们宣称 IE8 已通过**；真实非法输入必须确实经过约定的入口，D-03 待决定。
- **IE9**：不能在接口里新增 `reporter_id` 只为了跑测试；用外部 harness 的合成映射加输出/缓存/日志/代码 inspection，确认没有跨报告作者档案。

## 5. 特别需要双方确认的接口和数据决定

| ID / 主题 | 对测试的影响 | 处理原则 |
|---|---|---|
| D-01 — `body_source` | IE 合同草稿聚焦 initial，Integration sample/prototype 为 current | Current 样例可先用于**结构合同**测试；正式范围由双方明确；如采用 current，记录限制与 warning。 |
| D-02 — GitHub metadata nullable | Integration 的 paste/upload 允许 repository、issue_number、issue_url、时间字段为 null，IE 草稿要求一部分字段必须非空 | 测试不能同时断言两个冲突定义；先以 `Provisional` 标记。 |
| D-03 — invalid input 边界 | Pydantic IEReportRecord 可能在 `evaluate()` 之前拒绝输入 | 确定拒绝发生的层、返回何种可观察错误，再批准 IE8 的负例 oracle。 |
| OI-7 — Integration–CI | IE7 下游字段和 exactly-once 的最终定义 | 接口文件获双 owner 批准前，待确认项标记 `Blocked / Contract pending`。 |
| OI-8 — claim ID 唯一性 | IE5-T01 的 uniqueness scope | 草稿采用每响应内唯一、`(request_id, claim_id)` 关联；批准前不可擅自扩大范围。 |
| E10/E11 — 历史数据与匹配规则 | IE4 的真实 80% recall，IE10 的 mapping，IE2 的 Inspection sample | 先准备测试设计；没有 approved materials 不做正式 Pass 结论。 |
| E4 — 质量标准版本 | IE1、IE11 需要比对已发布标准版本 | 当前已知 C1–C7；测试实际应使用本次运行的**版本化**列表，不能静态依赖过期文件。 |

## 6. 修订后的团队动作（不写代码）

1. **两人共同（当前）：** 审查 Eligibility、starter 数据目录、P0 **18 项候选**；批准前不称为 baselined / frozen，不填未经人工确认的评分或 claim gold。
2. **Lurui：** cross-review IE1、IE3、IE4、IE5 的 expected behavior；对 P0 的结构性测试先完成 oracle，IE4 正式测试标 `Blocked (E10/E11)`；不要把 recall calculator 自测误报成 recall 达标。
3. **Julian：** cross-review IE2、IE6–IE11；确认 Integration PR/基线和 D-01/D-02/D-03；IE7 的下游协议 OI-7、IE8 的拒绝层不决时仍要保留 Blocked。
4. **双人交叉签字：** 在 `test_cases.csv` 或本 MD 标注 `reviewer` / `design_status`；需要人工 oracle 的时候独立标注并记录分歧，**不是**简单接受 `04_OUTPUT_SAMPLE.json` 的所有 rating 作为 gold。
5. **RED 准入：** 对 **单个**已经审核、fixture 可复现、依赖已解除的 P0 Case 开始 Red–Green–Refactor；其余继续设计和验证，不因 IE4/E10 阻断所有开发。
6. **正式 Verification：** 运行实际 IE + Integration，产出 commit、test command、actual/expected、Inspection/Analysis 证据。各条 requirements 的最终 Pass 必须严格按原要求，不能以“Gate 2 演示跑通”替代。

### 每个 Test Case 的审核登记模板

```text
Test ID: IE8-T03
Requirement: IE8
Method: Test (interface)
Priority: P0
Test type: Interface / Joint Test
Fixture: F-BAD-01 / missing required field
Fixture eligibility: Pending Review
Expected observable behavior: explicit non-normal result + reason
Pass condition: error reported; never completed
Oracle basis: original IE8 + approved interface clause (pending)
Reviewer / cross-reviewer: Julian / Integration owner (pending)
Design status: Proposed | Reviewed | Approved | Blocked
Execution status: Not Run | Pass | Fail | Blocked
Blocker(s): D-03 — pre-evaluate Pydantic validation ownership
Evidence (after execution): commit / command / fixture / actual result
```

### 6.1 本轮 Review 的 4 项修改及状态

| Review change | 修改后的位置 | 当前状态 |
|---|---|---|
| IE6: P0 使用真实 IE 输出 | IE6-T03 P0；IE6-T01 P1 smoke | 设计已改；实际 IE handoff 未运行；接口合同待批准 |
| IE9: multi-report + records | IE9-T01、IE9-T02 均 P0 | 设计已改；synthetic privacy fixture 和实际 inspection 待准备 |
| IE1: pinned criteria list | IE1-T01 | 动态集合/数量预期已定义；E4 pinned revision 待固定 |
| IE5: exact Unicode substring | IE5-T02 | 测试 oracle 已明确；如批准合同更改 normalization，需重新审核 |

### 6.2 Starter 数据目录（供 Review 与测试准备）

- `test-data/report_catalog.csv`：初始仅有**合成示例记录**，不可当 E10 真实历史集。
- `test-data/gold_criteria.csv`、`gold_claims.csv`、`gold_claim_summary.csv`：**仅表头**；无任何人工 rating/claim gold。
- `test-data/test_cases.csv`：48 个从本文映射导出的拟议 Test Case，包含 P0/P1 与 Review/Execution 状态。
- `test-data/test_case_fixtures.csv`：少量已知样例与待创建/待确认的 fixture 映射。
- `test-data/verification_runs.csv`：仅表头；未发生任何正式测试执行。
- `test-data/fixtures/`：Meshaal 的原始 input/output sample 副本与两份明确标记的派生 synthetic fixture（free-form / 缺少 raw_body）。

## 7. 自检 Gate：何时允许某个 Test Case 从 Test Design 进入 TDD RED？

- [ ] 对应 Requirement 的原文和 Pass 已核实，且未新增不属于该 requirement 的指标。
- [ ] 当前 Test Case 的输入条件/fixture 已固定且可复现。
- [ ] Expected Result 与 Pass Condition 明确，可由人工或机器判定。
- [ ] 所依赖的接口规则已经确认；若未确认，只允许做不依赖该决定的独立测试。
- [ ] Julian 与 Lurui 已完成对应 case 的 cross-review。
- [ ] 双方使用同一明确的 code baseline commit，并约定测试放置位置。

**至此才开始编写 RED test。不要等 IE4/E10 或 48 个案例全部批准才允许单项 P0 开发。**

**本 v3 文件只是团队审阅稿：48 个 Proposed Test Cases（18 个 P0 candidate）；0 个正式执行；没有任何已批准的人工语义金标准或正式 E10/E11 数据集。**

`test-data/` starter 中已包含有限的**合成结构示例与空 CSV**，不等于老师所要求的正式历史 bug-report database 已完成。团队签字之后才可另发 `Test Design Baseline v1 / Cross-reviewed / Approved for P0 RED / Not Yet Executed`，并只批准已具备 fixture 和 oracle 的 test cases。

