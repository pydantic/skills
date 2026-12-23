"""Verify Claude Code plugin manifests omit pinned versions so updates track Git SHAs."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def check_claude_plugin_versions(root: Path = ROOT) -> list[str]:
    """Return error messages for any missing, malformed, or version-pinned Claude manifests."""
    errors: list[str] = []
    marketplace_path = root / ".claude-plugin" / "marketplace.json"

    if not marketplace_path.is_file():
        return [f"MISSING Claude marketplace manifest: {marketplace_path.relative_to(root)}"]

    try:
        marketplace = json.loads(marketplace_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [f"INVALID JSON in {marketplace_path.relative_to(root)}: {exc}"]

    if not isinstance(marketplace, dict):
        return [f"INVALID Claude marketplace manifest (expected JSON object): {marketplace_path.relative_to(root)}"]

    plugins = marketplace.get("plugins")
    if not isinstance(plugins, list) or not plugins:
        return [f"INVALID Claude marketplace manifest (expected non-empty plugins list): {marketplace_path.relative_to(root)}"]

    manifest_paths: list[Path] = []
    seen: set[Path] = set()
    root_resolved = root.resolve()

    for idx, entry in enumerate(plugins):
        if not isinstance(entry, dict):
            errors.append(f"INVALID plugin entry at index {idx} in {marketplace_path.relative_to(root)}")
            continue
        name = entry.get("name", f"index {idx}")
        if "version" in entry:
            errors.append(
                f"PINNED Claude plugin version: {marketplace_path.relative_to(root)} "
                f"(plugin {name!r}; omit version so Claude Code tracks the Git commit SHA)"
            )
        source = entry.get("source")
        if isinstance(source, str) and source.startswith("./"):
            candidate = (root / source / ".claude-plugin" / "plugin.json").resolve()
            if not candidate.is_relative_to(root_resolved):
                errors.append(f"INVALID plugin source path outside repo for {name!r}: {source}")
                continue
            if candidate not in seen:
                seen.add(candidate)
                manifest_paths.append(candidate)

    for discovered in sorted(root.glob("plugins/*/.claude-plugin/plugin.json")):
        resolved = discovered.resolve()
        if resolved not in seen:
            seen.add(resolved)
            manifest_paths.append(resolved)

    if not manifest_paths:
        errors.append("MISSING Claude plugin manifests: none found from marketplace.json or plugins/*/.claude-plugin/plugin.json")
        return errors

    for manifest_path in manifest_paths:
        rel = manifest_path.relative_to(root_resolved)
        if not manifest_path.is_file():
            errors.append(f"MISSING Claude plugin manifest: {rel}")
            continue
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"INVALID JSON in {rel}: {exc}")
            continue
        if not isinstance(manifest, dict):
            errors.append(f"INVALID Claude plugin manifest (expected JSON object): {rel}")
            continue
        if "version" in manifest:
            errors.append(
                f"PINNED Claude plugin version: {rel} "
                f"(omit version so Claude Code tracks the Git commit SHA)"
            )

    return errors


def main() -> int:
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT
    errors = check_claude_plugin_versions(root)
    for error in errors:
        print(error)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
