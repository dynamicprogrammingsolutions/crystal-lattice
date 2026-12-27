# What bake.sh runs on the Windows machine before it keeps an image: the
# automatic sign-in off, and its password gone, so that the image holds
# neither.

$ErrorActionPreference = "Stop"

$key = "HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Winlogon"
$null = Set-ItemProperty -Path $key -Name AutoAdminLogon -Value "0"
Remove-ItemProperty -Path $key -Name DefaultPassword -ErrorAction SilentlyContinue
Write-Output "automatic sign-in is off"
