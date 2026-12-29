# Sign the NSIS installer only. No private keys or passwords in project files.
[CmdletBinding(DefaultParameterSetName='Check')]
param(
    [Parameter(Mandatory)][ValidatePattern('^[0-9A-Fa-f]{64}$')][string]$Sha256,
    [Parameter(Mandatory,ParameterSetName='Check')][switch]$Check,
    [Parameter(Mandatory,ParameterSetName='Sign')][ValidatePattern('^[0-9A-Fa-f]{40}$')][string]$Thumbprint,
    [Parameter(Mandatory,ParameterSetName='Sign')][uri]$TimestampUrl
)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$version = (Get-Content "$root/frontend/src-tauri/tauri.conf.json" -Raw | ConvertFrom-Json).version
$file = Get-Item -LiteralPath "$root/frontend/src-tauri/target/release/bundle/nsis/Super magnet na klientov_${version}_x64-setup.exe"
if ((Get-FileHash -LiteralPath $file.FullName).Hash -ne $Sha256) { throw 'Unexpected installer hash' }
if ((Get-AuthenticodeSignature -LiteralPath $file.FullName).Status -ne 'NotSigned') { throw 'Expected unsigned build' }
$tool = Get-ChildItem "${env:ProgramFiles(x86)}\Windows Kits\10\bin\*\x64\signtool.exe" |
    Sort-Object { [version]$_.Directory.Parent.Name } -Descending | Select-Object -First 1
if (!$tool -or (Get-AuthenticodeSignature -LiteralPath $tool.FullName).Status -ne 'Valid') {
    throw 'Trusted Windows SDK SignTool required'
}
$certs = @(Get-ChildItem Cert:\CurrentUser\My -CodeSigningCert | Where-Object {
    $_.HasPrivateKey -and $_.NotBefore -le (Get-Date) -and $_.NotAfter -gt (Get-Date)
})
if ($Check) {
    Write-Output "PASS hash and SignTool. Eligible certificates: $($certs.Count). No signing performed."
    return
}
if ($TimestampUrl.Scheme -ne 'https' -or $TimestampUrl.UserInfo) { throw 'Expected HTTPS timestamp URL without credentials' }
$cert = $certs | Where-Object Thumbprint -eq $Thumbprint
if (!$cert -or !$cert.Verify()) { throw 'Trusted code signing certificate with private key required' }
$dest = Join-Path $root ".cache/signed-$version"
if (Test-Path -LiteralPath $dest) { throw 'Signed output already exists' }
$stage = New-Item -ItemType Directory -Path (Join-Path $root ('.cache/sign-' + [guid]::NewGuid()))
$copy = Copy-Item -LiteralPath $file.FullName -Destination $stage.FullName -PassThru
if ((Get-FileHash -LiteralPath $copy.FullName).Hash -ne $Sha256) { throw 'Changed input' }
& $tool.FullName sign /s My /sha1 $Thumbprint /fd SHA256 /tr $TimestampUrl.AbsoluteUri /td SHA256 $copy.FullName
if ($LASTEXITCODE) { throw 'Signing failed' }
& $tool.FullName verify /pa /all /tw $copy.FullName
if ($LASTEXITCODE) { throw 'SignTool verification failed' }
$sig = Get-AuthenticodeSignature -LiteralPath $copy.FullName
if ($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Thumbprint -ne $Thumbprint -or !$sig.TimeStamperCertificate) {
    throw 'Missing timestamp or invalid signer'
}
$hash = (Get-FileHash -LiteralPath $copy.FullName).Hash
"$hash  $($copy.Name)" | Set-Content -LiteralPath ($copy.FullName + '.sha256') -Encoding ascii
[IO.Directory]::Move($stage.FullName, $dest)
Write-Output "Verified signed installer in $dest SHA256 $hash"
