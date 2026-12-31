"""V2.1 project memory. No approval or archive operations."""

import json
import re
import sys
from pathlib import Path

from .client import send
from .config import Failure


def check_server(client):
    try:
        data = send("GET", client.site + "/api/cli/capabilities")
    except Failure as exc:
        raise Failure(
            "无法确认组织记忆能力。请检查站点并运行 shengji doctor。原访谈命令仍可用。"
        ) from exc
    if "memory.proposal/1" not in data.get("contracts", []):
        raise Failure("此站点未启用组织记忆协议，请先升级服务端。")
    return data


def positive(value):
    n = int(value)
    if not 0 < n < 2**63:
        raise ValueError
    return n


def register(commands):
    actions = commands.add_parser("memory", help="查询已审核判断，提交待审建议").add_subparsers(
        dest="action", required=True
    )
    actions.add_parser("capabilities")

    def parser(group, name, identifier=None, body=False):
        p = group.add_parser(name)
        p.add_argument("--project", type=positive, required=True)
        if identifier:
            p.add_argument("--id", type=identifier, required=True)
        if body:
            p.add_argument("--file", required=True, help="JSON 文件或 - 从标准输入读取")
        return p

    for name in ("questions", "changes", "cases"):
        p = parser(actions, name)
        p.add_argument("--offset", type=int, default=0)
        if name == "changes":
            p.add_argument("--question")
            p.add_argument("--since", type=int, default=0, help="只列出变更号大于此值的记录")
    for name in ("question", "case", "change", "evidence"):
        parser(actions, name, str if name in ("question", "case") else positive)
    runs = actions.add_parser("run").add_subparsers(dest="op", required=True)
    parser(runs, "start", body=True)
    parser(runs, "status", positive)
    parser(runs, "context", positive).add_argument("--offset", type=int, default=0)
    proposals = actions.add_parser("proposal").add_subparsers(dest="op", required=True)
    parser(proposals, "validate", body=True)
    parser(proposals, "submit", body=True).add_argument("--key", required=True)
    parser(proposals, "show", positive)


def code(value, prefix):
    if not re.fullmatch(prefix + r"[0-9]{1,12}", value):
        raise Failure("编号须为 " + prefix + " 加数字。")
    return value


def payload(file):
    if file == "-":
        raw = sys.stdin.buffer.read(131073)
    else:
        with Path(file).open("rb") as src:
            raw = src.read(131073)
    if len(raw) > 131072:
        raise Failure("输入超过 128 KiB。")
    try:
        data = json.loads(raw.decode("utf-8"))
    except ValueError:
        raise Failure("请提供 UTF-8 JSON 对象。") from None
    if not isinstance(data, dict):
        raise Failure("请提供 JSON 对象。")
    return data


def run(client, args):
    if args.action == "capabilities":
        return check_server(client)
    path = f"projects/{args.project}/memory/"
    a = args.action
    if a in ("questions", "changes", "cases"):
        params = {"offset": args.offset}
        if a == "changes":
            params["since"] = args.since
            if args.question:
                params["question"] = code(args.question, "Q")
        return client.call(path + a, params=params)
    if a in ("question", "case"):
        return client.call(path + a + "s/" + code(args.id, "Q" if a == "question" else "C"))
    if a in ("change", "evidence"):
        return client.call(path + ("changes/" if a == "change" else "evidence/") + str(args.id))
    if a == "run":
        if args.op == "start":
            return client.call(path + "runs", "POST", json=payload(args.file))
        url = path + f"runs/{args.id}"
        return (
            client.call(url + "/context", params={"offset": args.offset})
            if args.op == "context"
            else client.call(url)
        )
    if args.op == "show":
        return client.call(path + f"proposals/{args.id}")
    body = payload(args.file)
    if args.op == "validate":
        return client.call(path + "proposals/validate", "POST", json=body)
    if not re.fullmatch(r"[A-Za-z0-9_-]{8,80}", args.key):
        raise Failure("幂等键须为 8–80 位英文字母、数字、下划线或连字符。")
    return client.call(path + "proposals", "POST", headers={"Idempotency-Key": args.key}, json=body)
