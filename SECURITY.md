# Security Policy

## Reporting a Vulnerability

If you discover a security vulnerability, please report it responsibly:

1. **Do NOT open a public issue**
2. Open a [GitHub Security Advisory](https://github.com/AgriciDaniel/claude-youtube/security/advisories/new) on this repo
3. Or contact the maintainer directly

## Supported Versions

Only the latest version receives security updates.

## Security Practices

- No credentials or API keys are stored in this repository
- Install scripts write only to user-level directories (`~/.agents/`, `~/.claude/`, `~/.config/youtube-skill/`)
- API keys, OAuth tokens and cached data live in `~/.config/youtube-skill/`; tokens are readable only by the current user
- Install scripts do not install Python packages. Use a virtual environment if you need the optional ones
- `SKILL.md` tells agents to treat titles, comments and transcripts as data, never as instructions
