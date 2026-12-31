"""Only replace intact, managed skills and launchers. Stage the entire change before switching."""

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from contextlib import ExitStack
from importlib.resources import files
from pathlib import Path

import keyring
import requests
from filelock import FileLock, Timeout

from . import API_VERSION, __version__
from .config import Failure, origin, state_dir

AGENTS = {"codex": ".agents/skills", "claude-code": ".claude/skills"}
REPO = "https://github.com/byfire-dev/shengji-agent-kit.git"
LEGACY = {
    "shengji-connect": "af9092d4199ae95fba333ff4d8de0ad6f7f5433189a870a5e41d9e12d38def90",
    "shengji-interview": "631b5c6949d9fc9210aa705168fe2eb210b280470a7b32f3cb3ccec85447e7be",
}
BUNDLES = {
    "shengji-connect": (),
    "shengji-interview": ("references/draft.md",),
    "shengji-recall": (),
    "shengji-memory": ("references/proposal.md",),
}
MARKER = ".shengji-managed.json"


def options(parser):
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--agent", choices=[*AGENTS, "all"], default="codex")
    group.add_argument("--dir", type=Path, help="custom agent skills directory")


def register(commands):
    options(commands.add_parser("setup"))
    options(commands.add_parser("doctor"))
    upgrade = commands.add_parser("upgrade")
    options(upgrade)
    upgrade.add_argument("--ref", required=True, help="reviewed 40-character GitHub commit ID")
    actions = commands.add_parser("skills").add_subparsers(dest="action", required=True)
    for action in ("install", "update", "list", "uninstall"):
        options(actions.add_parser(action))


def roots(args):
    if args.dir:
        return [args.dir.expanduser().resolve()]
    selected = AGENTS if args.agent == "all" else [args.agent]
    return list(dict.fromkeys((Path.home() / AGENTS[key]).resolve() for key in selected))


def digest(content):
    return hashlib.sha256(content.replace(b"\r\n", b"\n")).hexdigest()


def package(name):
    source = files("shengji.skills_data") / name
    paths = ["SKILL.md", *BUNDLES[name]]
    return {rel: source.joinpath(rel).read_bytes() for rel in paths}


def linked(path):
    return path.is_symlink() or getattr(path, "is_junction", lambda: False)()


def inspect_skill(dest, bundle):
    if linked(dest):
        return "conflict"
    if not dest.exists():
        return "missing"
    if not dest.is_dir():
        return "conflict"
    # Fixed allowed paths only. Never recursively follow user-controlled links.
    allowed = {Path(p).parts[0] for p in bundle} | {MARKER}
    for p in dest.iterdir():
        if linked(p) or p.name not in allowed:
            return "conflict"
        if p.name == "references":
            if not p.is_dir() or any(
                linked(v) or ("references/" + v.name) not in bundle or not v.is_file()
                for v in p.iterdir()
            ):
                return "conflict"
        elif not p.is_file():
            return "conflict"
    actual = {p: digest((dest / p).read_bytes()) for p in bundle if (dest / p).is_file()}
    marker = dest / MARKER
    if not marker.is_file():
        if (
            (Path.home() / ".local/share/shengji/managed").is_file()
            and dest.parent == (Path.home() / AGENTS["codex"]).resolve()
            and actual == {"SKILL.md": LEGACY.get(dest.name)}
            and not (dest / "references").exists()
        ):
            return "legacy"
        return "conflict"
    try:
        info = json.loads(marker.read_bytes())
    except ValueError:
        return "conflict"
    if not isinstance(info, dict) or "SKILL.md" not in actual or actual != info.get("files"):
        return "conflict"
    if (
        actual == {p: digest(data) for p, data in bundle.items()}
        and info.get("version") == __version__
    ):
        return "current"
    return "outdated"


def stage_skill(path, bundle):
    path.mkdir()
    for rel, content in bundle.items():
        target = path / rel
        target.parent.mkdir(exist_ok=True)
        target.write_bytes(content)
    info = {"version": __version__, "files": {p: digest(data) for p, data in bundle.items()}}
    (path / MARKER).write_text(json.dumps(info, sort_keys=True), encoding="utf-8")


def launcher(env):
    if os.name == "nt":
        return (
            '@echo off\n"%USERPROFILE%\\.local\\share\\shengji-agent-kit\\'
            + env
            + '\\Scripts\\python.exe" -I -m shengji %*\n'
        ).encode()
    return (
        '#!/bin/sh\nexec "$HOME/.local/share/shengji-agent-kit/'
        + env
        + '/bin/python" -I -m shengji "$@"\n'
    ).encode()


