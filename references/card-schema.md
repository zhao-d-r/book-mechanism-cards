# Card Schema, Micro-Components & SVG Cookbook

编写 `cards.json` 前查阅本文档，确保字段、内置样式类与内联 SVG 坐标一次写对。

---

## 1. `cards.json` 完整结构

```json
{
  "book": {
    "title": "书名（用于页脚来源与标题）",
    "title_cn": "中文展示名（可选，默认同 title）",
    "subtitle": "副标题或英文原名 · 作者（用于卡片馆侧栏）",
    "author": "完整作者名",
    "author_short": "简短作者名（如 Shankar & Husain / 于建国，保持页脚单行！）",
    "eyebrow": "左上眉标（如 AI 工程评测 · 机制卡）",
    "badge_char": "左下圆徽单字（如 评 / 学 / 思）",
    "footer_left": "左下短标（≤14字，如 AI 工程评测 · 22卡版）",
    "hub_filename": "《书名》学习卡片与阅读版.html",
    "source_index_url": "（可选）原课程/文章总目录 URL，显示在卡片馆侧栏顶部",
    "source_btn_label": "（可选）原文跳转按钮文案，默认 '📖 原课堂笔记'"
  },
  "cards": [
    {
      "id": "card00",
      "code": "00",
      "is_overview": true,
      "part": "全书导览",
      "chapter_label": "全书总览",
      "title": "十二章学习地图",
      "subtitle_en": "Overview · Optional English Subtitle",
      "source_label": "全书总览",
      "book_href": "preface.html",
      "source_url": "（可选）在线原课堂笔记/文章 URL，与 book_href 二选一",
      "video_url": "（可选）原视频 URL，在卡片馆与独立卡导航栏显示 '▶ 原视频'",
      "png_name": "第00章-全书全景总览.png",
      "thesis": "一句话副标题金句（陶土红展示，25–55 字）",
      "hero_lead": "120–170 字导语，用 <span class='hl'>高亮核心概念</span>（2–3 处即可）",
      "core_label": "核心 · 框架/公式标题（按书中整理）",
      "core_box": "<span class='k'>要点1</span>：...<br><span class='indent'>• <code>公式</code></span>",
      "example_bar": "<strong>贯穿示例：</strong>一句交代整张卡用来推演的具体真实案例。",
      "steps": [
        {
          "name": "四字短题",
          "sub": "副标 4–8 字",
          "body": "<div class='kv-list'>...</div>",
          "point": "右侧要点评注（55–90 字，升维提炼可迁移原则）",
          "point_label": "要点 1"
        }
      ],
      "pitfalls": "① 陷阱一；② 陷阱二；③ 陷阱三。（可选，建议每章末卡提供）",
      "golden_quote": "前半句铺垫，<span class='hl'>后半句陶土红点睛收束。</span>"
    }
  ]
}
```

**字段要点与单行字宽预算（防孤字折行）**：
- `book_href` 可省略（无配套原书 HTML 阅读版时卡片自动隐藏原书跳转按钮）。
- `subtitle_en`：英文书放英文副题；**中文原著留空 `""` 或仅填 ASCII/页码（如 `Ch.18 · P162–170`）**，因为 `.en-sub` 使用 Georgia 斜体，填中文会触发难看的伪斜体。
- 拆分为 A/B（或 A/B/C）卡时，`code` 写 `"05A"` / `"05B"`，`chapter_label` 写 `"第五章（上）"` / `"第五章（下）"`，`source_label` 写 `"第 5 章（上）"` / `"第 5 章（下）"`，指向同一 `book_href` 时渲染脚本会自动在该章顶部并排挂出全部卡片按钮。
- **单行字宽预算**：
  - `chapter_label + title` 合计控制在 **≤ 16 个汉字**（`32px` 宋体单行不折孤字，如 `第七章（上）` + `10 字以内短题`）；
  - `step.name` 控制在 **4–5 个汉字**（`104px` 左侧色带稳居一行），`step.sub` 控制在 **≤ 8 个汉字**；
  - `.code-mini` 每行控制在 **≤ 55 个半角字符**；在 `cards.json` 字符串中写入多行代码或引号时，务必转义为 `\n` 与 `\"`。
- 单张卡建议包含 **4–5 个 `steps`**（最多 6 个），保持最终 PNG 高度在 **2,800–3,900px**。

---

## 2. 中栏内置 HTML 微组件（禁止自定义杂乱内联样式）

在每个 `step.body` 中按内容形态灵活混搭下列微组件（切忌整张卡清一色纯文字）：

1. **键值卡片条（`.kv-list` + `.kv-item`）** — 适合拆解 2–4 条机制/步骤/对照：
   ```html
   <div class="kv-list">
     <div class="kv-item wide-key">
       <span class="kv-key">标签</span><!-- 配色可选: 默认陶土红 / blue / green / purple -->
       <span class="kv-val"><strong>粗体主词</strong>：简洁阐述 + 具体数字。</span>
     </div>
   </div>
   ```
   - 2–3 字标签用 `.kv-item`（左列 `52px`）；4–5 字标签用 `.kv-item wide-key`（左列 `68px`）。

