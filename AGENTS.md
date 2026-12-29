# AGENTS.md · 多 LLM 协作规矩

1. **`main` 分支保持稳定可用**：不要直接提交到 `main`（已装 `pre-commit` 护栏）。修 bug 或试新功能先开 `fix/<名>` 或 `exp/<名>` 分支；工具正在运行优先 `git worktree`。
2. **跨区协作与 `ISSUES.md`**：接手时先看 `git branch` 和 [ISSUES.md](ISSUES.md) 中有无 `[待合并 -> 分支名]`；从 `D:\research-hub` 过来改代码时，提交到分支并在 `ISSUES.md` 记录原因、改动摘要与验证方式。
3. **小步提交、先保底**：动手前先确认 `git status`；每次只解决一个小问题，验证合并回 `main` 后删除临时分支。
4. **密钥与大产物不进 Git**：`.env`、本地配置、输出文件和缓存保持在 `.gitignore` 中。
