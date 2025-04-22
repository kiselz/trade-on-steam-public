Write-Host "Activating virtual environment"
.\venv\Scripts\Activate.ps1

Write-Host "Running auto selling script"
python -m src.api.tm_market.scripts.auto_selling