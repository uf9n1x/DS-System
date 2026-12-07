# DS-System 局域网资料库 设计规格

- 日期：2026-12-02
- 状态：待评审
- 范围：在现有 DS-System（Flask + Vue3）基础上改造为局域网资料库系统
- 规模：单机部署，50 人以内

## 1. 目标与边界

### 1.1 目标

建设一个局域网内 50 人以内协同使用的资料库，支持：

1. 以"分类（项目文件夹）"组织资料，分类可多级嵌套；
2. 分类下可放**资料表**和**文本文档**，二者混排；
3. 资料表可自定义字段建表，支持增删改查、批量导入、导出 Excel、附件字段；
4. 文档支持上传、下载、版本管理、在线预览、全文检索；
5. 按节点授权，管理员与被授权者可建分类、建表、传文档、再授权。

### 1.2 明确不做（YAGNI）

| 不做 | 原因 |
| --- | --- |
| 表与表之间的关联字段 | 需求方确认"没有必要"，且会让导入导出与删除语义复杂化 |
| 富文本"资料页"（wiki 类） | 需求方确认文档上传下载已够用 |
| docx 在线协同编辑（OnlyOffice/Collabora） | 部署重量与收益不匹配；改为"下载—编辑—回传" |
| WebDAV 挂载 | **需求方确认无使用场景**（2026-12-06 拍板）：无外部工具需要直连资料库。若将来出现需求，必须先出 Q3 级设计（并发写 / 鉴权 / 路径映射 / 写回语义四个决策点），不得直接编码 |
| 老式 `.doc` 格式 | 需求方明确不再使用 |
| 全文分词检索 / Elasticsearch | 50 人规模下 MySQL `LIKE` 足够 |
| 邮件、短信、企业微信通知 | 局域网内部系统，只做站内通知 |
| 多工作区 / 个人私有区 | 全局一棵共享树，靠 ACL 裁剪可见性 |
| 同一资料挂载到多个分类 | 一个节点只有一个父节点，避免权限与删除语义冲突 |
| 移动端适配（含 44px 触控区） | **需求方确认无移动端使用场景**（2026-12-06 拍板）：本系统为局域网桌面端内部知识库。仅保留"窄窗口不破版"的被动可用性修复（已有 390px 几何断言），不主动投入响应式重排与触控区优化 |

## 2. 总体架构

### 2.1 改造策略

**改造 + 局部重写**，不推倒重写。

保留：

- 登录 / JWT / 单点登录校验（`backend/routes/auth.py`、`User.jwt_token_identifier`、`app.py` 中的 `token_verification_loader`）
- 表格数据的原生 SQL CRUD、分页、搜索、CSV/Excel 导出（`backend/utils/data_utils.py`）
- 文件存储与下载骨架（`backend/utils/file.py`）

重写 / 新增：

- 权限：单表授权 `TableAccess` → 节点 ACL（继承 + 三档权限）
- 新增：统一分类树、文档实体与版本、附件实体、用户组、审计、通知、回收站
- 表结构管理：全 VARCHAR 建表 → 字段设计器（8 种类型 + 附件）
- 前端：三平级页面 → "左侧分类树 + 右侧内容区"主框架

### 2.2 技术栈

| 层 | 选型 |
| --- | --- |
| 后端 | Python 3.11、Flask 3.0、Flask-JWT-Extended、SQLAlchemy 2.x |
| 数据库 | MySQL 8.0（本机 `D:\Mytools\Web_tools\App_Databases\mysql8`） |
| 前端 | Vue 3 + Pinia + Vue Router + Tailwind CSS + Vite |
| PDF 预览 | `pdfjs-dist`（前端渲染） |
| docx 预览 | `mammoth`（前端转 HTML） |
| 文档正文抽取 | `python-docx`（docx）、`pdfplumber`（pdf）、内置读取（txt/md） |
| 生产服务器 | `waitress`（Windows 可用的 WSGI 服务器） |

### 2.3 部署形态

