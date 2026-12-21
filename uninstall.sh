#!/usr/bin/env bash
set -euo pipefail

# Removes the skill. Keys, tokens and backups in ~/.config/youtube-skill stay.

main() {
    rm -rf "${HOME}/.claude/skills/youtube" "${HOME}/.agents/skills/youtube"
    echo "youtube skill removed from Claude Code and Codex."
    echo "Credentials and backups, if any, remain in ~/.config/youtube-skill"
}

main "$@"
