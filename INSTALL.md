# 安装声迹 CLI 和 Skills

安装目标是当前用户电脑。需要 Git、Python 3.11 或更新版本（含 venv 和 pip）、同机浏览器、可用的系统凭据管理器。服务端独立部署。桌面端需要能够运行本机命令，纯聊天网页不能直接运行此安装器。

## 1. 核对来源

使用 GitHub 账号已有的仓库访问权限。在新的空目录下克隆。若声迹页面或管理员给出了完整提交 SHA，必须检出该提交并对照 `git rev-parse HEAD`。以下 `COMMIT_SHA` 应替换为实际值。仓库仍在审核时默认分支可能只有介绍文件。

```sh
git clone https://github.com/byfire-dev/shengji-agent-kit.git
cd shengji-agent-kit
git checkout --detach COMMIT_SHA
git rev-parse HEAD
```

公开发布后也可使用审核过的发布标签并核对其提交。先检查仓库名、提交编号和安装程序。若无法确认来源，或只有未合并的默认分支，请向维护者获取版本信息。

## 2. 为当前智能体注册

在仓库根目录按目标执行一次。部分系统用 `python3` 或 `py -3` 调用 Python。

| 目标 | 命令 | 安装位置 |
| --- | --- | --- |
| [Codex](https://learn.chatgpt.com/docs/build-skills) | `python -I install.py --agent codex` | `~/.agents/skills` |
| [Claude Code](https://code.claude.com/docs/en/skills) | `python -I install.py --agent claude-code` | `~/.claude/skills` |
| 两者 | `python -I install.py --agent all` | 两个目录 |
| 其他支持 SKILL.md 的本机智能体 | `python -I install.py --dir "实际的技能目录"` | 由宿主指定，需自行验证发现机制 |

安装器会从当前工作副本构建独立 Python 环境，依赖从配置的 Python 包源获取。命令和 Skill 同版安装，已有的非托管文件或本地修改会阻止覆盖。安装器不会修改启动脚本、全局 PATH 或登录账号。

若终端找不到命令，PowerShell 使用 `& "$HOME\.local\bin\shengji.cmd" version`，macOS/Linux 使用 `"$HOME/.local/bin/shengji" version`。也可以把 `~/.local/bin` 加入用户 PATH。检查解析出的命令路径，避免调用其他版本。

```sh
shengji version
shengji skills list --agent codex
```

把 `--agent codex` 换成实际安装参数。四项 Skill（shengji-connect、shengji-interview、shengji-memory、shengji-recall）应为 `current`。新开智能体会话，再调用 `shengji-connect` 和 `shengji-interview`。

## 3. 连接用户指定的声迹站点

只使用用户或组织提供的 HTTPS 根地址。本机调试允许 HTTP 回环地址。示例域名需替换。

```sh
shengji config set server https://archive.example.test
shengji config show
shengji doctor --agent codex
shengji auth status
```

`SHENGJI_URL` 优先于 `~/.shengji/config.json`，未配置时仅指向本机。若生效地址与预期不同，请停止连接并核对。API v1 的匿名探测预期返回 HTTP 401 和版本头，`compatible` 为 true。探测失败先排查站点、网络、TLS 和接口版本。

用户要求连接且没有可用连接时，运行 `shengji auth login` 并保持进程运行。请用户在同机浏览器自行核对配对标记、选择项目并授权。仅上传转写可只授权基础访问。整理报告需要项目开放正文并勾选逐字稿与草稿权限。需要跨访谈对比时再申请历史权限。验证 `shengji auth status` 和 `shengji project list`。遇到 403 请核对项目权限，不能绕过。

## 4. 升级、修复与移除

- 用 `shengji upgrade --ref COMMIT_SHA --agent codex` 从上述 GitHub 仓库检出已审核的 40 位小写提交编号并重装。升级需要 GitHub 读取权限。选择原安装参数，完成后重新检查版本。
- `shengji setup` 和 `shengji skills install` 从已安装的 CLI 注册 Skill。`shengji skills update` 刷新托管内容。均支持相同目标参数。冲突时核对路径，先备份自己的修改。
- 用 `shengji auth logout` 断开当前站点。多个站点请分别操作，或到各站点撤销。用 `shengji skills uninstall --agent codex` 移除托管的 Skill。它不会清除账号、凭据或云端资料。
- 完全移除时，先断开所有站点并卸载各目标的 Skill。核对后仅移除本工具创建的 `~/.local/bin/shengji`（Windows 为 `shengji.cmd`）及 `~/.local/share/shengji-agent-kit` 下的环境。旧环境会保留到手动清理，勿删除整个共享目录。
