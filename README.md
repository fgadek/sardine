# SARDINE archiver (.sard)

Proste narzędzie wiersza poleceń do archiwizacji i rozpakowywania plików w formacie `.sard`.

## Wymagania

- Python 3.6+ (do zbudowania pliku wykonywalnego)

## Instalacja / Budowanie

Aby zbudować samodzielny plik wykonywalny `sardine`:

1. Uruchom skrypt budujący:
   ```bash
   ./build.sh
   ```
   Plik wykonywalny zostanie utworzony w katalogu `dist/sardine`.

2. (Opcjonalnie) Umieść plik w katalogu dostępnym w zmiennej `$PATH`, aby móc korzystać z polecenia `sardine` z dowolnego miejsca w terminalu:
   ```bash
   sudo cp dist/sardine /usr/local/bin/
   ```
   *lub w katalogu lokalnym użytkownika:*
   ```bash
   cp dist/sardine ~/.local/bin/
   ```

Do wyczyszczenia katalogów po kompilacji (`build/`, `dist/`):
```bash
./build.sh clean
```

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

- **Wypisanie metadanych plików w archiwum** (nazwy, rozmiary oraz offsety):
  ```bash
  sardine -m archiwum.sard
  ```

### 5. Pomoc i wersja

```bash
sardine --help
sardine --version
```
