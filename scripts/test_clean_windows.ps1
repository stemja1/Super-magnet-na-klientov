# Standalone acceptance test for a fresh Windows user. No Python or repository needed.
param([Parameter(Mandatory)][string]$Installer,
      [Parameter(Mandatory)][ValidatePattern('^[0-9A-Fa-f]{64}$')][string]$Sha256,
      [string]$PreviousInstaller,
      [ValidatePattern('^[0-9A-Fa-f]{64}$')][string]$PreviousSha256)
$ErrorActionPreference = 'Stop'
$installer = (Get-Item -LiteralPath $Installer).FullName
$dir = Join-Path $env:TEMP ('smk-install-' + [guid]::NewGuid())
$profileDir = Join-Path $env:TEMP ('smk-data-' + [guid]::NewGuid())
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
$first = $installer
if ([bool]$PreviousInstaller -ne [bool]$PreviousSha256) { throw 'Incomplete upgrade parameters' }
if ($PreviousInstaller) {
    $first = (Get-Item -LiteralPath $PreviousInstaller).FullName
    if ($PreviousSha256 -eq $Sha256 -or (Get-FileHash -LiteralPath $first).Hash -ne $PreviousSha256) {
        throw 'Unexpected previous installer hash'
    }
}
$setup = Start-Process -FilePath $first -WindowStyle Hidden -ArgumentList "/S /NS /D=$dir" -PassThru -Wait
if ($setup.ExitCode -ne 0) { throw 'NSIS failed' }
Assert-TestInstallation
$oldPath = $env:Path
$oldLocal = $env:LOCALAPPDATA
$oldWeb = $env:WEBVIEW2_USER_DATA_FOLDER
$oldArgs = $env:WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS
try {
    $env:Path = "$env:SystemRoot\System32;$env:SystemRoot"
    $env:LOCALAPPDATA = (New-Item -ItemType Directory -Path $profileDir).FullName
    $env:WEBVIEW2_USER_DATA_FOLDER = Join-Path $profileDir 'browser'
    $env:WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS = '--mute-audio'
    $app = Join-Path $dir 'Super magnet na klientov.exe'
    $db = Join-Path $profileDir 'SuperMagnet\app.db'
    $user = @{username='acceptance'; password=[guid]::NewGuid().ToString('N')} | ConvertTo-Json
    $company = 'Acceptance-' + [guid]::NewGuid()
    $launches = if ($PreviousInstaller) { 3 } else { 2 }
    foreach ($attempt in 1..$launches) {
        if ($PreviousInstaller -and $attempt -eq 2) {
            Assert-TestInstallation
            $legacy = Join-Path $dir 'server\_internal\cryptography-46.0.7.dist-info'
            if (!(Test-Path -LiteralPath "$legacy\METADATA")) { throw 'Expected legacy metadata missing' }
            $marker = Join-Path (Split-Path $legacy -Parent) ("acceptance-" + [guid]::NewGuid())
            $null = New-Item -ItemType File -Path $marker
            $env:LOCALAPPDATA = $oldLocal
            $update = Start-Process -FilePath $installer -WindowStyle Hidden -ArgumentList "/S /NS /D=$dir" -PassThru -Wait
            $env:LOCALAPPDATA = $profileDir
            if ($update.ExitCode -ne 0) { throw 'Upgrade failed' }
            Assert-TestInstallation
            if (!(Test-Path -LiteralPath $marker)) { throw 'Unrelated file removed' }
            Remove-Item -LiteralPath $marker
            if (Test-Path -LiteralPath $legacy) { throw 'Obsolete metadata still present' }
        }
        if ($PreviousInstaller) {
            $expected = if ($attempt -eq 1) { '0.10.0' } else { '1.0.0-rc.1' }
            if ((Get-ItemProperty $key).DisplayVersion -ne $expected) { throw 'Wrong installed version' }
        }
        if ($attempt -gt 1 -or !$PreviousInstaller) {
            $excluded = Get-ChildItem -LiteralPath $dir -File -Recurse | Where-Object {
                $_.Name -match '^(api-ms-win-|ucrtbase|msvcp|vcruntime|vcomp|concrt|vccorlib).*\.dll$|openblas|quadmath|libgfortran|libgcc_s'
            }
            if ($excluded) { throw 'Unexpected runtime after install or upgrade' }
            $notices = Join-Path $dir 'server/THIRD-PARTY-NOTICES.txt'
            if (!(Test-Path -LiteralPath $notices) -or (Get-Item $notices).Length -eq 0) { throw 'License notices missing' }
        }
        # Use the installed server's private stdin/stdout protocol without exposing the URL in logs.
        $info = New-Object System.Diagnostics.ProcessStartInfo
        $info.FileName = Join-Path $dir 'server\server.exe'
        $info.WorkingDirectory = $dir
        $info.UseShellExecute = $false
        $info.CreateNoWindow = $true
        $info.RedirectStandardInput = $true
        $info.RedirectStandardOutput = $true
        $server = [Diagnostics.Process]::Start($info)
        try {
            $line = $server.StandardOutput.ReadLineAsync()
            if (!$line.Wait(90000) -or $line.Result -cnotmatch '^READY (http://127\.0\.0\.1:[0-9]{1,5}/[a-f0-9]{64})$') {
                throw 'No private loopback endpoint'
            }
            $api = $Matches[1] + '/api'
            $post = @{Method='Post'; ContentType='application/json'; TimeoutSec=20; MaximumRedirection=0}
            if ($attempt -eq 1) {
                $null = Invoke-RestMethod "$api/auth/register" @post -Body $user
            }
            $login = Invoke-RestMethod "$api/auth/login" @post -Body $user
            $headers = @{Authorization="Bearer $($login.access_token)"}
            if ($attempt -eq 1) {
                $body = @{company_name=$company} | ConvertTo-Json
                $null = Invoke-RestMethod "$api/leads" @post -Body $body -Headers $headers
            }
            if ($PreviousInstaller) {
                if ($attempt -eq 1) {
                    $null = Invoke-RestMethod "$api/desktop/profile" @post -Body '{"threads":3}' -Headers $headers
                    $null = Invoke-RestMethod "$api/desktop/backup" @post -Headers $headers
                }
                $state = Invoke-RestMethod "$api/desktop" -Headers $headers -TimeoutSec 20 -MaximumRedirection 0
                if ($state.version -ne $expected) { throw 'Wrong server version' }
                if ($attempt -eq 1) {
                    $backup = $state.backups[0]
                    if (!$backup) { throw 'No original backup' }
                } elseif ($state.profile.threads -ne 3 -or $backup -notin $state.backups -or $state.backups.Count -ne 2) {
                    throw 'Profile or backup migration failed'
                }
            }
            $rows = Invoke-RestMethod "$api/leads" -Headers $headers -TimeoutSec 20 -MaximumRedirection 0
            if ($rows.Count -ne 1 -or $rows[0].company_name -ne $company) { throw 'Lead persistence failed' }
        } catch {
            throw "Private API check failed on launch $attempt"
        } finally {
            $server.StandardInput.Close()
            if (!$server.WaitForExit(15000)) { $server.Kill(); $server.WaitForExit(); throw 'Server shutdown failed' }
        }
        # Tauri 1 in 0.10.0 needs the MSVC runtime shipped with its own sidecar.
        # Scope the extra search path to the legacy child only, never the upgrade.
        $systemPath = $env:Path
        try {
            if ($PreviousInstaller -and $attempt -eq 1) {
                $env:Path += ";$dir\server\_internal"
            }
            $child = Start-Process -FilePath $app -WorkingDirectory $dir -WindowStyle Hidden -PassThru
        } finally { $env:Path = $systemPath }
        try {
            $deadline = [DateTime]::UtcNow.AddSeconds(90)
            do {
                Start-Sleep -Milliseconds 500
                $child.Refresh()
                if ($child.HasExited) { throw 'Application stopped during startup' }
                $views = Get-CimInstance Win32_Process -Filter "Name='msedgewebview2.exe' AND ParentProcessId=$($child.Id)"
                $ready = $views -and (Test-Path -LiteralPath $db) -and (Get-Item $db).Length -gt 0
            } until ($ready -or [DateTime]::UtcNow -gt $deadline)
            if (!$ready) { throw 'No WebView2 or database' }
            Start-Sleep -Seconds 3
            if ($child.HasExited) { throw 'Application exited early' }
        } finally {
            if (!$child.HasExited) {
                $null = $child.CloseMainWindow()
                if (!$child.WaitForExit(10000)) { $child.Kill(); $child.WaitForExit(); throw 'Desktop shutdown failed' }
            }
        }
        if ($attempt -eq 1) { $created = (Get-Item $db).CreationTimeUtc }
        elseif ((Get-Item $db).CreationTimeUtc -ne $created) { throw 'Database replaced on restart' }
    }
} finally {
    $env:Path = $oldPath
    $env:LOCALAPPDATA = $oldLocal
    $env:WEBVIEW2_USER_DATA_FOLDER = $oldWeb
    $env:WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS = $oldArgs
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
Write-Output 'PASS standalone setup, WebView2, account and lead persistence, restart, uninstall'
if ($PreviousInstaller) { Write-Output 'PASS upgrade 0.10.0 to 1.0.0-rc.1' }