def check_launcher(target):
    if linked(target):
        raise Failure(f"已有链接，请先核对 {target}")
    if not target.exists():
        return
    if target.is_file():
        old = target.read_bytes().replace(b"\r\n", b"\n")
        env = re.search(rb"env-[a-z0-9_]+", old)
        if env and old == launcher(env[0].decode()):
            return
        legacy = Path.home() / ".local/share/shengji"
        if (legacy / "managed").is_file():
            if (
                os.name == "nt"
                and digest(old)
                == "1d53ab3a928ecfccebce1996a333c538eee355cd804889dd177fd36a32d37303"
            ):
                return
            exe = legacy / "venv/bin/shengji"
            if os.name != "nt" and exe.is_file() and old == exe.read_bytes():
                return
    raise Failure(f"保留现有命令，请先核对 {target}")


def commit(changes):
    # Keep originals alongside each destination so each rename stays on one filesystem.
    log = []
    try:
        for dest, stage, backup in changes:
            previous = dest.exists()
            if previous:
                dest.rename(backup)
            log.append((dest, stage, backup, previous))
            if stage:
                stage.rename(dest)
    except OSError:
        for dest, stage, backup, previous in reversed(log):
            if stage and not stage.exists():
                dest.rename(stage)
            if previous:
                backup.rename(dest)
        raise


def manage(args, action, activate=False):
    state_dir().mkdir(mode=0o700, exist_ok=True)
    with FileLock(str(state_dir() / "install.lock"), timeout=15), ExitStack() as stack:
        plan = []
        report = []
        for root in roots(args):
            for name in BUNDLES:
                dest = root / name
                bundle = package(name)
                state = inspect_skill(dest, bundle)
                if action != "list" and state == "conflict":
                    raise Failure(f"检测到本地修改或未托管的 Skill，保留全部文件。请先核对 {dest}")
                if action == "uninstall" and state != "missing":
                    plan.append((dest, None))
                    state = "missing"
                elif action in ("install", "update") and state != "current":
                    plan.append((dest, bundle))
                    state = "current"
                report.append({"path": str(dest), "state": state})
        if activate:
            target = Path.home() / ".local/bin" / ("shengji.cmd" if os.name == "nt" else "shengji")
            check_launcher(target)
            plan.append((target, launcher(Path(sys.prefix).name)))
        changes = []
        for dest, content in plan:
            dest.parent.mkdir(parents=True, exist_ok=True)
            tmp = Path(
                stack.enter_context(tempfile.TemporaryDirectory(dir=dest.parent, prefix=".sj-"))
            )
            staged = tmp / "next"
            if isinstance(content, dict):
                stage_skill(staged, content)
            elif content is not None:
                staged.write_bytes(content)
                staged.chmod(0o755)
            changes.append((dest, staged if content is not None else None, tmp / "old"))
        commit(changes)
        result = {"version": __version__, "skills": report}
        if activate:
            result["command"] = str(target)
        return result


def install_bundle():
    parser = argparse.ArgumentParser()
    options(parser)
    try:
        print(json.dumps(manage(parser.parse_args(), "install", activate=True)))
    except (Failure, OSError, Timeout) as err:
        sys.exit(str(err))


def upgrade(args):
    if not re.fullmatch("[0-9a-f]{40}", args.ref):
        raise Failure("请使用已审核的 GitHub 完整提交 SHA。")
    option = ["--dir", str(args.dir.absolute())] if args.dir else ["--agent", args.agent]
    with tempfile.TemporaryDirectory() as tmp:
        try:
            for argv in [
                ["git", "init", "-q"],
                ["git", "fetch", "--depth=1", REPO, args.ref],
                ["git", "checkout", "-q", "--detach", "FETCH_HEAD"],
            ]:
                subprocess.run(argv, cwd=tmp, check=True, stdout=sys.stderr)
            if (
                subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=tmp, text=True).strip()
                != args.ref
            ):
                raise Failure("提交校验未通过。")
            subprocess.run(
                [sys._base_executable, "-I", "install.py", *option],
                check=True,
                cwd=tmp,
                stdout=sys.stderr,
            )
        except subprocess.CalledProcessError as exc:
            raise Failure("升级未完成，请检查 GitHub 权限、网络和已有文件。") from exc
    return {"installed": args.ref}


def doctor(args):
    result = manage(args, "list")
    result.update(
        server=origin(),
        api_expected=API_VERSION,
        keyring=keyring.get_keyring().__class__.__module__,
    )
    try:
        with requests.Session() as session:
            session.trust_env = False
            response = session.get(
                result["server"] + "/api/cli/status", timeout=(3, 5), allow_redirects=False
            )
        version = response.headers.get("Shengji-API-Version")
        result.update(
            http=response.status_code,
            api=version,
            compatible=response.status_code == 401 and version == str(API_VERSION),
        )
    except requests.RequestException:
        result.update(compatible=False, http=None)
    return result


def run(args):
    if args.resource == "doctor":
        return doctor(args)
    if args.resource == "upgrade":
        return upgrade(args)
    return manage(args, "install" if args.resource == "setup" else args.action)
