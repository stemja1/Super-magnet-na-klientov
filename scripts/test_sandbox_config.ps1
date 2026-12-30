# Static verification of the exact offline package. Does not launch a VM.
param([Parameter(Mandatory)][string]$Installer, [Parameter(Mandatory)][string]$Sha256,
      [string]$PreviousInstaller, [string]$PreviousSha256)
$ErrorActionPreference = 'Stop'
$launch = Join-Path $PSScriptRoot 'test_sandbox.ps1'
try {
    & $launch -Installer $Installer -Sha256 ('0' * 64) -PrepareOnly
    throw 'Wrong hash accepted'
} catch {
    if ($_.Exception.Message -ne 'Unexpected installer hash') { throw }
}
try {
    & $launch -Installer $Installer -Sha256 $Sha256 -RuntimeInstaller $Installer -PrepareOnly
    throw 'Runtime accepted without license consent'
} catch {
    if ($_.Exception.Message -notlike 'Supply the VC++ installer*') { throw }
}
$extra = @{}
$count = 3
if ($PreviousInstaller -or $PreviousSha256) {
    $extra = @{PreviousInstaller=$PreviousInstaller; PreviousSha256=$PreviousSha256}
    $count++
    try {
        & $launch -Installer $Installer -Sha256 $Sha256 -PreviousInstaller $PreviousInstaller -PreviousSha256 ('0' * 64) -PrepareOnly
        throw 'Wrong previous hash accepted'
    } catch {
        if ($_.Exception.Message -ne 'Unexpected previous installer hash') { throw }
    }
}
$config = & $launch -Installer $Installer -Sha256 $Sha256 -PrepareOnly @extra
[xml]$xml = Get-Content -LiteralPath $config -Raw
$c = $xml.Configuration
$maps = $c.MappedFolders.MappedFolder
if ($c.Networking -ne 'Disable' -or $c.ClipboardRedirection -ne 'Disable' -or
    $c.AudioInput -ne 'Disable' -or $maps.Count -ne 2 -or
    $maps[0].ReadOnly -ne 'true' -or $maps[0].SandboxFolder -ne 'C:\SMK' -or
    $maps[1].ReadOnly -ne 'false' -or $maps[1].SandboxFolder -ne 'C:\SMKResult' -or
    !$c.LogonCommand.Command.EndsWith('C:\SMK\run.ps1')) { throw 'Invalid isolation configuration' }
$dir = Split-Path $config -Parent
if ($maps[0].HostFolder -ne "$dir\input" -or $maps[1].HostFolder -ne "$dir\results" -or
    (Get-ChildItem "$dir\results" -Force) -or @(Get-ChildItem "$dir\input" -Force).Count -ne $count) {
    throw 'Unexpected shared files'
}
if ((Get-FileHash "$dir\input\setup.exe").Hash -ne $Sha256 -or
    (Get-FileHash "$dir\input\test_clean_windows.ps1").Hash -ne (Get-FileHash "$PSScriptRoot\test_clean_windows.ps1").Hash) {
    throw 'Invalid input package'
}
$guest = Get-Content "$dir\input\run.ps1" -Raw
if ($PreviousInstaller -and ((Get-FileHash "$dir\input\previous.exe").Hash -ne $PreviousSha256 -or
    !$guest.Contains("-PreviousInstaller C:\SMK\previous.exe -PreviousSha256 '$PreviousSha256'"))) {
    throw 'Missing or invalid previous package'
}
if (!$guest.Contains($Sha256)) { throw 'Missing expected digest' }
$null = [scriptblock]::Create($guest)
# Simulate unavailable CIM in a private scope, never write to the real guest report.
& {
    function Get-CimInstance { throw 'Simulated unavailable CIM' }
    $probe = New-Item -ItemType Directory -Path "$dir\probe"
    Push-Location $probe.FullName
    try {
        $failure = $guest.Replace('C:\SMKResult\pending.json', '.\pending.json')
        & ([scriptblock]::Create($failure))
        $result = Get-Content -LiteralPath '.\result.json' -Raw | ConvertFrom-Json
        if ($result.status -ne 'FAIL' -or $result.sha256 -ne $Sha256 -or
            $result.build -ne 0 -or !$result.error) { throw 'Guest failure not recorded' }
    } finally { Pop-Location }
}
Write-Output "PASS offline configuration only (no VM): $config"
