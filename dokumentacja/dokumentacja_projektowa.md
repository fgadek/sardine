# Projekt z przedmiotu: Podstawy kryptografii i kodowania

* **Kierunek:** IwSiUE

* **Semestr:** VII

* **Tytuł projektu:** Pakiet kompresji bezstratnej (Huffman, LZW, Arytmetyczne)​


* **Prowadzący projekt:** Dr hab. inż. Marcin Maciążek


* **Kierownik projektu:** Kacper Gędłek​


* **Numer grupy projektowej:** 3



### Pozostali członkowie grupy projektowej:

| Imię i nazwisko | Zakres obowiązków |
| --- | --- |
| Filip Gądek​ | Scrum Master / Główny Algorytmik​ |
| Szymon Dębkowski | Inżynier Systemowy / Backend & Network​ |
| Zachary Sitek | Frontend / UI & Wizualizacja​ |
| Marcin Biliński​ | QA Engineer / Pentester & Profiler​ |



**Gliwice, 2022**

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
6. Załączniki (nieobowiązkowe)

---

## 1. Wprowadzenie

Archiwizacja i bezstratna kompresja danych stanowią podstawowy element współczesnych systemów informatycznych, umożliwiając łączenie rozbudowanych struktur plików i katalogów w pojedyncze kontenery o mniejszym rozmiarze oraz bezpieczne przechowywanie i przesyłanie danych z zachowaniem ich stuprocentowej zgodności bitowej po odtworzeniu [SA1, SY1]. W ramach projektu powstał pakiet **SARDINE** (`sardine 0.1 beta`), łączący własny binarny format archiwum z autorskimi implementacjami algorytmów kompresji bezstratnej, weryfikacją integralności przy użyciu sum kontrolnych SHA-256 oraz interfejsem wiersza poleceń (CLI) i aplikacją okienkową (GUI).

### 1.1 Cel projektu

Celem projektu jest zaprojektowanie i implementacja wieloplatformowego narzędzia do bezstratnej archiwizacji oraz kompresji plików i katalogów pod nazwą **SARDINE**. Główne założenia motywujące realizację obejmują:

1. **Zrozumienie i samodzielną implementację algorytmów kodowania** — zaimplementowanie od podstaw kodowania Huffmana (`HuffmanCompressor`), algorytmu słownikowego LZW (`LZWCompressor`) oraz złożonego potoku dwuetapowego `huffman+lzw` (`HuffmanLZWCompressor`) wraz z własną obsługą bufora bajtowego, strumienia bitów i kodowania zmiennodługościowego VLQ (`bitstream.py`), bez odwoływania się do gotowych bibliotek kompresji (takich jak `zlib` czy `lzma`).
2. **Stworzenie spójnego formatu kontenera archiwum** — zdefiniowanie i wdrożenie czytelnego formatu binarnego (opisanego w pliku `SARDINE_FORMAT.txt`), który przechowuje strukturę katalogów (wraz z pustymi katalogami), metadane w formacie JSON oraz niezależnie kompresowane dane poszczególnych plików.
3. **Zapewnienie integralności danych** — automatyczne obliczanie i weryfikowanie skrótu kryptograficznego SHA-256 [NI1] dla każdego zarchiwizowanego pliku podczas dekompresji.
4. **Dostarczenie wygodnych interfejsów użytkownika** — udostępnienie zarówno narzędzia CLI (`src/sardine.py`), jak i desktopowego interfejsu graficznego (`src/sardine_GUI.py`) opartego na PySide6, a także przygotowanie automatyzacji budowania samodzielnych plików wykonywalnych (`build.sh`, `sardine.spec`).

### 1.2 Przegląd dostępnych rozwiązań

Na rynku istnieje wiele dojrzałych narzędzi do archiwizacji i bezstratnej kompresji danych, które wyznaczają standardy w systemach uniksowych oraz desktopowych [SA1, DE1]. W tabeli 1 zestawiono najważniejsze rozwiązania odniesienia wraz z ich cechami charakterystycznymi w porównaniu z projektem SARDINE.

