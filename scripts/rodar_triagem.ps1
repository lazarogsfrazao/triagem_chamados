$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $projectRoot

$python = Get-Command py -ErrorAction SilentlyContinue
if (-not $python) {
    $python = Get-Command python -ErrorAction SilentlyContinue
}
if (-not $python) {
    throw "Python não encontrado. Instale o Python 3 e tente novamente."
}

$venvPython = Join-Path $projectRoot ".venv\Scripts\python.exe"
if (Test-Path $venvPython) {
    $pythonExecutable = $venvPython
} elseif ($python.Name -eq "py") {
    $pythonExecutable = "py"
} else {
    $pythonExecutable = $python.Source
}
& $pythonExecutable (Join-Path $projectRoot "triagem.py")

if ($LASTEXITCODE -ne 0) {
    throw "A triagem terminou com erro."
}

Write-Host "Triagem concluída. Resultados em .\data e .\logs."
