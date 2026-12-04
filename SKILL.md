---
name: book-mechanism-cards
description: >-
  将书籍、电子书（EPUB/PDF/HTML/Markdown）、长文、博客（Blog/公众号/专栏/网页链接）、论文或技术文档提炼为《学习观》风格的高密度高清「学习卡片 / 机制卡」（1440px 高清 PNG + 交互 HTML 卡片 + 统一检索卡片馆 + 可选原书 HTML 阅读版）。内置内容密度审计与反过度压缩拆卡法则、重绘矢量 SVG 图解模板、自动化质检与逐张视觉核验。
  只要用户要求把某本书、文章、博客（blog）、论文、网页链接、文档或粘贴内容“做成学习卡片 / 知识卡片 / 重点卡片 / 书卡 / 机制卡 / 图文卡片 / 卡片版”或“turn this book/article/blog into learning cards/study cards”，无论输入是一整本书、几章内容还是单篇长文/博客，均务必触发本 skill。
  仅在用户只要纯文字总结、普通问答、完全不需要生成视觉学习卡片时才不触发。
---

# Book Mechanism Cards（书刊 · 文章 · Blog 机制学习卡工作流）

把书籍、电子书、深度文章、技术 Blog 或研究报告转化为**一卡一原子机制、可扫读、可直接抄作业**的高清学习卡片体系（720px 逻辑宽 → **1440px @2x 视网膜 PNG** + 可复制文字的独立 HTML 卡片 + 支持检索与筛选的交互式卡片总览馆 + 可选原书网页阅读版）。

> **为什么需要固定脚本与 Schema？**
> 每次从零手写 HTML/CSS 会导致视觉漂移、页脚折行、SVG 解析崩溃，且面对 5,000+ 词的大章或长文极易过度压缩，丢失原作最有价值的公式、模板与真实案例。本 skill 将**视觉系统、预检、渲染与冒烟测试固化为确定性脚本**，让模型把 100% 精力集中在**忠实精读、合理拆卡、精准提炼与清晰图解**上。

---

## 核心六步工作流

### Step 1：收集原文、拆包与密度审计（防过度压缩）

先将输入材料标准化并测算信息密度，再决定拆卡粒度：
- **本地文件/目录**（`.epub` / `.pdf` / `.html` / `.md` / `.txt`）：直接传给 `unpack_book.py`。
- **网页 / Blog URL 或用户直接粘贴的长文**：先抓取或将全文保存为 `<scratch_dir>/input.md`（或 `.html`，连同关键配图一并保存以便后续审图），再传入 `unpack_book.py`。

```bash
python3 <skill_dir>/scripts/unpack_book.py <input_path> \
  --out <scratch_dir>/unpacked \
  --assets-out <output_dir>/book/assets
```

脚本会将逐章 Markdown 写入 `<scratch_dir>/unpacked/chapters/<slug>.md`，并生成 `<scratch_dir>/unpacked/manifest.json` 及**章节密度审计表**（按等效英文词量 `eq_words = en_words + zh_chars / 1.8`、二级标题数、代码块与配图数自动给出拆卡建议）：
- **`SINGLE_CARD (1)`**（`< 3,400 eq_words`）：信息量聚焦单一机制，1 张卡刚好落在 **2,800–3,800px** 黄金阅读高度。
- **`OPTIONAL_SPLIT`**（`3,400–4,200 eq_words`）：视主题是否含两条独立方法论决定 1 卡或 A/B 两卡。
- **`SPLIT_2 (A/B)` / `SPLIT_2_OR_3 (A/B/C)`**（`≥ 4,200 eq_words`，或 `≥ 3,600` 且含 ≥2 代码块 / ≥3 配图）：**强烈建议拆为 A/B 两卡**；若同时达到 `≥ 4,500 eq_words` 且含 ≥4 张原图或 ≥2 段完整 Prompt/代码模板（或超 7,500 词），可直接拆为 **A/B/C 三卡**，避免单卡超 `4,300px` 或把核心模板与实证表压瘪。

**整书任务（≥ 5 章）的沟通建议**：将密度审计与拆卡计划简明呈现给用户，或默认采用「全书总览卡 `00` + 原子化拆卡」策略，确保单卡高度落在黄金区间。

若输入为整本 EPUB 且用户希望配套原书 HTML 阅读版，运行：
```bash
python3 <skill_dir>/scripts/build_book_html.py <epub_path> \
  --out <output_dir>/book \
  --hub-name "《书名》学习卡片与阅读版.html"
```

---

### Step 2：忠实精读原书与配图（零编造原则）

在写卡片之前，完整通读目标章节文本，并按需用 `read_file` 查看关键原书配图（如架构图、曲线图、热力图），使重绘的 SVG 忠实于原书视觉隐喻。