| Rozwiązanie / Format | Metoda kompresji / archiwizacji | Zalety | Wady | Wbudowana archiwizacja katalogów | Kontrola integralności |
| --- | --- | --- | --- | --- | --- |
| **tar** | Brak (czysty kontener) | Powszechny standard POSIX, prosta obsługa strumieniowa, zachowanie uprawnień i ścieżek | Brak wbudowanej kompresji (wymaga np. `gzip` lub `zstd`) | Tak | Brak (na poziomie pojedynczych plików w klasycznym `tar`) |
| **gzip** (`.gz`) [DE1] | DEFLATE (LZ77 + kodowanie Huffmana) | Bardzo wysoka kompatybilność, szybkość, dobrze opisany standard RFC 1951 | Kompresuje pojedyncze strumienie/pliki (nie tworzy archiwum bez `tar`) | Nie (samodzielnie) | CRC-32 |
| **ZIP** (`.zip`) | Najczęściej DEFLATE (lub Store, BZIP2, LZMA) | Niezależna kompresja każdego wpisu (łatwy dostęp do pojedynczych plików), powszechna obsługa w systemach OS | Większy narzut nagłówków przy dużej liczbie małych plików | Tak | CRC-32 |
| **7-Zip** (`.7z`) | LZMA / LZMA2 (kompresja blokowa *solid*) | Bardzo wysoki stopień kompresji, szyfrowanie AES-256 | Wolniejsza kompresja, mniejsza prostota formatu przy analizie ręcznej | Tak | CRC-32 / opcjonalnie SHA-256 |
| **SARDINE** (`.sard*`) | Brak (`.sard`), LZW (`.sard.lzw`), Huffman (`.sard.huff`), LZW+Huffman (`.sard.ine`) | Prosty, otwarty nagłówek JSON, niezależna kompresja plików, autorska implementacja algorytmów od zera, CLI + GUI | Brak kodowania arytmetycznego w bieżącej wersji, brak trybu *solid*, narzut drzewa Huffmana przy bardzo krótkich plikach | Tak (w tym puste katalogi) | SHA-256 dla każdego pliku |

*Tabela 1. Porównanie wybranych narzędzi archiwizacji i kompresji bezstratnej z pakietem SARDINE.*

W odróżnieniu od standardu DEFLATE [DE1], który łączy słownikowy algorytm LZ77 z kodowaniem Huffmana, w projekcie SARDINE w trybie `huffman+lzw` zastosowano połączenie słownikowego algorytmu LZW [WE1, ZL1] (kody o zmiennej szerokości 9–12 bitów) oraz statycznego kodowania Huffmana [HU1] dla każdego pliku niezależnie.

---

## 2. Opis projektu

Projekt SARDINE został podzielony na niezależne warstwy odpowiedzialne za operacje bitowe i algorytmy kompresji, obsługę binarnego kontenera archiwum oraz interfejsy użytkownika (CLI i GUI). Taka separacja pozwala na wykorzystanie warstwy kompresji jako samodzielnego pakietu Pythona oraz na uruchamianie tych samych operacji zarówno z poziomu terminala, jak i aplikacji okienkowej.

### 2.1 Założenia projektowe

Na podstawie specyfikacji `SARDINE_FORMAT.txt` oraz aktualnego kodu źródłowego przyjęto następujące założenia projektowe:

1. **Jednolity format kontenera z wariantami rozszerzeń**:
   * `.sard` — archiwum nieskompresowane (`none`),
   * `.sard.ine` — archiwum z domyślną kompresją dwuetapową `huffman+lzw`,
   * `.sard.lzw` — archiwum kompresowane algorytmem `lzw`,
   * `.sard.huff` — archiwum kompresowane algorytmem `huffman`.
2. **Struktura binarna pliku archiwum**:
   * pierwsze 4 bajty stanowią bezznakową liczbę całkowitą `uint32` w porządku *big-endian* określającą długość `L` nagłówka,
   * kolejne `L` bajtów to tablica JSON zakodowana w UTF-8 zawierająca metadane wpisów (`name`, `size`, `offset`, `sha256`, a dla wpisów skompresowanych także `compression` i `stored`; dla pustych katalogów `size: 0` i `is_dir: true`),
   * obszar danych (*data area*) mieści skonkatenowane bajty kolejnych wpisów bez wyrównywania (*paddingu*).
