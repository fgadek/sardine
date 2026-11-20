#!/usr/bin/env bash
set -e

# Katalog główny projektu
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Obsługa opcji 'clean'
if [ "$1" = "clean" ] || [ "$1" = "--clean" ]; then
    echo "==> Czyszczenie artefaktów budowania (build/, dist/)..."
    rm -rf build dist
    echo "==> Wyczyszczono pomyślnie. Plik sardine.spec został zachowany."
    exit 0
fi

# Obsługa pomocy
if [ "$1" = "help" ] || [ "$1" = "--help" ] || [ "$1" = "-h" ]; then
    echo "Użycie:"
    echo "  ./build.sh        - buduje plik wykonywalny dist/sardine"
    echo "  ./build.sh clean  - usuwa katalogi build/ i dist/ (zachowując sardine.spec)"
    exit 0
fi

# Sprawdzenie wirtualnego środowiska (.venv)
if [ -f ".venv/bin/python3" ]; then
    PYTHON=".venv/bin/python3"
else
    PYTHON="python3"
fi

# Sprawdzenie dostępności PyInstallera
if ! "$PYTHON" -m PyInstaller --version &> /dev/null; then
    echo "PyInstaller nie został znaleziony. Instalacja..."
    "$PYTHON" -m pip install pyinstaller
fi

# Budowanie na podstawie sardine.spec (jeśli istnieje) lub bezpośrednio ze źródła
if [ -f "sardine.spec" ]; then
    echo "==> Budowanie pliku wykonywalnego na podstawie sardine.spec..."
    "$PYTHON" -m PyInstaller sardine.spec --clean
elif [ -f "src/sardine.py" ]; then
    echo "==> Budowanie pliku wykonywalnego ze źródła src/sardine.py..."
    "$PYTHON" -m PyInstaller --onefile src/sardine.py -n sardine --clean
elif [ -f "sardine.py" ]; then
    echo "==> Budowanie pliku wykonywalnego ze źródła sardine.py..."
    "$PYTHON" -m PyInstaller --onefile sardine.py -n sardine --clean
else
    echo "Błąd: Nie znaleziono sardine.spec ani sardine.py"
    exit 1
fi

echo ""
echo "==> Gotowe! Plik wykonywalny znajduje się w: dist/sardine"