- **1–3 章**：直接完整读完，不跳段。
- **整本书（4+ 章）**：按篇/批次并行启动多个 `research` subagent（每个负责 2–3 章、~60–80KB 文本），要求每个 subagent 100% 忠实提取：核心论点、精确公式/阈值、贯穿案例与真实数字、可直抄的代码/Prompt 模板、4–6 个递进机制、原书配图结构、Common Pitfalls 与底句。
- **严守忠实度**：绝不杜撰书中没有的数字、案例或指标门槛；原文英文核心术语用「中文（English Term）」自然保留。

---

### Step 3：规划卡片内容并编写 `cards.json`

在动手编写 `cards.json` 之前，请先按需读取三份参考文档：
1. [references/card-schema.md](./references/card-schema.md) — `cards.json` 字段规范、内置 HTML 微组件（`.kv-list` / `.mini-table` / `.code-mini` / `.formula-strip`）与 **410px 宽内联 SVG 绘图法则**。
2. [references/writing-craft.md](./references/writing-craft.md) — 暖纸机制卡的写作工艺（如何写好 Hero 盒、为什么每卡必须有贯穿最小示例、如何让右侧「要点 N」升维而非复述、如何控制字数与高度在 2,800–3,900px）。
3. [examples/sample-card.json](./examples/sample-card.json) — 一份经实测验证的黄金样卡 JSON，直接对齐信息密度、SVG 精致度与排版节奏。

**四条高频避雷红线（写 JSON 时顺手规避）**：
1. **`<svg>` 内严禁写 HTML 标签**（`<strong>`/`<em>`/`<code>`/`<br>` 会破坏 HTML5 SVG 解析导致整图坍塌）；加粗一律用 `<tspan font-weight="700">...</tspan>`。
2. **HTML 字符串中禁用 Markdown 反引号**（`` `foo` `` 必须写成 `<code>foo</code>`）。
3. **代码或正则中的反斜杠正确转义**：JSON 中写 `\b\d{3}` 需写成 `\\b\\d{3}`，避免 `\b` 变成退格控制字符。
4. **页脚单行紧凑**：`book.footer_left` 控制在 12–16 个汉字内，`book.author_short` 使用简短姓氏/作者名，保证页脚在 720px 宽内一行呈现不折行。

---

### Step 4：自动预检、渲染 1440px PNG 与生成卡片馆

执行确定性渲染脚本：

```bash
python3 <skill_dir>/scripts/render_cards.py <scratch_dir>/cards.json \
  --out <output_dir> \
  [--book-dir <output_dir>/book]
```

脚本会自动完成：
1. 预检所有卡片的必填字段、SVG 标签合法性、残余反引号与控制字符（不通过直接报错中断）；
2. 复制标准 `card-style.css`，写入全部独立 HTML 卡片至 `<output_dir>/学习卡片-HTML/`（重拆/改名时会自动清理旧版残留卡，如需保留可加 `--keep-stale`）；
3. 调用无头 Chrome / Chromium（`720px @2x`）渲染 **1440px 高清 PNG** 至 `<output_dir>/学习卡片-PNG/`，并打印每张卡的精确像素宽高与高度/溢出预警；
4. 生成统一交互入口 HTML 卡片馆（有配套原书时默认命名 `《书名》学习卡片与阅读版.html`，纯卡片时默认 `《书名》学习卡片馆.html`；含 PNG/HTML/网格三模式、篇章筛选、全文搜索、`←/→` 翻卡）；
5. 若传入 `--book-dir`，自动在原书对应 HTML 章节顶部同步多卡跳转按钮。

---

### Step 5：自动化质量闸 + 逐张视觉质检（不可跳过）

自动化检查抓结构与溢出，肉眼审图抓 SVG 线字重叠与排版呼吸感，两者缺一不可：

1. **运行自动化质量闸**：
   ```bash
   python3 <skill_dir>/scripts/validate_cards.py <output_dir>
   ```
   确认全部 7 项检查均 `PASS`（1440px 宽、高度 1,900–4,300px、0 SVG 违规、0 溢出、单行页脚、卡片馆 0 浏览器报错）。
2. **用 `read_file` 批量目视检查生成的 PNG**（每次并行读 4–8 张）：
   - 检查每个 SVG 图表：箭头或折线是否穿过文字？图例与下方 caption 间距是否足够？文字是否被裁切？
   - 检查表格列宽：第一列是否因过窄导致 2–3 个字被拆成两行？
   - 检查单卡节奏：若某张卡超 4,200px 显拥挤，应拆分为 A/B 两卡或精炼冗余修饰词；若低于 2,100px 显单薄，补回原书具体案例、公式或正反对照表。
3. **发现瑕疵后**：修改 `cards.json`，重跑 `render_cards.py` 与 `validate_cards.py`，并再次 `read_file` 复核修改过的 PNG，直至零瑕疵。

---

### Step 6：结构化交付

向用户交付时提供可点击的 `file://` 链接：
1. 统一交互卡片馆 HTML 入口（说明支持 PNG/HTML/网格切换、搜索与翻卡）；
2. 全部 PNG 卡片的索引表（编号、篇章、PNG 链接、单卡原子主题）；
3. 若构建了原书 HTML 阅读版，提供阅读入口链接；
4. 简报自动化质检与视觉核验结果。