3. **Niezależna kompresja wpisów**: każdy plik w archiwum jest kompresowany osobno. Puste pliki (`size == 0`) tworzą pusty strumień danych (`stored = 0`).
4. **Rekurencyjna archiwizacja katalogów**: podczas pakowania katalogów zachowywane są ścieżki względne z separatorem `/`, natomiast całkowicie puste katalogi są rejestrowane jako jawne wpisy katalogowe z nazwą zakończoną znakiem `/` i polem `"is_dir": true`.
5. **Kontrola integralności i odporność na błędy**:
   * dla każdego pliku przed kompresją obliczany jest skrót SHA-256 (zapisywany jako 64 znaki szesnastkowe małymi literami); podczas wypakowywania sprawdzana jest kompletność odczytu, zgodność długości po dekompresji (`len(content) == size`) oraz zgodność skrótu SHA-256,
   * zachowana jest wsteczna zgodność ze starszymi archiwami nieposiadającymi pola `sha256` w metadanych,
   * program blokuje przypadkowe nadpisanie istniejącego pliku archiwum podanego jawnie, a przy braku nazwy wyjściowej generuje nazwę `RRRR-MM-DD.<rozszerzenie>` (z automatycznym sufiksem `(1)`, `(2)` itd. w razie kolizji).
6. **Implementacja algorytmów od podstaw**: moduły `bitstream.py`, `huffman.py` i `lzw.py` unikają wysokopoziomowych narzędzi biblioteki standardowej w głównych pętlach kodujących (m.in. nie używają `heapq`, `Counter`, `sorted`, `dict` do budowy kodów czy kopca ani wbudowanych funkcji kompresujących).
7. **Dwutorowy interfejs (CLI + GUI)**: interfejs graficzny `src/sardine_GUI.py` pełni rolę nakładki na CLI `src/sardine.py` — nie duplikuje logiki pakowania ani rozpakowywania, lecz wywołuje CLI w procesie potomnym `QProcess` (z flagą `--cli`), co gwarantuje spójność działania obu trybów.
8. **Zakres bieżącej wersji względem tytułu przedmiotu**: w aktualnym stanie projektu (`sardine 0.1 beta`) zaimplementowano kodowanie **Huffman**, **LZW** oraz **Huffman+LZW**. Kodowanie arytmetyczne nie zostało jeszcze wdrożone w kodzie źródłowym.

### 2.2 Architektura oprogramowania

Architektura systemu SARDINE składa się z trzech głównych warstw:

1. **Warstwa interfejsu graficznego (`src/sardine_GUI.py`)**:
   * Główne okno `ArchiveWindow` (`QMainWindow`) z panelem szybkiego dostępu do katalogów systemowych, paskiem ścieżki, wyborem algorytmu kompresji (`QComboBox`), drzewem plików (`QTreeWidget`), menu kontekstowym oraz operacjami: *Dodaj*, *Spakuj*, *Wypakuj*, *Otwórz*, *Usuń* (przeniesienie do Kosza przez `send2trash`) i *Odśwież*.
   * Okno podglądu zawartości archiwum `ArchiveMetadataDialog` parsujące surowy nagłówek JSON zwracany przez `sardine -m` i obliczające stopień redukcji rozmiaru.
   * Wbudowany punkt wejścia `run_embedded_cli()` obsługujący flagę `--cli`, dzięki czemu spakowana przez PyInstaller aplikacja GUI może uruchamiać logikę CLI w osobnym procesie bez zewnętrznego interpretera Pythona.
   * *(Uwaga porządkowa)*: w katalogu głównym znajduje się również wcześniejsza, niepodpięta do `sardine.spec` wersja pliku `gui.py` odwołująca się do modułu `cli_bridge` i wcześniejszej nazwy `xyz.py`.
2. **Warstwa logiki archiwizatora i CLI (`src/sardine.py`)**:
   * Obsługa argumentów wiersza poleceń (`argparse`), wykrywanie trybu pracy (pakowanie, rozpakowywanie, listowanie archiwum, zrzut metadanych JSON), rozpoznawanie formatu po rozszerzeniu oraz po nagłówku (`is_archive()`).
   * Funkcje `create_archive()`, `extract_archive()`, `list_archive()`, `print_metadata()`, `read_archive_raw_header()`, `read_archive_metadata()`.
