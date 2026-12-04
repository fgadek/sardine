import pytest

from sardine_compression import (
    SUPPORTED_ALGORITHMS,
    Compressor,
    HuffmanCompressor,
    HuffmanLZWCompressor,
    LZWCompressor,
    StoreCompressor,
    compress,
    decompress,
    get_compressor,
)
from sardine_compression.huffman import (
    compress as huffman_compress,
    decompress as huffman_decompress,
)
from sardine_compression.lzw import (
    compress as lzw_compress,
    decompress as lzw_decompress,
)


# UT-36: Kompresja i dekompresja pustych danych algorytmem Huffmana
def test_huffman_empty():
    assert huffman_compress(b"") == b""
    assert huffman_decompress(b"") == b""


# UT-37: Huffman dla pojedynczego bajtu oraz powtarzanego jednego bajtu
def test_huffman_single_and_repeated_byte():
    single = b"A"
    compressed_single = huffman_compress(single)
    assert huffman_decompress(compressed_single) == single

    repeated = b"A" * 1000
    compressed_repeated = huffman_compress(repeated)
    assert len(compressed_repeated) < len(repeated)
    assert huffman_decompress(compressed_repeated) == repeated


# UT-38: Huffman dla polskiego tekstu UTF-8 (zgodnosc i redukcja rozmiaru)
def test_huffman_polish_utf8_text():
    text = (
        "Algorytm Huffmana to klasyczna metoda bezstratnej kompresji danych, "
        "ktora przypisuje krotsze kody binarne czesciej wystepujacym znakom, "
        "a dluzsze kody znakom rzadszym. ZaĹĽĂłĹ‚Ä‡ gÄ™Ĺ›lÄ… jaĹşĹ„! "
        "Algorytm Huffmana to klasyczna metoda bezstratnej kompresji danych."
    )
    original = text.encode("utf-8")
    compressed = huffman_compress(original)

    assert len(compressed) < len(original)
    assert huffman_decompress(compressed) == original


# UT-39: Huffman dla wszystkich 256 wartosci bajtow i danych binarnych
def test_huffman_all_byte_values():
    all_bytes = bytes(range(256))
    compressed = huffman_compress(all_bytes)
    assert huffman_decompress(compressed) == all_bytes

    repeated_binary = bytes(range(256)) * 4 + b"\x00\xff\x7f\x80" * 50
    compressed_repeated = huffman_compress(repeated_binary)
    assert huffman_decompress(compressed_repeated) == repeated_binary


# UT-40: Wykrywanie uszkodzonego lub ucietego strumienia Huffmana
def test_huffman_corrupted_input():
    original = b"Ala ma kota, a kot ma Ale! " * 10
    compressed = huffman_compress(original)

    # Uciety strumien
    with pytest.raises(ValueError):
        huffman_decompress(compressed[:-1])

    # Ciag zerowych bitow nie moze wywolac RecursionError podczas odtwarzania drzewa
    malformed_zeros = b"\x0a" + b"\x00" * 128
    with pytest.raises(ValueError):
        huffman_decompress(malformed_zeros)


# UT-41: Kompresja i dekompresja pustych danych algorytmem LZW
def test_lzw_empty():
    assert lzw_compress(b"") == b""
    assert lzw_decompress(b"") == b""


# UT-42: LZW dla pojedynczego bajtu oraz przypadkow brzegowych KwKwK
def test_lzw_single_byte_and_kwkwk_patterns():
    for sample in (b"A", b"ABABABA", b"A" * 500, b"abababababab"):
        compressed = lzw_compress(sample)
        assert lzw_decompress(compressed) == sample


# UT-43: LZW dla polskiego tekstu UTF-8 (zgodnosc i redukcja rozmiaru)
def test_lzw_polish_utf8_text():
    text = (
        "Algorytm LZW to slownikowa metoda bezstratnej kompresji danych, "
        "ktora dynamicznie buduje slownik powtarzajacych sie sekwencji znakow. "
        "ZaĹĽĂłĹ‚Ä‡ gÄ™Ĺ›lÄ… jaĹşĹ„! "
        "Algorytm LZW to slownikowa metoda bezstratnej kompresji danych, "
        "ktora dynamicznie buduje slownik powtarzajacych sie sekwencji znakow."
    )
    original = text.encode("utf-8")
    compressed = lzw_compress(original)

    assert len(compressed) < len(original)
    assert lzw_decompress(compressed) == original


