# SARD.INE — GUI 2 z wrapperem CLI

Ta paczka bazuje na zaakceptowanym **GUI 2 — Original Uklad CLI Podstawa**.
Nie zmieniono rozstawienia przycisków ani bocznego panelu; brak dekoracyjnych ikon sardynki.

## Co rzeczywiście działa już teraz

- Eksploracja folderów, kopiowanie plików, otwieranie i przenoszenie do Kosza.
- **ZIP**: pakowanie plików i folderów, wypakowywanie, listowanie oraz test CRC32.
- Praca archiwizatora w osobnym wątku GUI, pasek postępu i anulowanie.
- Pod prawym przyciskiem myszy na archiwum: **Pokaż zawartość** oraz **Testuj integralność**.
- Wrapper wykonujący zewnętrzny CLI przez `subprocess.Popen` bez `shell=True`.
- Obsługa CLI `.py` lub `.exe`, logu błędów, kodów zakończenia i opcjonalnych komunikatów postępu.

## Czego jeszcze NIE MA

- **Prawdziwego silnika CLI SARD.INE ani formatu `.sard`.** Nie udajemy, że ZIP jest plikiem `.sard`.
- Faktycznych komend `pack/extract/list/test` Twojego przyszłego silnika. Komendy w konfiguracji to **tylko przykłady do dopasowania**.
- Dekodowania protokołu odpowiedzi innego niż uzgodniony JSON dla `list`.
- Opóźnionej zmiany wyglądu GUI (wygląd pozostał ze starszej wersji).

## Instalacja — Windows

1. Rozpakuj projekt, np. `C:\Users\...\Desktop\SARDINE-GUI\GUI2\SARD.INE_GUI2_Wrapper_Ready`.
2. Uruchom `INSTALL_WINDOWS.bat` (jeden raz).
3. Uruchom `START_WINDOWS.bat`.

Alternatywa w PowerShell (w folderze projektu):

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

## Podłączenie przyszłego CLI

Edytuj `cli_config.json`. Ustaw `enabled` na `true`, wskaż program i rzeczywiste komendy.
Przykład dla przyszłego programu — **to przykładowa składnia**:

```json
{
  "enabled": true,
  "program": "C:\\Sciezka\\do\\sardine.exe",
  "python_interpreter": "",
  "extension": ".sard",
  "commands": {
    "pack": ["pack", "--output", "{archive}", "{sources}"],
    "unpack": ["extract", "{archive}", "--output", "{destination}"],
    "list": ["list", "--json", "{archive}"],
    "verify": ["test", "{archive}"]
  }
}
```

Jeśli CLI będzie plikiem `.py`, wpisz ścieżkę skryptu w `program`. `python_interpreter` można zostawić pusty, jeśli skrypt ma być uruchamiany w Pythonie środowiska GUI.

**Ważne:** Wstaw tylko komendy i flagi faktycznie obsługiwane przez CLI. Po zmianie `cli_config.json` ponownie uruchom GUI.

### Kontrakt wrappera

- `{archive}` — pełna ścieżka archiwum (pojedynczy argument, bez ręcznego dodawania cudzysłowów).
- `{destination}` — folder docelowy.
- `{sources}` — lista plików i folderów. Musi być osobnym elementem tablicy argumentów.
- Komenda `list` powinna wypisywać na stdout JSON: `[ {"path":"folder/plik.txt","size":123,"method":"LZW"} ]` albo `{"entries":[...]}`.
- `verify` zgłasza sukces przez kod wyjścia `0`, błąd przez kod niezerowy.
- Opcjonalny postęp: w każdej nowej linii `PROGRESS 45` albo `{"progress":45}`.
- Użytkownik może anulować CLI; wrapper spróbuje zatrzymać proces.
- Operacje `pack` i `unpack` oraz pozostałe są dostępne w `cli_wrapper.CliArchiveBackend`.

Dodatkowy kontrakt dla programisty CLI znajduje się w `CLI_CONTRACT.md`.

## Testy

Bez instalowania PySide6 możesz uruchomić testy wrappera:

```powershell
py -m unittest discover -s tests -v
```

`tests/fake_cli.py` jest **wyłącznie atrapą do testów połączenia**. Nie jest kompresorem i nie tworzy prawdziwych archiwów `.sard`.
