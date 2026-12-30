# Windows acceptance test. Only run with a locally built, reviewed NSIS installer.
param([Parameter(Mandatory)][ValidatePattern('^[0-9A-Fa-f]{64}$')][string]$Sha256, [string]$Venv = ".venv-vulkan")
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$build = Join-Path $root 'frontend\src-tauri\target\release'
$installer = Join-Path $build 'bundle\nsis\Super magnet na klientov_1.0.0-rc.1_x64-setup.exe'
$dir = Join-Path $root ('.cache\smoke-' + [guid]::NewGuid().ToString())
$key = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\Super magnet na klientov'
$history = 'HKCU:\Software\supermagnet\Super magnet na klientov'
$exe = Join-Path $dir 'uninstall.exe'
if ((Get-FileHash -LiteralPath $installer).Hash -ne $Sha256) { throw 'Unexpected installer hash' }
if ((Test-Path $dir) -or (Test-Path $history) -or (Test-Path $key) -or
    (Test-Path 'HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall\Super magnet na klientov') -or
    (Get-Process 'Super magnet na klientov' -ErrorAction SilentlyContinue)) {
    throw 'Use a clean Windows profile without an existing installation.'
}
function Assert-TestInstallation {
    if ((Get-ItemProperty -LiteralPath $key).UninstallString.Trim('"') -ne $exe -or
        (Get-Item -LiteralPath $history).GetValue('') -ne $dir -or
        ((Get-Item -LiteralPath $dir).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw 'Installation location mismatch. Aborting.'
    }
}
$setup = Start-Process -FilePath $installer -WindowStyle Hidden -ArgumentList "/S /NS /D=$dir" -PassThru -Wait
if ($setup.ExitCode -ne 0) { throw 'NSIS failed' }
Assert-TestInstallation
try {
    $notices = Join-Path $dir 'server/THIRD-PARTY-NOTICES.txt'
    if (!(Test-Path -LiteralPath $notices) -or (Get-Item $notices).Length -eq 0) { throw 'Missing license notices' }
    $loader = Join-Path $dir 'server\_internal\llama_cpp\lib\vulkan-1.dll'
    if (!(Test-Path -LiteralPath $loader)) { throw 'Missing Vulkan loader' }
    foreach ($item in (Get-ChildItem -LiteralPath $dir -Recurse -File -Force)) {
        if ($item.Name -match '(^\.env|\.gguf$|\.db(-.*)?$|\.sqlite3?$|\.key$|tokens\.json$|^\.enc_key$)') {
            throw 'Unexpected private file in package'
        }
        if ($item.FullName -eq $exe) { continue }
        $relative = $item.FullName.Substring($dir.Length + 1)
        # NSIS bundles PyInstaller output directly. A clean build may have no target/release/server.
        $original = if ($relative.StartsWith('server\', [StringComparison]::OrdinalIgnoreCase)) {
            Join-Path $root "frontend\src-tauri\$relative"
        } else {
            Join-Path $build $relative
        }
        if ($relative -eq 'Super magnet na klientov.exe') {
            & (Join-Path $root ($Venv + '\Scripts\python.exe')) (Join-Path $PSScriptRoot 'check_nsis.py') $original $item.FullName
            if ($LASTEXITCODE -ne 0) { throw 'Unexpected NSIS executable' }
        } elseif ((Get-FileHash -LiteralPath $original).Hash -ne (Get-FileHash -LiteralPath $item.FullName).Hash) {
            throw "Unexpected payload: $relative"
        }
    }
    if (!(Test-Path -LiteralPath (Join-Path $dir 'Super magnet na klientov.exe'))) { throw 'Missing application' }
    & (Join-Path $root ($Venv + '\Scripts\python.exe')) (Join-Path $PSScriptRoot 'test_sidecar.py') (Join-Path $dir 'server\server.exe')
    if ($LASTEXITCODE -ne 0) { throw 'Packaged backend test failed' }
} finally {
    Assert-TestInstallation
    if (Get-Process 'Super magnet na klientov' -ErrorAction SilentlyContinue) { throw 'Application running' }
    $remove = Start-Process -FilePath $exe -WindowStyle Hidden -ArgumentList '/S' -Wait -PassThru
    if ($remove.ExitCode -ne 0 -or (Test-Path $key) -or (Test-Path $dir)) { throw 'Incomplete uninstall' }
    # NSIS remembers its installation directory even after a silent uninstall.
    if (Test-Path $history) {
        $entry = Get-Item -LiteralPath $history
        if ($entry.ValueCount -ne 1 -or $entry.SubKeyCount -ne 0 -or $entry.GetValue('') -ne $dir) {
            throw 'Unexpected installation history. Left unchanged.'
        }
        Remove-Item -LiteralPath $history
    }
}
Write-Output 'PASS Windows installation, payload, database recovery and uninstall'
