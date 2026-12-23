# Removes what the installer of the command-line tool alone installed on
# Windows, and keeps what is still in use.
#
# Called by the installer's uninstaller with -Root (where the versions lie)
# and -Stem (the directory of the version to remove). It prints one line per
# decision.
#
# Kept, and said so: the version a workspace service runs from (its
# definition names files under it), and the version the management
# application's `current` link points to.

param(
    [Parameter(Mandatory = $true)][string]$Root,
    [Parameter(Mandatory = $true)][string]$Stem
)

$ErrorActionPreference = "Stop"
$versionDirectory = [IO.Path]::GetFullPath((Join-Path $Root $Stem))

function Test-Under([string]$Path) {
    $full = [IO.Path]::GetFullPath($Path)
    return $full.StartsWith($versionDirectory, [StringComparison]::OrdinalIgnoreCase)
}

$inUse = @()

# Workspace services: each definition names the command and the environment.
$servicesRoot = if ($env:CRYSTAL_SERVICES_DIR) { $env:CRYSTAL_SERVICES_DIR } else { Join-Path $env:USERPROFILE ".crystal\services" }
if (Test-Path -LiteralPath $servicesRoot) {
    foreach ($definitionFile in (Get-ChildItem -Path $servicesRoot -Filter "definition.json" -Recurse -File -ErrorAction SilentlyContinue)) {
        try {
            $definition = Get-Content -LiteralPath $definitionFile.FullName -Raw | ConvertFrom-Json
            $named = @($definition.launch_command)
            if ($definition.environment) { $named += @($definition.environment.PSObject.Properties | ForEach-Object { $_.Value }) }
            foreach ($entry in $named) {
                if ($entry -and (Test-Under $entry)) {
                    $inUse += "the workspace service '$($definition.name)'"
                    break
                }
            }
        } catch {
            Write-Output "not read: $($definitionFile.FullName)"
        }
    }
}

# The link the management application makes.
$current = Join-Path $Root "current"
if (Test-Path -LiteralPath $current) {
    $target = (Get-Item -LiteralPath $current).Target
    if ($target -and (Test-Under $target)) {
        $inUse += "the management application ('current' points to it)"
    }
}

# The command, when it starts this version.
$commandDirectory = Join-Path $env:LOCALAPPDATA "Programs\Crystal Lattice\bin"
$command = Join-Path $commandDirectory "crystal-lattice.cmd"
if (Test-Path -LiteralPath $command) {
    $text = Get-Content -LiteralPath $command -Raw
    if ($text -and $text.Contains("\$Stem\")) {
        Remove-Item -LiteralPath $command -Force
        Write-Output "removed the command: $command"
    } else {
        Write-Output "kept the command: it starts another version"
    }
}

if ($inUse.Count -gt 0) {
    Write-Output "kept $versionDirectory : used by $($inUse -join ', ')"
    exit 0
}
if (Test-Path -LiteralPath $versionDirectory) {
    # A Python runtime reaches paths past MAX_PATH under a long user name,
    # where PowerShell's removal gives up: .NET's deletion with the long-path
    # prefix first, then robocopy for what stands, as the installer does.
    try {
        [IO.Directory]::Delete("\\?\$versionDirectory", $true)
    } catch {
        $empty = Join-Path ([IO.Path]::GetTempPath()) ("crystal-lattice-empty-" + [Guid]::NewGuid().ToString("N"))
        New-Item -ItemType Directory -Path $empty -Force | Out-Null
        try {
            & robocopy.exe $empty $versionDirectory /MIR /NFL /NDL /NJH /NJS /NP | Out-Null
        } finally {
            Remove-Item -LiteralPath $empty -Recurse -Force -ErrorAction SilentlyContinue
        }
        Remove-Item -LiteralPath $versionDirectory -Force -Recurse -ErrorAction SilentlyContinue
    }
    if (Test-Path -LiteralPath $versionDirectory) {
        Write-Output "NOT removed $versionDirectory : something still uses it or holds it"
        exit 1
    }
    Write-Output "removed $versionDirectory"
} else {
    Write-Output "nothing to remove at $versionDirectory"
}
exit 0
