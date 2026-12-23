"""Drive the real sync script, substituting only Git's remote clone boundary."""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


@unittest.skipUnless(shutil.which("rsync"), "rsync is required for upstream sync")
class UpstreamSyncTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        scripts = self.root / "scripts"
        scripts.mkdir()
        for filename in (
            "sync-from-upstream.sh",
            "logfire_skill_sources.py",
            "logfire-skill-sources.json",
        ):
            shutil.copy2(ROOT / "scripts" / filename, scripts / filename)
        self.sources = json.loads((scripts / "logfire-skill-sources.json").read_text())
        # The unchanged non-Logfire imports also need fixture directories, but
        # their contents are not part of this migration's assertions.
        imports = re.findall(
            r'sync_skill\s+\\\s*"([^"$]+)"\s+\\\s*"([^"$]+)"',
            (scripts / "sync-from-upstream.sh").read_text(),
        )
        imports += [
            (owner["repository"], owner["path"])
            for owner in self.sources.values()
            if owner["repository"] != "pydantic/skills"
        ]
        for repository, path in imports:
            source = self.root / "upstreams" / repository.split("/")[1] / path
            source.mkdir(parents=True, exist_ok=True)
            (source / "SKILL.md").write_text(f"source: {repository}/{path}\n")
        for name in self.sources:
            for prefix in ("plugins/logfire/skills", "skills"):
                mirror = self.root / prefix / name
                mirror.mkdir(parents=True)
                (mirror / "SKILL.md").write_text("local content\n")
                if self.sources[name]["repository"] != "pydantic/skills":
                    (mirror / "obsolete.md").write_text("stale mirror file\n")
        tools = self.root / "bin"
        tools.mkdir()
        git = tools / "git"
        git.write_text(
            f"#!{sys.executable}\n"
            "import os, pathlib, shutil, sys\n"
            "args = sys.argv[1:]\n"
            "if 'clone' in args:\n"
            "    for forbidden in ('GIT_ASKPASS', 'SSH_ASKPASS', 'GIT_CONFIG_PARAMETERS', 'GIT_CONFIG_COUNT', 'GIT_DIR', 'GIT_WORK_TREE'):\n"
            "        if forbidden in os.environ:\n"
            "            sys.exit(f'unexpected env var set during clone: {forbidden}')\n"
            "    if os.environ.get('GIT_TERMINAL_PROMPT') != '0':\n"
            "        sys.exit('GIT_TERMINAL_PROMPT must be 0')\n"
            "    if os.environ.get('GIT_CONFIG_GLOBAL') != '/dev/null':\n"
            "        sys.exit('GIT_CONFIG_GLOBAL must be /dev/null')\n"
            "    if os.environ.get('GIT_CONFIG_NOSYSTEM') != '1':\n"
            "        sys.exit('GIT_CONFIG_NOSYSTEM must be 1')\n"
            "    if not os.environ.get('HOME', '').endswith('/empty-home'):\n"
            "        sys.exit(f'HOME not isolated: {os.environ.get(\"HOME\")}')\n"
            "    if os.environ.get('XDG_CONFIG_HOME') != os.environ.get('HOME'):\n"
            "        sys.exit('XDG_CONFIG_HOME must match isolated HOME')\n"
            "    for flag in ('credential.helper=', 'credential.https://github.com.helper=', 'core.askPass=', 'http.extraheader=', 'http.https://github.com/.extraheader='):\n"
            "        if flag not in args:\n"
            "            sys.exit(f'missing git -c override: {flag}')\n"
            "    name = args[-2].rsplit('/', 1)[-1].removesuffix('.git')\n"
            "    clone_log = os.environ.get('CLONE_LOG')\n"
            "    if clone_log:\n"
            "        with open(clone_log, 'a', encoding='utf-8') as f:\n"
            "            f.write(f'{name}\\n')\n"
            "    fail_repos = {r for r in os.environ.get('FAIL_CLONE_REPOS', '').split(',') if r}\n"
            "    if name in fail_repos:\n"
            "        partial = pathlib.Path(args[-1])\n"
            "        partial.mkdir(parents=True, exist_ok=True)\n"
            "        (partial / 'partial-state').write_text('incomplete\\n')\n"
            "        sys.exit(128)\n"
            "    shutil.copytree(pathlib.Path(os.environ['FIXTURE_UPSTREAMS']) / name, args[-1])\n"
            "elif args[-2:] == ['rev-parse', 'HEAD']:\n"
            "    print('a' * 40)\n"
            "else:\n"
            "    sys.exit('unexpected Git operation')\n"
        )
        git.chmod(0o755)
        temporary = self.root / "temporary"
        temporary.mkdir()
        self.clone_log = temporary / "clones.log"
        self.environment = {
            **os.environ,
            "PATH": str(tools) + os.pathsep + os.environ.get("PATH", ""),
            "FIXTURE_UPSTREAMS": str(self.root / "upstreams"),
            "RUNNER_TEMP": str(temporary),
            "SUMMARY_FILE": str(temporary / "summary.md"),
            "CLONE_LOG": str(self.clone_log),
            "GIT_ASKPASS": "/bin/false",
            "SSH_ASKPASS": "/bin/false",
            "GIT_CONFIG_PARAMETERS": "'credential.helper=store'",
            "GIT_CONFIG_COUNT": "1",
        }

    def run_sync(self):
        return subprocess.run(
            ["bash", "scripts/sync-from-upstream.sh"],
            cwd=self.root,
            env=self.environment,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )

    def test_imports_all_seven_external_owners_without_overwriting_local_mcp(self):
        result = self.run_sync()
        self.assertEqual(result.returncode, 0, result.stderr)
        for name, owner in self.sources.items():
            for prefix in ("plugins/logfire/skills", "skills"):
                mirror = self.root / prefix / name
                if owner["repository"] == "pydantic/skills":
                    self.assertEqual(
                        (mirror / "SKILL.md").read_text(), "local content\n"
                    )
                else:
                    expected = f"source: {owner['repository']}/{owner['path']}\n"
                    self.assertEqual((mirror / "SKILL.md").read_text(), expected)
                    self.assertFalse((mirror / "obsolete.md").exists())
        summary = Path(self.environment["SUMMARY_FILE"]).read_text()
        self.assertIn("pydantic/logfire-cli@aaaaaaa", summary)
        self.assertNotIn("**logfire-query**", summary)
        self.assertNotIn("**logfire-ui**", summary)

    def test_skips_inaccessible_logfire_cli_and_syncs_public_upstreams(self):
        self.environment["FAIL_CLONE_REPOS"] = "logfire-cli"
        result = self.run_sync()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Skipping logfire-coding-agents", result.stderr)
        for prefix in ("plugins/logfire/skills", "skills"):
            cli_mirror = self.root / prefix / "logfire-coding-agents"
            self.assertEqual((cli_mirror / "SKILL.md").read_text(), "local content\n")
            self.assertTrue((cli_mirror / "obsolete.md").exists())
        for name, owner in self.sources.items():
            if owner["repository"] in {"pydantic/skills", "pydantic/logfire-cli"}:
                continue
            for prefix in ("plugins/logfire/skills", "skills"):
                mirror = self.root / prefix / name
                expected = f"source: {owner['repository']}/{owner['path']}\n"
                self.assertEqual((mirror / "SKILL.md").read_text(), expected)
                self.assertFalse((mirror / "obsolete.md").exists())
        for prefix in ("plugins/ai/skills", "skills"):
            advising = self.root / prefix / "advising-pydantic-ai-repos" / "SKILL.md"
            self.assertEqual(
                advising.read_text(),
                "source: pydantic/pydantic-ai/pydantic_ai_slim/pydantic_ai/.agents/skills/advising-pydantic-ai-repos\n",
            )
        summary = Path(self.environment["SUMMARY_FILE"]).read_text()
        self.assertIn(
            "- **logfire-coding-agents**: skipped (`pydantic/logfire-cli` is not publicly accessible)",
            summary,
        )
        self.assertIn("advising-pydantic-ai-repos", summary)
        self.assertIn("pydantic-ai-harness", summary)

    def test_skips_inaccessible_logfire_cli_once_for_multiple_skills_and_cleans_partial_clone(self):
        self.sources["logfire-cli-extra"] = {
            "repository": "pydantic/logfire-cli",
            "path": "skills/logfire-cli-extra",
        }
        (self.root / "scripts/logfire-skill-sources.json").write_text(
            json.dumps(self.sources)
        )
        self.environment["FAIL_CLONE_REPOS"] = "logfire-cli"
        result = self.run_sync()
        self.assertEqual(result.returncode, 0, result.stderr)
        clones = self.clone_log.read_text().splitlines()
        self.assertEqual(clones.count("logfire-cli"), 1)
        summary = Path(self.environment["SUMMARY_FILE"]).read_text()
        self.assertIn(
            "- **logfire-coding-agents**: skipped (`pydantic/logfire-cli` is not publicly accessible)",
            summary,
        )
        self.assertIn(
            "- **logfire-cli-extra**: skipped (`pydantic/logfire-cli` is not publicly accessible)",
            summary,
        )

    def test_fails_when_public_upstream_clone_fails(self):
        self.environment["FAIL_CLONE_REPOS"] = "pydantic-ai"
        result = self.run_sync()
        self.assertEqual(result.returncode, 1)
        self.assertIn("Cloning pydantic/pydantic-ai...", result.stdout)

    def test_invalid_owner_fails_before_changing_any_mirror(self):
        self.sources["logfire-frontend"]["path"] = "../logfire-frontend"
        (self.root / "scripts/logfire-skill-sources.json").write_text(
            json.dumps(self.sources)
        )
        result = self.run_sync()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("invalid owner path", result.stderr)
        for name in self.sources:
            mirror = self.root / "plugins/logfire/skills" / name / "SKILL.md"
            self.assertEqual(mirror.read_text(), "local content\n")


if __name__ == "__main__":
    unittest.main()