3. **Warstwa kompresji bezstratnej (`src/sardine_compression/`)**:
   * Zastosowano wzorzec **Strategia** z klasą bazową `Compressor` (`base.py`) oraz rejestrem algorytmów `_REGISTRY` w `__init__.py` udostępniającym funkcje `get_compressor()`, `compress()` i `decompress()`.
   * `bitstream.py`: `ByteBuffer`, `BitWriter`, `BitReader` (porządek MSB-first), `seq_len`, `write_vlq()` / `read_vlq()`.
   * `lzw.py`: `LZWCompressor` z drzewem prefiksowym `LZWCompressionDict` opartym na tablicach równoległych (`first_child`, `next_sibling`, `node_byte`).
   * `huffman.py`: `HuffmanCompressor` z kolejką priorytetową `MinHeap`, węzłami `HuffmanNode`, iteracyjnym wyznaczaniem kodów oraz serializacją drzewa w porządku *pre-order*.
   * `combined.py`: `HuffmanLZWCompressor` łączący etap LZW z etapem Huffmana (kolejność analogiczna do DEFLATE: najpierw redukcja powtórzeń sekwencyjnych przez LZW, następnie redukcja redundancji statystycznej strumienia wyjściowego przez kodowanie Huffmana).

```mermaid
flowchart TD
    GUI["src/sardine_GUI.py (PySide6 GUI)"] -->|"QProcess (--cli)"| CLI["src/sardine.py (CLI i obsługa kontenera .sard*)"]
    CLI -->|"compress / decompress"| FACADE["src/sardine_compression/__init__.py"]
    FACADE --> BASE["base.py (Compressor, StoreCompressor)"]
    FACADE --> LZW["lzw.py (LZWCompressor)"]
    FACADE --> HUFF["huffman.py (HuffmanCompressor)"]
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

---

## 3. Realizacja techniczna

Implementacja projektu została wykonana w języku Python z wyraźnym podziałem na kod niskopoziomowy algorytmów kompresji, logikę kontenera archiwum oraz wieloplatformową aplikację okienkową.

Poniżej przedstawiono kluczowe rozwiązania programistyczne zastosowane w poszczególnych modułach:

1. **Dynamiczny bufor i kodowanie VLQ (`src/sardine_compression/bitstream.py`)**:
   Własny `ByteBuffer` alokuje `bytearray` i podwaja pojemność przy zapełnieniu, unikając wywołań `.append()` / `.extend()`. Długości oryginalne strumieni kodowane są jako liczby bez znaku VLQ (*Variable-Length Quantity*) po 7 bitów na bajt (najmłodsza grupa jako pierwsza, bit `0x80` oznacza kontynuację, np. `300 -> AC 02`), z zabezpieczeniem przed przepełnieniem powyżej 63 bitów w `read_vlq()`. Strumień bitów działa w trybie MSB-first z dopełnianiem ostatniego bajtu zerami w `BitWriter.flush()`.
2. **Słownik Trie w LZW i obsługa przypadku `KwKwK` (`src/sardine_compression/lzw.py`)**:
   Kody mają zmienną szerokość od 9 (`MIN_BITS = 9`) do 12 bitów (`MAX_BITS = 12`, maksymalnie `MAX_DICT_SIZE = 4096`). Bajty `0..255` stanowią kody literałów, kod `256` to `CLEAR_CODE` resetujący słownik po jego zapełnieniu, a kody `257..4095` reprezentują wpisy słownikowe. Zamiast wbudowanego słownika `dict`, podczas kompresji użyto struktury Trie na równoległych tablicach `first_child`, `next_sibling`, `node_byte`. W dekompresji ograniczono początkową alokację bufora wyjściowego do `min(original_size, 65536)` (ochrona przed błędem pamięci przy uszkodzonym nagłówku VLQ) oraz zaimplementowano obsługę klasycznego przypadku szczególnego `code == next_code` (`KwKwK`).
3. **Kodowanie Huffmana z serializacją drzewa *pre-order* (`src/sardine_compression/huffman.py`)**:
   Drzewo Huffmana budowane jest deterministycznie z użyciem własnej klasy `MinHeap` (rozstrzyganie remisów częstości przez pole `order`). Zarówno generowanie kodów, jak i serializacja oraz deserializacja drzewa wykorzystują iteracyjne stosy o stałym rozmiarze `512` (drzewo o maks. 256 liściach ma co najwyżej 511 węzłów i 255 węzłów wewnętrznych). W strumieniu wyjściowym bit `0` oznacza węzeł wewnętrzny, a bit `1` + 8 bitów symbolu oznacza liść. Gdy dane składają się z jednego powtarzanego symbolu (`root.symbol != -1`), w strumieniu zapisywany jest jedynie pojedynczy liść bez dodatkowych bitów kodu.

Przykładowy fragment realizacji dwuetapowego potoku kompresji w `src/sardine_compression/combined.py`:

```python
class HuffmanLZWCompressor(Compressor):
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

