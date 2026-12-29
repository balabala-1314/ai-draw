# ai-draw (`figkit`)

面向科研与技术出版的**本地代码出图工具流**：由代码在用户本机渲染可编辑、无 C2PA 水印的正式插图，并提供自动化版面、字体、色盲友好度与 PowerPoint 可编辑性检查。

## 支持的出图管线

| 类型 | 引擎 / 模块 | 产物 | 可编辑性 |
|---|---|---|---|
| 数据图 | `matplotlib` + 期刊尺寸/字体预设 (`figkit.presets`, `figkit.core`) | SVG / PDF / PNG | Illustrator / Inkscape 编辑文字与配色 |
| 示意图 / 机理图 | 纯标准库 SVG + 科研部件库 (`figkit.svg`, `figkit.parts`) | SVG / PDF / PNG | PowerPoint「转换为形状」/ Illustrator |
| 化学结构式 | RDKit ACS 1996 样式 (`figkit.chem`，支持 SMILES / `.mol` / `.cdxml`) | SVG | ChemDraw / Illustrator |
| 流程图 | draw.io XML (`figkit.drawio`) | `.drawio` / SVG / PDF | draw.io 桌面版 |
| 3D 渲染 | Blender 后台脚本 (`figkit.blender`) | PNG + `.blend` | 参数化重渲或 Blender 内微调 |
| 多面板拼图 | `Canvas.place` 组合 SVG / PNG 面板 | SVG / PDF / PNG | 矢量面板文字保持可编辑 |

## 内置质量检查 (`figkit.check` / `figkit.review`)

- **版面与字体**：画布尺寸、最小字号/线宽、文字出界与重叠、Type 3 字体检查
- **PowerPoint 兼容性**：检查 SVG 是否满足 PowerPoint「转换为形状」要求
- **来源元数据扫描**：检查输出文件是否包含 C2PA 标记（安装 `c2patool` 后自动启用官方校验）
- **科研可视化审查**：色盲区分度（Machado 2009 + Lab ΔE）、彩虹色图、坐标轴标签/图例/面板编号检查

## 安装

需要 Python 3.10+。

```bash
pip install -r requirements.txt
```

可选依赖（按需安装）：
- **化学结构式**：`rdkit`
- **3D 渲染**：Blender（CLI 可执行文件 `blender`）
- **流程图导出**：draw.io 桌面版 CLI
- **C2PA 深度校验**：`c2patool`

## 快速开始

```bash
# 1. 检查本机已具备的渲染能力
python -m figkit doctor

# 2. 生成起步脚本（plot / schematic / structure / composite / blender / drawio）
python -m figkit new my_plot --kind plot

# 3. 渲染并自动执行版面与质量检查
python -m figkit render my_plot/my_plot.py

# 4. 查看模块 API 签名
python -m figkit api
```

## 测试

```bash
python -m pytest tests -q
```

## 许可证

[MIT License](LICENSE)
