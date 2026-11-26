<p align="center">
  <img src="assets/logo.png" alt="SARD.INE Logo" width="120">
</p>

# SARD.INE — Archiwizator i Kompresor (`.sard` / `.ine` / `.sard.ine`)

Narzędzie wiersza poleceń (`xyz.py`) oraz aplikacja okienkowa w PySide6 (`main.py`) z własnoręcznie zaimplementowanymi od podstaw algorytmami kompresji bezstratnej (bez użycia zewnętrznych bibliotek kompresji).

Projekt realizuje trójwarstwowy model kontenerów analogiczny do `.tar` / `.gz` / `.tar.gz`:

- **`.sard`** — sama archiwizacja wielu plików i katalogów (z zachowaniem hierarchii, pustych folderów, offsetów oraz sum kontrolnych `SHA-256`, bez kompresji).
- **`.ine`** — bezstratna kompresja pojedynczego pliku lub strumienia przy użyciu własnych algorytmów (`huffman`, `lzw`, `huffman+lzw`). Kompresja pliku `archiwum.sard` tworzy `archiwum.sard.ine`.
- **`.sard.ine`** — archiwizacja połączona z kompresją (strumień `.sard` spakowany w kontenerze `.ine`).

---

## Zaimplementowane algorytmy kompresji (`compression/`)

Wszystkie algorytmy znajdują się w pakiecie [compression/](compression/) i zostały napisane od zera w czystym Pythonie:

- **`huffman`** ([huffman.py](compression/huffman.py)) — statyczne kodowanie Huffmana oparte na własnym kopcu binarnym `MinHeap`, iteracyjnym wyznaczaniu kodów (DFS) i serializacji drzewa w porządku pre-order.
- **`lzw`** ([lzw.py](compression/lzw.py)) — kodowanie słownikowe Lempel-Ziv-Welch ze słownikiem Trie na tablicach równoległych, zmienną szerokością kodów (9–12 bitów), kodem resetu `CLEAR=256` oraz obsługą przypadku `KwKwK`.
- **`huffman+lzw`** ([combined.py](compression/combined.py)) — dwuetapowy potok kompresji (najpierw LZW usuwający powtórzenia sekwencyjne, następnie Huffman na wyjściu LZW).
- **`none`** ([base.py](compression/base.py)) — tryb zapisu bez kompresji.

Jeśli skompresowany strumień nie jest mniejszy od oryginału, warstwa `.ine` automatycznie przechowuje surowe dane z wpisem `compression: "none"` w metadanych (fallback bez straty miejsca).

---

## Struktura projektu

| Ścieżka | Rola |
|---|---|
| [xyz.py](xyz.py) | Główny silnik CLI (`.sard`, `.ine`, `.sard.ine`, obsługa starszych `.xyz`) |
| [main.py](main.py) | Aplikacja desktopowa **SARD.INE** (PySide6) |
| [cli_bridge.py](cli_bridge.py) | Adapter GUI → proces potomny CLI (`QProcess`, bez `shell=True`) |
| [cli_config.json](cli_config.json) | Konfiguracja mapowania akcji GUI na flagi `xyz.py` |
| [compression/](compression/) | Własne implementacje `bitstream`, `Huffman`, `LZW` i `Huffman+LZW` |
| [assets/logo.png](assets/logo.png) | Oficjalne logo projektu **SARD.INE** |
| [tests/](tests/) | Zestaw 73 testów jednostkowych i integracyjnych (`pytest`) |
| [dokumentacja/dokumentacja_projektowa.md](dokumentacja/dokumentacja_projektowa.md) | Szablon dokumentacji projektowej |
| [prezentacja.html](prezentacja.html) | Prezentacja omawiająca teorię i implementację Huffmana i LZW |
| [requirements.txt](requirements.txt) | Zależności interfejsu graficznego (`PySide6-Essentials`, `Send2Trash`) |
| [START_WINDOWS.bat](START_WINDOWS.bat) | Skrypt uruchamiający aplikację okienkową na Windows |

---

## Wymagania i instalacja

- **CLI i pakiet kompresji:** Python 3.8+ (wyłącznie biblioteka standardowa).
- **GUI (opcjonalnie):** pakiety z [requirements.txt](requirements.txt) (`PySide6-Essentials`, `Send2Trash`).

Instalacja zależności GUI (Windows / PowerShell):

```powershell
py -m pip install -r requirements.txt
```

*(Jeśli korzystasz ze środowiska `.venv`, uruchom z `.\.venv\Scripts\python.exe`.)*

---

## Interfejs graficzny (SARD.INE GUI)

Uruchomienie aplikacji okienkowej:

```powershell
py main.py
```

Alternatywnie z poziomu CLI lub pliku wsadowego Windows:

```powershell
py xyz.py --gui
```

lub dwuklikiem w [START_WINDOWS.bat](START_WINDOWS.bat).