- 单机 Windows，waitress 托管 Flask；
- 前端 `npm run build` 产出 `frontend/dist`，由 Flask 直接托管（现有 `app.py` 已有该路由）；
- 通过 `nssm` 或任务计划注册为 Windows 服务，开机自启、崩溃自动拉起；
- 数据库沿用本机 MySQL 8.0.45。

### 2.4 数据库命名

废弃原 `webtools` / `datashare`，改为：

| 库 | 用途 |
| --- | --- |
| `ds_system` | 用户、组、节点树、ACL、审计、通知、表元数据、文档元数据、附件清单 |
| `ds_data` | 各资料表的物理数据表 |

现有两库无业务数据，可直接重建，无需迁移脚本。

## 3. 信息架构

### 3.1 统一树

全局唯一一棵树，所有内容都是节点（`nodes` 表，`node_type` 区分）：

```
重点人库                      category
├── 重点人基本资料表            table
├── 历史位置表                  table
├── 研判报告                    category
│   ├── 2025年研判.docx        document
│   └── 现场照片说明.pdf        document
└── 技战法.docx                document
```

约束：

- 最大层级 **5 层**（根分类为第 1 层）；
- 单父节点下最多 **200 个子节点**；
- 同一父节点下**分类名唯一**；**表显示名全库唯一**；**文档名允许重名**（列表标注"重名"）；
- 节点支持**拖拽移动**与**同级排序**，移动后 ACL 继承关系随新父节点重算，并同步更新整棵子树的 `path` 与 `depth`（单事务完成）。

### 3.2 节点类型

| 类型 | 说明 | 可挂子节点 |
| --- | --- | --- |
| `category` | 分类 / 项目文件夹 | 是 |
| `table` | 资料表 | 否 |
| `document` | 文本文档 | 否 |

分类页展示：子分类、资料表、文档**混排**，用图标 + 类型标签区分，支持"只看表 / 只看文档"切换。

## 4. 权限模型

### 4.1 全局角色

仅两档：`admin`、`user`。

- `admin`：全库所有节点隐式拥有 `manage`，可管理用户、组、备份、审计、回收站全部内容。
- `user`：能力完全由节点 ACL 决定。

### 4.2 节点 ACL

权限三档，强弱顺序：`view` < `edit` < `manage`。

| 权限 | 可做的事 |
| --- | --- |
| `view` | 查看节点、查看表数据、预览/下载文档、导出（导出需额外记录审计） |
| `edit` | `view` 全部 + 增删改表行、批量导入、上传新版本、重命名文档 |
| `manage` | `edit` 全部 + 建子分类、建表、删节点、移动节点、标记保密、给他人授权 |

规则：

1. **只增不减继承**：有效权限 = 祖先节点继承权限与自身直接授权的**最大值**；不提供"拒绝"规则。
2. **授权只能授出自己拥有的权限**：拥有 `manage` 者可授予 `view`/`edit`/`manage`；仅有 `edit` 者不能授权。
3. **授权对象**：用户或用户组；同一节点上个人权限与组权限取并集。
4. **管理权边界**：`manage` 只在当前节点及其子树内生效，不能越级修改父节点 ACL。
5. 节点被移动后，其有效权限按**新父链**重新计算；原父链上的授权不再生效。

### 4.3 保密节点

- 节点字段 `is_confidential`，默认 `false`，仅 `manage` 权限者可修改；
- 开启后，无 `view` 权限的用户**完全不可见**：不出现在树、搜索结果、访问申请入口；
- 判定口径（阶段十二 D-1 定稿，2026-12-06）：保密节点按**有效权限**判定，即沿用 4.2 规则 1「只增不减继承」——用户对该保密节点或其任一祖先拥有 `view` 即可见；只有整条祖先链上都没有 `view` 时，才对用户按不存在处理（404）。禁止退化为“只看该保密节点的直接授权”。
- 口径撤销条件：若将来改为“保密必须直接授权”，必须**同时**修改以下 6 处，并同步本节；不允许只改一处（阶段十一曾因两处口径不一致导致“树里可见、点开 404”）：
  1. `backend/services/acl.py:confidential_visible_ancestors`
  2. `backend/services/nodes.py:confidential_ancestor_ids`（树、`/children`、搜索共用）
  3. `backend/services/nodes.py:build_tree`
  4. `backend/services/acl_view.py:restricted_nodes`
  5. `backend/services/access_requests.py:submit_request`
  6. `backend/services/search.py:_visible_nodes`
