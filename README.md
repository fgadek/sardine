<p align="center">
  <img src="assets/logo.png" alt="SARDINE logo" width="200">
</p>

# Archiwizator SARDINE (.sard.ine)

Proste narzędzie CLI do archiwizacji z kompresją plików w formacie `.sard.ine`.

**Aktualna wersja:** 0.1.0-beta

## Wymagania

- Python 3.9+
- pyinstaller >= 6.0
- PySide6 >= 6.5
- send2trash >= 1.8
- pillow >= 10.0

### Budowanie

#### - Linux/MacOS

```bash
python3 -m venv .venv
./build.sh
```

Pliki wykonywalne zostaną utworzone w katalogu `dist/` (opis poniżej).

Do wyczyszczenia katalogów po kompilacji (`build/`, `dist/`):
```bash
./build.sh clean
```
#### - Windows

```powershell
python -m venv .venv
.\build.ps1
```

Jeśli PowerShell blokuje uruchamianie skryptów, można zezwolić na nie w bieżącej sesji:
```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

Do wyczyszczenia katalogów po kompilacji (`build\`, `dist\`):
```powershell
.\build.ps1 clean
```

### Zawartość katalogu `dist/` po zbudowaniu

#### - Linux/MacOS (`build.sh`)

| Plik | System | Opis |
|---|---|---|
| `dist/sardine` | Linux, macOS | Program wiersza poleceń (CLI) – archiwizacja, kompresja, rozpakowywanie i podgląd archiwów. Uruchamiany z terminala. |
| `dist/sardine_GUI` | Linux, macOS | Program z interfejsem graficznym – nakładka na CLI |
| `dist/sardine_GUI.app` | tylko macOS | Ten sam program graficzny w postaci aplikacji macOS – można go przenieść do katalogu `Aplikacje`. |

Katalog `build/` zawiera pliki tymczasowe PyInstallera i nie jest potrzebny do działania programów.

#### - Windows (`build.ps1`)

| Plik | Opis |
|---|---|
| `dist\sardine.exe` | Program wiersza poleceń (CLI) – archiwizacja, kompresja, rozpakowywanie i podgląd archiwów. Uruchamiany z PowerShella lub wiersza poleceń (`cmd`). |
| `dist\sardine_GUI.exe` | Program z interfejsem graficznym – nakładka na CLI. Uruchamiany bez okna konsoli, np. dwuklikiem w Eksploratorze plików. |

Katalog `build\` zawiera pliki tymczasowe PyInstallera i nie jest potrzebny do działania programów.

## Składnia

```bash
sardine [opcje] [pliki / archiwum] [wyjście]
```

## Dostępne opcje

| Opcja | Pełna nazwa | Opis |
|---|---|---|
| `-p` | `--pack` | Pakowanie / tworzenie archiwum (tryb domyślny) |
| `-u` | `--unpack` | Rozpakowywanie archiwum |
| `-m` | `--metadata` | Wyświetlenie metadanych archiwum |
| `-v` | `--verbose` | Tryb szczegółowy (wypisywanie informacji o operacjach w terminalu) |
| | `--version` | Wyświetlenie wersji programu |
| | `--help` | Wyświetlenie pomocy i dostępnych opcji |

## Przykłady użycia

### 1. Tworzenie archiwum (pakowanie)

- **Podstawowe pakowanie** (tworzy archiwum o nazwie `RRRR-MM-DD.sard`, domyślnie bez wypisywania szczegółów):
  ```bash
  sardine plik1.txt plik2.png
  ```

- **Pakowanie katalogu (rekurencyjnie z zachowaniem struktury katalogów)**:
  ```bash
  sardine -p moj_katalog/
  ```

- **Pakowanie z jawną flagą `-p` oraz trybem szczegółowym (`-v`)**:
  ```bash
  sardine -p -v plik1.txt plik2.png
  ```

- **Pakowanie z własną nazwą pliku wyjściowego**:
  ```bash
  sardine -p -v plik1.txt moje_archiwum.sard
  ```

### 2. Rozpakowywanie archiwum

- **Rozpakowanie do bieżącego katalogu**:
  ```bash
  sardine -u archiwum.sard
  ```

- **Rozpakowanie z podglądem wyodrębnianych plików (`-v`)**:
  ```bash
  sardine -u -v archiwum.sard
  ```

- **Rozpakowanie do wskazanego folderu** (katalog zostanie automatycznie utworzony, jeśli nie istnieje):
  ```bash
  sardine -u -v archiwum.sard folder_docelowy/
  ```

### 3. Podgląd zawartości archiwum (listowanie)

Gdy na wejściu podany zostanie plik `.sard` bez dodatkowych parametrów trybu pracy, program domyślnie wylistuje jego zawartość:

- **Wypisanie listy plików w archiwum**:
  ```bash
  sardine archiwum.sard
  ```

- **Wypisanie szczegółowej listy plików (`-v`)**:
  ```bash
  sardine -v archiwum.sard
  ```

### 4. Wyświetlanie metadanych

- **Wypisanie metadanych plików w archiwum** (surowy nagłówek JSON):
  ```bash
  sardine -m archiwum.sard
  ```

### 5. Pomoc i wersja

```bash
sardine --help
sardine --version   # wypisuje: sardine 0.1.0-beta
```

## Licencja

Projekt jest udostępniany na licencji [GNU General Public License v3.0 lub nowszej](LICENSE) (GPL-3.0-or-later).
