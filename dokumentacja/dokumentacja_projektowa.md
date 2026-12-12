# Dokumentacja projektowa — Archiwizator plików SARDINE

* **Projekt z przedmiotu:** Podstawy kryptografii i kodowania
* **Kierunek:** IwSiUE
* **Semestr:** VII
* **Tytuł projektu:** Archiwizator plików SARDINE z bezstratną kompresją danych (Huffman, LZW, Huffman+LZW)
* **Prowadzący projekt:** Dr hab. inż. Marcin Maciążek
* **Kierownik projektu:** Kacper Gędłek
* **Numer grupy projektowej:** 3

### Pozostali członkowie grupy projektowej:

| Imię i nazwisko | Zakres obowiązków |
| --- | --- |
| Filip Gądek | Scrum Master / Główny Algorytmik |
| Szymon Dębkowski | Inżynier Systemowy / Backend & Network |
| Zachary Sitek | Frontend / UI & Wizualizacja |
| Marcin Biliński | QA Engineer / Pentester & Profiler |

**Gliwice, 2026**

---

## Spis treści

1. Wprowadzenie
   * 1.1 Cel projektu
   * 1.2 Przegląd dostępnych rozwiązań
2. Opis projektu
   * 2.1 Założenia projektowe
   * 2.2 Architektura oprogramowania
3. Realizacja techniczna
   * 3.1 Wykorzystane oprogramowanie i sprzęt
   * 3.2 Konfiguracja środowiska pracy
   * 3.3 Testy oprogramowania
4. Podsumowanie i wnioski
5. Spis literatury
6. Załączniki

---

## 1. Wprowadzenie

Archiwizacja i bezstratna kompresja danych stanowią podstawowy element współczesnych systemów informatycznych, umożliwiając łączenie rozbudowanych struktur plików i katalogów w pojedyncze kontenery o mniejszym rozmiarze oraz bezpieczne przechowywanie i przesyłanie danych z zachowaniem ich stuprocentowej zgodności bitowej po odtworzeniu [SA1, SY1]. W ramach projektu powstał pakiet **SARDINE** (`sardine 0.1.0-beta`), łączący własny binarny format archiwum z autorskimi implementacjami algorytmów kompresji bezstratnej, weryfikacją integralności przy użyciu sum kontrolnych SHA-256 [NI1], bezpiecznym trzyetapowym rozpakowywaniem oraz interfejsem wiersza poleceń (CLI) i wieloplatformową aplikacją okienkową (GUI).

### 1.1 Cel projektu

Celem projektu jest zaprojektowanie i implementacja wieloplatformowego narzędzia do bezstratnej archiwizacji oraz kompresji plików i katalogów pod nazwą **SARDINE** (`v0.1.0-beta`). Główne założenia motywujące realizację obejmują:

1. **Zrozumienie i samodzielną implementację algorytmów kodowania** — zaimplementowanie od podstaw kodowania Huffmana (`HuffmanCompressor`) [HU1], algorytmu słownikowego LZW (`LZWCompressor`) [WE1] oraz złożonego potoku dwuetapowego `huffman+lzw` (`HuffmanLZWCompressor`) wraz z własną obsługą bufora bajtowego, strumienia bitów i kodowania zmiennodługościowego VLQ (`bitstream.py`), bez odwoływania się do gotowych bibliotek kompresji (takich jak `zlib`, `gzip` czy `lzma`).
2. **Stworzenie spójnego, jawnego formatu kontenera archiwum** — zdefiniowanie i wdrożenie czytelnego formatu binarnego (opisanego w pliku `SARDINE_FORMAT.txt`), który przechowuje strukturę katalogów (wraz z pustymi katalogami), metadane w formacie JSON oraz niezależnie kompresowane dane poszczególnych plików.
3. **Zapewnienie integralności i bezpieczeństwa danych** — automatyczne obliczanie i weryfikowanie skrótu kryptograficznego SHA-256 [NI1] oraz rozmiaru dla każdego zarchiwizowanego pliku podczas dekompresji, a także ochronę przed atakami na ścieżki (*path traversal*, symlinki) i przypadkowym nadpisaniem plików.
4. **Dostarczenie wygodnych interfejsów użytkownika oraz wsparcia wieloplatformowego** — udostępnienie zarówno narzędzia CLI (`src/sardine.py`), jak i desktopowego interfejsu graficznego (`src/sardine_GUI.py`) opartego na PySide6 [PS1] (z trybem jasnym i ciemnym oraz nawigacją po historii katalogów), a także przygotowanie automatyzacji budowania samodzielnych plików wykonywalnych dla systemów Linux, macOS (`build.sh`, `sardine.spec`) oraz Windows (`build.ps1`).

### 1.2 Przegląd dostępnych rozwiązań

Na rynku istnieje wiele dojrzałych narzędzi do archiwizacji i bezstratnej kompresji danych, które wyznaczają standardy w systemach uniksowych oraz desktopowych [SA1, DE1]. W poniższej tabeli zestawiono najważniejsze rozwiązania odniesienia wraz z ich cechami charakterystycznymi w porównaniu z projektem SARDINE.

