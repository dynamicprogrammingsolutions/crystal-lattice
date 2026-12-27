# The package check of Crystal Lattice Manage on Windows.
#
# Run by scripts/package-check.py on a Windows machine with the artifacts
# beside it. It uses the real installers, silently, as a user would see them
# in the system's list of programs:
#
#   1. the installer runs and installs per user, where the system lists it;
#   2. an application with the tool carries the released archive, byte for byte;
#   3. the installed application starts and is still running ten seconds later;
#   4. the user's settings survive an upgrade over them;
#   5. with the tool installed and a workspace service running from it,
#      removing the application leaves the service running;
#   6. removing the application keeps the user's settings;
#   7. the installer of the tool alone installs the tool, and its uninstaller
#      keeps a version that a workspace service still uses.
#
# One line per assertion: `ok` or `FAILED`. The exit code is the number of
# failures, cut off at 100.

param(
    [Parameter(Mandatory = $true)][string]$Directory,
    [string]$Form = "app",
    [string]$UpgradeInstaller = "",
    [string]$CliInstaller = "",
    [string]$CliUpgradeInstaller = "",
    [int]$Port = 18642
)

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
$script:failures = 0
$script:hasService = $false
$product = "Crystal Lattice Manage"
$identifier = "dev.crystallattice.manage"
$installDirectory = Join-Path $env:LOCALAPPDATA $product
$application = Join-Path $installDirectory "crystal-lattice-manage.exe"
# The installer lists the application under its name.
$uninstallKey = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\$product"
$dataDirectory = Join-Path $env:APPDATA $identifier
$shortcut = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\$product.lnk"
$workspace = Join-Path $env:TEMP ("clm-package-check-" + [Guid]::NewGuid().ToString("N").Substring(0, 8))
$serviceName = "package-check"
$cliCommand = Join-Path $env:LOCALAPPDATA "Programs\Crystal Lattice\bin\crystal-lattice.cmd"

function Check([bool]$Condition, [string]$What, [string]$Detail = "") {
    if ($Condition) {
        Write-Output "ok       $What"
    } else {
        if ($Detail) { Write-Output "FAILED   $What : $Detail" } else { Write-Output "FAILED   $What" }
        $script:failures = $script:failures + 1
    }
}

function Run-Installer([string]$Path) {
    $process = Start-Process -FilePath $Path -ArgumentList "/S" -Wait -PassThru
    return $process.ExitCode
}

function Start-TheApplication() {
    Remove-Item -LiteralPath $dataDirectory -Recurse -Force -ErrorAction SilentlyContinue
    return Start-Process -FilePath $application -PassThru
}

function Test-TheApplication([System.Diagnostics.Process]$Process, [string]$Step) {
    Start-Sleep -Seconds 10
    $exited = $Process.HasExited
    $detail = ""
    if ($exited) { $detail = "it exited with $($Process.ExitCode)" }
    Check (-not $exited) "[$Step] the application is running ten seconds after it started" $detail
    Check (Test-Path -LiteralPath $dataDirectory) "[$Step] the application made its data directory"
    if (-not $exited) { Stop-Process -Id $Process.Id -Force -ErrorAction SilentlyContinue }
    Start-Sleep -Seconds 2
}

# A native command's error output ends this script under Windows PowerShell,
# which stops on errors; the calls that may produce some are made with that
# relaxed, through this function.
function Invoke-TheTool([string[]]$Arguments) {
    $previous = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        return (& $cliCommand @Arguments 2>&1 | Out-String)
    } finally {
        $ErrorActionPreference = $previous
    }
}

function Service-State() {
    if (-not $script:hasService) { return "none" }
    $text = Invoke-TheTool @("service", "status", "--name", $serviceName, "--json")
    try { return ($text | ConvertFrom-Json).state } catch { return "unknown" }
}

