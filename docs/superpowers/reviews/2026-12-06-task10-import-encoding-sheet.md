# 缺陷修复记录：导入编码探测、公式单元格、多工作表

- 日期：2026-12-06
- 来源：Task9 交付时主动登记的 3 个遗留项，用户要求「先修」
- 级别：P2（可用性，非阻塞但会导致数据丢失或无法导入）

---

## 一、三个问题与根因

### 1. GBK 编码 CSV 无法导入

**现象**：Windows 上 Excel「另存为 CSV」默认写 GBK；导入报
`文件解析失败：'utf-8' codec can't decode byte 0xd0 in position 0`。

**根因**：`_read_frame` 用 `pd.read_csv(BytesIO(...))`，pandas 默认按 UTF-8 解码；
`_raw_headers` 用 `decode('utf-8-sig', errors='replace')`，遇到 GBK 会**静默替换成乱码**，
于是表头匹配失败，报的却是「缺少列」——错误信息完全指错方向。

### 2. xlsx 公式单元格导致整行被静默跳过

**现象**：单元格是 `=SUM(A1:A3)` 时，该行不入库，且没有任何提示。

**根因**：`read_only=True, data_only=True` 读公式单元格返回的是**缓存值**；
若文件从未被 Excel 计算保存，缓存值为空 → 该行 `dropna(how='all')` 被整行丢弃。

### 3. 多 sheet 只能读第一张且不告知

**现象**：用户在第二张 sheet 里填数据，导入后为空/只导入了第一张。

**根因**：`pd.read_excel` 未传 `sheet_name`，默认第一张；响应里也不回传读了哪张。

## 二、修复内容

| 文件 | 改动 |
| --- | --- |
| `services/table_import.py` | 新增 `_decode_csv()`（按 `utf-8-sig → utf-8 → gbk → gb18030 → big5` 依次尝试，全失败给可操作提示）；新增 `_sheet_names()` / `_pick_sheet()`（支持 `sheet` 参数，不存在时 400 并列出可用名）；新增 `_detect_formula_cells()`（对比 `data_only=False/True` 两遍读取，找出公式无缓存值的单元格）；`_read_frame()` 改为返回 `(frame, used_sheet)`；`import_rows()` 返回值增加 `sheet` |
| `routes/tables.py` | 导入与预览接口接受 `sheet` 表单字段 |
| `frontend/src/views/TableView.vue` | 导入成功 toast 带「（工作表：X）」，避免"我改的是第二张"的误解 |

## 三、关键设计取舍

1. **编码不做启发式猜测，按固定顺序尝试解码**。顺序把 `utf-8-sig` 放最前（带 BOM 的 UTF-8 若按 `utf-8` 解会残留 `\ufeff` 在首列名里）；`gbk` 在 `gb18030` 之前，因为前者更严格、命中即可判定。
2. **公式检测只报错，不尝试回填**。回填需要解析公式引擎（如 `formulas` 库），成本高且结果未必与 Excel 一致；提示用户「选择性粘贴为值」是零风险路径。
3. **公式检测独立遍历两遍**，而不是在 pandas 结果里推断——因为 `data_only=True` 的空值无法区分"真的空"与"公式无缓存值"。
4. **多 sheet 默认读第一张**（保持向后兼容），只是把"读了哪张"回传给前端并展示。
5. **`sheet` 参数只对 xlsx 生效**，CSV 传入被忽略（不报错），避免前端多传参数导致 400。

## 四、验证

| 场景 | 用例 |
| --- | --- |
| GBK CSV 可导入 | `test_import_gbk_csv_is_detected` |
| GBK 表头按 GBK 解码（不再误报缺少列） | `test_import_gbk_csv_reports_headers_correctly` |
| UTF-8 / 带 BOM 仍正常 | `test_import_utf8_csv_still_works_after_encoding_change` |
| 公式单元格 → 400 且提「公式」 | `test_import_xlsx_formula_cell_warns_instead_of_silently_skipping` |
| 多 sheet 默认第一张 + 回传 sheet 名 | `test_import_xlsx_reads_first_sheet_by_default` |
| 可指定 sheet（用行数区分真假） | `test_import_xlsx_can_select_sheet_by_name` |
| 指定不存在 sheet → 400 列出可用名 | `test_import_unknown_sheet_returns_400_with_available_names` |

**全量**:pytest **402 passed**（395 → 402，+7）；Vitest 37 passed；E2E 23 passed / 0 skipped。

> 说明：`test_import_xlsx_can_select_sheet_by_name` 最初写成"两张 sheet 各 1 行"，
> 结果读到哪张都能通过（假阳性）。已改为第一张 1 行、第二张 2 行，用 `imported` 区分。

## 五、仍存在的边界（明确不做）

| 项 | 原因 |
| --- | --- |
| 单个 CSV 内混合编码 | 现实中不存在，只做整文件单一编码判定 |
| xlsx 合并单元格 | 非首格的值为空，属 Excel 语义；未做特殊展开 |
| 公式求值 | 见取舍 2，改由用户「粘贴为值」 |
| 导入预览接口的 sheet 选择 UI | 预览接口已支持 `sheet` 参数，但前端预览未加选择器；等有真实需求再加 |
