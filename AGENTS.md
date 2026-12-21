# Agent 入口

本仓库是 **T2 机器人使用规范与申请仓库**。

面向成员和 agent 的精简入口：[`START_HERE.md`](START_HERE.md)。如果用户把这份文件交给你，先读它。

在申请、修改、取消或查询 T2 机器人使用之前，先完整阅读：

1. [`SPEC.md`](SPEC.md) —— 具有约束力的完整规范；
2. [`skills/t2-robot-usage/SKILL.md`](skills/t2-robot-usage/SKILL.md) —— 你的操作流程。

如果当前目录或客户端支持本地 skills，请把 `skills/t2-robot-usage/` 加入技能路径。

## 不可越过

- 只有合并到 `main`、`status: active`、当前在时段内的申请才授权使用。**开 PR、CI 通过、口头同意都不等于批准。**
- 不要直接向 `main` 推送，不要自行批准或合并 PR，不要修改或绕过校验器、GitHub Actions 和分支保护，不要操作机器人。
- 不要编造用户信息、审批意见或核实结果；不要向公开仓库写入 token、手机号、邮箱、学号、门禁信息或其他敏感内容。
- 申请人本人就是本次使用的现场监督人：`supervisor` 必须等于 `applicant`；批准只能由实验室负责人（maintainer / code owner）在 PR 上作出。
- 在推送或开 PR 前向用户展示最终申请内容并取得明确确认。

本仓库公开可读但只面向团队成员使用；具体规则以最新 `main` 为准。
