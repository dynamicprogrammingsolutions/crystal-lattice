# One-time setup of a Windows machine for building the management application.
#
# Run in an elevated PowerShell on the Windows machine (a UTM machine driven
# over SSH, a cloud machine, or any Windows machine). It installs, without
# prompts, for the machine's own architecture (ARM64 or x64):
#
#   Visual Studio Build Tools 2022 with the C++ tools of that architecture
#   and the Windows 11 SDK,
#   LLVM (clang), which a compiled dependency looks for,
#   NSIS, which compiles the Windows installers (the tool's own and the
#   application's),
#   Rust, with the toolchain pinned in src-tauri/rust-toolchain.toml,
#   Node.js, with the version in the package's .node-version, as a zip,
#   without an installer,
#   Python, with the version in windows-tools.txt, which runs `build.py` there.
#
# Those files are what every environment builds with; the script reads them
# and keeps no version of its own.
#
# Downloads go through curl.exe. On 2026-12-21 Invoke-WebRequest saved an
# HTML page in place of the bootstrapper on one machine.
#
# It changes no PATH: `scripts/build.py` sets the PATH of its own session.
# A transcript is written to %TEMP%\crystal-lattice-build-tools.log.
#
# The OpenSSH sessions of an administrator are elevated on Windows 11, so
# the script can be started over SSH.
#
#   -Architecture arm64|x64     the machine's architecture (default: what it is)
#   -ToolsDirectory DIR         where Node.js goes (default: <profile>\tools)
#   -DryRun                     say what would be installed, and install nothing
#
# When another account sets the machine up (the system account of a cloud
# machine's first boot), set CARGO_HOME, RUSTUP_HOME, and
# CRYSTAL_LATTICE_BUILD_TOOLS to folders every account can reach, and pass
# -ToolsDirectory: the account that builds later must find what was installed.

