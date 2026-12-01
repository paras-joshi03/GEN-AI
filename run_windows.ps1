$ErrorActionPreference = "Stop"
if (-not (Test-Path ".venv")) { py -3.12 -m venv .venv }
& .\.venv\Scripts\Activate.ps1
python -m pip install -U pip
pip install -r requirements.txt
Write-Host "Checking Ollama..."
ollama list
Write-Host "Starting LearnAdapt at http://127.0.0.1:8000"
python -m uvicorn app.server:app --host 127.0.0.1 --port 8000
