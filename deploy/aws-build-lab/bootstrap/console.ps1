# What console.sh runs on the Windows machine, through SSM: automatic sign-in
# at boot for the machine's own administrator, so that Task Scheduler can run
# the tasks of a user who is signed in. @@PASSWORD@@ is filled by console.sh.

$ErrorActionPreference = "Stop"

& net.exe user Administrator "@@PASSWORD@@" | Out-Null
if ($LASTEXITCODE -ne 0) { throw "the password of Administrator could not be set" }
$key = "HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Winlogon"
$null = Set-ItemProperty -Path $key -Name AutoAdminLogon -Value "1"
$null = Set-ItemProperty -Path $key -Name DefaultUserName -Value "Administrator"
$null = Set-ItemProperty -Path $key -Name DefaultDomainName -Value $env:COMPUTERNAME
$null = Set-ItemProperty -Path $key -Name DefaultPassword -Value "@@PASSWORD@@"
Write-Output "automatic sign-in is set for Administrator; the machine restarts next"