- **口径单一入口（2026-12-06 修订）**：保密可见性只有两个判定函数 —— `confidential_visible_ancestors`（单节点，供 `assert_node_visible`）与 `confidential_ancestor_ids`（批量，供树/子节点/搜索）。两者都必须按有效权限判定，且批量版本必须接受 `user` 参数；`user=None` 的保守退化仅限无用户上下文的内部调用。
- 保密状态变更写入审计日志。

### 4.4 访问申请

- 非保密节点对无 `view` 权限用户仅暴露**名称与类型**；
- 用户可提交申请（理由必填），进入待审列表；
- 该节点的 `manage` 权限者或 `admin` 可批准/驳回；批准自动授予 `view`；
- 申请与审批结果写入审计，并通过站内通知告知。

### 4.5 用户组

- 管理员可创建组、增减成员；
- 组**不支持嵌套**；
- 组仅用于授权，不承载管理角色；
- 新用户**不强制**入组，允许游离用户。

## 5. 资料表

### 5.1 字段类型

固定 9 种，不做公式、富文本、关联字段：

| 类型 | MySQL 类型 | 说明 |
| --- | --- | --- |
| `text` 单行文本 | `VARCHAR(255)` | |
| `textarea` 多行文本 | `TEXT` | |
| `int` 整数 | `BIGINT` | |
| `decimal` 小数 | `DECIMAL(18,4)` | |
| `date` 日期 | `DATE` | |
| `datetime` 日期时间 | `DATETIME` | |
| `bool` 是否 | `TINYINT(1)` | |
| `select` 下拉选项 | `VARCHAR(64)` | 选项存于元数据 |
| `attachment` 附件 | 不建列 | 文件清单存 `attachments` 表 |

### 5.2 建表

两条路径：

1. **界面字段设计器（主路径）**：填显示名、说明，逐行添加字段（字段名、显示名、类型、必填、默认值、选项、排序）。
2. **Excel/CSV 导入建表（辅路径）**：上传后系统推断列类型，弹出预览供确认/修改，再建表。

命名规则：

- 用户只填中文**显示名**；
- 内部物理表名由系统生成：`t_` + 8 位十六进制，全库唯一，建后**固定不变**；
- 物理表位于 `ds_data` 库。

### 5.3 物理表系统列

每张资料表自动包含以下系统列，界面默认隐藏、不可编辑：

| 列 | 类型 | 说明 |
| --- | --- | --- |
| `id` | `BIGINT AUTO_INCREMENT PRIMARY KEY` | 唯一主键，不允许用户自定义 |
| `_version` | `INT NOT NULL DEFAULT 0` | 乐观锁版本号 |
| `_created_by` | `BIGINT` | 创建人用户 ID |
| `_created_at` | `DATETIME` | 创建时间 |
| `_updated_by` | `BIGINT` | 最后修改人 |
| `_updated_at` | `DATETIME` | 最后修改时间 |

### 5.4 表结构演进

| 操作 | 规则 |
| --- | --- |
| 加字段 | 随时可加；已有行取默认值或 `NULL` |
| 改字段 | 仅允许无损转换（文本→文本、整数→小数、日期→日期时间）；有损转换拒绝并提示"新建字段后迁移" |
| 删字段 | 软删除：界面隐藏、物理列保留，7 天内可恢复；彻底删除需二次确认且强制导出备份 |
| 改显示名 | 随时可改 |
| 改物理表名 | 不允许 |
| 调整字段顺序 | 仅影响显示顺序，不改物理列顺序 |

### 5.5 附件字段

- 一行的一个附件字段可挂 **0..N** 个文件；
- 文件存文件系统：`uploads/attachments/<table_meta_id>/<row_id>/<field_id>/<uuid>_<原名>`；
- 数据库只存清单（`attachments` 表），不使用 BLOB；
- 单文件上限 **100MB**，单行附件总大小在界面展示；
- 图片类在界面显示缩略图，其他类型显示文件名 + 大小；
- **删除行时附件一并物理删除**（文件 + 记录），不留孤儿文件。

