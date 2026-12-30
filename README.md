# 声迹 Agent Kit

[English](README.en.md) · [安装与升级](INSTALL.md) · [数据与授权](SECURITY.md) · [更新记录](CHANGELOG.md)

用自己的智能体整理访谈，在声迹里回听原话、审阅草稿和归档。这个仓库提供 `shengji` 命令和四项 Agent Skills。需要一个可访问的声迹站点和有项目权限的账号。安装不会授予任何项目权限。

## 把这段话发给智能体

> 请从 https://github.com/byfire-dev/shengji-agent-kit 安装声迹 CLI 和四项 Skills，按 INSTALL.md 为当前智能体注册，核对版本和安装状态。先不要登录或上传文件。

审核期间请使用有访问权限的 GitHub 账号，并附上管理员提供的完整提交编号或声迹网页复制的指令。安装需要能打开终端、读写本机文件的智能体。完成后开启新会话。

## 试一次访谈

1. 告诉智能体「用 shengji-connect 连接我的声迹站点，列出可用项目」。提供组织指定的站点地址。请自行在浏览器核对配对标记、项目和权限。
2. 告诉智能体「用 shengji-interview 把本机的设备回访.m4a 上传到测试项目。两人对谈，整理停机前后的时间线，给每条结论标出原话和时间，并列出需复核的故障原因」。
3. 打开智能体返回的审核链接。点脚注回听，核对说话人、时间和内容。可先请智能体修订，再由本人批准归档。

| 工具 | 能做什么 |
| --- | --- |
| [shengji-connect](skills/shengji-connect/SKILL.md) | 检查站点、授权、项目、权限，断开连接 |
| [shengji-interview](skills/shengji-interview/SKILL.md) | 上传、续办、转写、分析、生成带时间引用的待审稿 |
| `shengji doctor` | 检查本机安装和站点 API 版本，探测时不发送令牌 |
| `shengji --help` | 查看命令。业务结果为 UTF-8 JSON，失败时返回非零状态 |

转写由声迹服务端完成。录音和机转稿会在项目内共享，授权的文本可能发送给智能体使用的模型。请先使用合成录音验证权限。仅安装 Markdown 文件不会安装 CLI。

## 组织记忆（需要支持 memory.proposal/1 的服务端）

先运行 `shengji memory capabilities`。已有访谈连接继续可用，不会自动获得新权限。新登录会替换当前站点的本机授权，先说明范围并由用户在浏览器确认。

- `shengji auth login --profile memory-read` 只申请已审核记忆的读取权。用 [shengji-recall](skills/shengji-recall/SKILL.md) 回顾判断、案例和变更，不提供逐字稿。
- `shengji auth login --profile memory-update` 为本人录音申请处理、草稿以及记忆读取与提案权限。用 [shengji-memory](skills/shengji-memory/SKILL.md) 从已归档录音提交提案，按[格式示例](skills/shengji-memory/references/proposal.md)操作。
- 在 Web 审核后，另一位有权成员可以运行 `shengji memory questions --project 9` 及 `shengji memory changes --project 9 --question Q901`。请用实际授权项目与编号。CLI 没有批准、删除和跨项目共享命令。

## 开发

在独立的 Python 3.11+ 环境运行 `python -m pip install .`，然后运行 `python -m unittest discover -s tests -v`。测试使用临时目录，不要求真实账号。工作流按需生成 wheel 和校验值，未配置自动发布。服务端独立维护。客户端采用 [Apache-2.0](LICENSE)。
