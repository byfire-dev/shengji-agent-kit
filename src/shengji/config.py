import json
import os
import tempfile
from pathlib import Path
from urllib.parse import urlsplit


class Failure(Exception):
    pass


def state_dir():
    return Path.home() / ".shengji"


def atomic_write(path, data):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        temp = Path(f.name)
        try:
            f.write(data)
            f.close()
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)


def validate(value):
    err = "需要 HTTPS 站点根地址。本机调试允许 http://127.0.0.1:端口。"
    if not isinstance(value, str) or any(c.isspace() or ord(c) < 32 or c in "\\?#%" for c in value):
        raise Failure(err)
    value = value.removesuffix("/")
    try:
        p = urlsplit(value)
        if (
            not p.hostname
            or p.username is not None
            or p.path
            or p.netloc.endswith(":")
            or p.port == 0
            or (p.scheme != "https" and not (p.scheme == "http" and p.hostname == "127.0.0.1"))
        ):
            raise Failure(err)
    except ValueError as e:
        raise Failure(err) from e
    return value


def configure(value):
    data = {"server": validate(value)}
    atomic_write(state_dir() / "config.json", json.dumps(data).encode())
    return settings()


def settings():
    file = state_dir() / "config.json"
    if "SHENGJI_URL" in os.environ:
        return {"server": validate(os.environ["SHENGJI_URL"]), "source": "SHENGJI_URL"}
    if file.is_file():
        return {"server": validate(json.loads(file.read_bytes())["server"]), "source": "config"}
    return {"server": "http://127.0.0.1:8710", "source": "local"}


def origin():
    return settings()["server"]