| Rozwiązanie / Format | Metoda kompresji / archiwizacji | Zalety | Wady | Wbudowana archiwizacja katalogów | Kontrola integralności |
| --- | --- | --- | --- | --- | --- |
| **tar** | Brak (czysty kontener) | Powszechny standard POSIX, prosta obsługa strumieniowa, zachowanie uprawnień i ścieżek | Brak wbudowanej kompresji (wymaga np. `gzip` lub `xz`) | Tak | Brak (na poziomie pojedynczych plików w klasycznym `tar`) |
| **gzip** (`.gz`) [DE1] | DEFLATE (LZ77 + kodowanie Huffmana) | Bardzo wysoka kompatybilność, szybkość, dobrze opisany standard RFC 1951 | Kompresuje pojedyncze strumienie/pliki (nie tworzy archiwum bez `tar`) | Nie (samodzielnie) | CRC-32 |
| **ZIP** (`.zip`) | Najczęściej DEFLATE (lub Store, BZIP2, LZMA) | Niezależna kompresja każdego wpisu (łatwy dostęp do pojedynczych plików), powszechna obsługa w systemach OS | Większy narzut nagłówków przy dużej liczbie małych plików | Tak | CRC-32 |
| **7-Zip** (`.7z`) [SY1] | LZMA / LZMA2 (kompresja blokowa *solid*) | Bardzo wysoki stopień kompresji, szyfrowanie AES-256 | Wolniejsza kompresja, złożona specyfikacja binarna trudniejsza do analizy ręcznej | Tak | CRC-32 / opcjonalnie SHA-256 |
| **SARDINE** (`.sard*`) | Brak (`.sard`), LZW (`.sard.lzw`), Huffman (`.sard.huff`), LZW+Huffman (`.sard.ine`) | Prosty, otwarty nagłówek JSON (`-m`), niezależna kompresja plików, autorska implementacja algorytmów od zera, CLI + GUI, odporne rozpakowywanie | Brak kodowania arytmetycznego w bieżącej wersji, brak trybu *solid*, narzut drzewa Huffmana przy bardzo krótkich lub losowych danych, brak strumieniowania dla plików powyżej RAM | Tak (w tym puste katalogi) | SHA-256 + kontrola rozmiaru dla każdego pliku |

*Tabela 1. Porównanie wybranych narzędzi archiwizacji i kompresji bezstratnej z pakietem SARDINE.*

W odróżnieniu od standardu DEFLATE [DE1], który łączy słownikowy algorytm LZ77 z kodowaniem Huffmana, w projekcie SARDINE w trybie `huffman+lzw` zastosowano połączenie słownikowego algorytmu LZW [WE1, ZL1] (kody o zmiennej szerokości 9–12 bitów) oraz statycznego kodowania Huffmana [HU1] dla każdego pliku niezależnie.

---

## 2. Opis projektu

Projekt SARDINE został podzielony na niezależne warstwy odpowiedzialne za operacje bitowe i algorytmy kompresji, obsługę binarnego kontenera archiwum oraz interfejsy użytkownika (CLI i GUI). Taka separacja pozwala na wykorzystanie warstwy kompresji jako samodzielnego pakietu Pythona oraz na uruchamianie tych samych operacji zarówno z poziomu terminala, jak i aplikacji okienkowej.

### 2.1 Założenia projektowe

Na podstawie specyfikacji `SARDINE_FORMAT.txt` oraz aktualnego kodu źródłowego przyjęto następujące założenia projektowe:

1. **Jednolity format kontenera z wariantami rozszerzeń:**
   * `.sard` — archiwum nieskompresowane (`none`),
   * `.sard.ine` — archiwum z domyślną kompresją dwuetapową `huffman+lzw`,
   * `.sard.lzw` — archiwum kompresowane algorytmem `lzw`,
   * `.sard.huff` — archiwum kompresowane algorytmem `huffman`.
2. **Struktura binarna pliku archiwum:**
   * pierwsze 4 bajty stanowią bezznakową liczbę całkowitą `uint32` w porządku *big-endian* określającą długość `L` nagłówka,
   * kolejne `L` bajtów to tablica JSON zakodowana w UTF-8 zawierająca metadane wpisów (`name`, `size`, `offset`, `sha256`, a dla wpisów skompresowanych także `compression` i `stored`; dla pustych katalogów `size: 0` i `is_dir: true`),
   * obszar danych (*data area*) mieści skonkatenowane bajty kolejnych wpisów bez wyrównywania (*paddingu*).
3. **Niezależna kompresja wpisów:** każdy plik w archiwum jest kompresowany osobno. Puste pliki (`size == 0`) tworzą pusty strumień danych (`stored = 0`).
4. **Rekurencyjna archiwizacja katalogów:** podczas pakowania katalogów zachowywane są ścieżki względne z separatorem `/`, natomiast całkowicie puste katalogi są rejestrowane jako jawne wpisy katalogowe z nazwą zakończoną znakiem `/` i polem `"is_dir": true`.
5. **Kontrola integralności, bezpieczeństwo i odporność na błędy:**
   * dla każdego pliku przed kompresją obliczany jest skrót SHA-256 (zapisywany jako 64 znaki szesnastkowe małymi literami); podczas wypakowywania sprawdzana jest kompletność odczytu, zgodność długości po dekompresji (`len(content) == size`) oraz zgodność skrótu SHA-256,
   * zachowana jest wsteczna zgodność ze starszymi archiwami nieposiadającymi pola `sha256` w metadanych,
   * proces rozpakowywania odrzuca ścieżki bezwzględne, próby wyjścia poza katalog docelowy (*path traversal* / `..`), dowiązania symboliczne (symlinki) oraz konflikty ścieżek; nie nadpisuje istniejących plików (zapis wyłączny `"xb"`) i wycofuje częściowo utworzone pliki oraz katalogi w razie błędu,
   * przy pakowaniu program blokuje przypadkowe nadpisanie istniejącego pliku archiwum podanego jawnie, a przy braku nazwy wyjściowej generuje nazwę `RRRR-MM-DD.<rozszerzenie>` (z automatycznym sufiksem `(1)`, `(2)` itd. w razie kolizji).
