Projekt: Inteligentne Archiwum Adaptacyjne

  ## 1. Wprowadzenie i cel projektu

  Inteligentne Archiwum Adaptacyjne to narzędzie archiwizując, które łączy kompresję bezstratną, weryfikację integralności oraz elastyczny format kontenera binarnego .(tbc) .

  Projekt zakłada podejście hybrydowe (per-plik): każdy plik w archiwum jest kompresowana niezależnie, przy użyciu algorytmmu dającego dla niego najwyższy stopień upakowania.

  ## 2. Główne wyróżniki

  - Wieloalgorytmiczny kontener:
    Wewnątrz jednego pliku .pack różne pliki mogą być skompresowane różnymi algorytmami
  (np. plik main.cpp kompresowany przez LZW, manual.txt kodowaniem arytmetycznym, a
  icon.bmp kodem Huffmana).
  - Tryb adaptacyjny (Auto):
    Aplikacja nie zmusza użytkownika do ręcznego doboru metody. Przed kompresją
  pobierana jest próbka pliku (np. pierwsze 64 KB), na której w locie testowana jest
  efektywność każdego algorytmu. Program automatycznie wybiera zwycięską metodę.
  - Ochrona przed rozrostem (STORE fallback):
    Jeśli żaden z algorytmów nie zredukuje rozmiaru pliku (np. dla plików już
  skompresowanych jak .jpg czy .mp4), plik zapisywany jest bez kompresji (tryb STORE).
  - Integralność i bezpieczeństwo:
    Każdy plik posiada sumę kontrolną (CRC32 lub SHA-256) sprawdzaną przy dekompresji.
  Dodatkowo kontener wspiera opcjonalne szyfrowanie nagłówka i metadanych (np. proste
  XOR/ChaCha20/AES), ukrywając nazwy plików i strukturę katalogów przed osobami
  postronnymi.

  ## 5. Przepływ działania programu (Workflow)

    [Katalog/Plik źródłowy]
            │
            ▼
       Czytanie próbki (np. 64 KB)
            │
            ├──► Test Huffman
            ├──► Test LZW       ──► Porównanie stopnia kompresji
            └──► Test Arytm.
                        │
                        ▼
         Wybór najlepszego algorytmu (lub STORE)
                        │
                        ▼
         Kompresja całego strumienia + obliczenie sumy kontrolnej
                        │
                        ▼
         Zapis do wspólnego kontenera .(tbc) (+ opcjonalne szyfrowanie)


