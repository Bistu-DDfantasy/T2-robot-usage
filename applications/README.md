# 使用申请

这里存放已经合并生效的 T2 机器人使用申请，以及被取消的历史申请。

- 一条申请对应一个 YAML 文件：`applications/<年>/<月>/<申请编号>.yml`。
- 文件格式见 [`templates/application.yml`](../templates/application.yml) 和
  [`schemas/application.schema.json`](../schemas/application.schema.json)。
- 请通过 PR 提交，不要直接修改 `main`。完整流程见 [`SPEC.md`](../SPEC.md)。
- **PR 打开不等于批准。** 只有已经合并到 `main`、`status: active` 且当前时间在
  `starts_at` 与 `ends_at` 之间的申请，才授权申请人按申请内容使用对应机器人。
- 取消申请请修改原文件：把 `status` 改为 `cancelled`，填写 `cancelled_at` 和
  `cancel_reason`，再提 PR。不要直接删除文件。
- 不要在申请里写手机号、邮箱、学号、门禁信息、token 或其他敏感信息。公开仓库
  中的内容即使以后删除，也会保留在 Git 历史里。
