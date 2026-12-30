param([string]$Venv = ".venv-vulkan", [switch]$ReuseLlamaBuild)
# Run from a checkout with the Python runtime dependencies and npm ci.
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$python = Join-Path $root ($Venv + '\Scripts\python.exe')
function Invoke-BuildStep {
    param([string]$Tool, [string[]]$Arguments)
    & $Tool @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Tool failed ($LASTEXITCODE)" }
}
$previousNsis = $env:NSIS_PATH
$previousPath = $env:Path
$previousPython = $env:PYTHONPATH
Push-Location $root
try {
    $env:Path = "$HOME\.cargo\bin;$env:Path"
    $env:PYTHONPATH = Join-Path $root '.cache\packager'
    if (!(Test-Path "$env:PYTHONPATH\PyInstaller")) {
        Invoke-BuildStep $python @('-m','pip','install','--target',$env:PYTHONPATH,'pyinstaller==6.16.0')
    }
    # Build just the portable Vulkan loader. No SDK or machine-wide installation.
    $sources = @{
        loader = @('Vulkan-Loader','da8d2caad9341ca8c5a7c3deba217d7da50a7c24')
        headers = @('Vulkan-Headers','2cd90f9d20df57eac214c148f3aed885372ddcfe')
    }
    foreach ($name in $sources.Keys) {
        $repo, $commit = $sources[$name]
        $source = ".cache/$name"
        if (!(Test-Path $source)) {
            Invoke-BuildStep git @('clone','--depth','1','--branch','v1.4.321',"https://github.com/KhronosGroup/$repo.git",$source)
        }
        if ((git -C $source rev-parse HEAD) -ne $commit -or (git -C $source status --porcelain)) {
            throw "Unexpected source tree: $repo"
        }
    }
    $prefix = Join-Path $root '.cache/vulkan'
    Invoke-BuildStep cmake @('-S','.cache/headers','-B','.cache/build-headers','-G','Visual Studio 17 2022','-A','x64',"-DCMAKE_INSTALL_PREFIX=$prefix",'-DVULKAN_HEADERS_ENABLE_TESTS=OFF')
    Invoke-BuildStep cmake @('--install','.cache/build-headers','--config','Release')
    Invoke-BuildStep cmake @('-S','.cache/loader','-B','.cache/build-loader','-G','Visual Studio 17 2022','-A','x64',"-DCMAKE_PREFIX_PATH=$prefix",'-DBUILD_TESTS=OFF')
    Invoke-BuildStep cmake @('--build','.cache/build-loader','--config','Release','--target','vulkan','--parallel','4')
    $dll = (Get-Item '.cache/build-loader/loader/Release/vulkan-1.dll').FullName
    $env:Path = (Split-Path $dll -Parent) + ';' + $env:Path
    if (!(Test-Path .cache/numpy-overlay.txt)) {
        $env:PYTHONPATH = $previousPython
        Invoke-BuildStep $python @('scripts/redistribution.py','prepare')
    }
    $numpy = Join-Path "$root/.cache" (Get-Content .cache/numpy-overlay.txt -Raw)
    $env:PYTHONPATH = $previousPython
    if (!$ReuseLlamaBuild) {
        Invoke-BuildStep $python @('scripts/build_llama.py')
    }
    $llama = Join-Path "$root/.cache" ((Get-Content .cache/llama-root.txt -Raw) + '/runtime')
    $env:PYTHONPATH = "$llama;$numpy;$root/.cache/packager"
    Invoke-BuildStep $python @('scripts/redistribution.py','check')
    Invoke-BuildStep $python @('scripts/build_llama.py','--check')
    Invoke-BuildStep $python @('scripts/desktop_icon.py')
    Invoke-BuildStep $python @('-m','PyInstaller','--noconfirm','--onedir','--name','server',
        '--specpath','.cache','--workpath','.cache/pybuild','--distpath','frontend/src-tauri',
        '--add-binary',"$dll;llama_cpp/lib",'--add-data',"$root/.cache/loader/LICENSE.txt;licenses/Vulkan-Loader",
        '--add-data',"$root/.cache/headers/LICENSE.md;licenses/Vulkan-Headers",
        '--collect-all','llama_cpp','--collect-submodules','app','--collect-submodules','dns',
        '--hidden-import','uvicorn.protocols.http.h11_impl','--hidden-import','uvicorn.loops.asyncio',
        '--exclude-module','pytest','--exclude-module','tkinter','backend/desktop_server.py')
    $env:PYTHONPATH = "$llama;$numpy"
    Invoke-BuildStep $python @('scripts/redistribution.py','clean')
    Invoke-BuildStep $python @('scripts/build_llama.py','--clean')
    $packagedLoader = 'frontend/src-tauri/server/_internal/llama_cpp/lib/vulkan-1.dll'
    if ((Get-FileHash $packagedLoader).Hash -ne (Get-FileHash $dll).Hash) {
        throw 'Vulkan loader missing or changed in packaged backend'
    }
    $env:Path = "$HOME\.cargo\bin;$previousPath"
    Invoke-BuildStep $python @('scripts/audit_licenses.py')
    Invoke-BuildStep $python @('scripts/test_sidecar.py','frontend/src-tauri/server/server.exe')
    Invoke-BuildStep $python @('scripts/provenance.py','--prepare-nsis')
    $env:NSIS_PATH = Join-Path "$root/.cache" ((Get-Content .cache/nsis-root.txt -Raw) + '/nsis-3.13')
    $env:Path = "$env:NSIS_PATH;$env:Path"
    Set-Location frontend
    Invoke-BuildStep 'npm.cmd' @('run','lint')
    Invoke-BuildStep 'npm.cmd' @('run','build')
    Invoke-BuildStep 'cargo' @('test','--lib','--manifest-path','src-tauri/Cargo.toml','--release','--locked','--features','custom-protocol','-j','5')
    Invoke-BuildStep 'npm.cmd' @('run','tauri','--','build','--bundles','nsis')
    Set-Location $root
    Invoke-BuildStep $python @('scripts/provenance.py')
    Set-Location frontend
    $version = (Get-Content 'src-tauri/tauri.conf.json' -Raw | ConvertFrom-Json).version
    $setup = Get-Item "src-tauri/target/release/bundle/nsis/*_${version}_x64-setup.exe"
    $hash = (Get-FileHash -LiteralPath $setup.FullName).Hash
    "$hash  $($setup.Name)" | Set-Content -LiteralPath ($setup.FullName + '.sha256') -Encoding ascii
    Write-Output "$hash  $($setup.Name)"
} finally {
    $env:NSIS_PATH = $previousNsis
    $env:Path = $previousPath
    $env:PYTHONPATH = $previousPython
    Pop-Location
}