### 5.6 数据操作

- 分页、排序、按字段搜索沿用现有 SQL 实现；
- 单表超过 5 万行时，列表页提示"建议增加筛选条件"（不阻断）；
- 单表 10 万行为建议上限，不做硬性拦截。

### 5.7 批量导入

- 支持 `.xlsx` / `.csv`；
- **全有或全无**：任意一行校验失败则整批回滚，不写入任何数据；
- 校验项：必填、类型、下拉选项合法性、日期格式；
- 错误报告返回行号 + 列名 + 原因，可导出为 Excel，出错单元格标红；
- 检测与表内已有数据**完全相同的行**，提示数量，由用户决定是否继续；
- 单次上限 **5000 行**，同步执行（不引入任务队列）；
- 附件字段不参与导入。

### 5.8 导出

- 导出整表，或按当前筛选/排序结果导出；
- 格式：`.xlsx`（主）与 `.csv`（辅）；
- 附件列写文件名，多值以换行分隔；
- 可选"导出含附件"，额外打包 zip（Excel + 按行分目录的附件）；
- 导出行为写入审计日志。

## 6. 文档

### 6.1 白名单

| 类别 | 扩展名 |
| --- | --- |
| 可预览文档 | `docx`、`pdf`、`txt`、`md` |
| 可预览图片 | `jpg`、`jpeg`、`png` |
| 仅下载（不预览） | `xlsx`、`csv`、`pptx`、`ppt`、`zip`、`rar`、`7z`、`tar`、`gz` |

`.doc`（老式 Word）及其余扩展名一律拒收。

说明：

- 「仅下载」类文件只提供上传、下载、版本管理与删除，**不提供在线预览**，详情页提示"该类型不支持在线预览"；
- 图片由浏览器原生渲染，详情页直接显示原图；
- `ppt`/`pptx` 不做在线渲染（不引入 OnlyOffice/Collabora），如需查看请下载；
- 压缩包不自动解压，也不做内容索引。

### 6.2 修改方式

- 主流程：**下载 → 本地编辑 → 上传新版本**；
- 文档详情页固定两个按钮：「下载并编辑」「上传新版本」；
- 上传文件名与当前版本一致时，判定为新版本，弹窗确认；
- `txt` / `md` 提供**内置编辑器**，网页内直接改并保存，同样生成新版本；
- 支持把文件拖拽到已有文档条目上，等同于上传新版本；
- 支持多选 + 拖拽批量上传；标题默认取文件名（去扩展名），可修改。

### 6.3 版本

- 每次上传生成新版本，保留**最近 10 个**，超出自动清理最旧版本的文件；
- 支持查看历史版本列表、下载任意历史版本、回滚到指定版本（回滚本身生成新版本）。

### 6.4 PDF 只读

- 可预览、可下载；
- **不可上传新版本**、不可替换正文内容；
- 不可删除单个版本；删除只能针对整个文档条目，由拥有 `manage` 权限者执行，走软删除；
- 界面不展示「上传新版本」入口，服务端同样拒绝 PDF 的新版本请求。

### 6.5 预览

| 类型 | 方案 |
| --- | --- |
| `pdf` | 前端 `pdfjs-dist` 直接渲染 |
| `docx` | 前端 `mammoth` 转 HTML 展示（不保证页眉页脚、分栏等版式） |
| `txt` / `md` | 纯文本展示 |
| `jpg` / `jpeg` / `png` | 浏览器原生显示原图 |
| `xlsx` / `csv` | 不提供在线预览，仅下载 |
| `pptx` / `ppt` / `zip` / `rar` / `7z` / `tar` / `gz` | 不提供在线预览，仅下载 |

- 预览需要 `view` 权限，预览接口同样做权限校验；
- 预览内容**不禁止选中复制**（如需保密，使用节点"保密"开关）。

### 6.6 全文检索

