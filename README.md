# T2 机器人使用规范

**用之前先申请，合并批准后再上机。**

本仓库是团队 T2 机器人使用的规则入口和申请台账。仓库公开可读，但**只面向团队成员**；公开不等于开放使用。

[![validate](https://github.com/Bistu-DDfantasy/T2-robot-usage/actions/workflows/validate.yml/badge.svg)](https://github.com/Bistu-DDfantasy/T2-robot-usage/actions/workflows/validate.yml)

> **新成员，或想直接把说明交给 agent？** 从单文件入口 [`START_HERE.md`](START_HERE.md) 开始：成员能直接看懂，也包含可直接复制的提示词和 agent 执行摘要。

## 三台 T2

| 机器人编号 | 序列号（SN） |
|---|---|
| T2-228 | 02022026080058 |
| T2-231 | 02022026080061 |
| T2-235 | 02022026080065 |

登记表 [`governance/robots.yml`](governance/robots.yml) 是资产信息的准确来源。

## 怎么申请

### 让 agent 帮你写（推荐）

把下面的话发给你的 agent，并补齐你的使用信息：

```text
请阅读 https://github.com/Bistu-DDfantasy/T2-robot-usage 中的
skills/t2-robot-usage/SKILL.md 和 SPEC.md，按规范帮我申请使用 T2。
我的使用信息是：……
```

如果 agent 会自动发现本地 skills，把 [`skills/t2-robot-usage/`](skills/t2-robot-usage/) 整个目录复制或软链到它的 skills 目录（DeepSeek Harness 为 `~/.dsh/skills/t2-robot-usage`；其他 agent 见各自文档）。根目录的 [`AGENTS.md`](AGENTS.md) 也会把 agent 引到同一份 skill。

agent 会帮你检查时间冲突、生成申请文件、创建分支、运行校验并提交 PR，但**不会替你批准**。

### 自己提交

1. 从最新 `main` 创建分支：`apply/<你的GitHub用户名>/<申请编号>`。
2. 把 [`templates/application.yml`](templates/application.yml) 复制到  
   `applications/<年>/<月>/<申请编号>.yml` 并填写。
3. 运行校验，然后提交并推送，向 `main` 开 PR。

```bash
git clone https://github.com/Bistu-DDfantasy/T2-robot-usage.git
cd T2-robot-usage
git switch -c apply/<你的GitHub用户名>/<申请编号> origin/main
mkdir -p applications/2026/12
cp templates/application.yml applications/2026/12/<申请编号>.yml
# 编辑申请文件
python3 -m pip install -r requirements.txt   # 已有 PyYAML 可跳过
python3 scripts/validate.py
git add applications/2026/12/<申请编号>.yml
git commit -m "apply: <申请编号>"
git push -u origin HEAD
```

没有仓库写权限的成员可以先 fork，在 fork 里创建同名分支，再向本仓库 `main` 提 PR。

## 什么才算批准

申请必须同时满足：

1. GitHub Actions 的 `validate` 检查通过；
2. 实验室负责人（maintainer / code owner）在 PR 中审核并 **Approve**；
3. 实验室负责人把 PR **合并进 `main`**；
4. 当前时间在申请批准的时段内，且机器人、地点、用途、程序 commit 均未超出批准内容。

**打开 PR 不等于批准，CI 变绿也不等于批准。** 合并后 PR 分支自动删除。申请内容只在 `main` 上有效；`status: cancelled` 或时段结束即失效。

| 状态 | 含义 |
|---|---|
| PR 打开、CI 通过 | 待审核，未批准，不得上机 |
| 已合并、`status: active`、当前在时段内 | 已批准，可按申请内容使用 |
| 已过 `ends_at` | 授权到期；继续使用需要先申请延长 |
| `status: cancelled` | 已取消/撤销，不再有效 |

## 谁可以申请

- **申请人（也是现场监督人）**：在 [`governance/people.yml`](governance/people.yml) 中登记为 `member` 的团队成员。本规范下，**谁申请，谁就是该次使用的现场监督人**；`supervisor` 字段必须填写自己的 GitHub 用户名，不需要另找监督人。
- **实验室负责人（maintainer）**：审批并合并团队成员的申请，维护规范与登记表，可撤销申请。初始名单中 `Worril-224` 是实验室负责人（`member` + `maintainer`）；`Bistu-DDfantasy` 是团队仓库账号（`maintainer`，用于仓库技术维护）。其他成员需要先由负责人加入 `people.yml` 并赋予 `member` 角色，才能提交申请；名单以最新 `main` 为准。

申请里**只需要填写负责的监督人一人**，而这个人就是申请人本人。不需要填写操作员、保护员、记录员；申请人根据测试风险决定现场还需要哪些协助人员、防护和清场范围。

## 申请里写什么

完整要求见 [`SPEC.md`](SPEC.md)。必填内容：

| 内容 | 字段 | 说明 |
|---|---|---|
| 申请人 | `applicant` | GitHub 用户名，必须与 PR 作者一致 |
| 机器人 | `robot` | `T2-228`、`T2-231` 或 `T2-235` |
| 使用时间 | `starts_at`、`ends_at` | ISO 8601，必须带 `+08:00`；包含布置和收尾 |
| 使用地点 | `location` | 可公开的场地名称或区域 |
| 使用用途 | `purpose` | 目标、步骤、预期动作、风险 |
| 监督人 | `supervisor` | **必须与 `applicant` 相同**：申请人本人就是本次使用的现场监督人 |
| 测试程序 | `program.repo`、`program.branch`、`program.commit` | GitHub 仓库地址、分支、**完整 40 位 commit SHA**；`program.version` 可选 |
| 固件版本 | `firmware_version` | 实机当前版本，不要猜 |
| 急停安排 | `emergency_stop` | 急停方式与执行人 |
| 安全确认 | `safety_acknowledged` | 必须为 `true` |

`commit` 才是实际授权的版本。分支只是定位信息；分支后续新增提交不会自动获得授权。纯本地仿真、不接触实体机器人及其控制链路的工作不在本规范范围内，无需申请。

## 安全底线

- **同一台机器人同一时间只允许一个程序给它发控制指令。** 开始前先停掉其他 controller / brain。
- **申请人本人（即监督人）必须在场**，知道急停方式，有权暂停或叫停。不能到场时不得开始，应取消或改期。
- **本规范不授权刷机、升级/降级固件、恢复出厂、修改 kp/kd 等安全参数或绕过保护。** 这些操作需要另行专门审批。
- 严格按批准的机器人、时段、地点、用途和 commit 执行。出现异常立即停止，不盲目重试。
- 使用结束后 24 小时内在已合并的 PR 下评论回报结果与异常。事故立即上报，不得等 24 小时。

## 目录

```text
START_HERE.md                    成员与 agent 的单文件入口（从这里开始）
README.md                        本文件：使用说明
SPEC.md                          完整规范（具有约束力）
AGENTS.md                        agent 入口
skills/t2-robot-usage/SKILL.md   给 agent 的申请 skill
governance/people.yml            人员与角色登记表
governance/robots.yml            机器人登记表
applications/                    已合并的申请
schemas/application.schema.json  申请结构定义
templates/application.yml        申请模板
scripts/validate.py              本地与 CI 共用校验器
tests/                           校验器测试
.github/workflows/validate.yml   GitHub Actions 校验
.github/pull_request_template.md PR 模板
.github/CODEOWNERS               实验室负责人（code owner）审核
```

## 维护者

- 修改规范、登记表、skill 或脚本，也走 PR；适用分支保护，需要实验室负责人（maintainer）审核。
- 校验器的自动检查覆盖格式、登记信息、作者身份、监督人等于申请人、分支命名、时间冲突和提前量。代码内容是否正确、现场是否安全仍需实验室负责人人工判断。
- 本地自测：

```bash
python3 -m pip install -r requirements.txt
python3 scripts/validate.py
python3 -m unittest discover -s tests -v
```

## 许可

[MIT](LICENSE)