6. **Implementacja algorytmów od podstaw:** moduły `bitstream.py`, `huffman.py` i `lzw.py` unikają wysokopoziomowych narzędzi biblioteki standardowej w głównych pętlach kodujących (m.in. nie używają `heapq`, `Counter`, `sorted`, `dict` do budowy kodów czy kopca ani wbudowanych funkcji kompresujących).
7. **Dwutorowy interfejs (CLI + GUI) oraz wieloplatformowość:** interfejs graficzny `src/sardine_GUI.py` pełni rolę nakładki na CLI `src/sardine.py` — nie duplikuje logiki pakowania ani rozpakowywania, lecz wywołuje CLI w procesie potomnym `QProcess` (z flagą `--cli`), co gwarantuje spójność działania obu trybów. Aplikacja wspiera tryb jasny i ciemny z pamięcią ustawień oraz budowanie binariów dla systemów Linux, macOS (`build.sh`) i Windows (`build.ps1`) na licencji GPL-3.0-or-later.
8. **Zakres bieżącej wersji względem tytułu przedmiotu:** w aktualnym stanie projektu (`sardine 0.1.0-beta`) zaimplementowano kodowanie **Huffman**, **LZW** oraz **Huffman+LZW**. Kodowanie arytmetyczne nie zostało jeszcze wdrożone w kodzie źródłowym.

### 2.2 Architektura oprogramowania

Architektura systemu SARDINE składa się z trzech głównych warstw:

1. **Warstwa interfejsu graficznego (`src/sardine_GUI.py`):**
   * Główne okno `ArchiveWindow` (`QMainWindow`) z panelem szybkiego dostępu do katalogów systemowych (`standard_user_folder()` opartym o `QStandardPaths`, uwzględniającym przekierowane foldery w Windows np. OneDrive), paskiem ścieżki, przyciskami nawigacji (`back_history`, `forward_history`), wyborem algorytmu kompresji (`CompressionComboBox`), drzewem plików (`QTreeWidget`), menu kontekstowym oraz operacjami: *Dodaj*, *Spakuj*, *Wypakuj*, *Otwórz*, *Usuń* (przeniesienie do Kosza przez `send2trash`) i *Odśwież*.
   * Obsługa trybu jasnego i ciemnego (`LIGHT_STYLE`, `DARK_STYLE`, `theme_palette()`, własna ikona rysowana przez `build_theme_icon()`), zapamiętywanie wyboru pomiędzy uruchomieniami w `QSettings` (`gui/dark_mode`) oraz integracja z natywnym ciemnym paskiem tytułu systemu Windows poprzez `DwmSetWindowAttribute` w `set_native_title_bar_theme()`.
   * Okno podglądu zawartości archiwum `ArchiveMetadataDialog` parsujące surowy nagłówek JSON zwracany przez `sardine -m` i obliczające stopień redukcji rozmiaru.
   * Wbudowany punkt wejścia `run_embedded_cli()` obsługujący flagę `--cli`, dzięki czemu spakowana przez PyInstaller aplikacja GUI może uruchamiać logikę CLI w osobnym procesie bez zewnętrznego interpretera Pythona.
   * *(Uwaga porządkowa)*: w katalogu głównym repozytorium znajduje się również wcześniejsza, niepodpięta do `sardine.spec` wersja pliku `gui.py`.
2. **Warstwa logiki archiwizatora i CLI (`src/sardine.py`):**
   * Obsługa argumentów wiersza poleceń (`argparse`), wykrywanie trybu pracy (pakowanie, rozpakowywanie, listowanie archiwum, zrzut metadanych JSON), rozpoznawanie formatu po rozszerzeniu (`archive_extension()`, `compression_from_name()`, `strip_archive_extension()`) oraz po nagłówku (`is_archive()`).
   * Funkcje `create_archive()`, `list_archive()`, `print_metadata()`, `read_archive_raw_header()`, `read_archive_metadata()`, `_safe_extract_path()` oraz trzyetapowa procedura `extract_archive()`:
     * *Etap 1:* pełna walidacja nagłówka JSON, kontrola wszystkich ścieżek i sprawdzenie konfliktów oraz symlinków przed zapisem na dysk;
     * *Etap 2:* dekompresja i weryfikacja rozmiaru oraz sumy SHA-256 każdego pliku do katalogu tymczasowego (`tempfile.TemporaryDirectory`);
     * *Etap 3:* atomowe przeniesienie zweryfikowanych plików do katalogu docelowego w trybie wyłącznym (`"xb"`), z mechanizmem wycofania (*rollback*) w razie niepowodzenia.
