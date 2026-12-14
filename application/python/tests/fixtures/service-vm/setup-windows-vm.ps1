# One-time setup of a Windows VM for the Crystal Lattice service tests.
#
# Run inside the VM, in an *elevated* PowerShell (right-click Start button ->
# Terminal (Admin)), after Windows is installed and has network:
#
#   Set-ExecutionPolicy -Scope Process Bypass -Force
#   .\setup-windows-vm.ps1
#
# It enables the OpenSSH server (key login for the current user), opens the
# firewall for it, and installs Python for the venv the test harness builds.
# The public key below is the maintainer's default identity; replace it with
# yours if another machine drives the harness.

$ErrorActionPreference = "Stop"
$PublicKey = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIBN9hPqpyAqgin8wbHPuxoAGY1vI82r/U8+h9aFVr+xv qsevenn@DESKTOP-2AQ33O1"

Write-Host "[1/4] Enabling OpenSSH Server"
# OpenSSH Server is a Feature on Demand: Windows downloads it from Windows
# Update. This can take 3-15 minutes on a fresh VM and prints little; the
# progress bar is intentionally not suppressed. Already installed -> skip.
$sshCapability = Get-WindowsCapability -Online -Name OpenSSH.Server~~~~0.0.1.0
if ($sshCapability.State -ne "Installed") {
    Write-Host "      downloading from Windows Update; this can take several minutes..."
    $ProgressPreference = "SilentlyContinue"   # keeps the progress bar from slowing the download
    $result = Add-WindowsCapability -Online -Name OpenSSH.Server~~~~0.0.1.0
    $ProgressPreference = "Continue"
    if ($result.RestartNeeded) { Write-Warning "Windows asks for a restart before OpenSSH is fully available." }
} else {
    Write-Host "      already installed"
}
Start-Service sshd
Set-Service -Name sshd -StartupType Automatic
# Windows 11 scopes the rule the capability creates to the Private profile; a
# VM network is usually classified Public, which would still block SSH.
if (-not (Get-NetFirewallRule -Name "OpenSSH-Server-In-TCP" -ErrorAction SilentlyContinue)) {
    New-NetFirewallRule -Name "OpenSSH-Server-In-TCP" -DisplayName "OpenSSH Server (sshd)" `
        -Enabled True -Profile Any -Direction Inbound -Protocol TCP -Action Allow -LocalPort 22 | Out-Null
} else {
    Set-NetFirewallRule -Name "OpenSSH-Server-In-TCP" -Profile Any
}

Write-Host "[2/4] Authorizing the SSH key for $($env:USERNAME)"
$userKeys = Join-Path $env:USERPROFILE ".ssh\authorized_keys"
New-Item -ItemType Directory -Force -Path (Split-Path $userKeys) | Out-Null
if (-not (Test-Path $userKeys) -or -not (Select-String -Path $userKeys -SimpleMatch $PublicKey -Quiet)) {
    Add-Content -Path $userKeys -Value $PublicKey
}
# Members of Administrators are matched to this file by sshd's default config.
$adminKeys = "C:\ProgramData\ssh\administrators_authorized_keys"
New-Item -ItemType Directory -Force -Path "C:\ProgramData\ssh" | Out-Null
if (-not (Test-Path $adminKeys) -or -not (Select-String -Path $adminKeys -SimpleMatch $PublicKey -Quiet)) {
    Add-Content -Path $adminKeys -Value $PublicKey
}
icacls $adminKeys /inheritance:r /grant "Administrators:F" /grant "SYSTEM:F" | Out-Null
Restart-Service sshd

Write-Host "[3/4] Installing Python (winget)"
# winget's progress bar repaints the whole window; on a VM that is slower
# than the download itself.
$ProgressPreference = "SilentlyContinue"
winget install --id Python.Python.3.12 --exact --silent --scope user `
    --accept-package-agreements --accept-source-agreements --disable-interactivity
$ProgressPreference = "Continue"
# PowerShell does not stop on a native command's exit code: check it.
if ($LASTEXITCODE -ne 0) { throw "winget failed to install Python (exit $LASTEXITCODE). See Settings > Apps > Installed apps." }
# Make python visible to new SSH sessions (the installer edits the user PATH).
$machinePath = [Environment]::GetEnvironmentVariable("Path", "Machine")
$userPath = [Environment]::GetEnvironmentVariable("Path", "User")
$pythonDirs = @(Get-ChildItem "$env:LOCALAPPDATA\Programs\Python" -Directory -ErrorAction SilentlyContinue) +
    @(Get-ChildItem "$env:LOCALAPPDATA\Programs\Python" -Directory -ErrorAction SilentlyContinue |
        ForEach-Object { Join-Path $_.FullName "Scripts" }) |
    ForEach-Object { if ($_ -is [System.IO.DirectoryInfo]) { $_.FullName } else { $_ } }
foreach ($dir in $pythonDirs) { if ($userPath -notlike "*$dir*") { $userPath = "$userPath;$dir" } }
[Environment]::SetEnvironmentVariable("Path", $userPath, "User")

Write-Host "[4/4] Done. From the host, connect with: ssh $env:USERNAME@<vm-ip>"
ipconfig | Select-String "IPv4"
