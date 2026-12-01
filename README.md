<p align="center">
  <img src="assets/logo.png" alt="SARDINE logo" width="200">
</p>

# SARDINE archiver (.sard)

Proste narzędzie wiersza poleceń do archiwizacji i rozpakowywania plików w formacie `.sard`.

## Wymagania

- Python 3.9+
- pyinstaller >= 6.0
- PySide6 >= 6.5
- send2trash >= 1.8
- pillow >= 10.0

## Instalacja / Budowanie

Aby zbudować samodzielne pliki wykonywalne:

 ```bash
 ./build.sh
 ```

Pliki wykonywalne zostaną utworzone w katalogu `dist/` (opis poniżej).

Do wyczyszczenia katalogów po kompilacji (`build/`, `dist/`):
```bash
./build.sh clean
```

### Zawartość katalogu `dist/` po zbudowaniu

| Plik | System | Opis |
|---|---|---|
| `dist/sardine` | wszystkie | Program wiersza poleceń (CLI) – archiwizacja, kompresja, rozpakowywanie i podgląd archiwów. Uruchamiany z terminala. |
| `dist/sardine_GUI` | wszystkie | Program z interfejsem graficznym – nakładka na CLI (wbudowane CLI, nie wymaga pliku `dist/sardine`). Na macOS uruchomiony dwuklikiem z Findera otwiera dodatkowo okno Terminala. |
| `dist/sardine_GUI.app` | tylko macOS | Ten sam program graficzny w postaci aplikacji macOS – uruchamiany dwuklikiem z Findera, można go przenieść do katalogu `Aplikacje`. |

Wszystkie pliki mają ikonę z `assets/logo.png` (na macOS ikona plików `sardine` i `sardine_GUI` jest ustawiana jako ikona Findera i może zostać utracona np. przy pakowaniu do `.zip`).

Katalog `build/` zawiera pliki tymczasowe PyInstallera i nie jest potrzebny do działania programów.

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

## Parametry pozycyjne

| Parametr | Opis |
|---|---|
| `inputs` | Pliki lub katalogi wejściowe (do archiwizacji) lub plik archiwum (do rozpakowania / wyświetlenia) |
| `output` | Opcjonalna nazwa wyjściowa (nazwa archiwum lub katalog docelowy rozpakowania) |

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
sardine --version
```
