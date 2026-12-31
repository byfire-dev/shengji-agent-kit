import json
import sys
from unittest import TestCase
from unittest.mock import Mock, patch

from shengji import memory, registration
from shengji.client import Client
from shengji.config import Failure
from shengji.main import parse


class MemoryTests(TestCase):
    def command(self, *args):
        with patch.object(sys, "argv", ["shengji", "memory", *args, "--project", "9"]):
            return parse()

    def test_assets(self):
        bundle = registration.package("shengji-memory")
        examples = bundle["references/proposal.md"].decode().split("```json")[1:]
        self.assertEqual(len(examples), 2)
        run, payload = [json.loads(x.split("```")[0]) for x in examples]
        self.assertEqual(run["sources"][0]["asset_id"], payload["evidence"][0]["asset_id"])
        self.assertIn("SKILL.md", registration.package("shengji-recall"))

    def test_read(self):
        c = Mock()
        memory.run(c, self.command("question", "--id", "Q901"))
        c.call.assert_called_once_with("projects/9/memory/questions/Q901")
        with self.assertRaises(Failure):
            memory.run(c, self.command("case", "--id", "../approval"))

    def test_proposal(self):
        c = Mock()
        with patch.object(memory, "payload", return_value={"run_id": 1}):
            memory.run(c, self.command("proposal", "submit", "--file", "-", "--key", "sample-123"))
        c.call.assert_called_once_with(
            "projects/9/memory/proposals",
            "POST",
            json={"run_id": 1},
            headers={"Idempotency-Key": "sample-123"},
        )

    @patch("shengji.client.authorize", side_effect=Failure("cancel"))
    @patch("shengji.memory.send")
    def test_no_implicit_grant(self, probe, auth):
        c = Mock(site="https://archive.example.test")
        probe.return_value = {}
        with self.assertRaises(Failure):
            Client.login(c, True, "memory-read")
        auth.assert_not_called()
        probe.return_value = {"contracts": ["memory.proposal/1"]}
        with self.assertRaises(Failure):
            Client.login(c, True, "memory-read")
        auth.assert_called_once_with(c.site, True, "memory.read")
        c.issue.assert_not_called()
        with self.assertRaises(Failure):
            Client.login(c, True)
        auth.assert_called_with(c.site, True, "interview transcript draft history")
