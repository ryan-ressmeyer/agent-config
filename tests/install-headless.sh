#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

REPO="$TMP/agent-config"
HOME_DIR="$TMP/home"
mkdir -p "$REPO/.git/hooks" "$HOME_DIR"
cp -a \
  "$ROOT/install.sh" \
  "$ROOT/scripts" \
  "$ROOT/pi" \
  "$ROOT/antigravity" \
  "$ROOT/claude" \
  "$ROOT/ponytail" \
  "$ROOT/shared" \
  "$ROOT/machines" \
  "$ROOT/skills" \
  "$REPO/"

HOME="$HOME_DIR" "$REPO/install.sh" </dev/null >/dev/null

[[ ! -e "$HOME_DIR/.pi/agent/auth.json" ]] || {
  printf 'headless install unexpectedly created auth.json\n' >&2
  exit 1
}

BLACKHOLE_SOURCE="$REPO/pi/pi-blackhole/pi-blackhole-config.json"
BLACKHOLE_TARGET="$HOME_DIR/.pi/agent/pi-blackhole/pi-blackhole-config.json"
[[ -f "$BLACKHOLE_TARGET" ]] || {
  printf 'headless install did not deploy Blackhole config\n' >&2
  exit 1
}
cmp -s "$BLACKHOLE_SOURCE" "$BLACKHOLE_TARGET" || {
  printf 'deployed Blackhole config differs from tracked source\n' >&2
  exit 1
}

[[ -L "$REPO/.git/hooks/pre-commit" ]] || {
  printf 'installer exited before completing the post-key steps\n' >&2
  exit 1
}

jq -e '.defaultProvider == "openai-codex" and .defaultModel == "gpt-6.3-astra" and .defaultThinkingLevel == "xhigh"' \
  "$HOME_DIR/.pi/agent/settings.json" >/dev/null || {
  printf 'headless install did not set the GPT-6.3 Astra default with xhigh thinking\n' >&2
  exit 1
}

MODELS="$HOME_DIR/.pi/agent/models.json"
jq -e '
  .providers["openai-codex"].modelOverrides
  | with_entries(select(.key | endswith("-astra")))
  | map_values(.contextWindow) == {"gpt-6-astra": 1050000, "gpt-6.3-astra": 1050000}
' "$MODELS" >/dev/null || {
  printf 'headless install produced unexpected Astra context overrides\n' >&2
  exit 1
}

# A Glim checkout enables Antigravity discovery without a running daemon.
MANIFEST="$HOME_DIR/.gemini/config/skills.json"
[[ ! -e "$MANIFEST" ]] || { echo 'registered Glim without a checkout' >&2; exit 1; }
GLIM="$HOME_DIR/code/glim/integrations/generic-skill/glim"
mkdir -p "$GLIM" "${MANIFEST%/*}"
touch "$GLIM/SKILL.md"
printf '%s\n' '{"entries":[{"path":"~/my-skills"}]}' >"$MANIFEST"

# The pinned Pi package checkout enables Codex discovery without a running daemon.
CODEX_GLIM="$HOME_DIR/.codex/skills/glim"
[[ ! -e "$CODEX_GLIM" && ! -L "$CODEX_GLIM" ]] || { echo 'linked Codex Glim without a Pi package' >&2; exit 1; }
PI_GLIM="$HOME_DIR/.pi/agent/git/github.com/ryan-ressmeyer/glim/integrations/generic-skill/glim"
mkdir -p "$PI_GLIM"
touch "$PI_GLIM/SKILL.md"

# Reinstallation updates the managed limit without replacing local configuration.
jq '
  .providers["openai-codex"].modelOverrides["gpt-6.3-astra"] |=
    (.contextWindow = 272000 | .maxTokens = 64000)
  | .providers.local = {baseUrl: "http://localhost:11434/v1"}
' "$MODELS" > "$TMP/models.json"
mv "$TMP/models.json" "$MODELS"
HOME="$HOME_DIR" "$REPO/install.sh" </dev/null >/dev/null
jq -e '
  .providers["openai-codex"].modelOverrides["gpt-6.3-astra"] ==
    {contextWindow: 1050000, maxTokens: 64000}
  and .providers.local == {baseUrl: "http://localhost:11434/v1"}
' "$MODELS" >/dev/null
cp "$MODELS" "$TMP/models-before.json"
HOME="$HOME_DIR" "$REPO/install.sh" </dev/null >/dev/null
cmp "$TMP/models-before.json" "$MODELS"

jq -e '.entries == [
  {path: "~/my-skills"},
  {path: "~/code/glim/integrations/generic-skill", include_only: ["glim"]}
]' "$MANIFEST" >/dev/null || { echo 'Antigravity Glim registration missing, duplicated, or clobbered local skills' >&2; exit 1; }

[[ "$(readlink "$CODEX_GLIM")" == "$PI_GLIM" ]] || { echo 'Codex Glim link missing or not pointing at the Pi package' >&2; exit 1; }

printf 'headless installation passed (Astra context, Antigravity Glim, Codex Glim, local settings, idempotence)\n'