Przykładowy fragment zapisu nagłówka oraz danych pliku w `src/sardine.py`:

```python
header_json = json.dumps(metadata).encode("utf-8")
header_len = len(header_json)

with open(output_file, "wb") as out:
    out.write(header_len.to_bytes(4, byteorder="big"))
    out.write(header_json)
    for content in file_contents:
        out.write(content)
```

### 3.1 Wykorzystane oprogramowanie i sprzęt

W projekcie wykorzystano następujące technologie, biblioteki i narzędzia:

* **Język programowania:** Python 3.9 lub nowszy (weryfikacja uruchomieniowa w środowisku z Pythonem 3.15.2).
* **Zależności zewnętrzne (`requirements.txt`):**
  * `PySide6 >= 6.5` — szkielet interfejsu graficznego Qt6 (`src/sardine_GUI.py`),
  * `pyinstaller >= 6.0` — kompilacja skryptów Pythona do samodzielnych plików wykonywalnych (`sardine.spec`),
  * `send2trash >= 1.8` — bezpieczne przenoszenie plików i katalogów do Kosza systemowego z poziomu GUI,
  * `pillow >= 10.0` — obsługa zasobów graficznych (w projekcie plik `assets/logo.png`, PNG 256×256 px).
* **Wybrane moduły biblioteki standardowej Pythona:** `argparse`, `datetime`, `hashlib` (SHA-256), `json`, `os`, `sys`, `pathlib`, `shutil`, `abc`.
* **Narzędzia budowania i wersjonowania:** Git, powłoka Bash (`build.sh`), specyfikacja PyInstallera (`sardine.spec` dla platform Linux/Windows oraz pakietu `.app` na macOS), framework testowy `pytest` (używany przez testy w katalogu `tests/`).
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
3. **Automatyczne budowanie plików wykonywalnych (`build.sh` i `sardine.spec`):**
   Skrypt `./build.sh` automatycznie tworzy `.venv` (jeśli nie istnieje), instaluje pakiety z `requirements.txt` i uruchamia `PyInstaller sardine.spec --clean --noconfirm`:
   ```bash
   ./build.sh
   ```
   W wyniku budowania w katalogu `dist/` powstają:
   * `dist/sardine` — plik wykonywalny CLI (z `console=True`),
   * `dist/sardine_GUI` — plik wykonywalny GUI (z `console=False` i osadzonym `assets/logo.png`),
   * `dist/sardine_GUI.app` — dodatkowy pakiet aplikacji dla systemu macOS (w `build.sh` na macOS ustawiana jest także ikona plików binarnych przez `osascript`).
   Do usunięcia artefaktów budowania (`build/`, `dist/`) służy polecenie `./build.sh clean`.

### 3.3 Testy oprogramowania

W repozytorium znajduje się zestaw testów automatycznych w katalogu `tests/` (7 plików napisanych dla frameworka `pytest`, oznaczonych identyfikatorami od `UT-01` do `UT-35` — łącznie 34 funkcje testowe; identyfikator `UT-05` nie występuje, natomiast `UT-09` został przypisany dwukrotnie w `test_metadata.py` oraz `test_edge_cases.py`):