- 上传时抽取正文文本，存入 `document_versions.content_text`；
- 抽取方式：`docx` 用 `python-docx`、`pdf` 用 `pdfplumber`、`txt`/`md` 直接读取；图片、`xlsx`/`csv`、PPT、压缩包不抽取，标记 `skipped`；
- 抽取失败不阻断上传，记录告警并在文档详情标注"正文索引失败"；
- 抽取在请求内同步执行，大 PDF 可能增加数秒耗时。

## 7. 检索

### 7.1 覆盖范围

全局搜索一次覆盖：

- 分类名
- 表显示名
- 表内所有文本类字段（`text` / `textarea` / `select`）
- 文档标题
- 文档说明
- 文档正文（`content_text`）

### 7.2 行为

- 结果按类型分组（分类 / 资料表 / 文档）；
- 关键词高亮，展示命中位置前后 **30 字**上下文；
- 只返回当前用户有 `view` 权限的内容；
- 保密节点对无权限用户完全不参与搜索；
- 实现：MySQL `LIKE '%keyword%'`，不做分词、不做同义词。

## 8. 账号、审计、通知

### 8.1 账号

- 保留自助注册，但新账号状态为 `pending`（待审核），管理员批准后方可登录；
- 保留"同一账号只能一处登录"（`jwt_token_identifier`）；
- 密码规则：至少 8 位，同时包含字母与数字；
- 管理员可重置任意用户密码；重置后强制首次登录修改；
- 账号可**停用**（保留数据、禁止登录），不做物理删除。

### 8.2 审计

记录**写操作** + **导出/下载**：

- 登录、登出、登录失败
- 建/删/移动/重命名节点
- 建表、改表结构、删字段
- 表行增删改
- 导入、导出
- 文档上传新版本、回滚、删除
- 文档预览、下载
- 授权变更、用户组变更、访问申请与审批
- 备份触发、回收站彻底删除

每条记录：操作人、时间、对象类型、对象 ID、对象名称、动作、IP、附加信息（JSON）。

**不记录**普通"查看列表"行为，避免日志膨胀。

### 8.3 通知

- 仅站内通知：顶部小红点 + 通知列表；
- 触发场景：访问申请待审、申请被批准/驳回、被授予新权限；
- 不接邮件/短信/第三方 IM。

## 9. 回收站

### 9.1 范围

| 对象 | 删除方式 |
| --- | --- |
| 分类 | 软删除，整棵子树同批进入回收站（`delete_batch_id`） |
| 资料表 | 软删除，物理表与数据保留 |
| 文档 | 软删除，版本文件保留 |
| 表行 | **物理删除，不进回收站**（靠导出备份 + 审计兜底） |
| 附件 | 跟随所属行/文档删除 |

### 9.2 规则

- 仅 `manage` 权限者可见**自己权限范围内**的回收站条目，`admin` 可见全部；
- 保留 **30 天**，到期由定时任务物理清除；
- 恢复：按 `delete_batch_id` 整批恢复，恢复前校验父节点仍存在；
- 彻底删除：二次确认 + 输入条目名称；
- 回收站操作写入审计。

## 10. 并发与一致性

- 表行编辑使用**乐观锁**：提交时携带 `_version`；版本不一致返回 409，前端提示"该记录已被 {用户名} 于 {时间} 修改"，提供「覆盖」与「重新加载」；
- 表结构修改同样校验版本，冲突时提示重新加载；
- 编辑页面**不自动保存**，离开时提示未保存；
- 附件流程固定为**先保存行、再上传附件**，避免孤儿文件；
- 导入、批量删除使用数据库事务，失败整体回滚。

## 11. 备份与运维

- 每日凌晨 02:00 生成**一份完整备份 zip**：`ds_system` + `ds_data` 的 `mysqldump`，
  加上 `backend/uploads` 全量文件；保留 30 天，超期由每日 04:00 任务清理；
- **不单独做"每周增量备份上传目录"**：每日全量已覆盖上传目录，且比增量更强
  （增量恢复需要"全量 + 一串增量"按序重放，单份全量 zip 可独立恢复）；
- 后台提供"立即备份"按钮，生成同样结构的 zip（SQL + 上传文件）；
- 不做自动异地同步，备份文件存放于本机另一磁盘；
- 日志：`app.log` 保留 30 天，按天轮转。

