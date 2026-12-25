"""Inert clean-install tests: no real Docker, data, or installer invocation."""
import importlib.util
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location(
    "clean_install", Path(__file__).with_name("clean-install.py"))
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class CleanInstallTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        for name in (*module.FILES, "install.sh"):
            (self.root / name).write_text("placeholder")
        self.env = self.root / ".env"
        patches = [
            patch.object(module, "ROOT", self.root),
            patch.object(module, "EXPECTED_ROOT", self.root),
            patch.dict(os.environ, {}, clear=True),
            patch.object(module.shutil, "which", return_value="/mock"),
            patch.object(module, "docker", side_effect=self.fake_docker),
            patch.object(module, "resources"),
            patch.object(module, "validate_compose"),
            patch.object(module.os, "execv"),
        ]
        self.docker_calls = []
        self.fail_remove = False
        for obj in patches:
            obj.start()
            self.addCleanup(obj.stop)
        self.empty = (set(), set(), set())
        self.existing = ({"a" * 64}, {module.VOLUME}, {module.NETWORK})

    def fake_docker(self, *args):
        self.docker_calls.append(args)
        if args == ("context", "show"):
            return "default"
        if self.fail_remove and args[:2] == ("volume", "rm"):
            raise module.Refusal("mock removal failed")
        return ""

    def mutations(self):
        return [args for args in self.docker_calls if "rm" in args]

    def test_fresh_install(self):
        module.resources.return_value = self.empty
        self.assertEqual(module.main(), 0)
        self.assertFalse(self.mutations())
        module.os.execv.assert_called_once_with("/bin/bash", ["bash", str(self.root / "install.sh")])

    def test_cancel(self):
        self.env.write_text("OLD")
        module.resources.return_value = self.existing
        with patch("builtins.input", return_value="no"):
            self.assertEqual(module.main(), 0)
        self.assertEqual(self.env.read_text(), "OLD")
        self.assertFalse(self.mutations())
        module.os.execv.assert_not_called()

    def test_confirm_exact_scope_and_no_backup(self):
        self.env.write_text("OLD")
        prior = set(self.root.iterdir())
        module.resources.side_effect = [self.existing, self.existing, self.empty]
        with patch("builtins.input", return_value=module.CONFIRM):
            self.assertEqual(module.main(), 0)
        self.assertEqual(self.mutations(), [
            ("container", "rm", "-f", "a" * 64), ("volume", "rm", module.VOLUME),
            ("network", "rm", module.NETWORK)])
        self.assertFalse(self.env.exists())
        self.assertEqual(set(self.root.iterdir()), (prior - {self.env}) | {self.root / ".deployment.lock"})
        module.os.execv.assert_called_once()

    def test_failure_preserves_config_and_refuses_install(self):
        self.env.write_text("OLD")
        self.fail_remove = True
        module.resources.side_effect = [self.existing, self.existing]
        with patch("builtins.input", return_value=module.CONFIRM):
            self.assertEqual(module.main(), 1)
        self.assertEqual(self.env.read_text(), "OLD")
        module.os.execv.assert_not_called()

    def test_orphan_state_refuses(self):
        module.resources.return_value = self.existing
        self.assertEqual(module.main(), 1)
        self.assertFalse(self.mutations())
        module.os.execv.assert_not_called()

    def test_ambiguous_state_refuses(self):
        self.env.write_text("OLD")
        module.resources.side_effect = module.Refusal("shared volume")
        self.assertEqual(module.main(), 1)
        self.assertEqual(self.env.read_text(), "OLD")
        self.assertFalse(self.mutations())
        module.os.execv.assert_not_called()


if __name__ == "__main__":
    unittest.main()
