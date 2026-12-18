# agent-config

Personal coding-agent configuration for [pi](https://github.com/badlogic/pi-mono), [Claude Code](https://claude.ai/code), and [Codex](https://developers.openai.com/codex/cli/).

Single source of truth for:
- **Skills** (cross-tool, symlinked into each agent's discovery path)
- **Pi extensions, prompts, themes** (pi-only, symlinked into `~/.pi/agent/`)
- **Extension configuration** (installed into tool-specific and XDG config directories)
- **Global context files** (generated `AGENTS.md` / `CLAUDE.md`)
- **Settings fragments** (idempotently merged into each tool's settings.json)
- **Per-machine overrides** (hostname-keyed)

## Install

On a fresh machine:

```bash
git clone git@github.com:ryan-ressmeyer/agent-config.git ~/code/agent-config
cd ~/code/agent-config
./install.sh
```

The script is idempotent. Re-run it after pulling changes. When stdin is not interactive, installation skips OpenRouter key setup instead of prompting.

## Automatic updates in pi

The `agent-config-updater` extension checks `origin/main` in the background when pi starts. If the local checkout is clean and can be fast-forwarded, it offers to pull the changes, run `install.sh`, and reload pi's resources. If upstream changes exist but the checkout is dirty, diverged, detached, or on another branch, it warns without modifying the repository.

Run `/config-update` to check manually. The extension finds this repository through its installed extension path, so it does not depend on a fixed clone location.

## Layout

```
agent-config/
├── install.sh                  # entry point
├── skills/                     # categorized sources; individually linked into each agent
│   └── <category>/<name>/      # each skill contains SKILL.md and optional supporting files
├── pi/
│   ├── extensions/             # pi-only TS extensions
│   ├── prompts/                # pi-only /slash templates
│   ├── themes/                 # pi-only themes
│   ├── pi-blackhole/           # managed pi-blackhole configuration
│   ├── settings.fragment.json  # merged into ~/.pi/agent/settings.json
│   ├── models.fragment.json    # merged into ~/.pi/agent/models.json
│   └── keybindings.fragment.json
├── claude/
│   └── settings.fragment.json  # merged into ~/.claude/settings.json
├── shared/
│   └── AGENTS.md               # common context; prepended into all tools' context files
├── machines/
│   ├── default/                # template; copied to machines/<hostname>/ on first install
│   └── <hostname>/             # per-machine context + settings overrides
├── scripts/
│   ├── merge-json.py           # idempotent JSON fragment merger
│   ├── check-no-secrets.sh     # pre-commit hook
│   └── ...
└── docs/                       # design notes and historical plans
```

## What `install.sh` does

1. **Ensures a machine directory exists** for `$HOSTNAME` (copies from `machines/default/` if absent).
2. **Creates symlinks:**
   - Each `skills/<category>/<name>/` → `~/.claude/skills/<name>` and `~/.agents/skills/<name>`
   - `pi/{extensions,prompts,themes}/` → `~/.pi/agent/{extensions,prompts,themes}`
   - The `glim` skill from the pinned Pi package → `~/.codex/skills/glim`, when Pi has installed the package. Codex loads it at session start; it stays out of `~/.agents/skills` because Pi already loads it from the package.
3. **Installs extension configuration:** copies the Blackhole config into `~/.pi/agent/` and the Ponytail config into `${XDG_CONFIG_HOME:-$HOME/.config}/ponytail/`. Ponytail defaults to `full` mode through the shared configuration for Pi, Claude Code, and Codex. All Pi subagents load it. Scout allows Ponytail and the `ssh-inspect.ts` extension. Run `/ponytail off` to disable it for a session.
4. **Generates context files** (NOT symlinks): concatenates `machines/$HOSTNAME/context.md` + `shared/AGENTS.md` (machine first, shared second) into `~/.pi/agent/AGENTS.md`, `~/.claude/CLAUDE.md`, and `~/.codex/AGENTS.md`.
5. **Merges settings fragments** idempotently:
   - `pi/settings.fragment.json` + `machines/$HOSTNAME/settings.fragment.json` → `~/.pi/agent/settings.json`
   - `pi/keybindings.fragment.json` → `~/.pi/agent/keybindings.json`
   - `pi/models.fragment.json` → `~/.pi/agent/models.json`; sets a 1,050,000-token context window for `openai-codex/gpt-6.3-astra` and `openai-codex/gpt-6-astra` on every machine, preserving unrelated local model settings.
   - `antigravity/skills.fragment.json` → `~/.gemini/config/skills.json` when the `glim` skill is present in `~/code/glim`. Antigravity loads the skill without a startup hook. Run `/skills reload` in an open session to pick it up.
   - `claude/settings.fragment.json` → `~/.claude/settings.json`
6. **Prompts for the OpenRouter API key** during interactive installation if it is absent from `~/.pi/agent/auth.json`; headless runs skip this step.
7. **Installs the pre-commit hook** (`scripts/check-no-secrets.sh`) into this repo's `.git/hooks/`.

## Adding new skills, extensions, prompts, themes

Add resources to the matching directory.

- New skill: `skills/<category>/<name>/SKILL.md` (+ optional `references/`, `assets/`, `scripts/`)
- New pi extension: `pi/extensions/<name>.ts` (or directory)
- New pi prompt: `pi/prompts/<name>.md`
- New pi theme: `pi/themes/<name>.ts`

Re-run `./install.sh` after adding a skill so its individual links are created. Other resources appear through their existing directory links. The Pi `agent-bell.ts` extension is a regular file in `pi/extensions/`; it no longer depends on the Ubuntu configuration checkout.

## Remote file discovery in pi

`ssh_inspect` accepts structured arguments, not shell commands. Scout can use it for bounded remote discovery.

```json
{"host":"user@machine.tailnet.ts.net","operation":"read","path":"~/code/project/README.md","offset":1,"limit":100}
{"host":"lab-alias","operation":"ls","path":"/srv/project"}
{"host":"100.101.2.3","operation":"find","path":"/srv/project","pattern":"*.ts","maxDepth":5}
{"host":"lab-alias","operation":"grep","path":"/srv/project","pattern":"registerTool"}
```

- Any SSH destination and readable remote path is permitted, including secrets. There are no host/path allowlists. This tool is not a security sandbox or account-level read-only enforcement. Use a restricted remote account for that boundary.
- Local OpenSSH uses existing trusted identity/routing configuration, key-only noninteractive authentication, and strict known-host verification. Unknown hosts fail without prompting. Agent, X11, port/tunnel forwarding, configured local/remote commands, and connection multiplexing are disabled. Trusted SSH config may still run routing helpers (`ProxyCommand`, `ProxyJump`, `Match exec`); remote login startup files and filesystem reads may have side effects.
- Requires a POSIX-compatible remote login shell, `sh`, and GNU `timeout`, `sed`, `ls`, `find`, and `grep` on Linux. No remote installation is performed. Hosts accept aliases, DNS/IP addresses, and `user@host`; use SSH config for custom ports. Paths are literal except `~`/`~/` expands remote HOME; relative paths use the login directory. Symlinks may resolve outside the requested tree when explicitly read.
- `read` requires a readable regular file and returns line pages (`offset` 1–10,000,000; `limit` 1–2,000, default 200). Regular-file checks are not race-proof; execution limits also bound reads of changing or unusual files. `ls` includes dotfiles and escapes names. `find` matches basename globs, includes dotfiles, does not follow symlinks, and limits depth to 0–100 (default 5). `grep` searches recursively for case-sensitive literal single-line text, reports filename/line numbers, skips binary files/devices, and distinguishes no matches from errors. No shell expansion or regex matching is supported. Find/grep output uses newline-delimited names, which can be ambiguous for filenames containing newlines.
- `timeout` is 1–60 seconds (default 20) remotely; the local SSH deadline adds 3 seconds, with Pi allowing up to 5 more seconds before forced termination. Cancellation stops local SSH; the remote deadline bounds surviving operations if disconnect does not stop them. At most 64 KiB of combined stdout/stderr is captured. Results retain at most 48 KiB/1,900 lines plus status; truncation is explicit and the remainder is discarded, not saved. Narrow searches or request smaller read pages to continue.

Test without a remote connection: `node --test tests/ssh-inspect.test.mjs` (Node 24 and installed Pi required).

## Per-machine customization

Edit `machines/<hostname>/context.md` with machine-specific info the agent should know automatically (paths, hardware, use cases).

For per-machine settings overrides (different model, thinking level, permissions), edit `machines/<hostname>/settings.fragment.json`. These merge on top of the base `pi/settings.fragment.json` with fragment values winning.

Lists union rather than override, so a machine fragment can add to a list but not replace it. To drop something the base fragment adds, prefix it with `!`:

```json
{
  "packages": [
    "!npm:pi-smart-fetch"
  ]
}
```

This is how `solo` opts out of `pi-smart-fetch`, whose native `wreq-js` module needs glibc 2.34 while Ubuntu 20.04 ships 2.31. Every other machine still gets it.

Re-run `install.sh` after editing machine files to regenerate context and re-merge settings.

## Secrets

- **Never** commit `auth.json`, `.env`, or API keys. `.gitignore` and the pre-commit hook both block them.
- OpenRouter keys live in `~/.pi/agent/auth.json` (mode 600) — populated by `install.sh` on first run.

## Skill categories

- `agent-workflows/` — reusable agent process skills
- `communication/` — manuscripts, reviews, presentations, scientific figures, and style
- `infrastructure/` — machine and server operations
- `knowledge/` — literature discovery, paper summaries, and thematic synthesis
- `research-computing/` — uv workspaces and marimo notebooks
- `software/` — Python environments, Git, testing, debugging, and verification

## Sources

- [obra/superpowers](https://github.com/obra/superpowers) — process skills
- [davila7/claude-code-templates](https://github.com/davila7/claude-code-templates) — scientific skills (heavily reworked)
