#!/usr/bin/env bash
set -euo pipefail

# Ensure standalone skills/ copies stay byte-identical to plugin sources, and
# that Claude Code plugin manifests omit pinned versions.
#
# A recursive diff enforces the "plugin dir == standalone dir" invariant for
# each skill without depending on a hand-curated file list, which would go stale
# the moment a skill adds a new file.

exit_code=0

if ! python3 - <<'PY'
import json, pathlib, sys
root = pathlib.Path(".").resolve()
try: mp = json.loads((root / ".claude-plugin/marketplace.json").read_text(encoding="utf-8"))
except (OSError, json.JSONDecodeError) as e: sys.exit(f"INVALID .claude-plugin/marketplace.json: {e}")
plugins = mp.get("plugins") if isinstance(mp, dict) else None
if not isinstance(plugins, list) or not plugins: sys.exit("INVALID .claude-plugin/marketplace.json: expected non-empty plugins list")
errors, manifests = [], {p.resolve() for p in root.glob("plugins/*/.claude-plugin/plugin.json")}
for i, entry in enumerate(plugins):
    if not isinstance(entry, dict): errors.append(f"INVALID plugin entry {i} in .claude-plugin/marketplace.json"); continue
    if "version" in entry: errors.append(f"PINNED version in .claude-plugin/marketplace.json ({entry.get('name', i)!r})")
    if isinstance(src := entry.get("source"), str) and src.startswith("./"):
        p = (root / src / ".claude-plugin/plugin.json").resolve()
        if p.is_relative_to(root): manifests.add(p)
        else: errors.append(f"INVALID plugin source outside repo: {src}")
for p in sorted(manifests):
    rel = p.relative_to(root) if p.is_relative_to(root) else p
    try: data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e: errors.append(f"MISSING or invalid {rel}: {e}")
    else:
        if not isinstance(data, dict): errors.append(f"INVALID {rel}: expected JSON object")
        elif "version" in data: errors.append(f"PINNED version in {rel}")
if errors: sys.exit("\n".join(errors))
PY
then
    exit_code=1
fi

check_dir_sync() {
    local plugin_dir="$1"
    local standalone_dir="$2"

    if [ ! -d "$plugin_dir" ]; then
        echo "MISSING plugin dir: $plugin_dir"
        exit_code=1
        return
    fi

    if [ ! -d "$standalone_dir" ]; then
        echo "MISSING standalone dir: $standalone_dir (should mirror $plugin_dir)"
        exit_code=1
        return
    fi

    if ! diff -rq "$plugin_dir" "$standalone_dir"; then
        echo "OUT OF SYNC: $standalone_dir does not match $plugin_dir"
        echo "  Run: rsync -a --delete '$plugin_dir/' '$standalone_dir/'"
        exit_code=1
    fi
}

logfire_skills="$(python3 scripts/logfire_skill_sources.py --names)"
while IFS= read -r skill; do
    check_dir_sync "plugins/logfire/skills/$skill" "skills/$skill"
done <<< "$logfire_skills"

check_dir_sync \
    plugins/ai/skills/advising-pydantic-ai-repos \
    skills/advising-pydantic-ai-repos

check_dir_sync \
    plugins/ai/skills/building-pydantic-ai-agents \
    skills/building-pydantic-ai-agents

check_dir_sync \
    plugins/ai/skills/migrating-agno-to-pydantic-ai \
    skills/migrating-agno-to-pydantic-ai

check_dir_sync \
    plugins/ai/skills/migrating-claude-agent-sdk-to-pydantic-ai \
    skills/migrating-claude-agent-sdk-to-pydantic-ai

check_dir_sync \
    plugins/ai/skills/migrating-google-adk-to-pydantic-ai \
    skills/migrating-google-adk-to-pydantic-ai

check_dir_sync \
    plugins/ai/skills/migrating-langchain-to-pydantic-ai \
    skills/migrating-langchain-to-pydantic-ai

check_dir_sync \
    plugins/ai/skills/migrating-mastra-to-pydantic-ai \
    skills/migrating-mastra-to-pydantic-ai

check_dir_sync \
    plugins/ai/skills/migrating-openai-agents-sdk-to-pydantic-ai \
    skills/migrating-openai-agents-sdk-to-pydantic-ai

check_dir_sync \
    plugins/ai/skills/migrating-pi-to-pydantic-ai \
    skills/migrating-pi-to-pydantic-ai

check_dir_sync \
    plugins/ai/skills/migrating-vercel-ai-sdk-and-eve-to-pydantic-ai \
    skills/migrating-vercel-ai-sdk-and-eve-to-pydantic-ai

check_dir_sync \
    plugins/pydantic-ai-harness/skills/pydantic-ai-harness \
    skills/pydantic-ai-harness

check_dir_sync \
    plugins/pydantic-ai-harness/skills/migrating-deep-agents-to-pydantic-ai-harness \
    skills/migrating-deep-agents-to-pydantic-ai-harness

check_dir_sync \
    plugins/pydantic/skills/pydantic \
    skills/pydantic

exit $exit_code
