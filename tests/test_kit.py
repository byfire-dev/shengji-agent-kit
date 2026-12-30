import argparse
import json
import os
import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from shengji import registration as reg
from shengji.client import send
from shengji.config import Failure, configure, origin, validate


class Installation(TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.enterContext(patch.object(Path, "home", return_value=self.home))
        self.enterContext(patch.dict(os.environ))
        os.environ.pop("SHENGJI_URL", None)
        self.args = argparse.Namespace(agent="all", dir=None)

    def test_settings(self):
        self.assertEqual(origin(), "http://127.0.0.1:8710")
        configure("https://archive.example.test/")
        self.assertEqual(origin(), "https://archive.example.test")
        os.environ["SHENGJI_URL"] = "https://other.example.test"
        self.assertEqual(origin(), "https://other.example.test")

    def test_reject_unsafe_targets(self):
        for value in (
            "http://host",
            "http://127.0.0.1.evil.test",
            "https://a@b",
            "https://a/p",
            "https://b?",
            "https://c#frag",
            "https://a:0",
            "https://a\\b",
            "https://a:80231",
        ):
            with self.subTest(value=value), self.assertRaises(Failure):
                validate(value)

    def test_all_agents_and_reference(self):
        for action in ["install", "install", "update", "list"]:
            result = reg.manage(self.args, action)
            self.assertEqual([item["state"] for item in result["skills"]], ["current"] * 4)
        for root in reg.roots(self.args):
            self.assertTrue((root / "shengji-interview/references/draft.md").is_file())
        reg.manage(self.args, "uninstall")
        self.assertTrue(all(not Path(item["path"]).exists() for item in result["skills"]))

    def test_custom_directory_preserves_modifications(self):
        self.args.dir = self.home / "other skills"
        reg.manage(self.args, "install")
        target = self.args.dir / "shengji-interview/SKILL.md"
        target.write_text("custom", encoding="utf-8")
        for action in ["uninstall", "update", "install"]:
            with self.assertRaises(Failure):
                reg.manage(self.args, action)
            self.assertEqual(target.read_text(), "custom")

    def test_conflict_stops_entire_plan(self):
        first, last = reg.roots(self.args)
        (last / "shengji-interview").mkdir(parents=True)
        with self.assertRaises(Failure):
            reg.manage(self.args, "install", activate=True)
        self.assertFalse(first.exists())
        self.assertFalse((self.home / ".local/bin").exists())

    def test_keep_unrelated_command(self):
        cmd = self.home / "shengji"
        for data in [b"custom", reg.launcher("env-abcdef") + b"modified"]:
            cmd.write_bytes(data)
            with self.assertRaises(Failure):
                reg.check_launcher(cmd)
        cmd.write_bytes(reg.launcher("env-abc_def"))
        reg.check_launcher(cmd)

    def test_rollback_after_second_rename_fails(self):
        items = []
        for name in ("first", "second"):
            dest, stage, old = [self.home / (name + ext) for ext in ("", ".next", ".old")]
            dest.write_text("before")
            stage.write_text("after")
            items.append((dest, stage, old))
        real = Path.rename

        def fail_once(path, target):
            if path == items[1][1]:
                raise PermissionError
            real(path, target)

        with patch.object(Path, "rename", fail_once), self.assertRaises(PermissionError):
            reg.commit(items)
        self.assertEqual([item[0].read_text() for item in items], ["before", "before"])

    def test_upgrade_requires_exact_commit(self):
        self.args.ref = "main"
        with self.assertRaises(Failure):
            reg.upgrade(self.args)

    def test_probe_never_authenticates(self):
        with patch("requests.Session.get") as get, patch("keyring.get_keyring"):
            get.return_value.status_code = 401
            get.return_value.headers = {"Shengji-API-Version": "1"}
            self.assertTrue(reg.doctor(self.args)["compatible"])
            get.assert_called_once_with(
                origin() + "/api/cli/status", timeout=(3, 5), allow_redirects=False
            )
            get.return_value.headers = {}
            self.assertFalse(reg.doctor(self.args)["compatible"])

    def test_version_mismatch_and_redirect(self):
        with patch("requests.Session.request") as call:
            call.return_value.json.return_value = {}
            call.return_value.status_code = 200
            call.return_value.headers = {"Shengji-API-Version": "2"}
            with self.assertRaises(Failure):
                send("GET", origin())
            self.assertFalse(call.call_args.kwargs["allow_redirects"])

    def test_unmanaged_extra_files_are_preserved(self):
        item = Path(reg.manage(self.args, "install")["skills"][0]["path"])
        (item / "notes.txt").write_text("private")
        with self.assertRaises(Failure):
            reg.manage(self.args, "uninstall")
        self.assertTrue((item / "notes.txt").is_file())

    def test_version_change(self):
        with patch.object(reg, "__version__", "0.1.9"):
            reg.manage(self.args, "install")
        self.assertEqual(reg.manage(self.args, "list")["skills"][0]["state"], "outdated")
        target = Path(reg.manage(self.args, "update")["skills"][0]["path"])
        self.assertEqual(json.loads((target / reg.MARKER).read_bytes())["version"], reg.__version__)
