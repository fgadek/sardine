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

### 1.1 Cel projektu

Celem projektu **SARDINE** (`v0.1.0-beta`) jest zaprojektowanie oraz implementacja kompletnego, wieloplatformowego archiwizatora plików z bezstratną kompresją danych, opartego o własny, udokumentowany format kontenera binarnego (`.sard` oraz warianty skompresowane `.sard.ine`, `.sard.lzw`, `.sard.huff`). Projekt powstał w ramach przedmiotu *Podstawy kryptografii i kodowania* jako połączenie praktycznego narzędzia użytkowego (działającego zarówno w wierszu poleceń CLI, jak i w formie aplikacji okienkowej GUI) z samodzielną, napisaną od podstaw implementacją klasycznych algorytmów kompresji bezstratnej: kodowania Huffmana [HU52] oraz algorytmu słownikowego LZW [WE84], a także ich dwuetapowego złożenia `huffman+lzw`.

Motywacją do realizacji własnego archiwizatora zamiast korzystania wyłącznie z gotowych bibliotek (takich jak `zlib`, `gzip` czy `lzma`) było dokładne prześledzenie i zaimplementowanie każdego etapu przetwarzania strumienia danych: od operacji na pojedynczych bitach i kodowania długości zmiennej VLQ, poprzez budowę własnych struktur danych (kopiec binarny *min-heap* oraz drzewo prefiksowe Trie na tablicach równoległych), aż po projekt bezpiecznego kontenera plikowego z kontrolą integralności opartą o skróty kryptograficzne SHA-256 [NF15].

### 1.2 Przegląd dostępnych rozwiązań

Na rynku istnieje wiele dojrzałych formatów i programów archiwizujących, z których każdy realizuje inne kompromisy pomiędzy stopniem kompresji, szybkością działania, obsługą metadanych oraz złożonością specyfikacji. W poniższej tabeli zestawiono najważniejsze rozwiązania odniesione do projektu SARDINE.

| Rozwiązanie / format | Zastosowane algorytmy | Jednostka kompresji | Weryfikacja integralności | Zalety i ograniczenia względem SARDINE |
| --- | --- | --- | --- | --- |
| **ZIP (DEFLATE)** [SA06] | LZ77 + kodowanie Huffmana | Osobno dla każdego pliku | CRC-32 | Powszechna kompatybilność i szybki dostęp losowy; słabsza suma kontrolna (CRC-32) niż SHA-256 i rozbudowany nagłówek centralny. |
| **tar + gzip / xz** [ZL77] | DEFLATE lub LZMA2 | Ciągły strumień całego archiwum (*solid*) | Sumy kontrolne na poziomie kontenera/strumienia | Wysoki stopień kompresji przy wielu małych plikach; brak losowego podglądu pojedynczych wpisów bez dekompresji poprzedzających danych. |
| **7-Zip (.7z)** [SA06] | LZMA / LZMA2 (domyślnie) | Bloki *solid* lub per plik | CRC-32 | Bardzo wysoki współczynnik kompresji i szyfrowanie AES; złożona specyfikacja binarna trudniejsza do analizy dydaktycznej. |
| **SARDINE (.sard / .sard.ine)** | Brak, Huffman, LZW, LZW+Huffman | Osobno dla każdego pliku | SHA-256 (per plik) + kontrola rozmiaru | Prosta, jawna specyfikacja (4B długość + nagłówek JSON + dane), łatwe inspekcjonowanie metadanych (`-m`), wysoka odporność ścieżek przy rozpakowaniu; brak wsparcia strumieniowania plików nie mieszczących się w RAM. |

---

## 2. Opis projektu

### 2.1 Założenia projektowe

Na podstawie wymagań projektowych oraz specyfikacji formatu zapisanej w pliku `SARDINE_FORMAT.txt` przyjęto następujące założenia:

