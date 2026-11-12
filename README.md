# Simple CLI Archiver (.xyz)

Proste narzędzie wiersza poleceń w Pythonie do archiwizacji i rozpakowywania plików w formacie `.xyz`.

## Wymagania

- Python 3.6+ (wykorzystuje wyłącznie bibliotekę standardową)

## Składnia

```bash
python3 xyz.py [opcje] [pliki / archiwum] [wyjście]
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

- **Podstawowe pakowanie** (tworzy archiwum o nazwie `RRRR-MM-DD.xyz`, domyślnie bez wypisywania szczegółów):
  ```bash
  python3 xyz.py plik1.txt plik2.png
  ```

- **Pakowanie katalogu (rekurencyjnie z zachowaniem struktury katalogów)**:
  ```bash
  python3 xyz.py -p moj_katalog/
  ```

- **Pakowanie z jawną flagą `-p` oraz trybem szczegółowym (`-v`)**:
  ```bash
  python3 xyz.py -p -v plik1.txt plik2.png
  ```
  *Wypisze listę spakowanych plików, ich rozmiary oraz offsety w archiwum.*

- **Pakowanie z własną nazwą pliku wyjściowego**:
  ```bash
  python3 xyz.py -p -v plik1.txt moje_archiwum.xyz
  ```

### 2. Rozpakowywanie archiwum

- **Rozpakowanie do bieżącego katalogu**:
  ```bash
  python3 xyz.py -u archiwum.xyz
  ```

- **Rozpakowanie z podglądem wyodrębnianych plików (`-v`)**:
  ```bash
  python3 xyz.py -u -v archiwum.xyz
  ```

- **Rozpakowanie do wskazanego folderu** (katalog zostanie automatycznie utworzony, jeśli nie istnieje):
  ```bash
  python3 xyz.py -u -v archiwum.xyz folder_docelowy/
  ```

### 3. Podgląd zawartości archiwum (listowanie)

Gdy na wejściu podany zostanie plik `.xyz` bez dodatkowych parametrów trybu pracy, program domyślnie wylistuje jego zawartość:

- **Wypisanie listy plików w archiwum**:
  ```bash
  python3 xyz.py archiwum.xyz
  ```

- **Wypisanie szczegółowej listy plików (`-v`)**:
  ```bash
  python3 xyz.py -v archiwum.xyz
  ```

### 4. Wyświetlanie metadanych

- **Wypisanie metadanych plików w archiwum** (nazwy, rozmiary oraz offsety):
  ```bash
  python3 xyz.py -m archiwum.xyz
  ```

### 5. Pomoc i wersja

```bash
python3 xyz.py --help
python3 xyz.py --version
```
