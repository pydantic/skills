"""Tests for Claude Code plugin manifest version-pinning guard."""

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "check_claude_plugin_versions", ROOT / "scripts" / "check_claude_plugin_versions.py"
)
CHECKER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CHECKER)


class ClaudePluginVersionTests(unittest.TestCase):
    def _write_repo(self, root: Path, marketplace: dict, plugins: dict[str, dict]) -> None:
        (root / ".claude-plugin").mkdir(parents=True, exist_ok=True)
        (root / ".claude-plugin" / "marketplace.json").write_text(
            json.dumps(marketplace), encoding="utf-8"
        )
        for rel_source, manifest in plugins.items():
            plugin_dir = root / rel_source / ".claude-plugin"
            plugin_dir.mkdir(parents=True, exist_ok=True)
            (plugin_dir / "plugin.json").write_text(
                json.dumps(manifest), encoding="utf-8"
            )

    def test_current_repository_manifests_pass(self):
        self.assertEqual(CHECKER.check_claude_plugin_versions(ROOT), [])

    def test_rejects_pinned_version_in_marketplace(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_repo(
                root,
                {"plugins": [{"name": "ai", "source": "./plugins/ai", "version": "0.1.0"}]},
                {"plugins/ai": {"name": "ai"}},
            )
            errors = CHECKER.check_claude_plugin_versions(root)
            self.assertEqual(len(errors), 1)
            self.assertIn("PINNED Claude plugin version", errors[0])
            self.assertIn("marketplace.json", errors[0])

    def test_rejects_pinned_version_in_plugin_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_repo(
                root,
                {"plugins": [{"name": "ai", "source": "./plugins/ai"}]},
                {"plugins/ai": {"name": "ai", "version": "0.1.0"}},
            )
            errors = CHECKER.check_claude_plugin_versions(root)
            self.assertEqual(len(errors), 1)
            self.assertIn("PINNED Claude plugin version", errors[0])
            self.assertIn("plugins/ai/.claude-plugin/plugin.json", errors[0])

    def test_rejects_missing_marketplace_or_plugin_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            errors = CHECKER.check_claude_plugin_versions(root)
            self.assertTrue(any("MISSING Claude marketplace manifest" in e for e in errors))

            self._write_repo(
                root,
                {"plugins": [{"name": "ai", "source": "./plugins/ai"}]},
                {},
            )
            errors = CHECKER.check_claude_plugin_versions(root)
            self.assertTrue(
                any("MISSING Claude plugin manifest: plugins/ai/.claude-plugin/plugin.json" in e for e in errors)
            )

    def test_rejects_malformed_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".claude-plugin").mkdir(parents=True)
            (root / ".claude-plugin" / "marketplace.json").write_text("{not valid json", encoding="utf-8")
            errors = CHECKER.check_claude_plugin_versions(root)
            self.assertTrue(any("INVALID JSON" in e for e in errors))

    def test_ignores_nested_version_keys_and_checks_nested_plugin_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_repo(
                root,
                {
                    "metadata": {"version": "1"},
                    "plugins": [{"name": "nested", "source": "./plugins/group/nested"}],
                },
                {
                    "plugins/group/nested": {
                        "name": "nested",
                        "userConfig": {"api": {"version": "v2"}},
                    }
                },
            )
            self.assertEqual(CHECKER.check_claude_plugin_versions(root), [])


if __name__ == "__main__":
    unittest.main()