1. **Autorska implementacja algorytmów bezstratnych:** wszystkie algorytmy kompresji (`huffman`, `lzw`, `huffman+lzw`) oraz prymitywy strumienia bitów i kodowania VLQ muszą być zaimplementowane od zera w języku Python, bez delegowania kompresji do zewnętrznych lub wbudowanych bibliotek (`zlib`, `bz2`, `lzma`, `gzip`).
2. **Jawny i prosty format kontenera:** archiwum składa się z 4-bajtowego pola długości nagłówka (liczba bez znaku `uint32` w porządku *big-endian*), nagłówka JSON kodowanego w UTF-8 zawierającego tablicę metadanych wpisów oraz obszaru danych ułożonego sekwencyjnie bez wyrównań (*paddingu*).
3. **Obsługa czterech wariantów rozszerzeń:** `.sard` (tryb `none`, bez kompresji), `.sard.ine` (tryb domyślny `huffman+lzw` — najpierw LZW, następnie Huffman), `.sard.lzw` (`lzw`) oraz `.sard.huff` (`huffman`).
4. **Rekurencyjne archiwizowanie i zachowanie struktury:** program zachowuje względne ścieżki plików ze znakiem `/` jako separatorem oraz rejestruje puste katalogi (`"is_dir": true`).
5. **Integralność i bezpieczeństwo rozpakowywania:** każdy plik przechowuje w metadanych skrót SHA-256 oryginalnych danych oraz docelowy rozmiar. Proces rozpakowania odrzuca ścieżki bezwzględne, próby wyjścia poza katalog docelowy (*path traversal* / `..`), dowiązania symboliczne (symlinki) oraz konflikty nazw, nie nadpisuje istniejących plików i nie pozostawia częściowo wypakowanych plików w razie błędu.
6. **Podwójny interfejs (CLI + GUI) oraz wieloplatformowość:** rdzeń działa w terminalu (`sardine`), a aplikacja graficzna (`sardine_GUI`) w PySide6 obsługuje przeglądanie plików, nawigację (Wstecz/Dalej), podgląd metadanych oraz przełącznik trybu jasnego/ciemnego z pamięcią ustawień. Projekt udostępnia skrypty budujące pliki wykonywalne dla systemów Linux, macOS (`build.sh`) oraz Windows (`build.ps1`) na licencji GPL-3.0-or-later.

### 2.2 Architektura oprogramowania

System SARDINE został podzielony na trzy niezależne warstwy odpowiedzialności, co ułatwia testowanie jednostkowe oraz dalsze rozszerzanie projektu:

* **Warstwa kompresji (`src/sardine_compression/`):** oparta o wzorzec projektowy *Strategia*. Klasa abstrakcyjna `Compressor` (`base.py`) definiuje wspólny interfejs `compress(data)` / `decompress(data)` oraz walidację buforów bajtowych. Rejestr w `__init__.py` udostępnia fabrykę `get_compressor(algorithm)` oraz krotkę `SUPPORTED_ALGORITHMS`. Moduł `bitstream.py` dostarcza klasy `ByteBuffer`, `BitWriter`, `BitReader` (zapis/odczyt MSB-first) oraz funkcje `write_vlq` i `read_vlq`. Moduł `huffman.py` implementuje kodowanie Huffmana z własną kolejką priorytetową `MinHeap` i serializacją drzewa w kolejności *pre-order*. Moduł `lzw.py` wykorzystuje słownik oparty o drzewo Trie na tablicach równoległych (`LZWCompressionDict`), kody o zmiennej szerokości od 9 do 12 bitów (maksymalnie 4096 wpisów) i kod `CLEAR = 256` resetujący słownik po przepełnieniu. Moduł `combined.py` łączy oba etapy w klasie `HuffmanLZWCompressor` (najpierw redukcja powtórzeń sekwencyjnych przez LZW, następnie redukcja redundancji statystycznej przez Huffmana — analogicznie do kolejności znanej z formatu DEFLATE).
* **Warstwa archiwizatora i CLI (`src/sardine.py`):** realizuje obsługę argumentów wiersza poleceń (`argparse`), budowanie nagłówka JSON i zapis kontenera w `create_archive`, podgląd listy plików (`list_archive`), wypisywanie surowych metadanych (`print_metadata`) oraz trzyetapowe rozpakowywanie (`extract_archive`):
  * *Etap 1:* pełna walidacja nagłówka JSON, kontrola wszystkich ścieżek przez `_safe_extract_path` oraz sprawdzenie konfliktów i symlinków przed zapisem na dysk;
  * *Etap 2:* dekompresja i weryfikacja rozmiaru oraz sumy SHA-256 każdego pliku do katalogu tymczasowego (`tempfile.TemporaryDirectory`);
  * *Etap 3:* atomowe przeniesienie zweryfikowanych plików do katalogu docelowego w trybie wyłącznym (`"xb"`), z mechanizmem wycofania (*rollback*) w razie niepowodzenia.