### Możliwości GUI
- Przeglądarka plików i folderów z panelem szybkiego dostępu (`Folder domowy`, `Pulpit`, `Dokumenty`, `Pobrane`, `Wyżej`, `Wybierz folder...`) oraz zwijanym paskiem bocznym.
- Wybór trybu w nagłówku: `Huffman + LZW (.sard.ine)`, `LZW (.sard.ine)`, `Huffman (.sard.ine)` lub `Brak — archiwum (.sard)`.
- Przyciski paska narzędzi: `Dodaj`, `Spakuj`, `Wypakuj`, `Otwórz`, `Usuń` (przeniesienie do Kosza), `Odśwież`.
- Podgląd zawartości i metadanych `.sard`, `.ine`, `.sard.ine` oraz `.xyz` w tabeli z wyliczoną oszczędnością rozmiaru i sumami `SHA-256`.
- Menu kontekstowe (PPM) dopasowane do typu pliku (m.in. kompresja `.sard` → `.sard.ine`, dekompresja `.sard.ine` → `.sard`, weryfikacja integralności `SHA-256`).

---

## Składnia i opcje CLI (`xyz.py`)

```bash
py xyz.py [opcje] [pliki / archiwum] [wyjście]
```

| Opcja | Pełna nazwa | Opis |
|---|---|---|
| `-p` | `--pack` | Archiwizacja do `.sard` (lub `.sard.ine` przy podaniu `-c`) — tryb domyślny |
| `-z` | `--compress` | Kompresja pojedynczego pliku do `.ine` (lub `plik.sard` → `plik.sard.ine`) |
| `-u` | `--unpack` | Pełne rozpakowanie kontenera (`.sard`, `.ine`, `.sard.ine`, `.xyz`) |
| `-d` | `--decompress` | Zdjęcie tylko warstwy kompresji `.ine` (np. `.sard.ine` → `.sard`, `plik.txt.ine` → `plik.txt`) |
| `-m` | `--metadata` | Wyświetlenie metadanych archiwum / kontenera `.ine` |
| `-t` | `--verify` | Weryfikacja integralności danych i sum kontrolnych `SHA-256` |
| `-c` | `--compression` | Algorytm kompresji: `none`, `lzw`, `huffman`, `huffman+lzw` |
| `-o` | `--output` | Jawna ścieżka pliku wyjściowego lub katalogu docelowego |
| `-f` | `--force` | Nadpisanie istniejącego pliku wyjściowego |
| `-g` | `--gui` | Uruchomienie aplikacji okienkowej **SARD.INE** |
| `-v` | `--verbose` | Tryb szczegółowy (wypisywanie rozmiarów, offsetów i algorytmu) |
| | `--version` | Wyświetlenie wersji programu |
| | `--help` | Wyświetlenie pomocy CLI |

### Przykłady użycia CLI

#### 1. Sama archiwizacja (`.sard`)
```powershell
py xyz.py -p -v moj_katalog/
py xyz.py -p -v plik1.txt plik2.png -o paczka.sard
```

#### 2. Sama kompresja / dekompresja warstwy (`.ine`)
```powershell
# Kompresja pojedynczego pliku (domyślnie huffman+lzw -> raport.txt.ine)
py xyz.py -z -v raport.txt

# Kompresja istniejącego archiwum .sard -> paczka.sard.ine
py xyz.py -z -c lzw -v paczka.sard

# Zdjęcie samej warstwy .ine (paczka.sard.ine -> paczka.sard)
py xyz.py -d -v paczka.sard.ine
```

#### 3. Archiwizacja + kompresja w jednym kroku (`.sard.ine`)
```powershell
py xyz.py -p -c huffman+lzw -v moj_katalog/ -o archiwum.sard.ine
```

#### 4. Rozpakowywanie, podgląd i weryfikacja
```powershell
# Listowanie zawartości i metadane
py xyz.py archiwum.sard.ine
py xyz.py -m archiwum.sard.ine

# Weryfikacja sum SHA-256 obu warstw
py xyz.py -t -v archiwum.sard.ine

# Pełne rozpakowanie do wskazanego katalogu
py xyz.py -u -v archiwum.sard.ine -o folder_docelowy/
```

---

## Format binarny kontenerów

### Warstwa `.sard`
```text
[ 4 B: header_len (big-endian) ] [ JSON UTF-8: lista wpisów plików i katalogów ] [ surowe dane plików ]
```
Każdy wpis pliku zawiera `name`, `size`, `offset` oraz `sha256` (a pusty katalog `is_dir: true`).

### Warstwa `.ine` (oraz `.sard.ine`)
```text
[ 4 B: b"INE1" ] [ 4 B: ine_header_len (big-endian) ] [ JSON UTF-8: metadane .ine ] [ skompresowany strumień ]
```
Nagłówek `.ine` przechowuje m.in. `original_name`, `original_size`, `compressed_size`, `compression`, `requested_compression`, `sha256` oryginalnego strumienia oraz flagę `is_sard` pozwalającą automatycznie rozpakować cały plik `.sard.ine` pojedynczym poleceniem `-u`.

---

## Testy

Uruchomienie całego zestawu testów (`73` testy pokrywające archiwizację `.sard`, kompresję `.ine`, przepływ `.sard.ine`, algorytmy `Huffman`/`LZW`/`Huffman+LZW`, walidację i mostek `CliBridge`):

```powershell
uv run --no-project --with pytest python -m pytest -v
```
