#!/usr/bin/env bash
set -euo pipefail

# Sync skill content from upstream source repositories into this aggregator.
#
# Each entry below maps:
#   <upstream repo> : <upstream subpath>
#     -> <plugin destination>
#     -> <standalone destination>
#
# Paths are hardcoded on purpose. If upstream layout changes, this script must
# be updated explicitly so the change goes through review.

TMP_BASE="${RUNNER_TEMP:-${TMPDIR:-/tmp}}"
WORKDIR="$(cd "$(mktemp -d "${TMP_BASE%/}/skill-sync.XXXXXX")" && pwd)"
EMPTY_HOME="$WORKDIR/empty-home"
mkdir -p "$EMPTY_HOME"
trap 'rm -rf "$WORKDIR"' EXIT

SUMMARY_FILE="${SUMMARY_FILE:-$TMP_BASE/sync-summary.md}"
: > "$SUMMARY_FILE"

record_skipped_skill() {
    local skill_name="$1"
    local upstream_repo="$2"
    echo "::warning::Skipping $skill_name: $upstream_repo is not publicly accessible for unauthenticated sync" >&2
    printf -- "- **%s**: skipped (\`%s\` is not publicly accessible)\n" \
        "$skill_name" "$upstream_repo" \
        >> "$SUMMARY_FILE"
}

sync_skill() {
    local upstream_repo="$1"
    local upstream_subpath="$2"
    local plugin_dest="$3"
    local standalone_dest="$4"
    local skill_name="$5"

    local clone_dir unavailable_marker
    clone_dir="$WORKDIR/$(echo "$upstream_repo" | tr '/' '_')"
    unavailable_marker="$clone_dir.unavailable"

    if [ -f "$unavailable_marker" ]; then
        record_skipped_skill "$skill_name" "$upstream_repo"
        return 0
    fi

    if [ ! -d "$clone_dir" ]; then
        echo "Cloning $upstream_repo..."
        # Isolate the clone environment and disable all credential/config sources
        # (GIT_ASKPASS, SSH_ASKPASS, ~/.gitconfig insteadOf, ~/.netrc, local
        # .git/config extraheader, etc.) so clones stay strictly unauthenticated
        # in both CI and local developer environments.
        if ! (
            cd "$WORKDIR" && env \
                -u GIT_ASKPASS \
                -u SSH_ASKPASS \
                -u GIT_CONFIG_PARAMETERS \
                -u GIT_CONFIG_COUNT \
                -u GIT_DIR \
                -u GIT_WORK_TREE \
                HOME="$EMPTY_HOME" \
                XDG_CONFIG_HOME="$EMPTY_HOME" \
                GIT_CONFIG_GLOBAL=/dev/null \
                GIT_CONFIG_NOSYSTEM=1 \
                GIT_TERMINAL_PROMPT=0 \
                git \
                -c credential.helper= \
                -c credential.https://github.com.helper= \
                -c core.askPass= \
                -c http.extraheader= \
                -c http.https://github.com/.extraheader= \
                clone --depth=1 \
                "https://github.com/$upstream_repo.git" "$clone_dir"
        ); then
            rm -rf "$clone_dir"
            # pydantic/logfire-cli is an internal repository; skip it rather than
            # failing the entire sync or requiring private credentials in public CI.
            if [ "$upstream_repo" = "pydantic/logfire-cli" ]; then
                : > "$unavailable_marker"
                record_skipped_skill "$skill_name" "$upstream_repo"
                return 0
            fi
            exit 1
        fi
    fi

    local upstream_sha
    upstream_sha="$(git -C "$clone_dir" rev-parse HEAD)"

    local source_dir="$clone_dir/$upstream_subpath"
    if [ ! -d "$source_dir" ]; then
        echo "ERROR: $upstream_repo:$upstream_subpath not found at HEAD ($upstream_sha)" >&2
        exit 1
    fi

    # rsync --delete: plugin_dest and standalone_dest are mirrors of upstream;
    # any local-only files there will be removed. See CONTRIBUTING.md.
    echo "Syncing $skill_name from $upstream_repo@${upstream_sha:0:7}"
    mkdir -p "$plugin_dest" "$standalone_dest"
    rsync -a --delete "$source_dir/" "$plugin_dest/"
    rsync -a --delete "$source_dir/" "$standalone_dest/"

    printf -- "- **%s**: \`%s@%s\` (\`%s\`)\n" \
        "$skill_name" "$upstream_repo" "${upstream_sha:0:7}" "$upstream_subpath" \
        >> "$SUMMARY_FILE"
}

# Native-MCP entrypoints are owned here, not overwritten from the CLI bundle.
# Validate before any mirrors are modified; process substitution would hide a
# failed validator from `set -e`.
sources="$(python3 scripts/logfire_skill_sources.py --external)"
while IFS=$'\t' read -r skill repository source_path; do
    [ -n "$skill" ] || continue
    sync_skill \
        "$repository" \
        "$source_path" \
        "plugins/logfire/skills/$skill" \
        "skills/$skill" \
        "$skill"
