# employment-video-skill（就业向短视频 Skill 与 Prompt 仓库）

面向「就业事务部 · 老兔学长」抖音就业向短视频（机械 / 控制 / 自动化 / 工科校招与家长规划）的标准化 **Skill + 爆款文案 Prompt + 周度实战沉淀库**。

> **维护铁律**：本仓库只存轻文本规则、Prompt、复盘词库与版本日志（不传视频/音频大文件）。每次周四完成数据、评论、对标、销售线索复盘并讨论拍板后，直接在本仓库 `commit + push + tag`，并同步更新本机 `~/.agents/skills/employment-video-skill/`。

## 仓库结构

```text
employment-video-skill/
├── skills/employment-video-skill/      # 可直接挂载到 Agent 的标准 Skill
│   ├── SKILL.md                        # 核心规则总纲（防限流、选题、钩子、成片、迭代原则）
│   └── references/
│       ├── 01_anti-throttle-and-conversion.md
│       └── 02_opening-and-retention.md
├── prompts/                            # 可直接调用的分栏目爆款文案 Prompt
│   ├── 01_guess_salary_blindbox.md     # 猜薪资 / 开 Offer 盲盒（上下分屏）
│   ├── 02_report_truth_and_debate.md   # 高校年报真相 + 行业争议（升级控1/控4爆款公式）
│   ├── 03_splitscreen_pk.md            # 三/四分屏岗位与路线 PK
│   ├── 04_60s_campus_rules.md          # 45-60 秒校招硬规则短片
│   ├── 05_pinned_trust_story.md        # 主页置顶 3-4 分钟人设信任成交片
│   └── 06_parent_school_major_guide.md # 高校家长向专业/校招规划定稿模板（v1.2.4新增）
├── playbooks/                          # 来自真实运营数据的反哺沉淀库
│   ├── comment_pain_quotes.md          # 评论区高赞原话 & 高频查校痛点词库
│   ├── benchmark_formulas.md           # 对标账号爆款规律库（34条/25账号全量拆解+自身实测对照）
│   └── lead_scripts_and_sales_feedback.md  # 已出线索话术 & 销售反馈库（含私信实测回溯SOP）
├── tools/
│   └── jianying_bridge.py              # 剪映多轨草稿自动生成与 MCP 桥接服务（v1.2.5）
└── CHANGELOG.md                        # 周度版本迭代记录（含数据依据与下周实验计划）
```

## 更新原则

每次结合真实数据、评论原话、对标拆解与销售线索讨论定稿后，直接在本仓库 `commit + push + tag`，并同步本机 `~/.agents/skills/employment-video-skill/`。
