#!/usr/bin/env pwsh
# Installs the youtube skill for Claude Code and Codex on Windows.
# Files are copied to both locations, because symlinks need extra rights.

$ErrorActionPreference = "Stop"

Write-Host "=== Installing claude-youtube ===" -ForegroundColor Cyan
Write-Host ""

# Check prerequisites
try {
    git --version | Out-Null
    Write-Host "Git detected" -ForegroundColor Green
} catch {
    Write-Host "Error: Git is required but not installed." -ForegroundColor Red
    exit 1
}

# Set paths
$SkillDirs = @(
    "$env:USERPROFILE\.agents\skills\youtube",
    "$env:USERPROFILE\.claude\skills\youtube"
)
$BackupRoot = "$env:USERPROFILE\.config\youtube-skill\backups"
$RepoUrl = "https://github.com/sergsobol58/claude-youtube"

# Clone to temp directory
$TempDir = Join-Path $env:TEMP "claude-youtube-install-$(Get-Random)"

try {
    Write-Host "Downloading claude-youtube..." -ForegroundColor Yellow
    git clone --quiet --depth 1 $RepoUrl $TempDir
    if ($LASTEXITCODE -ne 0) { throw "git clone failed" }

    # Copy skill files
    Write-Host "Installing skill files..." -ForegroundColor Yellow
    foreach ($SkillDir in $SkillDirs) {
        if (Test-Path $SkillDir) {
            $Backup = Join-Path $BackupRoot "$(Get-Date -Format yyyyMMdd-HHmmss)-$(Get-Random)"
            New-Item -ItemType Directory -Force -Path $Backup | Out-Null
            Move-Item $SkillDir $Backup
            Write-Host "Previous copy saved to $Backup"
        }
        New-Item -ItemType Directory -Force -Path $SkillDir | Out-Null
        Copy-Item -Recurse -Force (Join-Path $TempDir "skills\claude-youtube\*") $SkillDir
    }
} catch {
    Write-Host "Installation failed: $($_.Exception.Message)" -ForegroundColor Red
    throw
} finally {
    if (Test-Path $TempDir) {
        Remove-Item -Recurse -Force $TempDir
    }
}

Write-Host ""
Write-Host "claude-youtube installed successfully!" -ForegroundColor Green
Write-Host ""
Write-Host "Usage:" -ForegroundColor Cyan
Write-Host "  Claude Code:  /youtube audit"
Write-Host '  Codex:        $youtube audit'