## 12. 数据模型

### 12.1 `ds_system` 库

**users**

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| id | BIGINT PK | |
| username | VARCHAR(50) UNIQUE | |
| password_hash | VARCHAR(255) | |
| email | VARCHAR(100) UNIQUE NULL | |
| role | ENUM('admin','user') | |
| status | ENUM('pending','active','disabled') | |
| must_change_password | TINYINT(1) | 首次登录/重置后强制改密 |
| jwt_token_identifier | VARCHAR(64) NULL | 单点登录校验 |
| created_at / updated_at | DATETIME | |

**user_groups**

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| id | BIGINT PK | |
| name | VARCHAR(50) UNIQUE | |
| description | VARCHAR(255) NULL | |
| created_at | DATETIME | |

**user_group_members**：`id`、`group_id`、`user_id`，`(group_id, user_id)` 唯一。

**nodes**（统一树）

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| id | BIGINT PK | |
| parent_id | BIGINT NULL | 根节点为 NULL |
| node_type | ENUM('category','table','document') | |
| name | VARCHAR(255) | 显示名 |
| path | VARCHAR(512) | 物化路径，如 `/1/5/9/` |
| depth | TINYINT | 1..5 |
| sort_order | INT | 同级排序 |
| is_confidential | TINYINT(1) | 保密节点 |
| deleted_at | DATETIME NULL | 软删除时间 |
| delete_batch_id | CHAR(32) NULL | 同批删除标识 |
| created_by / updated_by | BIGINT | |
| created_at / updated_at | DATETIME | |

索引：`(parent_id, sort_order)`、`path`、`delete_batch_id`。

**node_acl**

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| id | BIGINT PK | |
| node_id | BIGINT | |
| principal_type | ENUM('user','group') | |
| principal_id | BIGINT | |
| permission | ENUM('view','edit','manage') | |
| granted_by | BIGINT | |
| created_at / updated_at | DATETIME | |

唯一索引：`(node_id, principal_type, principal_id)`。

**access_requests**

`id`、`node_id`、`user_id`、`reason`、`status ENUM('pending','approved','rejected')`、`reviewed_by`、`reviewed_at`、`created_at`。

**notifications**

`id`、`user_id`、`type`、`title`、`content`、`link`、`is_read`、`created_at`。

**audit_logs**

`id`、`user_id`、`username`、`action`、`target_type`、`target_id`、`target_name`、`detail(JSON)`、`ip`、`created_at`。

索引：`(created_at)`、`(user_id, created_at)`、`(target_type, target_id)`。

**table_meta**

`id`、`node_id`（唯一）、`physical_name`（唯一）、`description`、`row_count`、`created_at`、`updated_at`。

**table_fields**

`id`、`table_meta_id`、`name`（物理列名，`f_` + 序号）、`display_name`、`field_type`、`is_required`、`default_value`、`options(JSON)`、`sort_order`、`is_deleted`、`deleted_at`、`created_at`、`updated_at`。

说明：`attachment` 类型字段不创建物理列，仅用于界面分组与附件归属。

**documents**

`id`、`node_id`（唯一）、`description`、`current_version_id`、`created_at`、`updated_at`。

**document_versions**

`id`、`document_id`、`version_no`、`filename`、`stored_name`、`size`、`mime`、`content_text(LONGTEXT)`、`extract_status ENUM('ok','failed','skipped')`、`uploaded_by`、`created_at`。

**attachments**

`id`、`scope ENUM('row','document')`、`table_meta_id NULL`、`row_id NULL`、`field_id NULL`、`document_version_id NULL`、`filename`、`stored_name`、`size`、`mime`、`uploaded_by`、`created_at`。

### 12.2 `ds_data` 库

每张资料表一张物理表：

```sql
CREATE TABLE `t_a1b2c3d4` (
  `id` BIGINT AUTO_INCREMENT PRIMARY KEY,
  `f_1` VARCHAR(255) NULL,
  `f_2` TEXT NULL,
  `_version` INT NOT NULL DEFAULT 0,
  `_created_by` BIGINT NULL,
  `_created_at` DATETIME NULL,
  `_updated_by` BIGINT NULL,
  `_updated_at` DATETIME NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
```

