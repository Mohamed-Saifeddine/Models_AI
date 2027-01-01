param([ValidateRange(1024, 65535)][int]$Port = 8000)

$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
        throw 'Installez uv puis relancez ce script.'
    }
    uv sync --locked --inexact --no-dev --group media
    if ($LASTEXITCODE -ne 0) { throw 'Installation des dependances impossible.' }
    if (-not $env:APP_API_KEY) { $env:APP_API_KEY = [guid]::NewGuid().ToString('N') }
    if ($env:APP_API_KEY.Length -lt 16) { throw 'APP_API_KEY doit contenir au moins 16 caracteres.' }
    if (-not $env:OLLAMA_MODEL) { $env:OLLAMA_MODEL = "qwen2.5:1.5b" }
    Write-Host "Modele Ollama $env:OLLAMA_MODEL"
    Write-Host "Interface http://127.0.0.1:$Port"
    Write-Host "Cle a saisir dans le navigateur $env:APP_API_KEY"
    uv run --no-sync uvicorn app.main:app --host 127.0.0.1 --port $Port --no-access-log --no-proxy-headers --limit-concurrency 16 --timeout-keep-alive 5
} finally {
    Pop-Location
}
