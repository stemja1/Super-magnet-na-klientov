# Verify the exact installer exercised by windows-fresh. Never invoke a signer.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Installer,
    [Parameter(Mandatory)][ValidatePattern('^[0-9A-Fa-f]{64}$')][string]$Sha256,
    [Parameter(Mandatory)][string]$Destination
)
$ErrorActionPreference = 'Stop'
$config = Get-Content "$PSScriptRoot/../frontend/src-tauri/tauri.conf.json" -Raw | ConvertFrom-Json
if ($config.productName -cne 'Super magnet na klientov' -or
    $config.version -notmatch '^\d+\.\d+\.\d+(-rc\.\d+)?$') { throw 'Unexpected release configuration' }
[xml]$policy = Get-Content -LiteralPath "$PSScriptRoot/signpath-rc.xml" -Raw
$pe = $policy.'artifact-configuration'.'zip-file'.'pe-file'
$filename = "$($config.productName)_$($config.version)_x64-setup.exe"
if (@($pe).Count -ne 1 -or $pe.path -cne $filename -or
    $pe.'product-name' -cne $config.productName -or $pe.'product-version' -cne $config.version) {
    throw 'SignPath configuration does not match the candidate'
}
$source = Get-Item -LiteralPath $Installer
if ($source.PSIsContainer -or ($source.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
    throw 'Expected a regular installer'
}
if ((Get-FileHash -LiteralPath $source.FullName -Algorithm SHA256).Hash -ne $Sha256) {
    throw 'Unexpected installer hash'
}
if ((Get-AuthenticodeSignature -LiteralPath $source.FullName).Status -ne 'NotSigned') {
    throw 'Expected an unsigned installer'
}
if ($source.VersionInfo.ProductName -cne $config.productName -or
    $source.VersionInfo.ProductVersion -cne $config.version) { throw 'Unexpected product or version' }
$dir = New-Item -ItemType Directory -Path $Destination
$file = Join-Path $dir.FullName $filename
[IO.File]::Copy($source.FullName, $file, $false)
if ((Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -ne $Sha256) {
    throw 'Staged installer mismatch'
}
Write-Output $file