3. **Warstwa kompresji bezstratnej (`src/sardine_compression/`):**
   * Zastosowano wzorzec **Strategia** z abstrakcyjną klasą bazową `Compressor` (`base.py`), klasą bezstratnego zapisu bez kompresji `StoreCompressor` oraz rejestrem algorytmów `_REGISTRY` i krotką `SUPPORTED_ALGORITHMS` w `__init__.py` udostępniającym funkcje `get_compressor()`, `compress()` i `decompress()`.
   * `bitstream.py`: `ByteBuffer`, `BitWriter`, `BitReader` (porządek MSB-first), `seq_len()`, `write_vlq()` / `read_vlq()`.
   * `lzw.py`: `LZWCompressor` z drzewem prefiksowym `LZWCompressionDict` opartym na tablicach równoległych (`first_child`, `next_sibling`, `node_byte`).
   * `huffman.py`: `HuffmanCompressor` z kolejką priorytetową `MinHeap`, węzłami `HuffmanNode`, iteracyjnym wyznaczaniem kodów oraz serializacją drzewa w porządku *pre-order*.
   * `combined.py`: `HuffmanLZWCompressor` łączący etap LZW z etapem Huffmana (kolejność analogiczna do DEFLATE: najpierw redukcja powtórzeń sekwencyjnych przez LZW, następnie redukcja redundancji statystycznej strumienia wyjściowego przez kodowanie Huffmana).

```mermaid
flowchart TD
    GUI["src/sardine_GUI.py (PySide6 GUI: ArchiveWindow, QSettings, Dark Mode)"] -->|"QProcess (--cli)"| CLI["src/sardine.py (CLI i obsługa kontenera .sard*)"]
    CLI -->|"compress / decompress"| FACADE["src/sardine_compression/__init__.py (get_compressor)"]
    FACADE --> BASE["base.py (Compressor, StoreCompressor)"]
    FACADE --> LZW["lzw.py (LZWCompressor, LZWCompressionDict)"]
    FACADE --> HUFF["huffman.py (HuffmanCompressor, MinHeap)"]
    FACADE --> COMB["combined.py (HuffmanLZWCompressor)"]
    COMB --> LZW
    COMB --> HUFF
    LZW --> BIT["bitstream.py (ByteBuffer, BitWriter/Reader, VLQ)"]
    HUFF --> BIT
```

*Rysunek 1. Diagram architektury modułów pakietu SARDINE.*

Binarny układ pliku archiwum zgodny ze specyfikacją `SARDINE_FORMAT.txt` przedstawiono na rysunku 2:

```mermaid
flowchart LR
    H["4 bajty: długość nagłówka L (uint32 big-endian)"] --> J["L bajtów: nagłówek JSON (UTF-8)"]
    J --> D1["Dane wpisu 0 (opcjonalnie skompresowane)"]
    D1 --> D2["Dane wpisu 1 ..."]
    D2 --> DN["Dane wpisu N-1"]
```

*Rysunek 2. Układ binarny kontenera SARDINE.*

Dwuetapowy przepływ kompresji i weryfikacji integralności dla domyślnego formatu `.sard.ine` ilustruje rysunek 3:

```mermaid
flowchart LR
    RAW["Surowe dane pliku + SHA-256"] --> LZW["Etap 1: LZW (9..12 bitów, CLEAR=256)"]
    LZW --> HUFF["Etap 2: Huffman (MinHeap, drzewo pre-order)"]
    HUFF --> STORED["Strumień stored w archiwum .sard.ine"]
    STORED --> DHUFF["Dekompresja 1: Huffman"]
    DHUFF --> DLZW["Dekompresja 2: LZW"]
    DLZW --> CHECK["Weryfikacja len == size i SHA-256"]
```

*Rysunek 3. Dwuetapowy potok kompresji i dekompresji w trybie `huffman+lzw` (`.sard.ine`).*

---

## 3. Realizacja techniczna

Implementacja projektu została wykonana w języku Python z wyraźnym podziałem na kod niskopoziomowy algorytmów kompresji, logikę kontenera archiwum oraz wieloplatformową aplikację okienkową.

Poniżej przedstawiono kluczowe rozwiązania programistyczne zastosowane w poszczególnych modułach:

1. **Dynamiczny bufor i kodowanie VLQ (`src/sardine_compression/bitstream.py`):**
   Własny `ByteBuffer` alokuje `bytearray` i podwaja pojemność przy zapełnieniu, unikając wywołań `.append()` / `.extend()`. Długości oryginalne strumieni kodowane są jako liczby bez znaku VLQ (*Variable-Length Quantity*) po 7 bitów na bajt (najmłodsza grupa jako pierwsza, bit `0x80` oznacza kontynuację, np. `300 -> AC 02`), z zabezpieczeniem przed przepełnieniem powyżej 63 bitów w `read_vlq()`. Strumień bitów działa w trybie MSB-first z dopełnianiem ostatniego bajtu zerami w `BitWriter.flush()`.
