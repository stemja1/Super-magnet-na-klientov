param([string]$Venv = ".venv-vulkan")
# Run from a checkout with the prebuilt Windows Vulkan environment and npm ci.
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$python = Join-Path $root ($Venv + '\Scripts\python.exe')
function Invoke-BuildStep {
    param([string]$Tool, [string[]]$Arguments)
    & $Tool @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Tool failed ($LASTEXITCODE)" }
}
$previousPath = $env:Path
$previousPython = $env:PYTHONPATH
Push-Location $root
try {
    $env:Path = "$HOME\.cargo\bin;$env:Path"
    $env:PYTHONPATH = Join-Path $root '.cache\packager'
    if (!(Test-Path "$env:PYTHONPATH\PyInstaller")) {
        Invoke-BuildStep $python @('-m','pip','install','--target',$env:PYTHONPATH,'pyinstaller==6.16.0')
    }
    Invoke-BuildStep $python @('-c','import llama_cpp')
    Invoke-BuildStep $python @('scripts/desktop_icon.py')
    Invoke-BuildStep $python @('-m','PyInstaller','--noconfirm','--onedir','--name','server',
        '--specpath','.cache','--workpath','.cache/pybuild','--distpath','frontend/src-tauri',
        '--collect-all','llama_cpp','--collect-submodules','app','--collect-submodules','dns',
        '--hidden-import','uvicorn.protocols.http.h11_impl','--hidden-import','uvicorn.loops.asyncio',
        '--exclude-module','pytest','--exclude-module','tkinter','backend/desktop_server.py')
    $env:PYTHONPATH = $previousPython
    Invoke-BuildStep $python @('scripts/test_sidecar.py','frontend/src-tauri/server/server.exe')
    Set-Location frontend
    Invoke-BuildStep 'npm.cmd' @('run','lint')
    Invoke-BuildStep 'npm.cmd' @('run','build')
    Invoke-BuildStep 'cargo' @('test','--manifest-path','src-tauri/Cargo.toml','--release','--locked','--features','custom-protocol','-j','5')
    Invoke-BuildStep 'npm.cmd' @('run','tauri','--','build','--bundles','nsis')
    Get-FileHash 'src-tauri/target/release/bundle/nsis/*-setup.exe'
} finally {
    $env:Path = $previousPath
    $env:PYTHONPATH = $previousPython
    Pop-Location
}
