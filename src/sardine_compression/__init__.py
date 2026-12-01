"""
Lossless compression package providing a unified Strategy interface and registry
for supported algorithms (none, huffman, lzw, huffman+lzw).
"""

from .base import Compressor, StoreCompressor
from .combined import HuffmanLZWCompressor
from .huffman import HuffmanCompressor
from .lzw import LZWCompressor

SUPPORTED_ALGORITHMS = ("none", "huffman", "lzw", "huffman+lzw")

_REGISTRY = {
    "none": StoreCompressor,
    "huffman": HuffmanCompressor,
    "lzw": LZWCompressor,
    "huffman+lzw": HuffmanLZWCompressor,
}


def get_compressor(algorithm: str) -> Compressor:
    """Returns a Compressor instance for the requested algorithm name."""
    if not isinstance(algorithm, str):
        raise ValueError(
            f"Unsupported compression algorithm: '{algorithm}'. "
            f"Supported: {', '.join(SUPPORTED_ALGORITHMS)}"
        )

    normalized = algorithm.strip().lower()
    compressor_cls = _REGISTRY.get(normalized)
    if compressor_cls is None:
        raise ValueError(
            f"Unsupported compression algorithm: '{algorithm}'. "
            f"Supported: {', '.join(SUPPORTED_ALGORITHMS)}"
        )
    return compressor_cls()


def compress(data: bytes, algorithm: str) -> bytes:
    """Compresses `data` with the specified algorithm."""
    return get_compressor(algorithm).compress(data)


def decompress(data: bytes, algorithm: str) -> bytes:
    """Decompresses `data` with the specified algorithm."""
    return get_compressor(algorithm).decompress(data)


__all__ = [
    "Compressor",
    "StoreCompressor",
    "HuffmanCompressor",
    "LZWCompressor",
    "HuffmanLZWCompressor",
    "SUPPORTED_ALGORITHMS",
    "get_compressor",
    "compress",
    "decompress",
]
