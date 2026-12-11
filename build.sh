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
    echo "  ./build.sh        - buduje pliki wykonywalne dist/sardine (CLI) i dist/sardine_GUI (GUI)"
    echo "  ./build.sh clean  - usuwa katalogi build/ i dist/ (zachowując sardine.spec)"
    exit 0
fi

# Wirtualne środowisko (.venv) musi zostać utworzone wcześniej (patrz README)
if [ ! -f ".venv/bin/python3" ]; then
    echo "Błąd: Nie znaleziono wirtualnego środowiska .venv."
    echo "Utwórz je poleceniem: python3 -m venv .venv"
    exit 1
fi
PYTHON=".venv/bin/python3"

# Automatyczna instalacja zależności z requirements.txt
echo "==> Instalacja zależności z requirements.txt..."
"$PYTHON" -m pip install --upgrade pip
"$PYTHON" -m pip install -r requirements.txt

# Budowanie na podstawie sardine.spec (jeśli istnieje) lub bezpośrednio ze źródła
if [ -f "sardine.spec" ]; then
    echo "==> Usuwanie poprzednich wyników budowania (dist/)..."
    rm -rf dist
    echo "==> Budowanie plików wykonywalnych (CLI + GUI) na podstawie sardine.spec..."
    "$PYTHON" -m PyInstaller sardine.spec --clean --noconfirm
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

# Usunięcie pomocniczego katalogu po budowaniu sardine_GUI.app
if [ -d "dist/sardine_GUI_app" ]; then
    rm -rf dist/sardine_GUI_app
fi

# Zwykły plik wykonywalny nie przechowuje ikony, więc logo ustawiane jest
# jako ikona pliku w Finderze (wymaga osascript)
if command -v osascript >/dev/null 2>&1 && [ -f "assets/logo.png" ]; then
    echo "==> Ustawianie ikony logo.png dla plików wykonywalnych..."
    for exe in dist/sardine dist/sardine_GUI; do
        if [ -f "$exe" ]; then
            osascript -l JavaScript -e "
                ObjC.import('AppKit');
                var img = \$.NSImage.alloc.initWithContentsOfFile('$SCRIPT_DIR/assets/logo.png');
                \$.NSWorkspace.sharedWorkspace.setIconForFileOptions(img, '$SCRIPT_DIR/$exe', 0);
            "
            echo "    ikona ustawiona: $exe"
        fi
    done
fi

echo ""
echo "==> Gotowe! Pliki wykonywalne znajdują się w katalogu dist/:"
echo "    dist/sardine      - CLI"
echo "    dist/sardine_GUI  - GUI"
if [ -d "dist/sardine_GUI.app" ]; then
    echo "    dist/sardine_GUI.app - GUI (aplikacja .app)"
fi
