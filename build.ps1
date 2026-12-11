#Requires -Version 5.1
param(
    [string]$Command = ""
)

$ErrorActionPreference = "Stop"

# Katalog główny projektu
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ScriptDir

# Uruchamia program zewnętrzny i przerywa skrypt, gdy zwróci błąd
function Invoke-Checked {
    param([string]$Exe, [string[]]$Arguments)
    & $Exe @Arguments
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Błąd: polecenie '$Exe $($Arguments -join ' ')' zakończyło się kodem $LASTEXITCODE" -ForegroundColor Red
        exit $LASTEXITCODE
    }
}

# Obsługa opcji 'clean'
if ($Command -eq "clean" -or $Command -eq "--clean") {
    Write-Host "==> Czyszczenie artefaktów budowania (build\, dist\)..."
    Remove-Item -Recurse -Force -ErrorAction SilentlyContinue build, dist
    Write-Host "==> Wyczyszczono pomyślnie. Plik sardine.spec został zachowany."
    exit 0
}

# Obsługa pomocy
if ($Command -in @("help", "--help", "-h")) {
    Write-Host "Użycie:"
    Write-Host "  .\build.ps1        - buduje pliki wykonywalne dist\sardine.exe (CLI) i dist\sardine_GUI.exe (GUI)"
    Write-Host "  .\build.ps1 clean  - usuwa katalogi build\ i dist\ (zachowując sardine.spec)"
    exit 0
}

# Wirtualne środowisko (.venv) musi zostać utworzone wcześniej (patrz README)
$Python = Join-Path $ScriptDir ".venv\Scripts\python.exe"
if (-not (Test-Path $Python)) {
    Write-Host "Błąd: Nie znaleziono wirtualnego środowiska .venv." -ForegroundColor Red
    Write-Host "Utwórz je poleceniem: python -m venv .venv"
    exit 1
}

# Automatyczna instalacja zależności z requirements.txt
Write-Host "==> Instalacja zależności z requirements.txt..."
Invoke-Checked $Python @("-m", "pip", "install", "--upgrade", "pip")
Invoke-Checked $Python @("-m", "pip", "install", "-r", "requirements.txt")

# Budowanie na podstawie sardine.spec (jeśli istnieje) lub bezpośrednio ze źródła
if (Test-Path "sardine.spec") {
    Write-Host "==> Usuwanie poprzednich wyników budowania (dist\)..."
    Remove-Item -Recurse -Force -ErrorAction SilentlyContinue dist
    Write-Host "==> Budowanie plików wykonywalnych (CLI + GUI) na podstawie sardine.spec..."
    Invoke-Checked $Python @("-m", "PyInstaller", "sardine.spec", "--clean", "--noconfirm")
} elseif (Test-Path "src\sardine.py") {
    Write-Host "==> Budowanie pliku wykonywalnego ze źródła src\sardine.py..."
    Invoke-Checked $Python @("-m", "PyInstaller", "--onefile", "src\sardine.py", "-n", "sardine", "--clean")
} elseif (Test-Path "sardine.py") {
    Write-Host "==> Budowanie pliku wykonywalnego ze źródła sardine.py..."
    Invoke-Checked $Python @("-m", "PyInstaller", "--onefile", "sardine.py", "-n", "sardine", "--clean")
} else {
    Write-Host "Błąd: Nie znaleziono sardine.spec ani sardine.py" -ForegroundColor Red
    exit 1
}

# Usunięcie pomocniczego katalogu po budowaniu sardine_GUI.app
if (Test-Path "dist\sardine_GUI_app") {
    Remove-Item -Recurse -Force "dist\sardine_GUI_app"
}

Write-Host ""
Write-Host "==> Gotowe! Pliki wykonywalne znajdują się w katalogu dist\:"
Write-Host "    dist\sardine.exe      - CLI"
Write-Host "    dist\sardine_GUI.exe  - GUI"
