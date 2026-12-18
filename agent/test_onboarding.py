"""Unit tests for the automated laptop-to-Gemini onboarding wizard."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from agent.config import ensure_env_gitignored, read_env_values, upsert_env_values
from agent.onboarding import disconnect_laptop, run_connect_wizard


class TestOnboarding(unittest.TestCase):
    def test_decline_does_not_install_or_write_env(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp).resolve()
            (proj / "main.py").write_text("", encoding="utf-8")
            calls = []

            def fake_runner(cmd, **kwargs):
                calls.append(cmd)
                return subprocess.CompletedProcess(cmd, 0)

            ok, msg = run_connect_wizard(
                existing_api_key="",
                model="gemini-4-hydrogen",
                project_dir=proj,
                input_fn=lambda _: "n",
                runner=fake_runner,
                conn_tester=lambda k, m: (True, "OK"),
                reexec_on_venv=False,
            )
            self.assertFalse(ok)
            self.assertIn("declined", msg.lower())
            self.assertEqual(calls, [])
            self.assertFalse((proj / ".env").exists())

    def test_accept_installs_saves_env_gitignores_and_verifies(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp).resolve()
            (proj / "main.py").write_text("", encoding="utf-8")
            (proj / ".gitignore").write_text("*.log\n", encoding="utf-8")
            (proj / "requirements.txt").write_text("google-genai>=3.0.0\n", encoding="utf-8")
            calls = []
            browser_urls = []
            answers = iter(["y", "y"])  # Connect? y, Open browser? y

            def fake_runner(cmd, **kwargs):
                calls.append(cmd)
                return subprocess.CompletedProcess(cmd, 0)

            with patch.dict(os.environ, {}, clear=False):
                os.environ.pop("GEMINI_API_KEY", None)
                ok, result = run_connect_wizard(
                    existing_api_key="",
                    model="gemini-4-hydrogen",
                    project_dir=proj,
                    input_fn=lambda _: next(answers),
                    secret_fn=lambda _: "TEST_KEY_1234567890",
                    open_browser_fn=lambda url: (browser_urls.append(url) or True),
                    runner=fake_runner,
                    conn_tester=lambda k, m: (k == "TEST_KEY_1234567890" and m == "gemini-4-hydrogen", "OK"),
                    reexec_on_venv=False,
                )
                self.assertTrue(ok)
                self.assertEqual(result, "TEST_KEY_1234567890")
                self.assertTrue(len(calls) >= 1)
                self.assertEqual(browser_urls, ["https://aistudio.google.com/apikey"])
                saved = read_env_values(proj / ".env")
                self.assertEqual(saved["GEMINI_API_KEY"], "TEST_KEY_1234567890")
                self.assertEqual(saved["GEMINI_MODEL"], "gemini-4-hydrogen")
                self.assertIn(".env", (proj / ".gitignore").read_text(encoding="utf-8"))

    def test_upsert_preserves_other_keys_and_disconnect_clears(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp).resolve()
            (proj / "main.py").write_text("", encoding="utf-8")
            env_file = proj / ".env"
            upsert_env_values(env_file, {"GEMINI_API_KEY": "ABC1234567890", "CUSTOM_FLAG": "keepme"})
            disconnect_laptop(project_dir=proj)
            vals = read_env_values(env_file)
            self.assertEqual(vals["GEMINI_API_KEY"], "")
            self.assertEqual(vals["CUSTOM_FLAG"], "keepme")

    def test_ensure_env_gitignored_creates_when_git_dir_present(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp).resolve()
            (proj / ".git").mkdir()
            ensure_env_gitignored(proj)
            self.assertIn(".env", (proj / ".gitignore").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
