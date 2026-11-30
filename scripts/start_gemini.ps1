# Run from PowerShell. The API key is entered without echo and kept in this process only.
param([ValidateRange(1024,65535)][int]$Port = 8503,[switch]$UseExistingKey)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$pythonPath = Join-Path $projectRoot '.venv-gemini\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $pythonPath)) { throw 'The dedicated .venv-gemini environment was not found. See docs/GEMINI_SETUP.md.' }
$originalKey = $env:GEMINI_API_KEY
if (-not $UseExistingKey -or (-not $env:GEMINI_API_KEY -and -not $env:GOOGLE_API_KEY)) {
    $secret = Read-Host 'Google Gemini API key (hidden; use a free-tier project)' -AsSecureString
    if ($secret.Length -eq 0) { $secret.Dispose(); throw 'No API key entered. The app was not started.' }
    $pointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secret)
    try { $env:GEMINI_API_KEY = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($pointer) }
    finally {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($pointer)
        $secret.Dispose()
    }
}
try {
    if ([string]::IsNullOrWhiteSpace($env:GEMINI_API_KEY) -and [string]::IsNullOrWhiteSpace($env:GOOGLE_API_KEY)) { throw 'No API key entered. The app was not started.' }
    Write-Host 'Using the dedicated .venv-gemini environment.'
    Write-Host "Open http://127.0.0.1:$Port and select Gemini API in Instruction interpreter."
    Write-Host 'Preview sends your instruction to Google; browser actions and downloads require separate UI actions.'
    & $pythonPath -m streamlit run (Join-Path $projectRoot 'src\neuropilot\agent\app.py') --server.address 127.0.0.1 --server.port $Port --server.headless true --server.fileWatcherType none
    if ($LASTEXITCODE -ne 0) { throw "Streamlit exited with code $LASTEXITCODE. If the port is occupied, use -Port 8504." }
}
finally { $env:GEMINI_API_KEY = $originalKey }