* **Warstwa interfejsu graficznego (`src/sardine_GUI.py`):** głównym oknem jest `ArchiveWindow` zarządzający przeglądarką plików, historią nawigacji (`back_history`, `forward_history`), skrótami folderów systemowych (`standard_user_folder` oparty o `QStandardPaths`) oraz oknem podglądu metadanych `ArchiveMetadataDialog`. Operacje archiwizacji i rozpakowania są wywoływane asynchronicznie przez `QProcess` przy użyciu funkcji `cli_program()` i `cli_arguments()`, co gwarantuje pełną spójność zachowania między CLI i GUI (w plikach binarnych PyInstallera GUI wywołuje sam siebie z wewnętrzną flagą `--sardine-cli`). Wygląd aplikacji obsługuje tryb jasny i ciemny (`LIGHT_STYLE`, `DARK_STYLE`, `theme_palette`), zapamiętuje wybór w `QSettings` oraz w systemie Windows ustawia ciemny pasek tytułu poprzez `DwmSetWindowAttribute` w funkcji `set_native_title_bar_theme`.

---

## 3. Realizacja techniczna

### 3.1 Wykorzystane oprogramowanie i sprzęt

Do realizacji i weryfikacji projektu wykorzystano następujące technologie oraz narzędzia:

* **Język programowania:** Python 3.9+ (w środowisku CI GitHub Actions testowany na Pythonie 3.13).
* **Biblioteki interfejsu i narzędzia (`requirements.txt`):**
  * `PySide6 >= 6.5` — szkielet GUI (Qt 6 dla Pythona), `QProcess`, `QSettings`, `QPalette`.
  * `send2trash >= 1.8` — bezpieczne przenoszenie plików do kosza systemowego z poziomu GUI.
  * `pillow >= 10.0` — obsługa grafiki i ikon.
  * `pyinstaller >= 6.0` — budowanie samodzielnych plików wykonywalnych na podstawie `sardine.spec`.
* **Testy i automatyzacja:** `pytest`, `pytest-cov`, GitHub Actions (`.github/workflows/tests.yml`) z macierzą systemów `windows-latest`, `ubuntu-latest` oraz `macos-latest`.
* **System kontroli wersji i licencja:** Git, licencja GNU GPL v3.0 lub nowsza (`LICENSE`).

### 3.2 Konfiguracja środowiska pracy

Pełne odtworzenie środowiska deweloperskiego i uruchomienie aplikacji przebiega w następujących krokach:

1. Utworzenie wirtualnego środowiska i instalacja zależności (Linux/macOS):
   ```bash
   python3 -m venv .venv
   .venv/bin/pip install -r requirements.txt
   ```
2. Uruchomienie aplikacji bezpośrednio z kodu źródłowego:
   ```bash
   # Interfejs wiersza poleceń (CLI)
   python3 src/sardine.py -p -c -v plik1.txt katalog/
   python3 src/sardine.py -u -v 2026-12-11.sard.ine katalog_wyjsciowy/
   python3 src/sardine.py -m 2026-12-11.sard.ine

   # Interfejs graficzny (GUI)
   python3 src/sardine_GUI.py
   ```
3. Zbudowanie samodzielnych plików wykonywalnych do katalogu `dist/`:
   * **Linux / macOS:** `./build.sh` (generuje `dist/sardine`, `dist/sardine_GUI`, a na macOS dodatkowo `dist/sardine_GUI.app`; czyszczenie przez `./build.sh clean`).
   * **Windows (PowerShell):** `.\build.ps1` (generuje `dist\sardine.exe` oraz `dist\sardine_GUI.exe`; czyszczenie przez `.\build.ps1 clean`).

### 3.3 Testy oprogramowania

Zestaw testów w katalogu `tests/` obejmuje **21 plików testowych** uruchamianych automatycznie na trzech systemach operacyjnych w GitHub Actions (`.github/workflows/tests.yml`, dla GUI z `QT_QPA_PLATFORM=offscreen`). W poniższej tabeli zestawiono poszczególne grupy testów.

