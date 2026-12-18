$ErrorActionPreference = "Stop"

if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    Write-Host "[ERROR] Python 3.11+ is required. Install from https://www.python.org/downloads/"
    exit 1
}

python main.py --setup
