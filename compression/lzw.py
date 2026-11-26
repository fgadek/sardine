"""
Lossless LZW (Lempel-Ziv-Welch) compression implemented from scratch in Python.
Uses a custom parallel-array Trie in compression and prefix tables in
decompression, with variable code widths (9..12 bits) and automatic dictionary reset.
"""

from .base import Compressor
from .bitstream import (
    BitReader,
    BitWriter,
    ByteBuffer,
    read_vlq,
    seq_len,
    write_vlq,
)

CLEAR_CODE = 256
FIRST_FREE_CODE = 257
MIN_BITS = 9
MAX_BITS = 12
MAX_DICT_SIZE = 1 << MAX_BITS  # 4096


class LZWCompressionDict:
    """
    LZW prefix Trie backed by parallel arrays (first_child / next_sibling),
    avoiding built-in dict lookups inside the compression loop.
    """

    def __init__(self, max_size=MAX_DICT_SIZE):
        self.max_size = max_size
        self.first_child = [-1] * max_size
        self.next_sibling = [-1] * max_size
        self.node_byte = [0] * max_size
        self.next_code = FIRST_FREE_CODE

        byte = 0
        while byte < 256:
            self.node_byte[byte] = byte
            byte += 1

    def reset(self):
        """Clears all multi-byte entries while preserving single-byte codes 0..255."""
        i = 0
        while i < self.next_code:
            self.first_child[i] = -1
            self.next_sibling[i] = -1
            i += 1
        self.next_code = FIRST_FREE_CODE

    def find(self, parent_code, byte):
        """Finds the child code for `(parent_code, byte)`, or returns -1."""
        child = self.first_child[parent_code]
        while child != -1:
            if self.node_byte[child] == byte:
                return child
            child = self.next_sibling[child]
        return -1

    def add(self, parent_code, byte):
        """Inserts `(parent_code, byte)` into the Trie and returns its new code."""
        new_code = self.next_code
        self.node_byte[new_code] = byte
        self.first_child[new_code] = -1
        self.next_sibling[new_code] = self.first_child[parent_code]
        self.first_child[parent_code] = new_code
        self.next_code += 1
        return new_code


class LZWCompressor(Compressor):
    """Lossless compressor using variable-width (9..12-bit) LZW coding."""

    name: str = "lzw"

    def compress(self, data: bytes) -> bytes:
        self._validate_bytes(data)

        size = seq_len(data)
        if size == 0:
            return b""

        buffer = ByteBuffer()
        write_vlq(buffer, size)

        writer = BitWriter(buffer)
        dictionary = LZWCompressionDict(MAX_DICT_SIZE)
        bit_width = MIN_BITS
        limit = 1 << bit_width

        current_code = data[0]
        i = 1
        while i < size:
            byte = data[i]
            found = dictionary.find(current_code, byte)
            if found != -1:
                current_code = found
            else:
                writer.write_bits(current_code, bit_width)
                if dictionary.next_code < MAX_DICT_SIZE:
                    dictionary.add(current_code, byte)
                    if dictionary.next_code > limit and bit_width < MAX_BITS:
                        bit_width += 1
                        limit = limit << 1
                else:
                    writer.write_bits(CLEAR_CODE, bit_width)
                    dictionary.reset()
                    bit_width = MIN_BITS
                    limit = 1 << bit_width
                current_code = byte
            i += 1

        writer.write_bits(current_code, bit_width)
        writer.flush()
        return buffer.to_bytes()

    def decompress(self, data: bytes) -> bytes:
        self._validate_bytes(data)

        if seq_len(data) == 0:
            return b""

        original_size, index = read_vlq(data, 0)
        reader = BitReader(data, index)

        # Cap initial allocation so malformed VLQ lengths cannot trigger MemoryError
        initial_capacity = original_size if original_size < 65536 else 65536
        result = ByteBuffer(initial_capacity)

        prefix = [-1] * MAX_DICT_SIZE
        char = [0] * MAX_DICT_SIZE
        stack = [0] * MAX_DICT_SIZE

        byte = 0
        while byte < 256:
            char[byte] = byte
            byte += 1

        next_code = FIRST_FREE_CODE
        bit_width = MIN_BITS
        limit = 1 << bit_width
        prev_code = -1
        prev_first_byte = 0

        while result.size < original_size:
            code = reader.read_bits(bit_width)

            if code == CLEAR_CODE:
                next_code = FIRST_FREE_CODE
                bit_width = MIN_BITS
                limit = 1 << bit_width
                prev_code = -1
                continue

            if code < next_code:
                stack_len = 0
                k = code
            elif code == next_code and prev_code != -1:
                # LZW special case (KwKwK): reconstruct entry before inserting it
                stack[0] = prev_first_byte
                stack_len = 1
                k = prev_code
            else:
                raise ValueError("Corrupted LZW data stream.")

            while k != -1:
                stack[stack_len] = char[k]
                stack_len += 1
                k = prefix[k]
            first_byte = stack[stack_len - 1]

            j = stack_len - 1
            while j >= 0:
                result.add(stack[j])
                j -= 1

            if prev_code != -1 and next_code < MAX_DICT_SIZE:
                prefix[next_code] = prev_code
                char[next_code] = first_byte
                next_code += 1
                if next_code == limit and bit_width < MAX_BITS:
                    bit_width += 1
                    limit = limit << 1

            prev_code = code
            prev_first_byte = first_byte

        if result.size != original_size:
            raise ValueError("Corrupted LZW data stream: output size mismatch.")

        return result.to_bytes()


_COMPRESSOR = LZWCompressor()


def compress(data: bytes) -> bytes:
    """Compresses `data` using the LZW algorithm."""
    return _COMPRESSOR.compress(data)


def decompress(data: bytes) -> bytes:
    """Decompresses `data` produced by LZW compression."""
    return _COMPRESSOR.decompress(data)
