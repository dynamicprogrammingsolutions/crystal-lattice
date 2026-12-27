# What up.sh runs on a new Windows machine, as the system account, through
# SSM. The words in capitals between two at signs are filled in by up.sh.
#
#   1. the OpenSSH server: the build is driven over SSH, through a forward;
#   2. long paths, which the tool's installer needs under a long user name;
#   3. the setup script of the package with the files it reads. The tools go
#      to folders every account reaches, named by three machine-wide
#      variables, because the account that builds is another one.

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

Write-Output "== OpenSSH server"
$capability = Get-WindowsCapability -Online -Name "OpenSSH.Server*" | Select-Object -First 1
if ($capability.State -ne "Installed") {
    $null = Add-WindowsCapability -Online -Name $capability.Name
}
Set-Service -Name sshd -StartupType Automatic
Start-Service -Name sshd
# An administrator's key: the session is elevated, as on a machine set up by hand.
$key = "C:\ProgramData\ssh\administrators_authorized_keys"
[IO.File]::WriteAllText($key, "@@PUBLIC_KEY@@`n")
& icacls.exe $key /inheritance:r /grant "Administrators:F" /grant "SYSTEM:F" | Out-Null
Restart-Service -Name sshd

Write-Output "== long paths"
$null = New-ItemProperty `
    -Path "HKLM:\SYSTEM\CurrentControlSet\Control\FileSystem" `
    -Name "LongPathsEnabled" `
    -Value 1 `
    -PropertyType DWORD `
    -Force

Write-Output "== the build tools"
$root = "C:\crystal-lattice-build-tools"
# Laid out as in the package: the setup script sits in scripts\ and reads
# windows-tools.txt beside it and the other files one level up.
$null = New-Item -ItemType Directory -Force -Path "$root\tools", "$root\cargo", "$root\rustup", "$root\src-tauri", "$root\scripts"
$variables = @{
    CRYSTAL_LATTICE_BUILD_TOOLS = "$root\tools"
    CARGO_HOME = "$root\cargo"
    RUSTUP_HOME = "$root\rustup"
}
foreach ($entry in $variables.GetEnumerator()) {
    [Environment]::SetEnvironmentVariable($entry.Key, $entry.Value, "Machine")
    Set-Item -Path "env:$($entry.Key)" -Value $entry.Value
}
$files = @(
    @{ Path = "scripts\setup-windows-build-vm.ps1"; Bytes = "@@SETUP@@" },
    @{ Path = "scripts\windows-tools.txt"; Bytes = "@@TOOLS@@" },
    @{ Path = ".node-version"; Bytes = "@@NODE_VERSION@@" },
    @{ Path = "src-tauri\rust-toolchain.toml"; Bytes = "@@RUST_TOOLCHAIN@@" }
)
foreach ($file in $files) {
    [IO.File]::WriteAllBytes((Join-Path $root $file.Path), [Convert]::FromBase64String($file.Bytes))
}
& (Join-Path $root "scripts\setup-windows-build-vm.ps1") -ToolsDirectory "$root\tools"
Write-Output "== done"
