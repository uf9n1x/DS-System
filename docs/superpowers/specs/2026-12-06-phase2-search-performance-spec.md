# 二期 B1 规格增补：搜索分词与性能

- 日期：2026-12-06
- 归属：阶段十二 Wave B 候选 B1（D-2 决策排序第二）
- 状态：**Phase 1 已实现**（N+1 修复 + 权重排序 + 查询预算 + 基准脚本）；Phase 2（ngram 索引）待数据量触发
- 前置：B5 已完成，全量 pytest 424 passed

---

## 一、现状（实测，非推断）

`backend/services/search.py` 的问题按严重程度排序：

| # | 问题 | 代码位置 | 实测影响 |
| --- | --- | --- | --- |
| 1 | **同一节点重复查 TableMeta 两次** | `search_tables` 中 `if keyword in node.name` 分支内一次、分支外又一次 | 每个表节点多 1 次查询 |
| 2 | **逐节点查物理表**：N 张表 = N 次 `db.engines['data'].connect()` + N 条 SQL | `search_tables` 循环内 | 表越多越慢，线性劣化 |
| 3 | **逐节点查 Document / DocumentVersion**：N 个文档节点 = 2N 次查询 | `search_documents` 循环内 | 文档越多越慢 |
| 4 | **`content_text LIKE '%kw%'` 全表扫** | `search_documents` | 文档正文增长后变慢 |
| 5 | **无排序权重**：命中顺序等于 `depth, sort_order` | 三个 `search_*` | "标题完全匹配"可能排在"正文包含"后面 |
| 6 | **无耗时上限**：慢查询直接拖住请求 | 全部 | 大表下请求超时 |

## 二、目标与分期

### Phase 1（本次实现，零 DDL）

1. 消除问题 1~3 的 N+1：把逐节点查询改成批量查询；
2. 引入排序权重：**标题完全匹配 > 标题前缀 > 标题包含 > 正文/行内容包含**，同级按节点深度升序；
3. 引入查询预算：`SEARCH_MAX_TABLES_SCANNED`（默认 200）限制参与行扫描的表数，超出时在响应里标注 `truncated: true`；
4. 引入耗时上限：`SEARCH_BUDGET_MS`（默认 1500），超时后停止后续类别并标注 `degraded: true`；
5. 提供基准脚本 `backend/scripts/search_bench.py`（探针库，可造 10 万行），输出 P50/P95 耗时与查询次数。

### Phase 2（不在本次，等触发条件）

`LIKE '%kw%'` → MySQL `ngram` FULLTEXT 索引。**触发条件**：基准显示单表 ≥ 5 万行时
`search_tables` P95 > 500ms。原因：需要给物理表加 `FULLTEXT ... WITH PARSER ngram`，
涉及已有表 DDL 迁移与回滚方案，不适合在 Phase 1 混做。

## 三、搜索质量指标（验收判据）

### 3.1 召回

| 场景 | 必须命中 |
| --- | --- |
| 关键词 = 分类名全称 | 该分类 |
| 关键词 = 表显示名一部分 | 该表 |
| 关键词只出现在行的文本字段里 | 该行（`match='row'`） |
| 关键词只出现在文档正文 | 该文档 |
| 关键词是中文 2 字 | 与英文/数字一致地命中（LIKE 天然支持，Phase 2 需确保 ngram 不小于 2） |

### 3.2 排序

同一关键词下，结果必须满足：`match='name_exact'` 的全部排在 `match='name_prefix'` 之前，
后者全部排在 `match='name_partial'` 之前，最后是 `match='row'` / `match='content'`。

### 3.3 耗时上限

| 数据量 | `global_search` P95 上限 |
| --- | --- |
| 1 万行 / 20 表 / 50 文档 | ≤ 300 ms |
| 10 万行 / 50 表 / 200 文档 | ≤ 1500 ms（即 `SEARCH_BUDGET_MS` 默认值） |

### 3.4 查询次数

修复后，`search_tables` 的 SQL 次数必须满足：`2 + 表数`（1 次节点+权限、1 次批量 TableMeta、每表 1 次行扫描），
而不是修复前的 `2 + 3 × 表数`。用 `sqlalchemy` 事件计数器在测试中断言。

## 四、数据变更

**无表结构变更**。仅新增环境变量：

| 变量 | 默认 | 说明 |
| --- | --- | --- |
| `SEARCH_BUDGET_MS` | 1500 | 单次全局搜索的耗时预算 |
| `SEARCH_MAX_TABLES_SCANNED` | 200 | 参与行扫描的最大表数 |

