# Copyright (C) 2026 jkatz5671
# SPDX-License-Identifier: GPL-3.0-only

# Install Silkscreen Knockout into the KiCad user scripting-plugins directory.
# Usage: powershell -ExecutionPolicy Bypass -File install.ps1 [kicad-version]
param([string]$Version = "10.0")

$ErrorActionPreference = "Stop"
$Here = Split-Path -Parent $MyInvocation.MyCommand.Path
$SourceDir = Join-Path $Here "silkscreen-knockout"

if (-not (Test-Path (Join-Path $SourceDir "__init__.py"))) {
    throw "Cannot find silkscreen-knockout next to this script."
}

$PluginsDir = Join-Path $env:USERPROFILE "Documents\KiCad\$Version\scripting\plugins"
$Target = Join-Path $PluginsDir "silkscreen-knockout"

New-Item -ItemType Directory -Force -Path $PluginsDir | Out-Null
if (Test-Path $Target) {
    Remove-Item -Recurse -Force $Target
}
Copy-Item -Recurse -Force $SourceDir $PluginsDir

Write-Host "Installed to $Target"
Write-Host "Restart KiCad, then use Tools > External Plugins > Silkscreen Knockout."
