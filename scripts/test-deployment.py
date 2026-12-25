#!/usr/bin/env python3
"""Non-destructive deployment checks; never use the live .env."""
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent

class DeploymentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "scripts").mkdir()
        shutil.copy2(ROOT / "scripts/configure-database.py", self.root / "scripts")
        self.env = self.root / ".env"
        self.env.write_text("PORT=3005\nDJANGO_SECRET_KEY=test-only\n")

    def configure(self):
        return subprocess.run([sys.executable, str(self.root / "scripts/configure-database.py")],
                              capture_output=True, text=True)

    def test_credentials_generated_and_preserved(self):
        result = self.configure()
        self.assertEqual(result.returncode, 0, result.stderr)
        original = self.env.read_text()
        self.assertIn("PORT=3005\n", original)
        password = re.search(r"^POSTGRES_PASSWORD=([0-9a-f]{64})$", original, re.M)
        self.assertIsNotNone(password)
        self.assertNotIn(password.group(1), result.stdout + result.stderr)
        self.assertEqual(stat.S_IMODE(self.env.stat().st_mode), 0o600)
        self.assertEqual(self.configure().returncode, 0)
        self.assertEqual(self.env.read_text(), original)

    def test_empty_password_refused(self):
        self.env.write_text("POSTGRES_PASSWORD=\n")
        self.assertNotEqual(self.configure().returncode, 0)
        self.assertEqual(self.env.read_text(), "POSTGRES_PASSWORD=\n")

    def test_duplicate_keys_refused(self):
        self.env.write_text("PORT=3005\nPORT=3006\n")
        self.assertNotEqual(self.configure().returncode, 0)

    def test_symlink_refused(self):
        self.env.unlink()
        target = self.root / "target"
        target.write_text("PORT=3005\n")
        self.env.symlink_to(target)
        self.assertNotEqual(self.configure().returncode, 0)
        self.assertEqual(target.read_text(), "PORT=3005\n")

    def test_shell_syntax(self):
        for path in [*ROOT.glob("*.sh"), *ROOT.glob("scripts/*.sh")]:
            with self.subTest(path=path.name):
                subprocess.run(["bash", "-n", str(path)], check=True)

    def test_compose_configuration(self):
        import json
        for name in ("docker-compose.yml", "compose.database.yml"):
            shutil.copy2(ROOT / name, self.root / name)
        self.assertEqual(self.configure().returncode, 0)
        env = {k: v for k, v in os.environ.items()
               if not k.startswith(("COMPOSE_", "POSTGRES_", "DJANGO_", "PORTAL_"))
               and k not in {"PORT", "BIND_ADDRESS"}}
        result = subprocess.run(["docker", "compose", "--env-file", ".env",
                                 "-f", "docker-compose.yml", "-f", "compose.database.yml",
                                 "config", "--format", "json"], cwd=self.root, env=env,
                                capture_output=True, text=True, check=True)
        config = json.loads(result.stdout)
        db = config["services"]["db"]
        web = config["services"]["web"]
        self.assertFalse(db.get("ports"))
        self.assertTrue(db.get("volumes"))
        self.assertEqual(web["environment"]["PORTAL_ENABLE_ACCOUNTS"], "1")
        self.assertEqual(web["depends_on"]["db"]["condition"], "service_healthy")

if __name__ == "__main__":
    unittest.main(verbosity=2)