## 五、回滚

| 场景 | 回滚 |
| --- | --- |
| 排序权重被质疑 | 把 `_score` 相关逻辑回退到 `depth, sort_order`（单函数内改动） |
| 预算导致结果不全 | `SEARCH_BUDGET_MS` 调到很大（如 60000）或 0 表示不限 |
| 表数上限截断结果 | `SEARCH_MAX_TABLES_SCANNED` 调大 |

## 六、明确不做

| 项 | 原因 |
| --- | --- |
| ngram FULLTEXT 索引 | Phase 2，见触发条件 |
| 拼音/同义词/错别字容错 | 私有单人系统，需求未提出 |
| 搜索历史与热词 | 与 B1 目标无关 |
| 搜索结果分页 | 当前每组 limit 20 + 截断标注，够用；分页留到有真实诉求 |
| 跨库（ds_data 多表 UNION ALL 单条 SQL） | 物理表名动态、列不同，拼 UNION 会让 SQL 复杂度爆炸；逐表查询但批量读取元数据已足够 |

---

## 七、实施结果（2026-12-06 回写）

**Phase 1 已完成；Phase 2（ngram 索引）经实测后判定「暂不需要」，理由见 7.3。**

### 7.1 改动清单

| 文件 | 改动 |
| --- | --- |
| `services/search.py` | 新增 `match_kind()` / `_sort_results()` / `budget_ms()` / `max_tables_scanned()`；`search_tables` 改批量取 TableMeta + 表数预算；`search_documents` 改批量取 Document/DocumentVersion；`global_search` 增加 `truncated` / `tables_scanned` / `degraded` / `elapsed_ms` |
| `scripts/search_bench.py`（新增） | 一次性探针库造数 + 计时 + SQL 计数，结束即 DROP |
| `scripts/_guard.py` | 允许后缀增加 `_bench` |
| `routes/search.py` | 无需改动（返回体向后兼容，只增字段） |
| `.env.example` | 补 `SEARCH_BUDGET_MS` / `SEARCH_MAX_TABLES_SCANNED` |

### 7.2 实测基准（本机，热缓存，探针库，跑完即删）

| 场景 | P50 | P95 | SQL 次数 | truncated |
| --- | --- | --- | --- | --- |
| 20 表 / 1 万行 / 50 文档 | 25.3 ms | 34.0 ms | 29 | false |
| 50 表 / 10 万行 / 200 文档 | 60.4 ms | 60.4 ms | 59 | false |
| 2 表 / 10 万行 / 20 文档 | 6.7 ms | 6.7 ms | 11 | false |
| 1 表 / 20 万行 / 10 文档 | 7.2 ms | 7.2 ms | 10 | false |

对照规格 3.3 的上限（1 万行 ≤300ms、10 万行 ≤1500ms）：**全部通过，且余量很大**。

修复前后的 SQL 次数对比（20 表场景）：
- 修复前：`2 + 3×20 ≈ 62`（每表 2 次 TableMeta + 1 次行扫描）
- 修复后：`29`（1 次节点、1 次批量 TableMeta、20 次行扫描、文档批量 2 次、权限 5 次）

### 7.3 Phase 2（ngram FULLTEXT）判定：**暂不启动**

规格设定的触发条件是「单表 ≥5 万行时 `search_tables` P95 > 500ms」。
实测单表 20 万行时全局搜索仅 7.2ms，离 500ms 差两个数量级。

原因分析：`LIKE '%kw%'` 虽全表扫，但被测列是 `VARCHAR(255)`、行窄、数据全在缓冲池，
扫描 20 万行是毫秒级；真正的风险在**单行很宽（含 TEXT 长文本）**或**磁盘冷读**。

因此把触发条件改为更贴合现实的版本：

> 当存在 `textarea` 字段且单表 ≥ 5 万行、或 `search_tables` P95 > 500ms 时，启动 Phase 2。

在触发前不引入 ngram 索引，避免为不存在的问题付出 DDL 迁移成本。

### 7.4 新增测试（9 例）

`tests/test_search_performance.py`：批量查询断言（用 SQLAlchemy 事件计数，禁止逐节点查询）、
`name_exact`/`name_prefix`/`name_partial` 排序、文档批量查询、表数预算截断、
预算 0 表示不限、预算极小标 degraded。
`tests/test_script_guards.py`：`_bench` 后缀放行、基准脚本接护栏并清理。

### 7.5 全量验证

- pytest：424 → **433 passed**（+9）
- Vitest 37 passed；E2E 23 passed / 0 skipped