2. **Słownik Trie w LZW i obsługa przypadku `KwKwK` (`src/sardine_compression/lzw.py`):**
   Kody mają zmienną szerokość od 9 (`MIN_BITS = 9`) do 12 bitów (`MAX_BITS = 12`, maksymalnie `MAX_DICT_SIZE = 4096`). Bajty `0..255` stanowią kody literałów, kod `256` to `CLEAR_CODE` resetujący słownik po jego zapełnieniu, a kody `257..4095` reprezentują wpisy słownikowe. Zamiast wbudowanego słownika `dict`, podczas kompresji użyto struktury Trie na równoległych tablicach `first_child`, `next_sibling`, `node_byte`. W dekompresji ograniczono początkową alokację bufora wyjściowego do `min(original_size, 65536)` (ochrona przed błędem pamięci przy uszkodzonym nagłówku VLQ) oraz zaimplementowano obsługę klasycznego przypadku szczególnego `code == next_code` (`KwKwK`).
3. **Kodowanie Huffmana z serializacją drzewa *pre-order* (`src/sardine_compression/huffman.py`):**
   Drzewo Huffmana budowane jest deterministycznie z użyciem własnej klasy `MinHeap` (rozstrzyganie remisów częstości przez pole `order`). Zarówno generowanie kodów, jak i serializacja oraz deserializacja drzewa wykorzystują iteracyjne stosy o stałym rozmiarze `512` (drzewo o maks. 256 liściach ma co najwyżej 511 węzłów i 255 węzłów wewnętrznych). W strumieniu wyjściowym bit `0` oznacza węzeł wewnętrzny, a bit `1` + 8 bitów symbolu oznacza liść. Gdy dane składają się z jednego powtarzanego symbolu (`root.symbol != -1`), w strumieniu zapisywany jest jedynie pojedynczy liść bez dodatkowych bitów kodu.
4. **Bezpieczne rozpakowywanie i ciemny pasek tytułu (`src/sardine.py`, `src/sardine_GUI.py`):**
   Funkcja `_safe_extract_path()` normalizuje ścieżki i sprawdza `os.path.commonpath()`, blokując znaki zerowe, ścieżki absolutne i sekwencje `..`, a trzyetapowa funkcja `extract_archive()` weryfikuje dane w katalogu tymczasowym przed atomowym zapisem. W warstwie GUI funkcja `set_native_title_bar_theme()` wywołuje w systemie Windows funkcję `DwmSetWindowAttribute` z `dwmapi` (atrybut `20`), zachowując pełną przenośność na systemach Linux i macOS.

Wybrane fragmenty kodu ilustrujące kluczowe rozwiązania implementacyjne:

```python
# 1. Dwuetapowy potok kompresji (src/sardine_compression/combined.py)
class HuffmanLZWCompressor(Compressor):
    """Two-stage pipeline: LZW (sequence redundancy) followed by Huffman (statistical redundancy of LZW output)."""

    name: str = "huffman+lzw"

    def compress(self, data: bytes) -> bytes:
        self._validate_bytes(data)
        if not data:
            return b""
        return self._huffman.compress(self._lzw.compress(data))

    def decompress(self, data: bytes) -> bytes:
        self._validate_bytes(data)
        if not data:
            return b""
        return self._lzw.decompress(self._huffman.decompress(data))
```

```python
# 2. Zapis 4-bajtowej długości nagłówka, JSON UTF-8 i obszaru danych (src/sardine.py)
header_json = json.dumps(metadata).encode("utf-8")
header_len = len(header_json)

with open(output_file, "wb") as out:
    out.write(header_len.to_bytes(4, byteorder="big"))
    out.write(header_json)
    for content in file_contents:
        out.write(content)
```

```python
# 3. Weryfikacja bezpieczeństwa ścieżki przy rozpakowywaniu (src/sardine.py)
base = os.path.realpath(output_dir)
target = os.path.realpath(os.path.join(base, *normalized.split("/")))
if os.path.commonpath([base, target]) != base:
    raise ValueError("Unsafe archive path")
```

```python
# 4. Natywny motyw paska tytułu w systemie Windows (src/sardine_GUI.py)
def set_native_title_bar_theme(window, dark: bool) -> None:
    if sys.platform != "win32":
        return
    try:
        import ctypes
        function = ctypes.windll.dwmapi.DwmSetWindowAttribute
        enabled = ctypes.c_int(int(dark))
        function(ctypes.c_void_p(int(window.winId())), 20, ctypes.byref(enabled), ctypes.sizeof(enabled))
    except (OSError, AttributeError, ValueError):
        pass
```

### 3.1 Wykorzystane oprogramowanie i sprzęt

Do realizacji i weryfikacji projektu wykorzystano następujące technologie, biblioteki i narzędzia:

* **Język programowania:** Python 3.9 lub nowszy [PY1] (w potoku CI GitHub Actions testowany na Pythonie 3.13, lokalnie weryfikowany m.in. w środowisku Python 3.15).
* **Zależności zewnętrzne (`requirements.txt`):**
  * `PySide6 >= 6.5` — szkielet interfejsu graficznego Qt6 (`src/sardine_GUI.py`: `QProcess`, `QSettings`, `QPalette`),
  * `pyinstaller >= 6.0` — kompilacja skryptów Pythona do samodzielnych plików wykonywalnych (`sardine.spec`),
  * `send2trash >= 1.8` — bezpieczne przenoszenie plików i katalogów do Kosza systemowego z poziomu GUI,
  * `pillow >= 10.0` — obsługa zasobów graficznych (w projekcie plik `assets/logo.png`, PNG 256×256 px).