| Obszar / moduł | Pliki testowe (`tests/`) | Zakres weryfikacji |
| --- | --- | --- |
| **Algorytmy kompresji** | `test_compression.py`, `test_compression_internals.py`, `test_beta_compression_strategy.py` | Poprawność bezstratna (puste dane, 1 bajt, wzorce `KwKwK`, UTF-8 z polskimi znakami, wszystkie wartości bajtów `0..255`, reset słownika LZW, uszkodzone wejście, interfejs Strategii, brak mutacji `bytearray`). |
| **Format i metadane** | `test_metadata.py`, `test_sard_ine_formats.py`, `test_archive_detection.py`, `test_recursive_archiving.py`, `test_edge_cases.py`, `test_behavior.py` | Zapis i odczyt `.sard`, `.sard.ine`, `.sard.lzw`, `.sard.huff`, offsety w nagłówku JSON, puste pliki i katalogi, nazwy z polskimi znakami, domyślne nazewnictwo i kolizje nazw. |
| **Bezpieczeństwo i odporność** | `test_checksum.py`, `test_validation.py`, `test_archive_security.py`, `test_beta_archive_resilience.py` | Weryfikacja SHA-256, odrzucanie krótkich/uszkodzonych nagłówków i uciętych strumieni, blokada *path traversal* i symlinków, ochrona przed nadpisaniem plików i brak częściowych wyników po błędzie. |
| **Mostek CLI i aplikacja GUI** | `test_cli_bridge.py`, `test_cli_bridge_validation.py`, `test_gui_helpers.py`, `test_gui_validation.py`, `test_gui_navigation_fixes.py`, `test_beta_gui_actions.py`, `test_titlebar_theme.py`, `test_beta_titlebar_contract.py` | Generowanie argumentów CLI, pełny *roundtrip* GUI–CLI, walidacja akcji pakowania/rozpakowywania, przełączanie i zapis trybu ciemnego, nawigacja po folderach, zwijanie paska bocznego oraz kontrakt `DwmSetWindowAttribute` dla Windowsa. |

Dodatkowo przygotowano skrypt pomiarowy `benchmarks/compression_benchmark.py`, który porównuje zaimplementowane algorytmy na czterech powtarzalnych zestawach danych (3 powtórzenia, mediana czasu). Procentową oszczędność rozmiaru wyznaczono według zależności (1):

```
oszczędność [%] = (1 - rozmiar_po_kompresji / rozmiar_oryginalny) * 100%   (1)
```

Wyniki wykonania polecenia `python3 benchmarks/compression_benchmark.py` na stacji roboczej przedstawia poniższa tabela:

| Zbiór danych | Rozmiar oryg. [B] | `huffman` [B] (oszczędność / czas komp.) | `lzw` [B] (oszczędność / czas komp.) | `huffman+lzw` [B] (oszczędność / czas komp.) |
| --- | --- | --- | --- | --- |
| `tekst_utf8` (polski UTF-8) | 18 800 | 11 596 (38,32% / 24,69 ms) | 1 668 (91,13% / 8,39 ms) | 1 963 (89,56% / 12,85 ms) |
| `zapis_binarny` (`bytes(range(256)) * 64`) | 16 384 | 16 707 (-1,97% / 34,71 ms) | 3 806 (76,77% / 10,98 ms) | 4 062 (75,21% / 20,68 ms) |
| `powtarzalne` (wzorce blokowe) | 16 250 | 4 884 (69,94% / 12,01 ms) | 1 057 (93,50% / 5,38 ms) | 1 347 (91,71% / 9,68 ms) |
| `losowe` (PRNG seed=2026) | 16 384 | 16 707 (-1,97% / 35,05 ms) | 22 313 (-36,19% / 57,05 ms) | 20 664 (-26,12% / 100,48 ms) |

Wybrane krótkie fragmenty kodu ilustrujące kluczowe rozwiązania architektoniczne:

```python
# 1. Dwuetapowa kompresja (src/sardine_compression/combined.py)
class HuffmanLZWCompressor(Compressor):
    def compress(self, data: bytes) -> bytes:
        self._validate_bytes(data)
        if not data:
            return b""
        return self._huffman.compress(self._lzw.compress(data))
```

```python
# 2. Zabezpieczenie ścieżki przy rozpakowaniu (src/sardine.py)
base = os.path.realpath(output_dir)
target = os.path.realpath(os.path.join(base, *normalized.split("/")))
if os.path.commonpath([base, target]) != base:
    raise ValueError("Unsafe archive path")
```