2. **紧凑对比表（`.mini-table`）** — 适合指标选型、混淆矩阵、前后对照、实验网格：
   ```html
   <table class="mini-table">
     <thead><tr><th style="width:74px">维度</th><th>说明</th><th class="num">数值</th></tr></thead>
     <tbody>
       <tr><td class="tag-bad"><strong>重点项</strong></td><td>具体细节</td><td class="num">0.89</td></tr>
     </tbody>
   </table>
   ```
   - 单元格辅助类：`.num`（右对齐等宽数字）、`.center`、`.tag-bad`（陶土红）、`.tag-good`（苔青绿）、`.tag-blue`（靛蓝）。
   - 第一列中文宽度留足（4 字至少 `64px`，5 字 `76px`），防止两三字尴尬断行。

3. **可直抄代码 / Prompt 模板盒（`.code-mini`）** — 适合原书核心 Prompt、校验 Schema、护栏代码：
   ```html
   <div class="code-mini"><span class="ck">### Role</span>  You are ...
   <span class="cb">def check</span>(x): return <span class="cg">True</span>  <span class="cm"># 简短注释</span></div>
   ```

4. **公式条（`.formula-strip`）与补充注（`.body-note`）**：
   ```html
   <div class="formula-strip">P_o = 0.85 ｜ P_e = 0.71 → <strong>κ = 0.48</strong></div>
   <div class="body-note"><strong>关键提示：</strong>一句话补齐边界条件。</div>
   ```

---

## 3. 内联 SVG 图解规范（410px 坐标系 Cookbook）

每张卡片至少包含 **1 个**（最多 2 个）信息高密度的矢量 SVG 图解（用 `<div class="fig-wrap"><svg viewBox="0 0 410 H" width="410" height="H" ...>...</svg><div class="fig-cap">...</div></div>` 包裹），用于可视化核心循环、管线、敏感度曲线、热力图或前后对比。

### 色彩 Token（与卡片暖纸完全和谐）
- 蓝组（分析/输入/基线）：填充 `#edf1f4`、描边/字 `#2f5d7c`
- 红组（核心机制/热点/警告）：填充 `#f6eae4`、描边/字 `#b6533f`（强热格底 `#b6533f` 白字）
- 绿组（通过/输出/收敛）：填充 `#ecf2ec`、描边/字 `#3f6f52`
- 沙组（基准/终态/辅助）：填充 `#f2eee6`、描边/字 `#9b6b28`
- 主墨 `#292621`、次墨 `#464139`、灰注 `#6f685e`

### 铁律（防止 90% 的 SVG 视觉缺陷）
1. **固定逻辑宽度 `viewBox="0 0 410 H"`**（高度 `H` 依内容控制在 `46–170` 之间），确保在中栏 `~390px` 宽内清晰锐利、字号统一（框内主标题 `9–10.5px`，副字 `8–8.8px`，绝不小于 `7.4px`）。
2. **严禁在 `<svg>` 内放任何 HTML 标签**：绝不用 `<strong>`/`<em>`/`<code>`/`<br>`，加粗用 `<tspan font-weight="700" fill="...">...</tspan>`，换行用多个 `<text>`。
3. **每个 `<svg>` 使用唯一箭头 `marker id`**（如 `id="ar05a"`、`id="ar07b"`），避免在交互预览页多图冲突。
4. **线字分离法则**：
   - 返回虚线箭头放在底部 `y = H - 22`，对应说明文字放在线**下方** `y = H - 7`，绝不压在线上；
   - 垂直连线与旁注文字横向至少留出 `12px` 间距；
   - 两端圆角矩形之间留 `10–14px` 放箭头，箭头终点 `x2` 距目标框左边缘留 `2–3px` 防箭头扎进边框。

### 常用模板骨架（4 步横向闭环）
```xml
<svg viewBox="0 0 410 74" width="410" height="74" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <marker id="arX" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="5.5" markerHeight="5.5" orient="auto">
      <path d="M0,1 L7,4 L0,7 Z" fill="#2f5d7c"/>
    </marker>
  </defs>
  <rect x="4" y="6" width="90" height="36" rx="6" fill="#edf1f4" stroke="#2f5d7c" stroke-width="1.2"/>
  <text x="49" y="21" text-anchor="middle" font-size="9.2" font-weight="700" fill="#292621">1. 第一步</text>
  <text x="49" y="34" text-anchor="middle" font-size="8.2" fill="#6f685e">副说明</text>
  <line x1="94" y1="24" x2="106" y2="24" stroke="#2f5d7c" stroke-width="1.2" marker-end="url(#arX)"/>
  <!-- 后续 3 框 x=108, 212, 316；底线 y=55；文字 y=69 -->
  <path d="M361,42 L361,55 L49,55 L49,45" stroke="#b6533f" stroke-width="1.1" stroke-dasharray="3,2" fill="none" marker-end="url(#arX)"/>
  <text x="205" y="69" text-anchor="middle" font-size="8.4" fill="#b6533f">反馈循环说明文字</text>
</svg>
```
