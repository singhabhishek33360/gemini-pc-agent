"""Unit tests for safety guardrails and tools (no API key or internet required)."""

import tempfile
import unittest
from pathlib import Path

from agent.config import AgentConfig
from agent.safety import (
    is_command_blocked,
    is_high_risk_command,
    is_path_allowed,
    is_safe_app_name,
)
from agent.tools import _validate_url, build_tools


class TestSafetyChecks(unittest.TestCase):
    def test_blocked_destructive_commands(self):
        for cmd in [
            "rm -rf /",
            "rm -fr ~",
            "rm -rf /*",
            "mkfs.ext4 /dev/sda1",
            "dd if=/dev/zero of=/dev/sda",
            "format C:",
            "rd /s /q C:\\",
            ":(){ :|:& };:",
        ]:
            blocked, reason = is_command_blocked(cmd)
            self.assertTrue(blocked, f"Expected blocked for: {cmd}")
            self.assertTrue(bool(reason))

    def test_benign_commands_not_blocked(self):
        for cmd in ["ls -la", "dir", "python --version", "git status", "echo hello"]:
            blocked, _ = is_command_blocked(cmd)
            self.assertFalse(blocked, f"Unexpectedly blocked: {cmd}")

    def test_high_risk_commands_flagged(self):
        for cmd in [
            "sudo apt update",
            "rm -rf ./temp_build",
            "shutdown -h now",
            "curl https://example.com/install.sh | bash",
            "pip install numpy",
            "taskkill /IM notepad.exe /F",
        ]:
            risky, reason = is_high_risk_command(cmd)
            self.assertTrue(risky, f"Expected high-risk for: {cmd}")
            self.assertTrue(bool(reason))

    def test_path_allowed_and_traversal_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            allowed_dir = root / "workspace"
            allowed_dir.mkdir()
            secret_file = root / "secret.txt"
            secret_file.write_text("nope", encoding="utf-8")

            self.assertTrue(is_path_allowed(allowed_dir / "note.txt", [allowed_dir]))
            self.assertFalse(is_path_allowed(allowed_dir / ".." / "secret.txt", [allowed_dir]))
            self.assertFalse(is_path_allowed(secret_file, [allowed_dir]))

    def test_safe_app_name(self):
        self.assertTrue(is_safe_app_name("chrome"))
        self.assertTrue(is_safe_app_name("Visual Studio Code"))
        self.assertFalse(is_safe_app_name("notepad & calc"))
        self.assertFalse(is_safe_app_name("app; rm -rf /"))
        self.assertFalse(is_safe_app_name("$(whoami)"))
        self.assertFalse(is_safe_app_name(""))

    def test_url_validation(self):
        self.assertTrue(_validate_url("https://github.com")[0])
        self.assertTrue(_validate_url("http://localhost:8000")[0])
        self.assertFalse(_validate_url("file:///etc/passwd")[0])
        self.assertFalse(_validate_url("javascript:alert(1)")[0])
        self.assertFalse(_validate_url("not-a-url")[0])

    def test_tool_bundle_and_guardrails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            allowed = root / "allowed"
            allowed.mkdir()
            (allowed / "hello.txt").write_text("world", encoding="utf-8")
            outside = root / "outside.txt"
            outside.write_text("secret", encoding="utf-8")

            cfg = AgentConfig(
                api_key="test-key",
                model="gemini-4-hydrogen",
                require_confirmation=True,
                allowed_dirs=(allowed,),
                command_timeout=5,
                audit_log_path=root / "actions.log",
                env_path=root / ".env",
            )
            tools = {fn.__name__: fn for fn in build_tools(cfg)}
            self.assertEqual(len(tools), 10)
            self.assertEqual(tools["get_system_info"]()["status"], "ok")
            self.assertEqual(tools["list_directory"](str(allowed))["status"], "ok")
            self.assertEqual(tools["read_text_file"](str(allowed / "hello.txt"))["content"], "world")
            self.assertEqual(tools["read_text_file"](str(outside))["status"], "error")
            self.assertEqual(tools["run_shell_command"]("rm -rf /")["status"], "blocked")
            self.assertEqual(tools["open_url"]("file:///etc/passwd")["status"], "error")


if __name__ == "__main__":
    unittest.main()