try {
    New-Item -ItemType Directory -Path $workspace | Out-Null
    $manifest = Get-Content -LiteralPath (Join-Path $Directory "manifest.json") -Raw | ConvertFrom-Json
    # The installer is the one this manifest describes, at the size it
    # records: never an older file of the same product that happens to be in
    # the directory.
    $named = $manifest.artifacts | Where-Object { $_.kind -eq "installer" } | Select-Object -First 1
    Check ($null -ne $named) "the manifest names the application's installer"
    $installer = $null
    if ($null -ne $named) {
        $installer = Get-Item -LiteralPath (Join-Path $Directory $named.file) -ErrorAction SilentlyContinue
    }
    Check ($null -ne $installer) "the application's installer is here" $(if ($null -ne $named) { $named.file })
    if ($null -eq $installer) { throw "no installer" }
    Check ($installer.Length -eq $named.bytes) "the installer is the one the manifest describes" "found $($installer.Length) bytes, the manifest says $($named.bytes)"

    # 1. Installed per user, and listed.
    $code = Run-Installer $installer.FullName
    Check ($code -eq 0) "the installer ran silently and exited 0" "exit code $code"
    Check (Test-Path -LiteralPath $application) "the application is installed per user" $application
    Check (Test-Path -LiteralPath $uninstallKey) "the system lists the application among its programs"
    Check (Test-Path -LiteralPath $shortcut) "the Start menu has the application"

    # 2. The archive the application carries is the released one.
    foreach ($archive in $manifest.cliArchives) {
        $inside = Join-Path $installDirectory "cli\$($archive.file)"
        $digest = ""
        if (Test-Path -LiteralPath $inside) { $digest = (Get-FileHash -LiteralPath $inside -Algorithm SHA256).Hash.ToLower() }
        Check ($digest -eq $archive.sha256) "the application carries $($archive.file), identical to the release"
    }

    # 3. It starts and stays running.
    Test-TheApplication (Start-TheApplication) "first installation"

    # 4. Settings survive an upgrade.
    New-Item -ItemType Directory -Path $dataDirectory -Force | Out-Null
    $settings = '{"firstRunDone": true, "startAtSignIn": false, "cliPath": null, "dockIcon": false}'
    Set-Content -LiteralPath (Join-Path $dataDirectory "settings.json") -Value $settings
    if ($UpgradeInstaller) {
        $code = Run-Installer $UpgradeInstaller
        Check ($code -eq 0) "the newer installer ran over the older installation" "exit code $code"
        $kept = Get-Content -LiteralPath (Join-Path $dataDirectory "settings.json") -Raw
        Check ($kept.Trim() -eq $settings) "the user's settings survived the upgrade"
        $listed = (Get-ItemProperty -Path $uninstallKey -Name "DisplayVersion").DisplayVersion
        Check ($listed -eq $manifest.version) "the system lists the newer version" "listed: $listed"
        Test-TheApplication (Start-TheApplication) "after the upgrade"
        Set-Content -LiteralPath (Join-Path $dataDirectory "settings.json") -Value $settings
    }

    # 5. A workspace service running from the tool is left alone by removal.
    if ($CliInstaller) {
        $cliManifest = Get-Content -LiteralPath (Join-Path (Split-Path -Parent $CliInstaller) "manifest.json") -Raw | ConvertFrom-Json
        $code = Run-Installer $CliInstaller
        Check ($code -eq 0) "the installer of the tool alone ran silently" "exit code $code"
        Check (Test-Path -LiteralPath $cliCommand) "the tool's command is installed" $cliCommand
        # What every release answers (the installer script verifies the same
        # way); `--version` comes with the release that has it.
        $layout = Invoke-TheTool @("--runtime-layout-json")
        Check ($layout -match '"python-runtime"') "the command answers --runtime-layout-json" "it said: $($layout.Trim())"
        # The installer gives the bundle a folder of its own, named after the
        # archive without the package's prefix (the shorter name keeps every
        # file within Windows' path limit for longer account names).
        $stem = ($cliManifest.cliArchives[0].file -replace '\.zip$', '') -replace '^crystal-lattice-python-runtime-', ''
        Check (Test-Path -LiteralPath (Join-Path $env:USERPROFILE ".local\opt\crystal-lattice-cli\$stem\Scripts\crystal-lattice.cmd")) "the bundle of release $($cliManifest.version) is in place"
        # A workspace service needs the tool's `service` command, which a
        # release before it has not; those steps are then said to be skipped.
        $help = Invoke-TheTool @("service", "--help")
        # The usage line must be the service command's own; an older tool
        # prints its general usage, which names no service command on that line.
        $script:hasService = $help -match "(?m)^usage:[^\r\n]*\bservice\b"
        if ($script:hasService) {
            $project = Join-Path $workspace "project"
            New-Item -ItemType Directory -Path (Join-Path $project ".crystal") -Force | Out-Null
            $install = Invoke-TheTool @("service", "install", "--project-dir", $project, "--name", $serviceName, "--port", "$Port", "--json")
            $state = Service-State
            Check ($state -eq "running") "a workspace service runs from the tool" "state: $state; $install"
        } else {
            Write-Output "skipped  a workspace service from the tool: this release of the tool has no service command yet"
        }
    }

    # 6. Removal: the application goes, settings and services stay.
    $uninstaller = Join-Path $installDirectory "uninstall.exe"
    $process = Start-Process -FilePath $uninstaller -ArgumentList "/S", "_?=$installDirectory" -Wait -PassThru
    Check ($process.ExitCode -eq 0) "the uninstaller ran silently" "exit code $($process.ExitCode)"
    Check (-not (Test-Path -LiteralPath $application)) "the application is removed"
    Check (-not (Test-Path -LiteralPath $uninstallKey)) "the system no longer lists the application"
    $kept = ""
    if (Test-Path -LiteralPath (Join-Path $dataDirectory "settings.json")) { $kept = Get-Content -LiteralPath (Join-Path $dataDirectory "settings.json") -Raw }
    Check ($kept.Trim() -eq $settings) "the user's settings are kept after removal"
    if ($CliInstaller -and $script:hasService) {
        $state = Service-State
        Check ($state -eq "running") "the workspace service still runs after the application was removed" "state: $state"
    }

    # 7. The tool's own uninstaller keeps a version in use, then removes it.
    if ($CliInstaller) {
        $cliRoot = Join-Path $env:USERPROFILE ".local\opt\crystal-lattice-cli"
        $cliUninstaller = Join-Path $cliRoot "Uninstall-crystal-lattice-cli.exe"
        $cliUninstallKey = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\Crystal Lattice CLI"
        Check (Test-Path -LiteralPath $cliUninstaller) "the tool's uninstaller is beside the versions"
        Check (Test-Path -LiteralPath $cliUninstallKey) "the system lists the tool among its programs"
        $process = Start-Process -FilePath $cliUninstaller -ArgumentList "/S", "_?=$cliRoot" -Wait -PassThru
        if ($script:hasService) {
            Check ($process.ExitCode -eq 0) "the tool's uninstaller ran while a service used the tool" "exit code $($process.ExitCode)"
            Check (Test-Path -LiteralPath (Join-Path $cliRoot $stem)) "the version a service uses was kept"
            $removed = Invoke-TheTool @("service", "uninstall", "--name", $serviceName, "--json")
            $state = Service-State
            Check ($state -ne "running") "the workspace service is removed" "state: $state"
            if ($CliUpgradeInstaller) {
                $code = Run-Installer $CliUpgradeInstaller
                Check ($code -eq 0) "the tool's installer ran again over the kept version" "exit code $code"
            }
            $process = Start-Process -FilePath $cliUninstaller -ArgumentList "/S", "_?=$cliRoot" -Wait -PassThru
        } else {
            Write-Output "skipped  keeping a version a service uses: no service could be installed"
        }
        Check ($process.ExitCode -eq 0) "the tool's uninstaller ran silently" "exit code $($process.ExitCode)"
        Check (-not (Test-Path -LiteralPath (Join-Path $cliRoot $stem))) "with nothing using it, the version is removed"
        Check (-not (Test-Path -LiteralPath $cliCommand)) "the tool's command is removed with its version"
        Check (-not (Test-Path -LiteralPath $cliUninstallKey)) "the system no longer lists the tool"
    }
} catch {
    Check $false "the check itself failed" $_.Exception.Message
} finally {
    Remove-Item -LiteralPath $workspace -Recurse -Force -ErrorAction SilentlyContinue
}

Write-Output ("{0} failure(s)" -f $script:failures)
exit ([Math]::Min($script:failures, 100))