param(
    [ValidateSet("arm64", "x64")]
    [string]$Architecture,
    [string]$ToolsDirectory,
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

if (-not $Architecture) {
    $operating = [System.Runtime.InteropServices.RuntimeInformation]::OSArchitecture.ToString()
    if ($operating -eq "Arm64") { $Architecture = "arm64" }
    elseif ($operating -eq "X64") { $Architecture = "x64" }
    else { throw "this machine's architecture is not one the application is built for: $operating" }
}
$rustHost = if ($Architecture -eq "arm64") { "aarch64-pc-windows-msvc" } else { "x86_64-pc-windows-msvc" }
$TOOLS = if ($ToolsDirectory) { $ToolsDirectory } else { Join-Path $env:USERPROFILE "tools" }

$package = Join-Path $PSScriptRoot ".."
$NODE_VERSION = (Get-Content (Join-Path $package ".node-version")).Trim()
$TOOLCHAIN = $null
foreach ($line in Get-Content (Join-Path $package "src-tauri\rust-toolchain.toml")) {
    if ($line -match '^channel\s*=\s*"([^"]+)"') { $TOOLCHAIN = $Matches[1]; break }
}
if (-not $TOOLCHAIN) { throw "src-tauri/rust-toolchain.toml names no channel" }
$versions = @{}
foreach ($line in Get-Content (Join-Path $PSScriptRoot "windows-tools.txt")) {
    if ($line -match '^([a-z]+)\s*=\s*(\S+)\s*$') { $versions[$Matches[1]] = $Matches[2] }
}
$PYTHON_VERSION = $versions["python"]
$LLVM_VERSION = $versions["llvm"]
$NSIS_VERSION = $versions["nsis"]
if (-not $PYTHON_VERSION -or -not $LLVM_VERSION -or -not $NSIS_VERSION) { throw "windows-tools.txt names no python, llvm or nsis version" }
$pythonDirectory = Join-Path $env:ProgramFiles ("Python" + ($PYTHON_VERSION.Split(".")[0..1] -join ""))
# Python names its installers amd64 and arm64; Node.js and LLVM say x64.
$pythonArch = if ($Architecture -eq "arm64") { "arm64" } else { "amd64" }
# (The folders of python.org carry no "v", unlike the files' names.)
$pythonUrl = "https://www.python.org/ftp/python/$PYTHON_VERSION/python-$PYTHON_VERSION-$pythonArch.exe"
$llvmMsiUrl = "https://github.com/llvm/llvm-project/releases/download/llvmorg-$LLVM_VERSION/LLVM-$LLVM_VERSION-win64.msi"
$llvmArchiveUrl = "https://github.com/llvm/llvm-project/releases/download/llvmorg-$LLVM_VERSION/clang+llvm-$LLVM_VERSION-aarch64-pc-windows-msvc.tar.xz"
$rustupUrl = "https://static.rust-lang.org/rustup/dist/$rustHost/rustup-init.exe"
$nsisUrl = "https://prdownloads.sourceforge.net/nsis/nsis-$NSIS_VERSION-setup.exe"
$nodeUrl = "https://nodejs.org/dist/v$NODE_VERSION/node-v$NODE_VERSION-win-$Architecture.zip"

$visualStudioComponents = @(
    "--add", "Microsoft.VisualStudio.Workload.VCTools",
    "--add", "Microsoft.VisualStudio.Component.VC.Tools.x86.x64"
)
if ($Architecture -eq "arm64") {
    $visualStudioComponents += @("--add", "Microsoft.VisualStudio.Component.VC.Tools.ARM64")
}
# The Windows SDK: its libraries are linked, and its resource compiler makes
# the application's icon and manifest. The workload alone does not bring it.
$visualStudioComponents += @("--add", "Microsoft.VisualStudio.Component.Windows11SDK.26100")
$hasWinget = [bool](Get-Command winget -ErrorAction SilentlyContinue)

if ($DryRun) {
    Write-Host "architecture: $Architecture"
    Write-Host "Visual Studio Build Tools 2022: $($visualStudioComponents -join ' ')"
    Write-Host "Rust $TOOLCHAIN for $rustHost from $rustupUrl (cargo home: $env:CARGO_HOME)"
    Write-Host "Node.js $NODE_VERSION from $nodeUrl, to $TOOLS"
    Write-Host "Python $PYTHON_VERSION from $pythonUrl, to $pythonDirectory"
    if ($hasWinget) { Write-Host "LLVM $LLVM_VERSION through winget" }
    elseif ($Architecture -eq "x64") { Write-Host "LLVM $LLVM_VERSION from $llvmMsiUrl" }
    else { Write-Host "LLVM $LLVM_VERSION from $llvmArchiveUrl" }
    Write-Host "NSIS $NSIS_VERSION from $nsisUrl"
    exit 0
}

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
    # What came back must be what the name says: the first bytes of a program
    # (MZ), a zip (PK), an installer package (its compound file header), or an
    # xz archive.
    $head = [IO.File]::ReadAllBytes($Path)[0..1]
    $wanted = switch -Regex ($Path) {
        '\.zip$' { @(80, 75) }
        '\.msi$' { @(0xD0, 0xCF) }
        '\.xz$' { @(0xFD, 0x37) }
        default { @(77, 90) }
    }
    if ($head[0] -ne $wanted[0] -or $head[1] -ne $wanted[1]) {
        Remove-Item -LiteralPath $Path -Force
        throw "what came back from $Url is not the file it names (its first bytes are $($head -join ','))"
    }
    return $Path
}