# UT-44: LZW dla wszystkich 256 wartosci bajtow
def test_lzw_all_byte_values():
    all_bytes = bytes(range(256))
    compressed = lzw_compress(all_bytes)
    assert lzw_decompress(compressed) == all_bytes


# UT-45: LZW dla duzych danych wymuszajacych zmiane szerokosci bitow (9..12) i resety slownika
def test_lzw_large_input_with_dictionary_resets():
    chunks = []
    state = 0x12345678
    for i in range(900):
        state = (1664525 * state + 1013904223) & 0xFFFFFFFF
        if i % 3 == 0:
            chunks.append(b"SARDINE-COMPRESSION-BLOCK-" + bytes([(state >> 16) & 0xFF]))
        else:
            chunks.append(
                bytes(
                    [
                        (state >> 0) & 0xFF,
                        (state >> 8) & 0xFF,
                        (state >> 16) & 0xFF,
                        (state >> 24) & 0xFF,
                        (i * 17) & 0xFF,
                        (i * 31) & 0xFF,
                    ]
                )
                * 4
            )
    large_payload = b"".join(chunks)
    assert len(large_payload) > 20000

    compressed = lzw_compress(large_payload)
    assert lzw_decompress(compressed) == large_payload


# UT-46: Wykrywanie uszkodzonego lub ucietego strumienia LZW
def test_lzw_corrupted_input():
    original = b"Powtarzalny tekst do testu uszkodzenia LZW. " * 10
    compressed = lzw_compress(original)

    with pytest.raises(ValueError):
        lzw_decompress(compressed[:-1])

    # Bledny kod w strumieniu (np. kod 300 przed wpisaniem go do slownika)
    corrupted = b"\x05\xff\xff\xff"
    with pytest.raises(ValueError):
        lzw_decompress(corrupted)


# UT-47: Rejestr algorytmow pakietu compression (none, huffman, lzw, huffman+lzw)
def test_registry_and_strategy_interface():
    assert SUPPORTED_ALGORITHMS == ("none", "huffman", "lzw", "huffman+lzw")

    sample = b"Test kompresji dla wszystkich zarejestrowanych algorytmow. " * 8

    expected_types = {
        "none": StoreCompressor,
        "HUFFMAN": HuffmanCompressor,
        " Lzw ": LZWCompressor,
        "Huffman+LZW": HuffmanLZWCompressor,
    }
    for name, expected_cls in expected_types.items():
        compressor = get_compressor(name)
        assert isinstance(compressor, Compressor)
        assert isinstance(compressor, expected_cls)

        compressed = compress(sample, name)
        assert isinstance(compressed, bytes)
        assert decompress(compressed, name) == sample


# UT-48: Nieznany algorytm kompresji rzuca ValueError
def test_unknown_algorithm_raises_value_error():
    with pytest.raises(ValueError):
        get_compressor("arithmetic")

    with pytest.raises(ValueError):
        compress(b"abc", "zlib")

    with pytest.raises(ValueError):
        decompress(b"abc", "")

    with pytest.raises(ValueError):
        get_compressor(None)


# UT-49: Niepoprawny typ danych wejsciowych rzuca TypeError
def test_invalid_input_type_raises_type_error():
    for algorithm in SUPPORTED_ALGORITHMS:
        for invalid in ("tekst", 123, ["a"]):
            with pytest.raises(TypeError):
                compress(invalid, algorithm)
            with pytest.raises(TypeError):
                decompress(invalid, algorithm)


# UT-50: Obsluga bytearray jako wejscia i zwracanie bytes
def test_bytearray_input_returns_bytes():
    raw = bytearray(b"Dane wejsciowe typu bytearray! " * 10)
    for algorithm in SUPPORTED_ALGORITHMS:
        compressed = compress(raw, algorithm)
        assert type(compressed) is bytes

        decompressed = decompress(bytearray(compressed), algorithm)
        assert type(decompressed) is bytes
        assert decompressed == bytes(raw)