## 13. 接口约定

统一前缀 `/api`，JWT 置于 `Authorization: Bearer <token>`。

### 13.1 认证与用户

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/api/auth/register` | 注册，落库为 `pending` |
| POST | `/api/auth/login` | 登录，`pending`/`disabled` 拒绝 |
| POST | `/api/auth/logout` | 登出 |
| GET | `/api/auth/me` | 当前用户 |
| POST | `/api/auth/change-password` | 修改密码 |
| GET/POST | `/api/admin/users` | 用户列表 / 创建 |
| PUT | `/api/admin/users/<id>` | 审核、停用、重置密码 |
| GET/POST/PUT/DELETE | `/api/admin/groups` | 用户组管理 |

### 13.2 节点树

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/nodes/tree` | 当前用户可见树（按 ACL 裁剪，保密节点过滤） |
| GET | `/api/nodes/<id>` | 节点详情 + 当前用户有效权限 |
| POST | `/api/nodes` | 新建分类 / 表 / 文档 |
| PUT | `/api/nodes/<id>` | 重命名、移动、排序、保密开关 |
| DELETE | `/api/nodes/<id>` | 软删除（分类整棵子树同批） |
| GET | `/api/nodes/<id>/children` | 子节点列表 |
| GET/POST/DELETE | `/api/nodes/<id>/acl` | 查看 / 新增 / 撤销授权 |
| POST | `/api/nodes/<id>/access-requests` | 申请访问 |
| GET | `/api/admin/access-requests` | 待审列表 |
| POST | `/api/admin/access-requests/<id>/review` | 批准 / 驳回 |

### 13.3 资料表

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/api/tables` | 字段设计器建表 |
| POST | `/api/tables/import` | Excel/CSV 导入建表（含类型推断预览） |
| GET | `/api/tables/<id>` | 表元数据 + 字段定义 |
| PUT | `/api/tables/<id>` | 改显示名 / 加字段 / 改字段 / 软删字段 |
| DELETE | `/api/tables/<id>` | 软删除 |
| GET | `/api/tables/<id>/rows` | 分页、排序、搜索 |
| POST | `/api/tables/<id>/rows` | 新增行 |
| PUT | `/api/tables/<id>/rows/<row_id>` | 更新行（携带 `_version`） |
| DELETE | `/api/tables/<id>/rows/<row_id>` | 删除行 |
| POST | `/api/tables/<id>/rows/import` | 向已有表导入（全有或全无） |
| GET | `/api/tables/<id>/export` | 导出 Excel / CSV，可选含附件 |
| POST | `/api/tables/<id>/rows/<row_id>/attachments` | 上传附件 |
| DELETE | `/api/tables/<id>/rows/<row_id>/attachments/<att_id>` | 删除附件 |

### 13.4 文档

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/api/documents` | 新建文档条目 + 首个版本 |
| GET | `/api/documents/<id>` | 元数据 + 版本列表 |
| PUT | `/api/documents/<id>` | 改标题 / 说明 |
| DELETE | `/api/documents/<id>` | 软删除 |
| POST | `/api/documents/<id>/versions` | 上传新版本 |
| GET | `/api/documents/<id>/versions/<vid>/download` | 下载指定版本 |
| POST | `/api/documents/<id>/versions/<vid>/rollback` | 回滚 |
| GET | `/api/documents/<id>/versions/<vid>/preview` | 预览（pdf 原文件 / docx 原文件） |
| PUT | `/api/documents/<id>/content` | txt/md 内置编辑器保存 |

### 13.5 搜索、审计、回收站、备份

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/search` | 全局搜索 |
| GET | `/api/notifications` | 通知列表 |
| POST | `/api/notifications/<id>/read` | 标记已读 |
| GET | `/api/admin/audit-logs` | 审计查询（分页 + 筛选） |
| GET | `/api/recycle-bin` | 回收站列表 |
| POST | `/api/recycle-bin/<batch_id>/restore` | 整批恢复 |
| DELETE | `/api/recycle-bin/<batch_id>` | 彻底删除 |
| POST | `/api/admin/backup` | 立即备份 |

## 14. 前端结构

### 14.1 主框架

```
AppLayout
├── TopBar          搜索框、通知铃铛、用户名菜单
├── SideTree        分类树（懒加载、拖拽、右键菜单）
└── ContentPane     节点内容区
    ├── CategoryView    子分类 + 表 + 文档混排
    ├── TableView       表数据（分页、筛选、增删改、导入导出）
    ├── DocumentView    文档详情（版本、预览、上传新版本）
    └── TableDesigner   字段设计器