---

## 4. Podsumowanie i wnioski

Wszystkie podstawowe założenia projektu **SARDINE (`v0.1.0-beta`)** zostały zrealizowane i zweryfikowane:

* Zbudowano czytelny, udokumentowany format kontenera `.sard` / `.sard.ine` łączący prosty nagłówek JSON z kontrolą integralności SHA-256 i rozmiaru każdego pliku.
* Zaimplementowano od podstaw trzy warianty bezstratnej kompresji danych (`huffman`, `lzw`, `huffman+lzw`), a testy i benchmark wykazały bezstratność oraz wysoką skuteczność na danych tekstowych i powtarzalnych (ponad 89–93% redukcji rozmiaru przy użyciu LZW i Huffman+LZW). Jednocześnie na danych losowych o wysokiej entropii widoczny jest narzut drzewa/słownika, co jest typową własnością teoretyczną tych metod [SA06].
* Prace w Sprincie 4 zamknęły wydanie wersji beta: dodano pełny tryb ciemny w GUI z pamięcią ustawień i integracją z paskiem tytułu Windows, skrypt budowania `build.ps1` dla Windowsa oraz rozbudowaną regresyjną bazę testów w CI (która pozwoliła wykryć i usunąć błędy walidacji archiwum przed wypakowaniem i ryzyko nadpisania istniejących plików).
* **Kierunki dalszego rozwoju i znane ograniczenia:** w kolejnych iteracjach warto rozważyć implementację kodowania arytmetycznego jako kolejnej strategii `Compressor`, przetwarzanie strumieniowe dla plików o rozmiarach przekraczających dostępną pamięć RAM oraz wprowadzenie automatycznego lintera w CI. Ponadto samodzielne binarium GUI budowane przez PyInstaller wraz z Qt/PySide6 przekracza kilkadziesiąt megabajtów, dlatego dystrybucję plików wykonywalnych należy realizować poza załącznikami o limicie 5 MB (np. poprzez *GitHub Releases*).

---

## 5. Spis literatury

| Skrót | Pozycja bibliograficzna |
| --- | --- |
| **[HU52]** | Huffman D. A.: *A Method for the Construction of Minimum-Redundancy Codes*, Proceedings of the IRE, vol. 40, no. 9, pp. 1098–1101, 1952. |
| **[NF15]** | National Institute of Standards and Technology (NIST): *Secure Hash Standard (SHS)*, FIPS PUB 180-4, August 2015. |
| **[PY24]** | Python Software Foundation: *Python 3 Documentation (`argparse`, `hashlib`, `json`, `tempfile`)*, https://docs.python.org/3/ |
| **[QT24]** | The Qt Company: *Qt for Python (PySide6) Documentation*, https://doc.qt.io/qtforpython-6/ |
| **[SA06]** | Sayood K.: *Introduction to Data Compression*, Third Edition, Morgan Kaufmann, 2006. |
| **[WE84]** | Welch T. A.: *A Technique for High-Performance Data Compression*, IEEE Computer, vol. 17, no. 6, pp. 8–19, June 1984. |
| **[ZL77]** | Ziv J., Lempel A.: *A Universal Algorithm for Sequential Data Compression*, IEEE Transactions on Information Theory, vol. 23, no. 3, pp. 337–343, May 1977. |

---

## 6. Załączniki

* **Załącznik A — Struktura repozytorium projektu:**
  * `src/sardine.py` — rdzeń archiwizatora i interfejs CLI;
  * `src/sardine_GUI.py` — aplikacja okienkowa PySide6;
  * `src/sardine_compression/` — pakiet algorytmów kompresji (`base.py`, `bitstream.py`, `huffman.py`, `lzw.py`, `combined.py`, `__init__.py`);
  * `tests/` — 21 plików testów jednostkowych i regresyjnych;
  * `benchmarks/compression_benchmark.py` — narzędzie pomiaru skuteczności i czasu kompresji;
  * `SARDINE_FORMAT.txt` — specyfikacja formatu binarnego;
  * `build.sh`, `build.ps1`, `sardine.spec` — konfiguracja budowania binariów dla Linuxa, macOS i Windowsa;
  * `.github/workflows/tests.yml` — definicja potoku CI (GitHub Actions);
  * `README.md`, `LICENSE` — instrukcja użytkownika i treść licencji GPL-3.0-or-later.
