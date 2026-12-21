# T2 机器人使用 · 成员入口

> **先申请，实验室负责人批准并合并后，才能在批准时段内使用。申请人本人就是当次使用的现场监督人。**

写给团队成员，也写给接受成员委托的 agent。**纯本地仿真、不接触实体机器人及其控制链路的工作不需要申请。**

- 仓库：<https://github.com/Bistu-DDfantasy/T2-robot-usage>
- 完整规范（权威）：[SPEC.md](https://github.com/Bistu-DDfantasy/T2-robot-usage/blob/main/SPEC.md)
- 给 agent 的操作手册：[skills/t2-robot-usage/SKILL.md](https://github.com/Bistu-DDfantasy/T2-robot-usage/blob/main/skills/t2-robot-usage/SKILL.md)
- 申请模板：[templates/application.yml](https://github.com/Bistu-DDfantasy/T2-robot-usage/blob/main/templates/application.yml)
- 人员与角色：[governance/people.yml](https://github.com/Bistu-DDfantasy/T2-robot-usage/blob/main/governance/people.yml)
- 三台机器人：[governance/robots.yml](https://github.com/Bistu-DDfantasy/T2-robot-usage/blob/main/governance/robots.yml)（T2-228、T2-231、T2-235）

> **给成员委托的 agent：** 读完本文件后，请再取得并阅读仓库 `main` 最新的 `SPEC.md` 和 `skills/t2-robot-usage/SKILL.md`，然后按它们执行。本文件只是入口和摘要，不能替代完整规范，也不是批准凭证。**不要直接向 `main` 推送，不要自行批准或合并 PR，不要把“已提交/CI 通过”说成“已批准”。**

## 一、给成员：最短流程

1. 确认 [`governance/people.yml`](https://github.com/Bistu-DDfantasy/T2-robot-usage/blob/main/governance/people.yml) 中有你的 GitHub 用户名，并且角色包含 `member`。没有的话，先请实验室负责人把你加入名单；**只有名单里的 `member` 能申请**。
2. 把下面的提示词和你的使用信息发给 agent。
3. 核对 agent 生成的申请内容，确认后由 agent 创建分支并向 `main` 提 PR。
4. 等待 GitHub Actions 的 `validate` 检查和实验室负责人（maintainer / code owner）的审核。**只有 PR 被合并进 `main`，并且当前处于批准时段内，才能开始使用。**
5. 使用当天你本人必须在场；结束后 24 小时内在已合并的 PR 下评论回报结果。

### 可直接复制给 agent 的提示词

```text
请阅读这份 T2 机器人使用入口：
https://github.com/Bistu-DDfantasy/T2-robot-usage/blob/main/START_HERE.md

再读取仓库 main 的 SPEC.md 和 skills/t2-robot-usage/SKILL.md，按规范帮我申请使用 T2 机器人。

我的 GitHub 用户名：<你的 GitHub 用户名>
机器人：<T2-228 / T2-231 / T2-235>
使用开始时间（+08:00）：<例如 2026-12-24T14:00:00+08:00>
使用结束时间（+08:00）：<包含布置和收尾>
使用地点：<可公开的场地名称或区域>
使用用途（目标、步骤、预期动作、风险）：<...>
测试程序仓库：<https://github.com/owner/repo>
分支：<...>
commit（完整 40 位 SHA；只有分支名也可以，请 agent 解析后让我确认）：<...>
版本名（可选）：<...>
固件版本：<...>
急停安排：<急停方式和执行人>

我确认由我本人担任本次使用的现场监督人，并会在批准时段全程在场。
```

### 需要准备什么

| 内容 | 要求 |
|---|---|
| 申请人 `applicant` | 你的 GitHub 用户名，必须与 PR 作者一致，且在 `people.yml` 中具有 `member` 角色 |
| 机器人 `robot` | `T2-228`、`T2-231` 或 `T2-235` |
| 使用时间 `starts_at` / `ends_at` | 精确日期时间，必须带 `+08:00`；时间窗包含布置、启动和收尾；同一台机器人不能与已生效申请重叠；须在 PR 创建至少 24 小时后才开始 |
| 使用地点 `location` | 可公开的场地名称或区域，不写门禁密码等敏感信息 |
| 使用用途 `purpose` | 目标、主要步骤、预期动作、已知风险，不能只写“测试一下” |
| 现场监督人 `supervisor` | **必须等于 `applicant`：申请人本人就是当次使用的现场监督人**，不需要另找监督人 |
| 测试程序 `program` | GitHub 仓库 URL、分支、实际要运行的完整 40 位 commit SHA；`version`（tag 或版本名）可选，不能代替 commit |
| 固件版本 `firmware_version` | 实机当前版本，向用户核实，不要猜 |
| 急停安排 `emergency_stop` | 现场急停方式、由谁执行、异常时怎么停机 |
| 安全确认 `safety_acknowledged` | 用户明确确认后填 `true` |

## 二、必须知道的规则

- **什么算批准：** `validate` 检查通过 + 实验室负责人 Approve + PR **合并进 `main`** + 当前时间在批准时段内 + 实际机器人、地点、用途、程序 commit 与申请一致。**打开 PR 或 CI 变绿都不是批准。** 未合并的 PR 不占用时段。
- **申请人就是现场监督人：** `supervisor` 必须等于 `applicant`。申请人必须在批准时段内、机器人通电或可能运动时**全程在场**，知道急停方式并有权叫停。无法到场时不得开始，应取消或改期；若由另一位成员实际负责，应由对方作为申请人重新提交。现场需要多少协助人员、防护和清场由申请人按风险决定，申请里**不需要填写操作员、保护员、记录员**。
- **审批人：** 实验室负责人（`maintainer` / code owner）审核并合并；其他人不能批准。当前实验室负责人为 `Worril-224`；`Bistu-DDfantasy` 是团队仓库账号，仅用于仓库技术维护。名单以最新 `main` 为准。
- **实际授权的是 commit：** 分支只是定位；分支新增提交或换版本不会自动获得授权，使用前必须修改申请并重新获批。
- **时间与修改：** 使用时段不可重叠；需要延长要在原 `ends_at` 之前提 PR 并获批；取消申请把 `status` 改为 `cancelled`，填写 `cancelled_at` 和 `cancel_reason`，不要删除文件；取消后不能重新激活。
- **安全底线：** 同一台机器人同一时间只允许一个程序给它发指令；开始前停止其他 controller / brain。**本规范不授权刷机、升级/降级固件、恢复出厂、修改 kp/kd 等安全参数或绕过保护**。出现异常立即停止，不盲目重试；发生事故第一时间私下通知实验室负责人。
- **使用后回报：** 使用结束后 24 小时内在已合并的申请 PR 下评论：实际起止时间、是否按计划完成、实际机器人/commit/固件版本、异常或偏差、是否发生安全事件。没有异常写“无异常”。
- **公开仓库：** 申请内容会长期公开在 GitHub（包括历史）。**不要写手机号、私人邮箱、学号、门禁密码、token、密钥或内网凭据。** 地点只写可公开信息；事故细节先私下报告，公开记录只写脱敏摘要。

## 三、给 agent 的操作要点

1. **先读最新文档。** 以 `main` 最新的 `SPEC.md`、`skills/t2-robot-usage/SKILL.md`、`governance/` 和申请模板为准；不要凭记忆或旧副本操作。若没有本地仓库，先向用户取得仓库访问或请用户提供最新的这些文件。
2. **核实身份与资格。** 确认当前 GitHub 认证账号就是用户本人（`applicant` 必须等于 PR 作者），并在 `people.yml` 中有 `member` 角色。没有资格就停止并请实验室负责人先更新名单，不要绕过校验。
3. **收集并核实信息。** 缺什么就问用户，**不要编造**时间、用途、监督人、commit、固件版本或急停安排。`supervisor` 直接填 `applicant`，并提醒用户其本人必须全程在场。只给了分支/tag 时先解析成完整 40 位 commit SHA，再让用户确认。
4. **预检并生成申请。** 检查同一机器人在 `main` 上已生效的 active 申请有没有时间重叠；时间必须带 `+08:00`、`starts_at < ends_at`、距离 PR 创建至少 24 小时且开始时间在未来。申请编号用 `YYYYMMDD-<小写英文短标题>`（日期取 `starts_at` 的 +08:00 日期），文件放 `applications/<年>/<月>/<申请编号>.yml`，从最新 `main` 建分支 `apply/<PR作者的GitHub用户名>/<申请编号>`。按模板填写并运行：
   ```bash
   python3 scripts/validate.py
   ```
   直到输出 `OK`；失败就修申请，不要修改校验器或忽略错误。
5. **先给用户确认，再提交。** 把最终申请摘要和校验结果展示给用户，得到明确同意后才 commit、push、向 `main` 开 PR（正文用仓库 PR 模板）。只改这一条申请；普通成员不能夹带其他文件。没有 GitHub 权限时就停下，把文件和 PR 文案交给用户，不要假称已提交。
6. **不批准、不合并。** 不要 Approve、不要 merge、不要直接推 `main`、不要修改分支保护或绕过 CI。CI 失败时在同一分支追加提交修正，不要 force-push。完成后把 PR 链接和真实的 CI 状态告诉用户。
7. **如实回答状态。** PR 未合并 = 未批准；`main` 上 `status: active` 且当前在时段内 = 已批准；过了 `ends_at` = 已过期；`status: cancelled` = 已取消。使用结束后提醒用户做 24 小时回报。

完整细节、允许/拒绝场景和逐步命令必须以 [`skills/t2-robot-usage/SKILL.md`](https://github.com/Bistu-DDfantasy/T2-robot-usage/blob/main/skills/t2-robot-usage/SKILL.md) 与 [`SPEC.md`](https://github.com/Bistu-DDfantasy/T2-robot-usage/blob/main/SPEC.md) 为准。

## 四、状态速查

| 看到的情况 | 能不能上机 |
|---|---|
| PR 刚打开、CI 绿色、有人评论支持 | **不能**，仍待实验室负责人审批和合并 |
| PR 已合并、`status: active`、当前在时段内、内容一致 | **可以**，按批准内容使用 |
| 已合并但已过 `ends_at` | **不能**，已过期；延长需先重新获批 |
| `status: cancelled` | **不能**，已取消 |

有疑问时，先看 [`SPEC.md`](https://github.com/Bistu-DDfantasy/T2-robot-usage/blob/main/SPEC.md) 或联系实验室负责人；不要凭口头同意或旧消息上机。
