# ISSUES · 待处理问题与需求

> 在 `D:\research-hub` 或日常使用中遇到问题时，让当前会话的 LLM 直接在「待处理」下追加一条（**先记录、不顺手改 `main`**）。
> 修复时开 `fix/<简短名>` 或 `exp/<简短名>` 分支，验证通过后再合并回 `main` 并移到「已解决」。

## 待处理

<!-- 格式示例：
- [ ] **[2026-12-22] 简短标题**
  - **来源**：`research-hub/<课题名>` / 工具名
  - **现象/报错**：...
  - **复现方式**：命令或输入
  - **期望行为**：...
-->

## 已解决

- [x] **[2026-12-22] 新增机理图三段式工作流与无字生图参考模板**（已 fast-forward 合并 `exp/mechanism-workflow` → `main` `189a9f1`，并清理 worktree 与分支）
  - **来源**：`research-hub/dmp-polyurea-pdbs`（Fig1d / Fig1a 对比实验）
  - **改动**：新增 `toolbox/agents/claude-projects/skills/figkit/MECHANISM_WORKFLOW.md`，并在 `SKILL.md` 的 `Schematics` 段落挂接。
