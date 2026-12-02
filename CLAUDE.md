# CLAUDE.md

@AGENTS.md

五板多参数监护仪工程样机。**项目已结项冻结**：main `26a5329`，标签 `closeout/20261201`，验收报告待负责人签认。

我（Claude）是 PI / 审查员，只在 VPS 上做离线工作，不碰实板。构建、刷写、部署和现场测试由算力机上的 Codex CLI 执行：我写卡、下指令，Codex 交回执，我审计。

**新会话先读 `CLAUDE-KNOWLEDGE.md`**（同目录，约 95% 的项目知识：现状、角色、规则、硬件、算法、CANopen、网关、云端、构建、验收、问题、决策、时间线、文档索引）。读完再按需打开 `docs/handbook/` 的对应篇目，不要从头通读手册。进度看 `PROGRESS.md`。

要点（详见知识库 §3）：
- 刷写、sector3、选项字节、ESP 固件、云配置、回滚、推送、建 PR、合并，每项都要负责人当次授权；
- 对外文档用功能名称，不用 A–E、Rxx 和“待补”；
- `cloud/backend/app/main.py` 和 node-a 的许多文件是 CRLF，编辑前先查换行；
- 工作区 `gateway/` 显示的删除状态保持不动，查看源码用 `git show HEAD:gateway/...`；
- 分析脚本用 `/home/claudedev/workspaces/mmpm-review/.venv/bin/python3 -s -E`；Node 在 `~/.local/bin`。

最近完成：R136 项目书修订（2026-12-02），审计 PASS，在分支 `codex/project-book-engineer-review-20261202` @5659cb1，未合并；R137 手册更正在 `codex/handbook-sy8120-fix-20261202` @767b20f，未合并。