| Plik testowy | Liczba testów | Zakres weryfikowanych wymagań |
| --- | --- | --- |
| `tests/test_validation.py` | 7 (`UT-01`–`UT-04`, `UT-21`–`UT-23`) | Walidacja braku plików wejściowych, nieistniejących plików i archiwów, ochrona przed nadpisaniem, błędny nagłówek JSON, archiwum krótsze niż 4 bajty |
| `tests/test_metadata.py` | 7 (`UT-06`–`UT-09`, `UT-26`–`UT-28`) | Zapis nazw, rozmiarów, offsetów wielu plików, długości nagłówka JSON oraz funkcje `list_archive` i `print_metadata` |
| `tests/test_edge_cases.py` | 4 (`UT-09`–`UT-12`) | Puste pliki, pełny zakres bajtów binarnych `0..255`, polskie znaki w nazwach plików (UTF-8), puste archiwum |
| `tests/test_behavior.py` | 5 (`UT-13`–`UT-16`, `UT-30`) | Domyślna nazwa archiwum z bieżącą datą, obsługa kolizji nazw `(1)`, tryb `verbose` i tryb cichy przy pakowaniu oraz rozpakowywaniu |
| `tests/test_recursive_archiving.py` | 5 (`UT-17`–`UT-20`, `UT-29`) | Rekurencyjne zbieranie plików, względne ścieżki podfolderów, puste podkatalogi oraz całkowicie pusty katalog wejściowy |
| `tests/test_archive_detection.py` | 2 (`UT-24`–`UT-25`) | Wykrywanie poprawnych i odrzucanie niepoprawnych archiwów przez `is_archive()` |
| `tests/test_checksum.py` | 5 (`UT-31`–`UT-35`) | Zapis SHA-256 w metadanych, pozytywna weryfikacja przy rozpakowaniu, wykrywanie modyfikacji bajtów (`Checksum mismatch`) i ucięcia danych (`Incomplete data`), kompatybilność wsteczna bez pola `sha256` |

*Tabela 2. Zestawienie testów jednostkowych zgromadzonych w katalogu `tests/`.*

**Aktualny stan uruchomieniowy testów z `tests/`:** wszystkie pliki w katalogu `tests/` pochodzą z wcześniejszego etapu projektu i importują funkcje z modułu `xyz` (`from xyz import ...`, operując na rozszerzeniu `.xyz`), podczas gdy bieżący kod źródłowy znajduje się w `src/sardine.py`. Ponadto w środowisku uruchomieniowym podczas prac nad dokumentacją nie był zainstalowany pakiet `pytest`, w związku z czym pakiet `tests/` nie został uruchomiony automatycznie i wymaga zaktualizowania importów na `sardine` oraz uzupełnienia o testy jednostkowe dla pakietu `src/sardine_compression/` i GUI `src/sardine_GUI.py`.

**Bezpośrednia weryfikacja funkcjonalna kodu bieżącego (Python 3.15.2):** przeprowadzono bezpośrednie testy uruchomieniowe aktualnych modułów w katalogach tymczasowych:
1. **Testy algorytmów z `src/sardine_compression/`** dla powtarzalnych danych tekstowych (`b"ABRACADABRA " * 20`, 240 B) potwierdziły stuprocentową bezstratność (`decompress(compress(data)) == data`) dla wszystkich obsługiwanych trybów:
   * `none`: 240 B → 240 B,
   * `huffman`: 240 B → 80 B,
   * `lzw`: 240 B → 74 B,
   * `huffman+lzw`: 240 B → 132 B.
2. **Testy pełnego cyklu CLI (`src/sardine.py`)** dla katalogu zawierającego plik `hello.txt` (150 B) oraz pusty podkatalog `empty_dir/` (operacje `-p -a <alg>`, `-m`, `-u`) potwierdziły poprawne odtworzenie pliku, weryfikację SHA-256 oraz odtworzenie pustego katalogu przy końcowych rozmiarach archiwów:
   * `.sard` (`none`): 361 B (dane: 150 B),
   * `.sard.huff` (`huffman`): 337 B (skompresowane dane: 87 B),
   * `.sard.lzw` (`lzw`): 316 B (skompresowane dane: 70 B),
   * `.sard.ine` (`huffman+lzw`): 384 B (skompresowane dane: 128 B).

---

## 4. Podsumowanie i wnioski

Projekt **SARDINE** realizuje w działającym oprogramowaniu kluczowe założenia archiwizatora z bezstratną kompresją danych:

* Zdefiniowano i wdrożono specyfikację formatu kontenera (`SARDINE_FORMAT.txt`) z obsługą metadanych JSON, rekurencyjnego pakowania katalogów (wraz z pustymi katalogami) oraz weryfikacją integralności SHA-256.
* Zaimplementowano od podstaw w Pythonie niskopoziomową warstwę operacji bitowych i VLQ (`bitstream.py`) oraz trzy warianty kompresji bezstratnej: słownikowy `LZWCompressor`, statyczny `HuffmanCompressor` oraz dwuetapowy `HuffmanLZWCompressor`.
* Przygotowano zarówno czytelny interfejs CLI (`src/sardine.py`), jak i pełny graficzny menedżer archiwów w PySide6 (`src/sardine_GUI.py`) wraz ze skryptem budującym samodzielne pliki wykonywalne (`build.sh`, `sardine.spec`).

