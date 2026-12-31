import argparse
import json
import sys

import keyring
import requests
from filelock import Timeout

from . import __version__, interviews, memory, registration
from .client import Client
from .config import Failure, configure, settings


def parse():
    root = argparse.ArgumentParser(prog="shengji", description="声迹访谈工具 · 输出 UTF-8 JSON")
    root.add_argument("--version", action="version", version=f"shengji {__version__}")
    commands = root.add_subparsers(dest="resource", required=True)
    actions = commands.add_parser("auth").add_subparsers(dest="action", required=True)
    login = actions.add_parser("login")
    login.add_argument(
        "--profile", choices=("interview", "memory-read", "memory-update"), default="interview"
    )
    login.add_argument("--no-browser", action="store_true")
    actions.add_parser("status")
    actions.add_parser("logout")
    commands.add_parser("projects").set_defaults(action="status")
    commands.add_parser("project").add_subparsers(dest="action", required=True).add_parser("list")

    commands.add_parser("version")
    config = commands.add_parser("config").add_subparsers(dest="action", required=True)
    config.add_parser("show")
    save = config.add_parser("set")
    save.add_argument("field", choices=["server"])
    save.add_argument("site")
    registration.register(commands)
    interviews.register(commands)
    memory.register(commands)
    return root.parse_args([x for x in sys.argv[1:] if x != "--json"])


def run(args):
    if args.resource == "version":
        return {"version": __version__}
    if args.resource == "config":
        return configure(args.site) if args.action == "set" else settings()
    if args.resource in ("skills", "setup", "doctor", "upgrade"):
        return registration.run(args)
    client = Client()
    if args.resource in ("auth", "projects", "project"):
        if args.action == "login":
            client.login(args.no_browser, args.profile)
        if args.action == "logout":
            return client.logout()
        return client.call("status")
    if args.resource == "memory":
        return memory.run(client, args)
    return interviews.run(client, args)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    try:
        data = run(parse())
        print(json.dumps(data, ensure_ascii=False))
    except (
        Failure,
        ValueError,
        OSError,
        Timeout,
        keyring.errors.KeyringError,
        KeyError,
        requests.RequestException,
    ) as exc:
        message = (
            str(exc)
            if isinstance(exc, Failure)
            else f"操作失败（{type(exc).__name__}），请检查网络、输入及系统凭据管理器。"
        )
        print(json.dumps({"error": message}, ensure_ascii=False), file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