```

### 14.2 主要页面

| 页面 | 说明 |
| --- | --- |
| 登录 / 注册 | 注册后提示"等待审核" |
| 主框架 | 左侧树 + 右侧内容 |
| 分类页 | 混排列表、新建/上传入口、权限入口 |
| 表数据页 | 表格、分页、搜索、行编辑抽屉、附件上传 |
| 表设计页 | 字段增删改、类型选择 |
| 文档页 | 预览区、版本列表、下载/上传新版本 |
| 授权面板 | 选人/选组、三档权限、继承说明 |
| 用户管理 | 审核、停用、重置密码、用户组 |
| 审计日志 | 筛选 + 分页 |
| 回收站 | 恢复 / 彻底删除 |

### 14.3 前端依赖新增

`pdfjs-dist`、`mammoth`。

## 15. 错误处理

| 场景 | 行为 |
| --- | --- |
| 无权限 | 403，前端显示"没有访问权限"，保密节点按不存在处理 |
| 未登录 / 令牌失效 | 401，清除本地状态并跳登录 |
| 账号待审 / 停用 | 403 + 明确提示 |
| 乐观锁冲突 | 409 + 冲突详情（谁、何时） |
| 导入校验失败 | 400 + 行级错误报告 |
| 文件类型不允许 | 400 + 白名单提示 |
| 文件超限 | 413 |
| 预览抽取失败 | 上传成功，文档页提示"正文索引失败" |
| 数据库异常 | 500，前端通用错误提示，详情写日志 |

## 16. 测试策略

### 16.1 后端

- 单元测试：ACL 有效权限计算（继承、组并集、移动后重算）、字段类型映射、导入校验、乐观锁；
- 接口测试：`pytest` + Flask test client，覆盖 13 章全部端点的主路径与权限拒绝路径；
- 数据库测试使用独立测试库 `ds_system_test` / `ds_data_test`，每个用例事务回滚。

### 16.2 前端

- 不引入 E2E 框架（规模与收益不匹配）；
- 关键交互（树拖拽、行编辑、附件上传、版本回滚）做人工验收清单。

### 16.3 验收清单

1. 管理员建三级分类，在叶子建表、传文档；
2. 授予普通用户某分类 `view`，该用户只能看到该分类及子内容；
3. 子分类额外授 `edit`，用户可在该子分类加行，但父分类不可；
4. 保密节点对无权限用户不可见、不可搜、不可申请；
5. 上传 600 行 Excel，第 301 行日期非法 → 整批不导入，报告可下载；
6. 导出含附件 → zip 内 Excel 与按行分目录的附件齐全；
7. 两人同时编辑同一行 → 后保存者收到 409 冲突提示；
8. 删除含 3 层子节点的分类 → 回收站可见，整批恢复成功；
9. docx / pdf 预览正常，txt 可在网页内编辑并生成新版本；
10. 全局搜索能命中文档正文中的关键词。

## 17. 实施顺序

1. 数据模型与权限内核：库名切换、`nodes`、`node_acl`、ACL 计算、审计、回收站基础
2. 分类树 + 表设计器 + 表 CRUD / 导入导出 / 附件
3. 文档模块：上传、版本、预览、正文抽取
4. 授权界面、用户组、申请审批、站内通知
5. 前端主框架整合 + 全局搜索
6. 部署脚本、备份、Windows 服务

## 18. 待确认

本规格评审通过后进入实施计划编写阶段。评审时请重点确认：

1. 第 12 章数据模型的字段是否够用；
2. 第 13 章接口划分是否符合预期；
3. 第 16.3 节验收清单是否覆盖真实业务场景。
