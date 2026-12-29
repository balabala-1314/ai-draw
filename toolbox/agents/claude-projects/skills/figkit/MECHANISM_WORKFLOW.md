# 机理图 / 概念图工作流（先发散找构图，再精准复刻）

> 适用场景：数据图（`plot`）和标准反应式（`structure`）直接走 `figkit` 代码即可；
> 只有 **机理图、跨尺度示意图、材料构效概念图** 才建议走下面的流程。

## 核心原则

- **写代码的模型**擅长“画准、对齐、可编辑”，但直接盲画机理图时，容易退化成扁平矩形、同粗细黑线和拥挤的圆圈。
- **大模型生图**擅长“0 → 1 的美术指导”（构图、视角、光影、材质层次、景深），但**绝不能直接投稿**（化学键易错、缺少证据边界标注、位图不可编辑、可能带 C2PA/AI 图像声明问题）。
- 把二者解耦：**宽约束生图发散找构图 →（可选）紧约束收敛定细节 → Blender / SVG / RDKit 精准复刻成可编辑终稿**。

---

## 第 1 轮：宽约束发散（只给科学故事，不给框线布局）

**什么时候用**：构图还没定的时候。**不要一上来就把方位词和形状词写死**（不要写 `left/center/right`、`rounded box`、`magnifying glass`、`zoom cone`），否则生图模型只能“美颜旧草稿”，发挥不出空间叙事创意。

**关于“要不要无字”**：
- 只要最终不把 AI 原像素放进论文里，第 1 轮 **允许极简短标签**（`very minimal short labels allowed to help layout`，不写长句子或完整化学式）反而更好——模型会自己预留文字呼吸区，构图更像真正的顶刊 Fig. 1，也方便人一眼读懂各模块。
- 只有打算直接拿图做**图生图继续迭代**，或担心算力被乱码文字拖累时，才强制 `NO text, NO labels`。

### Prompt 模板 A：宽约束发散（推荐默认起步）

```text
Create ONE creative, minimalist, high-end scientific journal concept illustration
(Nature Materials / Advanced Materials style, wide horizontal ~16:9) visualizing this story:

[用 2 句话写清科学故事与物理/化学因果，不写方位词和框线布局]

Let your imagination lead the composition, perspective, scale transitions, and visual hierarchy
to tell this story in the clearest, most striking, publication-worthy way. Do NOT default to a
rigid flat multi-box grid unless you truly think it is best—feel free to use seamless perspective,
cutaway depth, floating callouts, or continuous zoom transitions.

Constraints:
- Pure clean white background (#FFFFFF)
- Restrained, harmonious scientific palette: [列出 4–5 个语义色]
- Very minimal short English labels are ALLOWED only if they naturally help the layout and clarity
  (no long sentences, no cramped paragraphs, no watermarks)
- Soft studio lighting, tactile semi-translucent 3D materials, generous breathing room.
```

---

## 第 2 轮：紧约束收敛（可选，挑中构图后定语义配色与细节）

当你从第 1 轮的 1–3 张方案里挑中了最满意的骨架（例如“落球 3D 剖面 + 无缝弹出分子放大镜”），再根据需要收紧约束（或基于选中的构图做图生图微调），锁定语义色板、层级主次和无字干净底图。

### Prompt 模板 B：紧约束收敛（锁定构图）

```text
Generate ONE high-end scientific journal mechanism illustration strictly as a clean composition
and material reference (wide horizontal aspect ratio, ~16:9).

CRITICAL: Absolutely NO text, NO letters, NO numbers, NO chemical element symbols, NO watermarks.
Pure clean white background (#FFFFFF).

Composition (locked):
[按第 1 轮挑中的构图描述每个核心视觉锚点、视角、放大关系与留白位置]

Style: Minimalist ultra-clean scientific 3D illustration, soft matte + translucent glass +
glossy ball-and-stick, bright even studio lighting, generous white breathing room,
restrained palette: [列出 4–5 个语义色].
```

---

## 第 3 步：对照参考图精准复刻（禁止混用生图原像素）

| 视觉要素 | 推荐实现工具 | 注意事项 |
|---|---|---|
| **立体基底 / 透明薄膜 / 钢球 / 刮刀 / 剖面光影** | **B 机 Blender**（`figkit.blender`，Cycles + OptiX GPU） | 先 `--draft` 或 128 samples 定相机与布光；四周留白给 SVG 标注；不要在 Blender 里写文字 |
| **微相域 / 放大引线 / 景深链条 / 渐变球棍** | **`figkit` SVG**（`svg.Canvas` / 纯 SVG 渐变） | 优先用 `<linearGradient>` / `<radialGradient>`、前后透明度分层、柔和弯曲硬段束，避免同粗细黑边圆圈堆砌 |
| **标准化学结构式 / 反应式** | **RDKit**（`figkit.chem`） | 绝不手画苯环或抄生图里的错误键角；必须来自用户确认的 SMILES / `.mol` / `.cdxml` |
| **文字、图例、`proposed` / `possible` 边界** | **`figkit` SVG** 顶层 | 保留 `<text>` 可编辑；明确区分实测（如 `XPS`）、提议（`proposed`）与推测（`possible`） |

---

## 第 4 步：自检与归档

1. **视觉与排版自检**：检查放大光束/虚线是否压到原子或文字、图例是否和主图语义 1:1 对应、最小字号 ≥ 5 pt。
2. **科学核验**：对照一手数据/文献，确认参考图里的“美化简化”（例如漏掉的 `B–B` 键或 `Si–O–B` 骨架）没有被误带进最终矢量层。
3. **合规与清理**：
   - 最终稿 **不包含** AI 生图原像素（只保留本地 Blender 渲染 + 本地矢量 SVG/PDF）；
   - B 机上的临时脚本与中间测试图（`_tmp_*`）跑完及时清理；
   - 在图文件夹的 `README.md` 记录“视觉参考来源（如有）、Blender 场景参数、哪些相互作用为 `proposed` / `possible`”。
