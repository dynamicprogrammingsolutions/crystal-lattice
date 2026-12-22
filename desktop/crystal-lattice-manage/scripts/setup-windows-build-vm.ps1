# One-time setup of a Windows machine for building the management application.
#
# Run in an elevated PowerShell on a Windows ARM64 machine (a UTM machine
# driven over SSH, or any Windows machine). It installs, without prompts:
#
#   Visual Studio Build Tools 2022 with the C++ tools for ARM64 and x64 and
#   the Windows 11 SDK,
#   LLVM (clang), which a compiled dependency looks for,
#   Rust (the toolchain pinned in TOOLCHAIN) for both Windows targets,
#   Node.js (the version in NODE_VERSION) as a zip, without an installer.
#
# Downloads go through curl.exe. On 2026-12-21 Invoke-WebRequest saved an
# HTML page in place of the bootstrapper on one machine.
#
# It changes no PATH: `scripts/build.py` sets the PATH of its own session.
# A transcript is written to %TEMP%\crystal-lattice-build-tools.log.
#
# The OpenSSH sessions of an administrator are elevated on Windows 11, so
# the script can be started over SSH.

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

$TOOLCHAIN = "1.93.1"
$NODE_VERSION = "20.19.5"
$TOOLS = Join-Path $env:USERPROFILE "tools"

Start-Transcript -Path (Join-Path $env:TEMP "crystal-lattice-build-tools.log") -Force
$clock = [Diagnostics.Stopwatch]::StartNew()

function Get-File([string]$Url, [string]$Path) {
    # curl follows the redirect (aka.ms) and fails on an error page, where
    # Invoke-WebRequest of Windows PowerShell once saved an HTML page as the file.
    if (-not (Test-Path -LiteralPath $Path)) {
        Write-Host "downloading $Url"
        & curl.exe --fail --location --silent --show-error --retry 3 --output $Path $Url
        if ($LASTEXITCODE -ne 0) { throw "the download failed: $Url" }
    }
    # What came back must be what the name says: MZ for a program, PK for a zip.
    $head = [IO.File]::ReadAllBytes($Path)[0..1]
    $wanted = if ($Path.EndsWith(".zip")) { @(80, 75) } else { @(77, 90) }
    if ($head[0] -ne $wanted[0] -or $head[1] -ne $wanted[1]) {
        Remove-Item -LiteralPath $Path -Force
        throw "what came back from $Url is not the file it names (its first bytes are $($head -join ','))"
    }
    return $Path
}

try {
    Write-Host "== Visual Studio Build Tools 2022 (ARM64)"
    # The regular bootstrapper; on an ARM64 machine it installs the Arm64
    # tools (https://aka.ms/winonarm). There is no vs_BuildToolsARM64 short link:
    # that address leads to a search page.
    $bootstrapper = Get-File "https://aka.ms/vs/17/release/vs_BuildTools.exe" (Join-Path $env:TEMP "vs_BuildTools.exe")
    $process = Start-Process -FilePath $bootstrapper -Wait -PassThru -ArgumentList @(
        "--quiet", "--wait", "--norestart", "--nocache",
        "--add", "Microsoft.VisualStudio.Workload.VCTools",
        "--add", "Microsoft.VisualStudio.Component.VC.Tools.x86.x64",
        "--add", "Microsoft.VisualStudio.Component.VC.Tools.ARM64",
        # The Windows SDK: its libraries are linked, and its resource compiler
        # makes the application's icon and manifest. The workload alone does
        # not bring it.
        "--add", "Microsoft.VisualStudio.Component.Windows11SDK.26100"
    )
    Write-Host "Build Tools exit code: $($process.ExitCode) (0 is success, 3010 is success with a restart due) after $([int]$clock.Elapsed.TotalMinutes) minutes"
    $vswhere = Join-Path ${env:ProgramFiles(x86)} "Microsoft Visual Studio\Installer\vswhere.exe"
    if (Test-Path -LiteralPath $vswhere) {
        $installation = & $vswhere -all -products * -property installationPath
        Write-Host "installed at: $installation"
    } else {
        Write-Host "vswhere.exe is missing: the Build Tools did not install"
        exit 1
    }

    Write-Host "== Rust $TOOLCHAIN"
    $rustup = Get-File "https://static.rust-lang.org/rustup/dist/aarch64-pc-windows-msvc/rustup-init.exe" (Join-Path $env:TEMP "rustup-init.exe")
    & $rustup -y --no-modify-path --profile minimal --default-host aarch64-pc-windows-msvc --default-toolchain $TOOLCHAIN
    if ($LASTEXITCODE -ne 0) { throw "rustup-init failed" }
    $cargoBin = Join-Path $env:USERPROFILE ".cargo\bin"
    & (Join-Path $cargoBin "rustup.exe") target add "x86_64-pc-windows-msvc" --toolchain $TOOLCHAIN
    & (Join-Path $cargoBin "rustc.exe") --version

    Write-Host "== Node.js $NODE_VERSION"
    $zip = Join-Path $env:TEMP "node.zip"
    if (-not (Test-Path -LiteralPath $zip)) {
        $zip = Get-File "https://nodejs.org/dist/v$NODE_VERSION/node-v$NODE_VERSION-win-arm64.zip" $zip
    }
    Expand-Archive -LiteralPath $zip -DestinationPath $TOOLS -Force
    $node = Join-Path $TOOLS "node-v$NODE_VERSION-win-arm64"
    & (Join-Path $node "node.exe") --version

    Write-Host "== LLVM"
    # A C library compiled with a dependency (ring) looks for clang when it
    # does not find the MSVC compiler the way it expects on an ARM64 host.
    & winget install --id LLVM.LLVM -e --silent --accept-package-agreements --accept-source-agreements --disable-interactivity
    Write-Host "clang: $(Test-Path (Join-Path $env:ProgramFiles 'LLVM\bin\clang.exe'))"

    Write-Host "== done after $([int]$clock.Elapsed.TotalMinutes) minutes"
    Write-Host "installation path: $installation"
    Write-Host "cargo bin: $cargoBin"
    Write-Host "node: $node"
} finally {
    Stop-Transcript
}
