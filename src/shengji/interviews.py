import json
import sys
import time
from pathlib import Path

from requests_toolbelt import MultipartEncoder


def register(commands):
    interviews = commands.add_parser("interview").add_subparsers(dest="action", required=True)
    for action in ("upload", "status", "retry", "transcript", "search", "submit", "draft"):
        parser = interviews.add_parser(action)
        parser.add_argument("--project", type=int, required=True)
        if action not in ("upload", "search"):
            parser.add_argument("--id", type=int, required=True)
        if action == "upload":
            parser.add_argument("--file", required=True, type=Path)
            parser.add_argument("--title", required=True)
            parser.add_argument("--speakers", type=int, choices=range(1, 13), default=2)
        if action == "status":
            parser.add_argument("--wait", type=int, default=0, help="最多等待秒数")
        if action in ("transcript", "search"):
            parser.add_argument("--offset", type=int, default=0)
        if action == "transcript":
            parser.add_argument("--limit", type=int, default=60)
        if action == "search":
            parser.add_argument("--query", default="")
        if action == "submit":
            parser.add_argument("--file", required=True, help="草稿 JSON 文件路径或 - 表示标准输入")


def run(client, args):
    path = f"projects/{args.project}/interviews"
    if args.action == "upload":
        with args.file.open("rb") as file:
            body = MultipartEncoder(
                fields={
                    "file": ("audio" + args.file.suffix, file, "application/octet-stream"),
                    "title": args.title,
                    "speakers": str(args.speakers),
                }
            )
            return client.call(
                path + "/upload", "POST", data=body, headers={"Content-Type": body.content_type}
            )
    if args.action == "search":
        return client.call(path, params={"q": args.query, "offset": args.offset})
    path += f"/{args.id}"
    if args.action == "status":
        deadline = time.monotonic() + args.wait
        while True:
            result = client.call(path)
            if result["state"] not in ("queued", "working") or time.monotonic() >= deadline:
                return result
            time.sleep(2)
    path += "/" + args.action
    if args.action == "transcript":
        return client.call(path, params={"offset": args.offset, "limit": args.limit})
    if args.action == "submit":
        raw = sys.stdin.buffer.read() if args.file == "-" else Path(args.file).read_bytes()
        return client.call(path, "POST", json=json.loads(raw.decode("utf-8-sig")))
    return client.call(path, "POST" if args.action == "retry" else "GET")
