"""Static checks for the Windows launchers.

The launchers start long-running local services, so these tests verify their
configuration and paths without starting Ollama, the bridge, or Weasel.
"""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class LauncherTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cmd = (ROOT / "scripts" / "start-local.cmd").read_text(encoding="utf-8")
        cls.vbs = (ROOT / "scripts" / "start-local.vbs").read_text(encoding="utf-8")

    def test_launchers_exist(self):
        self.assertTrue((ROOT / "scripts" / "start-local.cmd").is_file())
        self.assertTrue((ROOT / "scripts" / "start-local.vbs").is_file())

    def test_cmd_launcher_configuration(self):
        for expected in (
            "OLLAMA_HOST=127.0.0.1:11434",
            "OLLAMA_KEEP_ALIVE=-1",
            "OLLAMA_NUM_PARALLEL=1",
            "OLLAMA_MAX_LOADED_MODELS=1",
            "TA_LOCAL_MODEL=qwen2.5:7b",
            "TA_LOCAL_DATA=%ROOT%\\data",
            "OLLAMA_EXE=ollama",
            "PYTHONW=pyw -3",
            "bridge\\proxy.py",
            "bridge\\warmup.py",
            "WeaselServer.exe",
        ):
            self.assertIn(expected, self.cmd)

    def test_vbs_launcher_configuration(self):
        for expected in (
            'env("OLLAMA_HOST") = "127.0.0.1:11434"',
            'env("OLLAMA_KEEP_ALIVE") = "-1"',
            'If model = "" Then model = "qwen2.5:7b"',
            'root & "\\bridge\\proxy.py"',
            'root & "\\bridge\\warmup.py"',
            'WeaselServer.exe',
        ):
            self.assertIn(expected, self.vbs)

    def test_launchers_do_not_reference_unix_shells(self):
        for text in (self.cmd, self.vbs):
            self.assertNotIn("/bin/sh", text)
            self.assertNotIn("bash ", text)


if __name__ == "__main__":
    unittest.main()
