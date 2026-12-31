# Shengji Agent Kit

[中文](README.md) · [Installation](INSTALL.md) · [Security](SECURITY.md)

Use the `shengji` CLI and four local Agent Skills to submit recordings to your own Shengji server, prepare timestamped drafts and review the source audio in a browser. You need project access, a desktop browser, Git, Python 3.11+ with venv and a supported OS credential store.

Ask your local agent to install from https://github.com/byfire-dev/shengji-agent-kit following [INSTALL.md](INSTALL.md). During review, use an authorized GitHub account and the exact commit provided by your administrator. In the checked-out repository run `python -I install.py --agent codex` or use `--agent claude-code`, `--agent all` or `--dir PATH`. Add `~/.local/bin` to PATH if needed and start a new session.

Set the trusted HTTPS origin using `shengji config set server https://archive.example.test` with your actual address. Check `shengji doctor`, then use `shengji-connect` to authorize in your own browser. Never share codes or tokens. Use `shengji-interview` to process a synthetic sample in a test project before submitting a real interview. Project members can access uploaded audio. Authorized text may reach the agent's model. Only a person reviewing in Shengji can approve a draft for the archive.

On a compatible server, check `shengji memory capabilities`. Use `shengji auth login --profile memory-read` for approved summaries with shengji-recall. For your own archived interviews, `--profile memory-update` requests interview and proposal access with shengji-memory. Each new login replaces the local connection to that site. Confirm scopes in your browser. Only a designated Web reviewer can publish.

Run `shengji auth logout` to disconnect. Removing skills alone leaves the authorization active. Licensed under [Apache-2.0](LICENSE).