* **Wybrane moduły biblioteki standardowej Pythona:** `argparse`, `ctypes`, `datetime`, `hashlib` (SHA-256), `json`, `ntpath`, `os`, `pathlib`, `shutil`, `sys`, `tempfile`, `abc`.
* **Narzędzia budowania, jakości i wersjonowania:** Git, powłoka Bash (`build.sh`), PowerShell (`build.ps1`), specyfikacja PyInstallera (`sardine.spec` dla platform Linux/Windows oraz pakietu `.app` na macOS), framework testowy `pytest` wraz z `pytest-cov` oraz GitHub Actions (`.github/workflows/tests.yml`) na systemach `windows-latest`, `ubuntu-latest` i `macos-latest`. Licencja: GNU GPL v3.0 lub nowsza (`LICENSE`).
* **Środowisko sprzętowe:** dowolny komputer klasy PC lub Apple Mac obsługujący system Linux, Windows albo macOS zdolny do uruchomienia Pythona 3.9+ oraz interfejsu graficznego Qt6 (brak specjalistycznych wymagań sprzętowych).

### 3.2 Konfiguracja środowiska pracy

Aby w pełni odtworzyć środowisko programistyczne, uruchomić kod źródłowy oraz zbudować binaria dystrybucyjne, należy wykonać poniższe kroki:

