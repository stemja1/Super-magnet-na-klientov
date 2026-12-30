# Exercise Authenticode on a disposable NSIS copy. Never add trust or export a key.
param([Parameter(Mandatory)][ValidatePattern('^[0-9A-Fa-f]{64}$')][string]$Sha256,
      [switch]$KeepCopy)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$release = Join-Path $PSScriptRoot 'sign_release.ps1'
& $release -Check -Sha256 $Sha256
$version = (Get-Content "$root/frontend/src-tauri/tauri.conf.json" -Raw | ConvertFrom-Json).version
$source = "$root/frontend/src-tauri/target/release/bundle/nsis/Super magnet na klientov_${version}_x64-setup.exe"
$tool = Get-ChildItem "${env:ProgramFiles(x86)}\Windows Kits\10\bin\*\x64\signtool.exe" |
    Sort-Object { [version]$_.Directory.Parent.Name } -Descending | Select-Object -First 1
if (!$tool -or (Get-AuthenticodeSignature -LiteralPath $tool.FullName).Status -ne 'Valid') {
    throw 'Trusted SDK SignTool required'
}
# Use an existing signed, timestamped SDK binary as a verification fixture only.
$fixture = Get-AuthenticodeSignature -LiteralPath $tool.FullName
$fixtureHash = (Get-FileHash -LiteralPath $tool.FullName).Hash
& $release -VerifyFile $tool.FullName -Sha256 $fixtureHash -Thumbprint $fixture.SignerCertificate.Thumbprint
try {
    & $release -VerifyFile $tool.FullName -Sha256 $fixtureHash -Thumbprint ('0' * 40)
    throw 'Wrong publisher accepted'
} catch {
    if ($_.Exception.Message -ne 'Missing timestamp or invalid signer') { throw }
}
$stage = New-Item -ItemType Directory -Path "$root/.cache/test-sign-$([guid]::NewGuid())"
$copy = Join-Path $stage.FullName 'TEST-ONLY-setup.exe'
$damaged = Join-Path $stage.FullName 'tampered.bin.exe'
$retain = $false
try {
    $prepare = Join-Path $PSScriptRoot 'prepare_signing.ps1'
    $folder = Join-Path $stage.FullName 'unsigned'
    try {
        & $prepare -Installer $source -Sha256 ('0' * 64) -Destination $folder
        throw 'Wrong candidate hash accepted'
    } catch {
        if ($_.Exception.Message -ne 'Unexpected installer hash') { throw }
    }
    $candidate = & $prepare -Installer $source -Sha256 $Sha256 -Destination $folder
    try {
        if (@(Get-ChildItem -LiteralPath $folder -Force).Count -ne 1 -or
            (Split-Path $candidate -Leaf) -cne (Split-Path $source -Leaf) -or
            (Get-FileHash -LiteralPath $candidate).Hash -ne $Sha256) { throw 'Invalid signing input' }
        Write-Output 'PASS single unsigned installer, product, version and tested SHA256'
    } finally {
        Remove-Item -LiteralPath $candidate
        [IO.Directory]::Delete($folder, $false)
    }
    Copy-Item -LiteralPath $source -Destination $copy
    if ((Get-FileHash -LiteralPath $copy).Hash -ne $Sha256) { throw 'Unexpected test input' }
    $cert = New-SelfSignedCertificate -Subject "CN=SuperMagnet TEST ONLY $([guid]::NewGuid())" -Type CodeSigningCert -CertStoreLocation Cert:\CurrentUser\My -KeyExportPolicy NonExportable -HashAlgorithm SHA256 -NotAfter (Get-Date).AddDays(1)
    try {
        $id = $cert.Thumbprint
        & $tool.FullName sign /s My /sha1 $id /fd SHA256 $copy
        if ($LASTEXITCODE) { throw 'Test signing failed' }
        $sig = Get-AuthenticodeSignature -LiteralPath $copy
        if ($sig.SignerCertificate.Thumbprint -ne $id -or $sig.Status -notin 'UnknownError','NotTrusted' -or $sig.TimeStamperCertificate) {
            throw "Unexpected test signer or trust status: $($sig.Status)"
        }
        $hash = (Get-FileHash -LiteralPath $copy).Hash
        if ($hash -eq $Sha256) { throw 'Signature not embedded' }
        try {
            & $release -Sha256 $Sha256 -Thumbprint $id -TimestampUrl 'https://invalid.invalid/'
            throw 'Test certificate accepted for release'
        } catch {
            if ($_.Exception.Message -ne 'Trusted code signing certificate with private key required') { throw }
        }
    } finally {
        Remove-Item -LiteralPath "Cert:\CurrentUser\My\$($cert.Thumbprint)" -DeleteKey -Force
    }
    if (Test-Path "Cert:\CurrentUser\My\$id") { throw 'Temporary signing certificate not removed' }
    try {
        try {
            & $prepare -Installer $copy -Sha256 $hash -Destination $folder
            throw 'Test signature accepted for signing'
        } catch {
            if ($_.Exception.Message -ne 'Expected an unsigned installer') { throw }
        }
        & $release -VerifyFile $copy -Sha256 $hash -Thumbprint $id
        throw 'Untrusted installer accepted for release'
    } catch {
        if ($_.Exception.Message -ne 'SignTool verification failed') { throw }
    }
    try {
        Copy-Item -LiteralPath $copy -Destination $damaged
        $stream = [IO.File]::Open($damaged, 'Open', 'ReadWrite')
        try {
            $stream.Position = 4096
            $value = $stream.ReadByte()
            $stream.Position = 4096
            $stream.WriteByte($value -bxor 1)
        } finally { $stream.Dispose() }
        $status = (Get-AuthenticodeSignature -LiteralPath $damaged).Status
        if ($status -ne 'HashMismatch') { throw "Tamper detection failed: $status" }
    } finally {
        if (Test-Path -LiteralPath $damaged) { Remove-Item -LiteralPath $damaged }
    }
    if ((Get-FileHash -LiteralPath $source).Hash -ne $Sha256) { throw 'Source changed' }
    $retain = $KeepCopy
    Write-Output 'PASS test signature, rejection for release, tamper detection and key removal.'
    if ($retain) { Write-Output "TEST ONLY: $copy SHA256 $hash" }
} finally {
    if (!$retain) {
        if (Test-Path -LiteralPath $copy) { Remove-Item -LiteralPath $copy }
        [IO.Directory]::Delete($stage.FullName, $false)
    }
}
