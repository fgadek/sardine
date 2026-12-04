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

# Wirtualne środowisko (.venv) - tworzone automatycznie, jeśli nie istnieje
if [ ! -f ".venv/bin/python3" ]; then
    echo "==> Tworzenie wirtualnego środowiska .venv..."
    python3 -m venv .venv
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

# macOS: usunięcie pomocniczego katalogu po budowaniu sardine_GUI.app
if [ -d "dist/sardine_GUI_app" ]; then
    rm -rf dist/sardine_GUI_app
fi

# macOS: zwykły plik wykonywalny nie przechowuje ikony, więc logo
# ustawiane jest jako ikona pliku w Finderze
if [ "$(uname)" = "Darwin" ] && [ -f "assets/logo.png" ]; then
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

# Linux: pliki ELF nie przechowują ikon (PyInstaller ignoruje icon=),
# więc ikona trafia do pliku .desktop oraz do metadanych menedżera plików
if [ "$(uname)" = "Linux" ] && [ -f "assets/logo.png" ]; then
    echo "==> Ustawianie ikony logo.png (Linux: plik .desktop + metadane gio)..."
    cp assets/logo.png dist/sardine.png
    ICON_PATH="$SCRIPT_DIR/dist/sardine.png"

    DESKTOP_FILE="dist/sardine_GUI.desktop"
    cat > "$DESKTOP_FILE" <<EOF
[Desktop Entry]
Type=Application
Name=SARDINE
Comment=Archiwizator SARDINE (.sard / .sard.ine)
Exec="$SCRIPT_DIR/dist/sardine_GUI" %f
Icon=$ICON_PATH
Terminal=false
Categories=Utility;Archiving;
StartupWMClass=sardine_GUI
EOF
    chmod +x "$DESKTOP_FILE"
    echo "    utworzono: $DESKTOP_FILE"

    # Ikona pliku w menedżerach plików opartych na GVfs (Nautilus, Nemo, Caja, Thunar)
    if command -v gio >/dev/null 2>&1; then
        for exe in dist/sardine dist/sardine_GUI; do
            if [ -f "$exe" ] && gio set -t string "$exe" metadata::custom-icon "file://$ICON_PATH" 2>/dev/null; then
                echo "    ikona ustawiona: $exe"
            fi
        done
        gio set -t string "$DESKTOP_FILE" metadata::trusted true 2>/dev/null || true
    else
        echo "    (brak polecenia gio - pominięto ikony plików w menedżerze plików)"
    fi
fi

echo ""
echo "==> Gotowe! Pliki wykonywalne znajdują się w katalogu dist/:"
echo "    dist/sardine      - CLI"
echo "    dist/sardine_GUI  - GUI"
if [ -d "dist/sardine_GUI.app" ]; then
    echo "    dist/sardine_GUI.app - GUI (aplikacja macOS)"
fi
if [ -f "dist/sardine_GUI.desktop" ]; then
    echo "    dist/sardine_GUI.desktop - skrót GUI z ikoną (Linux); aby dodać do menu:"
    echo "        cp dist/sardine_GUI.desktop ~/.local/share/applications/"
fi