1. **Utworzenie wirtualnego środowiska i instalacja zależności:**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install --upgrade pip
   pip install -r requirements.txt
   ```
2. **Uruchamianie aplikacji bezpośrednio ze źródeł:**
   * Interfejs CLI (`src/sardine.py`):
     ```bash
     python3 src/sardine.py --help
     python3 src/sardine.py -p -c -v plik1.txt moj_katalog/ archiwum.sard.ine
     python3 src/sardine.py -p -a lzw plik1.txt archiwum.sard.lzw
     python3 src/sardine.py -m archiwum.sard.ine
     python3 src/sardine.py -u -v archiwum.sard.ine katalog_wyjsciowy/
     ```
   * Dostępne flagi CLI w `src/sardine.py`: `-p` / `--pack` (pakowanie), `-c` / `--compress` (kompresja domyślnym `huffman+lzw`), `-a` / `--algorithm` (`none`, `huffman`, `lzw`, `huffman+lzw`), `-u` / `--unpack` (rozpakowanie), `-m` / `--metadata` (wyświetlenie surowego nagłówka JSON), `-v` / `--verbose` (szczegółowe komunikaty), `--version`, `--help`. Podanie samego pliku archiwum bez flag wypisuje listę plików.
   * Interfejs graficzny GUI (`src/sardine_GUI.py`):
     ```bash
     python3 src/sardine_GUI.py
     ```
3. **Automatyczne budowanie plików wykonywalnych (`build.sh`, `build.ps1` i `sardine.spec`):**
   * **Linux / macOS:** skrypt `./build.sh` instaluje pakiety z `requirements.txt` w `.venv` i uruchamia `PyInstaller sardine.spec --clean --noconfirm`, generując `dist/sardine` (CLI, `console=True`), `dist/sardine_GUI` (GUI, `console=False` z ikoną `assets/logo.png`) oraz na macOS dodatkowo `dist/sardine_GUI.app` (w `build.sh` na macOS ustawiana jest także ikona plików w Finderze przez `osascript`). Czyszczenie artefaktów: `./build.sh clean`.
   * **Windows (PowerShell):** skrypt `.\build.ps1` instaluje zależności w `.venv` i z tego samego pliku `sardine.spec` buduje `dist\sardine.exe` (CLI) oraz `dist\sardine_GUI.exe` (GUI). Czyszczenie artefaktów: `.\build.ps1 clean`.

### 3.3 Testy oprogramowania

Zestaw testów w katalogu `tests/` obejmuje **21 plików testowych** dla frameworka `pytest` (w tym bazowe testy jednostkowe oznaczone identyfikatorami `UT-01`–`UT-35` oraz rozbudowane w Sprincie 4 testy regresyjne `test_beta_*`, GUI i nawigacji). Testy uruchamiane są automatycznie w GitHub Actions (`.github/workflows/tests.yml`) na systemach Windows, Ubuntu i macOS (dla GUI w trybie bezekranowym `QT_QPA_PLATFORM=offscreen`). W poniższej tabeli zestawiono wszystkie grupy testów.

| Obszar / moduł | Pliki testowe (`tests/`) | Zakres weryfikowanych wymagań |
| --- | --- | --- |
| **Algorytmy kompresji** | `test_compression.py`, `test_compression_internals.py`, `test_beta_compression_strategy.py` | Bezstratność dla danych pustych, 1-bajtowych, wzorców `KwKwK`, UTF-8 z polskimi znakami, wszystkich wartości bajtów `0..255`; reset słownika LZW; odporność na uszkodzone wejście; interfejs Strategii, normalizacja nazw algorytmów i brak mutacji `bytearray`. |
| **Format, walidacja i metadane** | `test_validation.py` (`UT-01`–`UT-04`, `UT-21`–`UT-23`), `test_metadata.py` (`UT-06`–`UT-09`, `UT-26`–`UT-28`), `test_edge_cases.py` (`UT-09`–`UT-12`), `test_behavior.py` (`UT-13`–`UT-16`, `UT-30`), `test_recursive_archiving.py` (`UT-17`–`UT-20`, `UT-29`), `test_archive_detection.py` (`UT-24`–`UT-25`), `test_sard_ine_formats.py` | Walidacja braku plików, błędnych nagłówków i archiwów < 4 B; zapis offsetów i metadanych; obsługa `.sard`, `.sard.ine`, `.sard.lzw`, `.sard.huff`; puste pliki i katalogi; nazwy UTF-8; domyślne nazewnictwo i kolizje `(1)`; tryb `verbose` i cichy. |
| **Bezpieczeństwo i odporność** | `test_checksum.py` (`UT-31`–`UT-35`), `test_archive_security.py`, `test_beta_archive_resilience.py` | Zapis i kontrola sum SHA-256, wykrywanie przekłamań i uciętych danych, kompatybilność wsteczna bez pola `sha256`, blokada *path traversal* i symlinków, zakaz cichego nadpisywania plików oraz brak częściowo wypakowanych danych po błędzie. |
| **Mostek CLI i aplikacja GUI** | `test_cli_bridge.py`, `test_cli_bridge_validation.py`, `test_gui_helpers.py`, `test_gui_validation.py`, `test_gui_navigation_fixes.py`, `test_beta_gui_actions.py`, `test_titlebar_theme.py`, `test_beta_titlebar_contract.py` | Budowanie argumentów CLI, pełny *roundtrip* GUI–CLI, walidacja akcji pakowania/rozpakowywania, przełączanie i zapis trybu ciemnego w `QSettings`, nawigacja po folderach, zwijanie panelu bocznego oraz kontrakt `DwmSetWindowAttribute` dla Windowsa. |

*Tabela 2. Zestawienie testów jednostkowych i regresyjnych zgromadzonych w katalogu `tests/`.*

Dodatkowo przygotowano skrypt pomiarowy `benchmarks/compression_benchmark.py`, który porównuje zaimplementowane algorytmy na czterech powtarzalnych zestawach danych (3 powtórzenia, mediana czasu). Procentową oszczędność rozmiaru wyznaczono według zależności (1):

```
oszczędność [%] = (1 - rozmiar_po_kompresji / rozmiar_oryginalny) * 100%   (1)
```

Wyniki wykonania polecenia `python3 benchmarks/compression_benchmark.py` na stacji roboczej przedstawia tabela 3:

| Zbiór danych | Rozmiar oryg. [B] | `huffman` [B] (oszczędność / czas komp.) | `lzw` [B] (oszczędność / czas komp.) | `huffman+lzw` [B] (oszczędność / czas komp.) |
| --- | --- | --- | --- | --- |
| `tekst_utf8` (polski UTF-8) | 18 800 | 11 596 (38,32% / 24,69 ms) | 1 668 (91,13% / 8,39 ms) | 1 963 (89,56% / 12,85 ms) |
| `zapis_binarny` (`bytes(range(256)) * 64`) | 16 384 | 16 707 (-1,97% / 34,71 ms) | 3 806 (76,77% / 10,98 ms) | 4 062 (75,21% / 20,68 ms) |
| `powtarzalne` (wzorce blokowe) | 16 250 | 4 884 (69,94% / 12,01 ms) | 1 057 (93,50% / 5,38 ms) | 1 347 (91,71% / 9,68 ms) |
| `losowe` (PRNG seed=2026) | 16 384 | 16 707 (-1,97% / 35,05 ms) | 22 313 (-36,19% / 57,05 ms) | 20 664 (-26,12% / 100,48 ms) |

*Tabela 3. Wyniki testów porównawczych algorytmów kompresji (`benchmarks/compression_benchmark.py`).*

---

## 4. Podsumowanie i wnioski

Projekt **SARDINE (`v0.1.0-beta`)** realizuje w działającym oprogramowaniu wszystkie kluczowe założenia archiwizatora z bezstratną kompresją danych:

* Zdefiniowano i wdrożono specyfikację formatu kontenera (`SARDINE_FORMAT.txt`) z obsługą metadanych JSON, rekurencyjnego pakowania katalogów (wraz z pustymi katalogami), weryfikacją integralności SHA-256 oraz trzyetapowym bezpiecznym rozpakowywaniem.
* Zaimplementowano od podstaw w Pythonie niskopoziomową warstwę operacji bitowych i VLQ (`bitstream.py`) oraz trzy warianty kompresji bezstratnej: słownikowy `LZWCompressor`, statyczny `HuffmanCompressor` oraz dwuetapowy `HuffmanLZWCompressor`.
* Przygotowano zarówno czytelny interfejs CLI (`src/sardine.py`), jak i pełny graficzny menedżer archiwów w PySide6 (`src/sardine_GUI.py`) z trybem ciemnym i nawigacją Wstecz/Dalej, wraz ze skryptami budującymi samodzielne pliki wykonywalne dla Linuxa, macOS (`build.sh`) oraz Windowsa (`build.ps1`, `sardine.spec`).
* Rozszerzona w Sprincie 4 baza 21 plików testów w CI (`.github/workflows/tests.yml`) pozwoliła wykryć i wyeliminować błędy walidacji archiwum przed rozpakowaniem oraz ryzyko cichego nadpisywania plików, a pomiary benchmarkowe potwierdziły redukcję rozmiaru na poziomie ok. 89–93% dla danych tekstowych i powtarzalnych.

**Elementy wymagające uzupełnienia i dalszego rozwoju:**

1. **Kodowanie arytmetyczne:** mimo uwzględnienia w pierwotnym temacie ogólnym projektu, moduł kodowania arytmetycznego nie został jeszcze zaimplementowany w pakiecie `src/sardine_compression/` — zastosowany wzorzec Strategia ułatwia jego dopisanie w kolejnych wersjach.
2. **Wnioski algorytmiczne i tryb adaptacyjny:** dla krótkich lub losowych strumieni danych (o wysokiej entropii) narzut serializowanego drzewa Huffmana i kodów LZW powoduje wzrost rozmiaru (np. `-1,97%` dla Huffmana oraz `-26,12%` dla `huffman+lzw` na próbce losowej 16 KiB w tabeli 3). Praktycznym usprawnieniem byłoby wprowadzenie trybu adaptacyjnego wybierającego najmniejszy wynik spośród etapów lub tryb `none`.
3. **Skalowalność, jakość kodu i dystrybucja:** warto rozważyć przetwarzanie strumieniowe plików nie mieszczących się w pamięci RAM oraz dodanie statycznego lintera w CI. Ponadto samodzielne binarium GUI budowane przez PyInstaller wraz z bibliotekami Qt/PySide6 przekracza limit 5 MB na plik załącznika na platformie, dlatego dystrybucję plików wykonywalnych należy realizować osobnym kanałem (np. poprzez *GitHub Releases*), a starszy prototyp `gui.py` z katalogu głównego zarchiwizować lub usunąć przed wydaniem finalnym.

---

## 5. Spis literatury

| Skrót | Pozycja bibliograficzna |
| --- | --- |
| **[DE1]** | Deutsch P.: *DEFLATE Compressed Data Format Specification version 1.3*, RFC 1951, IETF, 1996. |
| **[HU1]** | Huffman D. A.: *A Method for the Construction of Minimum-Redundancy Codes*, Proceedings of the IRE, vol. 40, no. 9, pp. 1098–1101, 1952. |
| **[NI1]** | National Institute of Standards and Technology (NIST): *Secure Hash Standard (SHS)*, FIPS PUB 180-4, August 2015. |
| **[PS1]** | The Qt Company: *Qt for Python (PySide6) Documentation*, https://doc.qt.io/qtforpython-6/ |
| **[PY1]** | Python Software Foundation: *Python 3 Standard Library Documentation (`argparse`, `ctypes`, `hashlib`, `json`, `tempfile`)*, https://docs.python.org/3/ |
| **[SA1]** | Salomon D., Motta G.: *Handbook of Data Compression*, Fifth Edition, Springer, 2010. |
| **[SY1]** | Sayood K.: *Introduction to Data Compression*, Fifth Edition, Morgan Kaufmann, 2017. |
| **[WE1]** | Welch T. A.: *A Technique for High-Performance Data Compression*, IEEE Computer, vol. 17, no. 6, pp. 8–19, June 1984. |
| **[ZL1]** | Ziv J., Lempel A.: *Compression of Individual Sequences via Variable-Rate Coding*, IEEE Transactions on Information Theory, vol. 24, no. 5, pp. 530–536, 1978. |

---

## 6. Załączniki

**Załącznik A. Struktura plików w repozytorium**

* `SARDINE_FORMAT.txt` — specyfikacja formatu binarnego kontenera SARDINE v1.0,
* `README.md` — instrukcja instalacji, budowania i użycia narzędzia CLI,
* `LICENSE` — treść licencji GNU General Public License v3.0 or later (`GPL-3.0-or-later`),
* `requirements.txt` — lista wymaganych pakietów (`pyinstaller`, `PySide6`, `send2trash`, `pillow`),
* `build.sh`, `build.ps1`, `sardine.spec` — automatyzacja tworzenia plików wykonywalnych CLI i GUI dla Linuxa, macOS i Windowsa,
* `assets/logo.png` — ikona i logo aplikacji (PNG 256×256 px),
* `src/sardine.py` — główny program CLI oraz logika pakowania i bezpiecznego rozpakowywania archiwów,
* `src/sardine_GUI.py` — aplikacja desktopowa GUI (PySide6) korzystająca z `sardine.py`,
* `src/sardine_compression/` — pakiet algorytmów kompresji (`__init__.py`, `base.py`, `bitstream.py`, `huffman.py`, `lzw.py`, `combined.py`),
* `tests/` — 21 plików testów jednostkowych i regresyjnych dla CLI, kompresji oraz GUI,
* `benchmarks/compression_benchmark.py` — skrypt pomiaru skuteczności i czasu kompresji,
* `.github/workflows/tests.yml` — definicja potoku CI w GitHub Actions (`windows-latest`, `ubuntu-latest`, `macos-latest`),
* `gui.py` — starszy prototyp interfejsu graficznego zachowany w katalogu głównym.
