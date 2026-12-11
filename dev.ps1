# Fast developer task runner for Sutradhar (Windows PowerShell 5.1+).
#
#   .\dev.ps1 test-fast      parallel run without the slow Qt WebEngine file (~6 s)
#   .\dev.ps1 test           full suite, one process
#   .\dev.ps1 test-webui     only the Qt WebEngine tests
#   .\dev.ps1 test-one timer -k style: .\dev.ps1 test-one "monitor"
#   .\dev.ps1 check          fast syntax check of every source tree
#   .\dev.ps1 setup          install the free dev tools (pytest, pytest-xdist)
#   .\dev.ps1 build          PyInstaller one-directory build (reuses .build-work)
#   .\dev.ps1 zip            source-only ZIP in dist\
#
# No paid tools: pytest and pytest-xdist are MIT-licensed.

param(
    [Parameter(Position = 0)][string]$Task = 'test',
    [Parameter(ValueFromRemainingArguments = $true)][string[]]$Rest
)

$ErrorActionPreference = 'Stop'
$Root = $PSScriptRoot
$Python = Join-Path $Root '.venv\Scripts\python.exe'
if (Test-Path $Python) {
    $PythonArgs = @()
} else {
    $Python = 'py'
    $PythonArgs = @('-3.12')
}
$Rest = @($Rest | Where-Object { $_ })

function Test-Xdist {
    $probe = & $Python @PythonArgs -c "import importlib.util as u; print(1 if u.find_spec('xdist') else 0)"
    return ($probe.Trim() -eq '1')
}

switch ($Task) {
    'setup' {
        & $Python @PythonArgs -m pip install --disable-pip-version-check -r "$Root\requirements-dev.txt"
    }
    'test' {
        & $Python @PythonArgs -B -m pytest -q tests @Rest
    }
    'test-fast' {
        $parallel = @()
        if (Test-Xdist) { $parallel = @('-n', 'auto') }
        # test_webui.py needs one shared Qt WebEngine process, so run it separately in test-webui.
        & $Python @PythonArgs -B -m pytest -q @parallel --ignore=tests/test_webui.py tests @Rest
    }
    'test-webui' {
        & $Python @PythonArgs -B -m pytest -q tests/test_webui.py @Rest
    }
    'test-one' {
        if (-not $Rest) { Write-Host 'Usage: .\dev.ps1 test-one <keyword>'; exit 2 }
        & $Python @PythonArgs -B -m pytest -q tests -k $Rest[0]
    }
    'check' {
        & $Python @PythonArgs -m compileall -q "$Root\app" "$Root\sutradhar" "$Root\plugins" "$Root\tests"
    }
    'build' {
        & $Python @PythonArgs "$Root\build\package.py" @Rest
    }
    'zip' {
        & $Python @PythonArgs "$Root\build\source_zip.py"
    }
    default {
        Write-Host "Unknown task '$Task'. Tasks: setup, test, test-fast, test-webui, test-one, check, build, zip"
        exit 2
    }
}
exit $LASTEXITCODE
