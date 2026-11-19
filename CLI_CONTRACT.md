# Proponowany kontrakt: silnik CLI ↔ SARD.INE GUI 2

Ten dokument opisuje **propozycję API**, a nie istniejący projekt CLI.

## Operacje

- `pack --output <archiwum.sard> <plik1> [plik2 folder...]`: nowy kontener.
- `extract <archiwum.sard> --output <katalog>`: wypakowanie (kontrola ścieżek po stronie CLI).
- `list --json <archiwum.sard>`: lista wpisów; standard output wyłącznie JSON.
- `test <archiwum.sard>`: walidacja sum kontrolnych, zwraca 0 tylko przy poprawności.

Komendy są propozycją. Gdy silnik CLI ma inną składnię, wystarczy zmienić tablice `commands` w `cli_config.json` — bez zmiany layoutu GUI.

## Format danych list

```json
{
  "entries": [
    {"path": "folder/dane.txt", "size": 1205, "method": "LZW"},
    {"path": "zdjecie.png", "size": 43821, "method": "Huffman"}
  ]
}
```

W `list`, komunikaty diagnostyczne CLI powinny trafiać na stderr, żeby nie zepsuć formatu JSON stdout.

## Postęp

CLI może emitować na stdout/stderr linię `PROGRESS 45` lub JSON `{"progress":45}`; GUI aktualizuje pasek postępu. Jeśli brak takich danych, pasek pozostaje w trybie nieokreślonym.

## Błędy

CLI powinno zwracać 0 dla sukcesu, niezerową wartość dla błędu i pisać opis błędu na stderr. Wrapper przekazuje wiadomość GUI.

## Uwaga bezpieczeństwa

- Wrapper nie używa powłoki `shell=True`, więc argumenty ze spacjami są przekazywane w całości.
- CLI nadal musi własnoręcznie zabezpieczać wypakowywanie przed `../`, symlinkami, nadpisaniem niechcianych plików i bombami dekompresyjnymi.
- Przerwanie przez `terminate` może pozostawić częściowe pliki; CLI powinno używać plików tymczasowych i sprzątać po anulowaniu.
- Obsługa hasła/szyfrowania nagłówka i dobór algorytmu będą określone po powstaniu CLI; nie są zaimplementowane w GUI.
