# book-mechanism-cards

将书籍、电子书（EPUB / PDF / HTML / Markdown）、技术博客、课程笔记或论文转化为《学习观》风格的**高密度高清机制学习卡片**（`1440px @2x` 视网膜 PNG + 可复制文字的独立 HTML 卡片 + 支持全文检索/篇章筛选/网格切换的交互式卡片馆 + 可选原书 HTML 阅读版）。

Turn books, technical blogs, course notes, and papers into high-density, retina-crisp **Mechanism Learning Cards** (`1440px @2x` PNG + standalone HTML cards + searchable interactive Card Hub), backed by deterministic unpacking, anti-overcompression density auditing, rendering, and automated 7-point QA validation scripts.

---

## 核心特性 / Features

- **反过度压缩密度审计（`scripts/unpack_book.py`）**：自动统计等效英文词量、标题、代码与配图数量，输出拆卡建议（单卡 / A-B 两卡 / A-B-C 三卡），杜绝把万字重课硬压成单卡。
- **暖纸机制卡视觉系统（`assets/card-style.css`）**：固定 `720px` 逻辑宽（`@2x` 导出 `1440px` 高清 PNG），内置 `.kv-list`、`.mini-table`、`.code-mini`、`.formula-strip` 与 `410px` 坐标系内联矢量 SVG 图解规范。
- **确定性渲染与交互卡片馆（`scripts/render_cards.py`）**：
  - 渲染前自动静态预检（SVG 内非法 HTML 标签、残余 Markdown 反引号、控制字符、必填字段）；
  - 导出独立 HTML 卡片 + 1440px PNG + 统一交互式卡片馆（支持 PNG / HTML / 网格三视图、篇章筛选、全文实时搜索、`←/→` 键盘翻卡）；
  - 支持挂载本地原书阅读版（`book_href`）或在线原课堂笔记与原视频直达入口（`source_url` / `video_url` / `source_index_url`）。
- **7 项自动化质量闸（`scripts/validate_cards.py`）**：自动校验 1440px 宽度、舒适高度区间（`1,900–4,300px`）、0 SVG 违规、0 反引号、0 横向溢出、单行页脚、卡片馆 0 浏览器控制台报错。

---

## 安装 / Installation

将本仓库克隆到你的 Agent Skills 目录（兼容 Antigravity / Claude Code / Codex / OpenClaw 等支持 Agent Skills 规范的工具）：

```bash
git clone https://github.com/zhao-d-r/book-mechanism-cards.git ~/.agents/skills/book-mechanism-cards
```

### Python 依赖

```bash
pip install playwright beautifulsoup4 pillow
playwright install chromium
```

（若本机已安装 Google Chrome / Chromium，`render_cards.py` 与 `validate_cards.py` 会自动优先复用系统浏览器。）

---

## 目录结构 / Structure

```text
book-mechanism-cards/
├── SKILL.md                    # Agent Skill 主指令（六步工作流与质量红线）
├── assets/
│   └── card-style.css          # 暖纸机制卡标准样式表
├── references/
│   ├── card-schema.md          # cards.json 字段规范、微组件与 410px SVG Cookbook
│   └── writing-craft.md        # 写作工艺与反过度压缩拆卡指南
├── examples/
│   └── sample-card.json        # 经实测验证的黄金样卡 JSON
└── scripts/
    ├── unpack_book.py          # 原文拆包与内容密度审计
    ├── build_book_html.py      # 可选：EPUB 转配套原书 HTML 阅读版
    ├── render_cards.py         # 预检 + HTML/1440px PNG 渲染 + 交互式卡片馆生成
    └── validate_cards.py       # 7 项自动化质量闸校验
```

---

## 快速使用 / Quick Start

在支持 Skills 的 AI Agent 中直接发出指令，例如：
- 「把这本书（`.epub` / `.pdf`）做成学习卡片」
- 「把这个课程链接 / 博客文章做成高密度机制知识卡片，按信息量拆卡」

或直接用命令行测试示例样卡渲染：

```bash
python3 scripts/render_cards.py examples/sample-card.json --out ./demo-out
python3 scripts/validate_cards.py ./demo-out
```

---

## License

MIT