**Elementy wymagające uzupełnienia i dalszego rozwoju:**

1. **Kodowanie arytmetyczne**: mimo uwzględnienia w temacie ogólnym projektu, moduł kodowania arytmetycznego nie został jeszcze zaimplementowany w pakiecie `src/sardine_compression/`.
2. **Aktualizacja i rozszerzenie testów**: istniejące testy w `tests/` wymagają dostosowania importów po zmianie nazwy modułu z `xyz` na `sardine` oraz dopisania zestawu testów dla `src/sardine_compression/` i wywołań GUI; należy też usunąć lub zarchiwizować starszy plik `gui.py` z katalogu głównego.
3. **Wnioski algorytmiczne**: przeprowadzone próby wykazały, że dla krótkich strumieni danych dwuetapowe połączenie `huffman+lzw` potrafi dawać wynik większy niż sam `lzw` lub `huffman` (np. 132 B vs 74 B dla próbki 240 B), ponieważ w drugim etapie do danych dopisywane jest serializowane drzewo Huffmana. Praktycznym usprawnieniem w kolejnych wersjach byłoby wprowadzenie trybu adaptacyjnego, w którym dla małych plików wybierany jest mniejszy wynik spośród etapów lub tryb `none`.

---

## 5. Spis literatury

* **[DE1]** Deutsch P.: *DEFLATE Compressed Data Format Specification version 1.3*, RFC 1951, IETF, 1996.
* **[HU1]** Huffman D. A.: *A Method for the Construction of Minimum-Redundancy Codes*, Proceedings of the IRE, vol. 40, no. 9, pp. 1098–1101, 1952.
* **[NI1]** National Institute of Standards and Technology (NIST): *Secure Hash Standard (SHS)*, FIPS PUB 180-4, 2015.
* **[PS1]** The Qt Company: *Qt for Python (PySide6) Documentation*, https://doc.qt.io/qtforpython-6/.
* **[PY1]** Python Software Foundation: *Python 3 Standard Library Documentation*, https://docs.python.org/3/.
* **[SA1]** Salomon D., Motta G.: *Handbook of Data Compression*, Fifth Edition, Springer, 2010.
* **[SY1]** Sayood K.: *Introduction to Data Compression*, Fifth Edition, Morgan Kaufmann, 2017.
* **[WE1]** Welch T. A.: *A Technique for High-Performance Data Compression*, IEEE Computer, vol. 17, no. 6, pp. 8–19, 1984.
* **[ZL1]** Ziv J., Lempel A.: *Compression of Individual Sequences via Variable-Rate Coding*, IEEE Transactions on Information Theory, vol. 24, no. 5, pp. 530–536, 1978.

---

## 6. Załączniki (nieobowiązkowe)

**Załącznik A. Struktura plików w repozytorium**

* `SARDINE_FORMAT.txt` — specyfikacja formatu binarnego kontenera SARDINE v1.0,
* `README.md` — instrukcja instalacji, budowania i użycia narzędzia CLI,
* `requirements.txt` — lista wymaganych pakietów (`pyinstaller`, `PySide6`, `send2trash`, `pillow`),
* `build.sh`, `sardine.spec` — automatyzacja tworzenia plików wykonywalnych CLI i GUI,
* `assets/logo.png` — ikona i logo aplikacji (PNG 256×256 px),
* `src/sardine.py` — główny program CLI oraz logika pakowania/rozpakowywania archiwów,
* `src/sardine_GUI.py` — aplikacja desktopowa GUI (PySide6) korzystająca z `sardine.py`,
* `src/sardine_compression/` — pakiet algorytmów kompresji (`__init__.py`, `base.py`, `bitstream.py`, `huffman.py`, `lzw.py`, `combined.py`),
* `tests/` — testy jednostkowe (`test_validation.py`, `test_metadata.py`, `test_edge_cases.py`, `test_behavior.py`, `test_recursive_archiving.py`, `test_archive_detection.py`, `test_checksum.py`),
* `gui.py` — starszy prototyp interfejsu graficznego zachowany w katalogu głównym.
