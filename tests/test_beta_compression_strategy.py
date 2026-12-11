"""Testy kontraktu silnika kompresji i mozliwosci rozszerzenia rejestru."""

import random

import pytest
import sardine_compression as compression_module
from sardine_compression import Compressor, compress, decompress, get_compressor


SAMPLES = [
    pytest.param(b"", id="empty"),
    pytest.param(bytes(range(256)), id="all-byte-values"),
    pytest.param(b"A\x00B\xff" * 128, id="binary-pattern"),
    pytest.param(random.Random(2026).randbytes(1024), id="random-seeded"),
]


@pytest.mark.parametrize("algorithm", ["none", "huffman", "lzw", "huffman+lzw"])
@pytest.mark.parametrize("payload", SAMPLES)
def test_compression_is_lossless_and_deterministic(algorithm, payload):
    """Identyczne dane daja identyczny wynik i mozna je odzyskac."""
    first = compress(payload, algorithm)
    second = compress(payload, algorithm)

    assert isinstance(first, bytes)
    assert first == second
    assert decompress(first, algorithm) == payload


@pytest.mark.parametrize("algorithm", ["none", "huffman", "lzw", "huffman+lzw"])
def test_compression_does_not_modify_mutable_input(algorithm):
    """Kompresja nie moze zmieniac przekazanego bytearray."""
    original = bytearray(b"DANE\x00\xff" * 40)
    snapshot = bytes(original)

    encoded = compress(original, algorithm)

    assert original == snapshot
    assert decompress(encoded, algorithm) == snapshot


class ReverseTestCompressor(Compressor):
    """Minimalny algorytm testowy (nie jest to plugin uzytkownika)."""

    name = "test-reverse"

    def compress(self, data: bytes) -> bytes:
        self._validate_bytes(data)
        return bytes(data)[::-1]

    def decompress(self, data: bytes) -> bytes:
        self._validate_bytes(data)
        return bytes(data)[::-1]


@pytest.mark.parametrize("payload", [b"", b"12345", b"\x00\xff\x01"])
def test_temporary_custom_algorithm_works_in_registry(monkeypatch, payload):
    """Wlasna klasa dziala po recznym zarejestrowaniu w istniejacym rejestrze."""
    monkeypatch.setitem(compression_module._REGISTRY, "test-reverse", ReverseTestCompressor)

    compressed = compress(payload, "test-reverse")

    assert compressed == payload[::-1]
    assert decompress(compressed, "test-reverse") == payload


def test_registry_returns_independent_compressor_objects():
    """Kazde pobranie z rejestru tworzy osobny obiekt kompresora."""
    first = get_compressor("huffman")
    second = get_compressor("huffman")

    assert first is not second
    assert type(first) is type(second)


def test_algorithm_name_is_normalized():
    """Wyszukanie algorytmu toleruje biale znaki i wielkosc liter."""
    assert type(get_compressor("  LZW  ")) is type(get_compressor("lzw"))
