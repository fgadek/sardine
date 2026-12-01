"""
Combined two-stage lossless compression (LZW followed by Huffman).

During compression, LZW first removes sequential/dictionary redundancy and
Huffman then removes statistical redundancy from the LZW output stream — the
same pipeline order as DEFLATE (dictionary stage first, entropy coding second).
Decompression reverses the stages: Huffman first, then LZW.
"""

from .base import Compressor
from .huffman import HuffmanCompressor
from .lzw import LZWCompressor


class HuffmanLZWCompressor(Compressor):
    """Two-stage pipeline: LZW (sequence redundancy) followed by Huffman (statistical redundancy of LZW output)."""

    name: str = "huffman+lzw"

    def __init__(self):
        self._lzw = LZWCompressor()
        self._huffman = HuffmanCompressor()

    def compress(self, data: bytes) -> bytes:
        """Compresses raw bytes with LZW and then Huffman coding."""
        self._validate_bytes(data)
        if not data:
            return b""
        return self._huffman.compress(self._lzw.compress(data))

    def decompress(self, data: bytes) -> bytes:
        """Decompresses Huffman+LZW payload by running Huffman then LZW decoding."""
        self._validate_bytes(data)
        if not data:
            return b""
        return self._lzw.decompress(self._huffman.decompress(data))