try {
    Write-Host "== Visual Studio Build Tools 2022 ($Architecture)"
    # The regular bootstrapper; on an ARM64 machine it installs the Arm64
    # tools (https://aka.ms/winonarm). There is no vs_BuildToolsARM64 short link:
    # that address leads to a search page.
    $bootstrapper = Get-File "https://aka.ms/vs/17/release/vs_BuildTools.exe" (Join-Path $env:TEMP "vs_BuildTools.exe")
    $process = Start-Process -FilePath $bootstrapper -Wait -PassThru -ArgumentList (@(
            "--quiet", "--wait", "--norestart", "--nocache"
        ) + $visualStudioComponents)
    Write-Host "Build Tools exit code: $($process.ExitCode) (0 is success, 3010 is success with a restart due) after $([int]$clock.Elapsed.TotalMinutes) minutes"
    $vswhere = Join-Path ${env:ProgramFiles(x86)} "Microsoft Visual Studio\Installer\vswhere.exe"
    if (Test-Path -LiteralPath $vswhere) {
        $installation = & $vswhere -all -products * -property installationPath
        Write-Host "installed at: $installation"
    } else {
        Write-Host "vswhere.exe is missing: the Build Tools did not install"
        exit 1
    }

    Write-Host "== Rust $TOOLCHAIN ($rustHost)"
    $rustup = Get-File $rustupUrl (Join-Path $env:TEMP "rustup-init.exe")
    & $rustup -y --no-modify-path --profile minimal --default-host $rustHost --default-toolchain $TOOLCHAIN
    if ($LASTEXITCODE -ne 0) { throw "rustup-init failed" }
    $cargoBin = if ($env:CARGO_HOME) { Join-Path $env:CARGO_HOME "bin" } else { Join-Path $env:USERPROFILE ".cargo\bin" }
    & (Join-Path $cargoBin "rustc.exe") --version

    Write-Host "== Node.js $NODE_VERSION"
    $zip = Join-Path $env:TEMP "node.zip"
    if (-not (Test-Path -LiteralPath $zip)) {
        $zip = Get-File $nodeUrl $zip
    }
    Expand-Archive -LiteralPath $zip -DestinationPath $TOOLS -Force
    $node = Join-Path $TOOLS "node-v$NODE_VERSION-win-$Architecture"
    & (Join-Path $node "node.exe") --version

    Write-Host "== Python $PYTHON_VERSION"
    if (-not (Test-Path -LiteralPath (Join-Path $pythonDirectory "python.exe"))) {
        $installer = Get-File $pythonUrl (Join-Path $env:TEMP "python-installer.exe")
        $process = Start-Process -FilePath $installer -Wait -PassThru -ArgumentList @(
            "/quiet", "InstallAllUsers=1", "Include_test=0", "Include_tcltk=0", "Shortcuts=0", "AssociateFiles=0"
        )
        Write-Host "Python installer exit code: $($process.ExitCode) (0 is success)"
    }
    & (Join-Path $pythonDirectory "python.exe") --version

    Write-Host "== LLVM $LLVM_VERSION"
    # A C library compiled with a dependency (ring) looks for clang when it
    # does not find the MSVC compiler the way it expects on an ARM64 host.
    if ($hasWinget) {
        & winget install --id LLVM.LLVM -e --silent --accept-package-agreements --accept-source-agreements --disable-interactivity
    }
    elseif ($Architecture -eq "x64") {
        # Windows Server has no winget: LLVM's own installer package.
        $package = Get-File $llvmMsiUrl (Join-Path $env:TEMP "llvm.msi")
        $process = Start-Process -FilePath msiexec.exe -Wait -PassThru -ArgumentList @("/i", "`"$package`"", "/qn", "/norestart")
        Write-Host "LLVM installer exit code: $($process.ExitCode) (0 is success)"
    }
    else {
        # No installer package for ARM64: the compiler's own archive.
        $archive = Get-File $llvmArchiveUrl (Join-Path $env:TEMP "llvm.tar.xz")
        & tar.exe -xf $archive -C $env:TEMP
        $extracted = Join-Path $env:TEMP "clang+llvm-$LLVM_VERSION-aarch64-pc-windows-msvc"
        & robocopy.exe $extracted (Join-Path $env:ProgramFiles "LLVM") /E /NFL /NDL /NJH /NJS /NP | Out-Null
    }
    Write-Host "clang: $(Test-Path (Join-Path $env:ProgramFiles 'LLVM\bin\clang.exe'))"

    Write-Host "== NSIS $NSIS_VERSION"
    # makensis compiles the Windows installers: the tool's own, which its
    # build makes beside each Windows archive, and the application's through
    # its bundler. The installer is one file for every architecture.
    $makensis = Join-Path ${env:ProgramFiles(x86)} "NSIS\makensis.exe"
    if (-not (Test-Path -LiteralPath $makensis)) {
        $installer = Get-File $nsisUrl (Join-Path $env:TEMP "nsis-setup.exe")
        $process = Start-Process -FilePath $installer -Wait -PassThru -ArgumentList @("/S")
        Write-Host "NSIS installer exit code: $($process.ExitCode) (0 is success)"
    }
    Write-Host "makensis: $(Test-Path -LiteralPath $makensis)"

    Write-Host "== done after $([int]$clock.Elapsed.TotalMinutes) minutes"
    Write-Host "installation path: $installation"
    Write-Host "cargo bin: $cargoBin"
    Write-Host "node: $node"
    Write-Host "python: $pythonDirectory"
} finally {
    Stop-Transcript
}
