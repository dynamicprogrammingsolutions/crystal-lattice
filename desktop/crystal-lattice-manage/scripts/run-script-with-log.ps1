# Runs a PowerShell script and keeps everything it says in a log.
#
# The Windows installer of the command-line tool alone runs the script
# installer through this: a silent installer shows nothing, and what the
# script said is kept beside the versions (`install-log.txt`). The exit code
# is the script's. What ends the script is written to the log too, because
# under Windows PowerShell a native command's error output can stop a script
# without a word.
param(
    [Parameter(Mandatory = $true)][string]$Script,
    [Parameter(Mandatory = $true)][string]$Log
)

try {
    & $Script *>&1 | Tee-Object -FilePath $Log
}
catch {
    ($_ | Out-String) | Tee-Object -FilePath $Log -Append
    exit 1
}
exit $LASTEXITCODE
