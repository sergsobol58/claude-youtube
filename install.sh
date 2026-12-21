#!/usr/bin/env bash
set -euo pipefail

# Installs the youtube skill once and shares it between Codex and Claude Code:
#   ~/.agents/skills/youtube   the files (Codex reads this folder)
#   ~/.claude/skills/youtube   a symlink to them (Claude Code reads this one)
#
# Run it from a checkout to install that checkout, or on its own to download.

REPO_URL="${YOUTUBE_SKILL_REPO:-https://github.com/sergsobol58/claude-youtube}"
SHARED="${HOME}/.agents/skills/youtube"
CLAUDE="${HOME}/.claude/skills/youtube"
BACKUPS="${HOME}/.config/youtube-skill/backups"
TEMP_DIR=""

cleanup() { if [ -n "${TEMP_DIR}" ]; then rm -rf "${TEMP_DIR}"; fi; }
trap cleanup EXIT

# Move an existing copy out of the skill folders, so it is neither lost nor
# listed as a second skill. A symlink is only a pointer, so it is just removed.
set_aside() {
    if [ -L "$1" ]; then
        rm "$1"
    elif [ -e "$1" ]; then
        mkdir -p "${BACKUPS}"
        local dest
        dest="$(mktemp -d "${BACKUPS}/$(date +%Y%m%d-%H%M%S)-XXXX")"
        mv "$1" "${dest}/youtube"
        echo "Previous copy saved to ${dest}/youtube"
    fi
}

main() {
    local here src
    here="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" && pwd)"
    if [ -f "${here}/skills/claude-youtube/SKILL.md" ]; then
        src="${here}/skills/claude-youtube"
    else
        command -v git >/dev/null 2>&1 || { echo "Error: git is required."; exit 1; }
        TEMP_DIR="$(mktemp -d)"
        echo "Downloading ${REPO_URL}..."
        git clone --quiet --depth 1 "${REPO_URL}" "${TEMP_DIR}/repo"
        src="${TEMP_DIR}/repo/skills/claude-youtube"
    fi

    mkdir -p "$(dirname "${SHARED}")" "$(dirname "${CLAUDE}")"
    set_aside "${SHARED}"
    set_aside "${CLAUDE}"
    cp -R "${src}" "${SHARED}"
    find "${SHARED}" -name '__pycache__' -type d -prune -exec rm -rf {} +
    ln -s "../../.agents/skills/youtube" "${CLAUDE}"

    echo "Installed: ${SHARED}"
    echo "  Claude Code:  /youtube audit"
    echo "  Codex:        \$youtube audit"
    echo "Restart either app if the skill does not appear."
}

main "$@"
