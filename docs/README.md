# DS-System 文档索引

## 一、先看什么

| 目标 | 文档 |
| --- | --- |
| 了解项目、快速启动 | `README.md` |
| Docker 一键部署 | `deploy/docker/README.md` |
| 部署到 Windows | `deploy/windows.md` |
| 部署到 Linux | `deploy/linux.md` |
| 内网断网部署 | `deploy/README.md` 的「内网断网部署总览」及各手册离线章节 |
| 给客户讲解 / 现场演示 | `docs/guides/DS-System-客户讲解.md` |
| 查规格与边界 | `docs/superpowers/specs/` |
| 查分阶段实施与验收 | `docs/superpowers/plans/` |
| 查缺陷复盘与验收证据 | `docs/superpowers/reviews/` |

## 二、目录说明

```text
docs/
├── guides/                  # 面向客户/使用者的讲解与操作材料
└── superpowers/
    ├── specs/               # 需求规格：功能、交互、视觉、验收判据
    ├── plans/               # 分阶段实施计划与任务复选框
    └── reviews/             # Review、事故复盘、验收证据
```

## 三、规格（specs）

规格描述“为什么做、做成什么样、如何验收”，优先于计划文档。

- `2026-12-02-ds-system-knowledge-base-design.md`：总体设计
- `2026-12-06-phase2-document-preview-spec.md`：文档预览
- `2026-12-06-phase2-notification-read-at-spec.md`：通知已读
- `2026-12-06-phase2-ops-readiness-spec.md`：运维就绪
- `2026-12-06-phase2-search-performance-spec.md`：搜索性能
- `2026-12-07-phase13-spec-gap-closure.md`：一期规格欠账
- `2026-12-07-phase14-ux-and-export-fixes.md`：体验与导出修复
- `2026-12-07-phase15-sidebar-ux.md`：侧栏交互（已由阶段十六承接）
- `2026-12-07-phase16-visual-identity.md`：Archive 视觉体系

## 四、计划（plans）

计划描述“分几个 Task、每个 Task 改什么、如何测试与提交”。
索引与阶段状态见 `docs/superpowers/plans/README.md`。

当前里程碑：

- `v0.15-phase15`：侧栏类型识别、权限降噪、键盘导航、筛选
- `v0.16-phase16`：Archive 视觉体系与全宽自适应

## 五、复盘与验收（reviews）

重点文档：

- `2026-12-06-task2-business-db-incident.md`：误删业务库事故复盘
- `2026-12-07-health-check-503-incident.md`：健康检查 503 复盘
- `2026-12-06-phase11-review.md`：阶段十一独立复核
- `2026-12-05-phase11-acceptance.md`：阶段十一验收

## 六、维护约定

- 规格与计划冲突时，以仓库根 `AGENTS.md` 为准
- 每完成一个 Task：测试通过 → 回写计划复选框 → 提交
- 每阶段验收通过后打里程碑 tag
- 文档中的命令统一使用项目根目录与 `.venv\Scripts\python.exe`（Windows）
- 不在文档中写入真实密码、密钥、客户数据
