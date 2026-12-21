"""
Agent-neutral locations for credentials and cached data.

Default: ~/.config/youtube-skill (override with YOUTUBE_SKILL_HOME).
Credential files already saved under ~/.claude by older versions are still found.

Cache writes are best effort: sandboxed agents may not be allowed to write to
the home directory, and a script must still print its result in that case.
"""

import json
import os
from pathlib import Path

LEGACY_DIR = Path.home() / ".claude"


def config_dir():
    """Return the base directory for this skill's private files."""
    override = os.environ.get("YOUTUBE_SKILL_HOME")
    return Path(override).expanduser() if override else Path.home() / ".config" / "youtube-skill"


def cache_dir():
    """Return the cache directory (not created here)."""
    return config_dir() / "cache"


def _prefer(new, legacy):
    return legacy if legacy.exists() and not new.exists() else new


def credentials_path():
    return _prefer(config_dir() / "credentials.json", LEGACY_DIR / "youtube-credentials.json")


def client_secrets_path():
    return _prefer(config_dir() / "client_secrets.json", LEGACY_DIR / "youtube_client_secrets.json")


def token_path():
    return _prefer(config_dir() / "oauth_token.json", LEGACY_DIR / ".tmp" / "youtube_oauth_token.json")


def read_json(path):
    """Return parsed JSON, or None if the file is missing or unreadable."""
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def write_json(path, data):
    """Write JSON if possible. Return True on success, False if not permitted."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        return True
    except OSError:
        return False


def write_private(path, text):
    """Write a secret so that only the current user can read it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text)
    os.chmod(path, 0o600)
