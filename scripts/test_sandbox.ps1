# Host launcher for Windows Sandbox. Only the disposable output folder is writable.
param(
    [Parameter(Mandatory)][string]$Installer,
    [Parameter(Mandatory)][ValidatePattern('^[0-9A-Fa-f]{64}$')][string]$Sha256,
    [string]$PreviousInstaller,
    [ValidatePattern('^[0-9A-Fa-f]{64}$')][string]$PreviousSha256,
    [switch]$PrepareOnly,
    [string]$RuntimeInstaller,
    [switch]$AcceptRuntimeLicense,
    [switch]$ExpectMissingRuntime,
    [switch]$Networking
)
$ErrorActionPreference = 'Stop'
if ((Get-FileHash -LiteralPath $Installer).Hash -ne $Sha256) { throw 'Unexpected installer hash' }
if ([bool]$PreviousInstaller -ne [bool]$PreviousSha256) { throw 'Supply both previous installer and hash' }
if ($PreviousInstaller -and ($PreviousSha256 -eq $Sha256 -or
    (Get-FileHash -LiteralPath $PreviousInstaller).Hash -ne $PreviousSha256)) { throw 'Unexpected previous installer hash' }
$runtimeHash = ''
if ([bool]$RuntimeInstaller -ne [bool]$AcceptRuntimeLicense) { throw 'Supply the VC++ installer and explicit license acceptance together' }
if ($RuntimeInstaller) {
    if ($ExpectMissingRuntime) { throw 'Conflicting runtime options' }
    $runtimeHash = (Get-FileHash -LiteralPath $RuntimeInstaller).Hash
    $signature = Get-AuthenticodeSignature -LiteralPath $RuntimeInstaller
    if ($signature.Status -ne 'Valid' -or
        $signature.SignerCertificate.GetNameInfo('SimpleName', $false) -ne 'Microsoft Corporation' -or
        (Get-Item -LiteralPath $RuntimeInstaller).VersionInfo.ProductName -notlike 'Microsoft Visual C++*Redistributable*x64*') {
        throw 'Expected Microsoft signed Visual C++ x64 Redistributable'
    }
}
$launcher = Join-Path $env:SystemRoot 'System32\WindowsSandbox.exe'
if (!$PrepareOnly) {
    $cpu = Get-CimInstance Win32_Processor
    $hostSystem = Get-CimInstance Win32_ComputerSystem
    if (!$hostSystem.HypervisorPresent -and !$cpu.VirtualizationFirmwareEnabled) {
        throw 'Virtualization disabled in firmware. Enable SVM in UEFI before using Windows Sandbox.'
    }
    if (!(Test-Path -LiteralPath $launcher)) { throw 'Enable Windows Sandbox, then restart Windows.' }
}
$root = Split-Path $PSScriptRoot -Parent
$run = Join-Path $root ('.cache\sandbox-' + [guid]::NewGuid())
$source = (New-Item -ItemType Directory -Path "$run\input" -Force).FullName
$output = (New-Item -ItemType Directory -Path "$run\results").FullName
Copy-Item -LiteralPath $Installer -Destination "$source\setup.exe"
Copy-Item -LiteralPath "$PSScriptRoot\test_clean_windows.ps1" -Destination $source
if ($RuntimeInstaller) { Copy-Item -LiteralPath $RuntimeInstaller -Destination "$source\vc_redist.x64.exe" }
$upgradeArgs = ''
if ($PreviousInstaller) {
    Copy-Item -LiteralPath $PreviousInstaller -Destination "$source\previous.exe"
    $upgradeArgs = " -PreviousInstaller C:\SMK\previous.exe -PreviousSha256 '$PreviousSha256'"
}
if ($ExpectMissingRuntime -and $PreviousInstaller) { throw 'Use a fresh guest for prerequisite tests' }
$guest = @"
`$ErrorActionPreference = 'Stop'
`$report = @{sha256='$Sha256'; build=0; os='unknown'; status='FAIL'}
try {
    `$os = Get-CimInstance Win32_OperatingSystem -ErrorAction Stop
    `$report.build = `$os.BuildNumber
    `$report.os = `$os.Caption
    if (`$os.ProductType -ne 1 -or [int]`$os.BuildNumber -lt 22000) { throw 'Expected Windows 11 client' }
    if ('$PreviousSha256') { `$report.previousSha256 = '$PreviousSha256' }
    if ('$runtimeHash') {
        if ((Get-FileHash C:\SMK\vc_redist.x64.exe).Hash -ne '$runtimeHash') { throw 'Unexpected runtime hash' }
        `$vc = Start-Process C:\SMK\vc_redist.x64.exe -WindowStyle Hidden -ArgumentList '/install /quiet /norestart' -Wait -PassThru
        if (`$vc.ExitCode -notin 0,3010) { throw 'VC++ setup failed' }
        `$report.runtimeSha256 = '$runtimeHash'
    }
    if ('$ExpectMissingRuntime' -eq 'True') {
        if (Test-Path "`$env:SystemRoot\System32\vcruntime140.dll") { throw 'Runtime already installed' }
        if ((Get-FileHash C:\SMK\setup.exe).Hash -ne '$Sha256') { throw 'Unexpected installer' }
        `$result = Start-Process C:\SMK\setup.exe -ArgumentList '/S /D=C:\SMKTest' -WindowStyle Hidden -Wait -PassThru
        `$report.exitCode = `$result.ExitCode
        if (`$result.ExitCode -ne 42 -or (Test-Path C:\SMKTest\server\server.exe)) { throw 'Unexpected prerequisite result' }
        `$report.status = 'PASS'
        return
    }
    `$test = & C:\SMK\test_clean_windows.ps1 -Installer C:\SMK\setup.exe -Sha256 '$Sha256'$upgradeArgs
    if (!(@(`$test) -match '^PASS standalone setup,')) { throw 'Missing acceptance result' }
    if ('$PreviousSha256' -and !(@(`$test) -match '^PASS upgrade 0[.]10[.]0 to 1[.]0[.]0-rc[.]1$')) { throw 'Missing upgrade result' }
    `$report.status = 'PASS'
} catch {
    `$report.line = `$_.InvocationInfo.ScriptLineNumber
    `$report.error = `$_.Exception.GetType().Name
} finally {
    `$report | ConvertTo-Json | Set-Content C:\SMKResult\pending.json -Encoding UTF8
    Rename-Item -LiteralPath C:\SMKResult\pending.json -NewName result.json
}
"@
$guest | Set-Content "$source\run.ps1" -Encoding UTF8
$network = if ($Networking) { 'Enable' } else { 'Disable' }
$config = Join-Path $run 'acceptance.wsb'
@"
<Configuration>
  <Networking>$network</Networking>
  <ClipboardRedirection>Disable</ClipboardRedirection>
  <AudioInput>Disable</AudioInput>
  <vGPU>Disable</vGPU>
  <MappedFolders>
    <MappedFolder><HostFolder>$([Security.SecurityElement]::Escape($source))</HostFolder><SandboxFolder>C:\SMK</SandboxFolder><ReadOnly>true</ReadOnly></MappedFolder>
    <MappedFolder><HostFolder>$([Security.SecurityElement]::Escape($output))</HostFolder><SandboxFolder>C:\SMKResult</SandboxFolder><ReadOnly>false</ReadOnly></MappedFolder>
  </MappedFolders>
  <LogonCommand><Command>powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File C:\SMK\run.ps1</Command></LogonCommand>
</Configuration>
"@ | Set-Content $config -Encoding UTF8
if ($PrepareOnly) { Write-Output $config; return }
Start-Process -FilePath $launcher -WindowStyle Hidden -ArgumentList ('"' + $config + '"')
$result = Join-Path $output 'result.json'
Write-Output "Waiting for $result"
$limit = [DateTime]::UtcNow.AddMinutes(12)
while (!(Test-Path -LiteralPath $result)) {
    if ([DateTime]::UtcNow -gt $limit) { throw 'Sandbox timed out. No verified result.' }
    Start-Sleep -Seconds 2
}
$report = Get-Content -LiteralPath $result -Raw | ConvertFrom-Json
if ([string]$report.runtimeSha256 -ne $runtimeHash -or [string]$report.previousSha256 -ne [string]$PreviousSha256 -or $report.sha256 -ne $Sha256 -or $report.status -ne 'PASS' -or [int]$report.build -lt 22000) {
    throw "Sandbox acceptance failed. See $result"
}
if ($ExpectMissingRuntime) { Write-Output "PASS missing runtime, exit $($report.exitCode)"; return }
Write-Output "PASS Windows Sandbox build $($report.build), SHA256 $Sha256"
