import json
import sys
import time

import keyring
import requests
from filelock import FileLock

from . import API_VERSION
from .auth import CLIENT, authorize
from .config import Failure, origin, state_dir


def send(method, url, **kwargs):
    with requests.Session() as session:
        session.trust_env = False
        try:
            response = session.request(
                method, url, allow_redirects=False, timeout=(8, 300), **kwargs
            )
        except requests.RequestException as exc:
            raise Failure("声迹连接失败，请用 shengji doctor 核对站点和网络。") from exc
    try:
        data = response.json()
    except ValueError:
        raise Failure(f"声迹响应异常 HTTP {response.status_code}，请检查站点和服务版本。") from None
    if not isinstance(data, dict):
        raise Failure("声迹返回了不兼容的数据。")
    if response.status_code != 200:
        if data.get("error") == "invalid_grant":
            raise Failure("授权失效，请运行 shengji auth login 重新连接。")
        raise Failure(f"HTTP {response.status_code} · " + str(data.get("error", "请求失败")))
    if path_version := response.headers.get("Shengji-API-Version"):
        if path_version != str(API_VERSION):
            raise Failure("声迹接口版本不匹配，请核对客户端和服务端版本。")
    return data


class Client:
    def __init__(self):
        self.site = origin()
        backend = keyring.get_keyring()
        if backend.__class__.__module__.split(".")[-1] not in (
            "Windows",
            "macOS",
            "SecretService",
            "kwallet",
        ):
            raise Failure("请启用系统凭据管理器，声迹不会将令牌写入明文文件。")
        self.vault = backend
        folder = state_dir()
        folder.mkdir(mode=0o700, exist_ok=True)
        self.lock = FileLock(str(folder / "credentials.lock"), timeout=15)

    def credentials(self):
        raw = self.vault.get_password(CLIENT, self.site)
        return json.loads(raw) if raw else None

    def issue(self, fields):
        result = send("POST", self.site + "/oauth/token", data=dict(fields, client_id=CLIENT))
        record = dict(
            access=result["access_token"],
            refresh=result["refresh_token"],
            expires=time.time() + int(result["expires_in"]),
        )
        self.vault.set_password(CLIENT, self.site, json.dumps(record))
        return record

    def login(self, manual, profile="interview"):
        scopes = {
            "interview": "interview transcript draft history",
            "memory-read": "memory.read",
            "memory-update": "interview transcript draft memory.read memory.propose",
        }
        if profile != "interview":
            from .memory import check_server

            check_server(self)
        values = authorize(self.site, manual, scopes[profile])
        with self.lock:
            old = self.credentials()
            self.issue(values)
            if old:
                try:
                    self.call("logout", method="POST", token=old["access"])
                except (Failure, requests.RequestException):
                    print("请在声迹「我的账号」核对并撤销旧授权。", file=sys.stderr)

    def call(self, path, method="GET", token=None, **kwargs):
        if not token:
            with self.lock:
                entry = self.credentials()
                if not entry:
                    raise Failure("尚未连接当前站点，请先运行 shengji auth login。")
                if entry["expires"] < time.time() + 60:
                    entry = self.issue(
                        dict(grant_type="refresh_token", refresh_token=entry["refresh"])
                    )
                token = entry["access"]
        headers = kwargs.pop("headers", {})
        headers["Authorization"] = "Bearer " + token
        return send(method, self.site + "/api/cli/" + path, headers=headers, **kwargs)

    def logout(self):
        with self.lock:
            entry = self.credentials()
            if not entry:
                return {"connected": False}
            try:
                if entry["expires"] < time.time() + 30:
                    entry = self.issue(
                        dict(grant_type="refresh_token", refresh_token=entry["refresh"])
                    )
                self.call("logout", "POST", token=entry["access"])
            except Failure as exc:
                if "401" not in str(exc) and "授权失效" not in str(exc):
                    raise
            self.vault.delete_password(CLIENT, self.site)
        return {"connected": False}
