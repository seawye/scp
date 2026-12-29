$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
if (-not (Test-Path ".\scp-prepare.exe")) {
    throw "Missing scp-prepare.exe. Re-extract the Launcher + Client archive."
}
# Imports the player's own pinned Minecraft install; never redistributes Mojang files.
# Java 25 JDK is needed for the original Java exporters on first preparation.
& ".\scp-prepare.exe" --prepare --complete --root $PSScriptRoot --output (Join-Path $PSScriptRoot "resources")
if ($LASTEXITCODE -ne 0) {
    throw "Resource preparation failed. Check Java 25 JDK, the pinned Minecraft install and CLIENT_SETUP.md."
}
& ".\scp-prepare.exe" --check --root $PSScriptRoot --output (Join-Path $PSScriptRoot "resources")
if ($LASTEXITCODE -ne 0) { throw "Prepared resources are incomplete; do not launch the client." }
