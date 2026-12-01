from abc import ABC, abstractmethod


class Compressor(ABC):
    """Abstract base class for lossless data compression algorithms."""

    name: str = ""

    @staticmethod
    def _validate_bytes(data: bytes) -> None:
        """Ensures input payload is a bytes-like binary buffer (bytes or bytearray)."""
        if not isinstance(data, (bytes, bytearray)):
            raise TypeError(
                f"Expected bytes or bytearray, got {type(data).__name__}."
            )

    @abstractmethod
    def compress(self, data: bytes) -> bytes:
        """Compresses raw bytes and returns the compressed byte stream."""

    @abstractmethod
    def decompress(self, data: bytes) -> bytes:
        """Decompresses a compressed byte stream and returns the original bytes."""


class StoreCompressor(Compressor):
    """Pass-through compressor that stores data without compression."""

    name: str = "none"

    def compress(self, data: bytes) -> bytes:
        self._validate_bytes(data)
        return bytes(data)

    def decompress(self, data: bytes) -> bytes:
        self._validate_bytes(data)
        return bytes(data)
