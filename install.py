"""Install the checked-out release for the current user, without administrator access."""

import argparse
import os
import subprocess
import sys
import tempfile
import venv
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    target = parser.add_mutually_exclusive_group()
    target.add_argument("--agent", choices=["codex", "claude-code", "all"])
    target.add_argument("--dir", type=Path, help="custom agent skills directory")
    args = parser.parse_args()
    if sys.version_info < (3, 11):
        parser.error("Python 3.11+ required")
    root = Path(__file__).resolve().parent
    versions = Path.home() / ".local/share/shengji-agent-kit"
    versions.mkdir(parents=True, mode=0o700, exist_ok=True)
    # Build in a new environment. No active files are modified by pip.
    env = Path(tempfile.mkdtemp(prefix="env-", dir=versions))
    venv.create(env, with_pip=True)
    python = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    subprocess.run(
        [python, "-I", "-m", "pip", "install", "--disable-pip-version-check", "--quiet", str(root)],
        check=True,
    )
    subprocess.run([python, "-I", "-m", "pip", "check"], check=True)
    options = (
        ["--dir", str(args.dir.absolute())] if args.dir else ["--agent", args.agent or "codex"]
    )
    subprocess.run(
        [
            python,
            "-I",
            "-c",
            "from shengji.registration import install_bundle; install_bundle()",
            *options,
        ],
        check=True,
    )
    print("Open a new agent session. If needed, add ~/.local/bin to PATH.")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as exc:
        sys.exit(exc.returncode)