done <<< "$sources"

sync_skill \
    "pydantic/pydantic-ai" \
    "pydantic_ai_slim/pydantic_ai/.agents/skills/advising-pydantic-ai-repos" \
    "plugins/ai/skills/advising-pydantic-ai-repos" \
    "skills/advising-pydantic-ai-repos" \
    "advising-pydantic-ai-repos"

sync_skill \
    "pydantic/pydantic-ai" \
    "pydantic_ai_slim/pydantic_ai/.agents/skills/building-pydantic-ai-agents" \
    "plugins/ai/skills/building-pydantic-ai-agents" \
    "skills/building-pydantic-ai-agents" \
    "building-pydantic-ai-agents"

sync_skill \
    "pydantic/pydantic-ai" \
    "pydantic_ai_slim/pydantic_ai/.agents/skills/migrating-agno-to-pydantic-ai" \
    "plugins/ai/skills/migrating-agno-to-pydantic-ai" \
    "skills/migrating-agno-to-pydantic-ai" \
    "migrating-agno-to-pydantic-ai"

sync_skill \
    "pydantic/pydantic-ai" \
    "pydantic_ai_slim/pydantic_ai/.agents/skills/migrating-claude-agent-sdk-to-pydantic-ai" \
    "plugins/ai/skills/migrating-claude-agent-sdk-to-pydantic-ai" \
    "skills/migrating-claude-agent-sdk-to-pydantic-ai" \
    "migrating-claude-agent-sdk-to-pydantic-ai"

sync_skill \
    "pydantic/pydantic-ai" \
    "pydantic_ai_slim/pydantic_ai/.agents/skills/migrating-google-adk-to-pydantic-ai" \
    "plugins/ai/skills/migrating-google-adk-to-pydantic-ai" \
    "skills/migrating-google-adk-to-pydantic-ai" \
    "migrating-google-adk-to-pydantic-ai"

sync_skill \
    "pydantic/pydantic-ai" \
    "pydantic_ai_slim/pydantic_ai/.agents/skills/migrating-langchain-to-pydantic-ai" \
    "plugins/ai/skills/migrating-langchain-to-pydantic-ai" \
    "skills/migrating-langchain-to-pydantic-ai" \
    "migrating-langchain-to-pydantic-ai"

sync_skill \
    "pydantic/pydantic-ai" \
    "pydantic_ai_slim/pydantic_ai/.agents/skills/migrating-mastra-to-pydantic-ai" \
    "plugins/ai/skills/migrating-mastra-to-pydantic-ai" \
    "skills/migrating-mastra-to-pydantic-ai" \
    "migrating-mastra-to-pydantic-ai"

sync_skill \
    "pydantic/pydantic-ai" \
    "pydantic_ai_slim/pydantic_ai/.agents/skills/migrating-openai-agents-sdk-to-pydantic-ai" \
    "plugins/ai/skills/migrating-openai-agents-sdk-to-pydantic-ai" \
    "skills/migrating-openai-agents-sdk-to-pydantic-ai" \
    "migrating-openai-agents-sdk-to-pydantic-ai"

sync_skill \
    "pydantic/pydantic-ai" \
    "pydantic_ai_slim/pydantic_ai/.agents/skills/migrating-pi-to-pydantic-ai" \
    "plugins/ai/skills/migrating-pi-to-pydantic-ai" \
    "skills/migrating-pi-to-pydantic-ai" \
    "migrating-pi-to-pydantic-ai"

sync_skill \
    "pydantic/pydantic-ai" \
    "pydantic_ai_slim/pydantic_ai/.agents/skills/migrating-vercel-ai-sdk-and-eve-to-pydantic-ai" \
    "plugins/ai/skills/migrating-vercel-ai-sdk-and-eve-to-pydantic-ai" \
    "skills/migrating-vercel-ai-sdk-and-eve-to-pydantic-ai" \
    "migrating-vercel-ai-sdk-and-eve-to-pydantic-ai"

sync_skill \
    "pydantic/pydantic-ai" \
    "src/pydantic_ai_harness/pydantic_ai_harness/.agents/skills/pydantic-ai-harness" \
    "plugins/pydantic-ai-harness/skills/pydantic-ai-harness" \
    "skills/pydantic-ai-harness" \
    "pydantic-ai-harness"

sync_skill \
    "pydantic/pydantic-ai" \
    "src/pydantic_ai_harness/pydantic_ai_harness/.agents/skills/migrating-deep-agents-to-pydantic-ai-harness" \
    "plugins/pydantic-ai-harness/skills/migrating-deep-agents-to-pydantic-ai-harness" \
    "skills/migrating-deep-agents-to-pydantic-ai-harness" \
    "migrating-deep-agents-to-pydantic-ai-harness"

sync_skill \
    "pydantic/pydantic" \
    ".agents/skills/pydantic" \
    "plugins/pydantic/skills/pydantic" \
    "skills/pydantic" \
    "pydantic"

echo
echo "Sync complete. Summary:"
cat "$SUMMARY_FILE"
