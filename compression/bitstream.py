"""
From-scratch byte buffer, MSB-first bit stream, and VLQ integer primitives
without external imports or built-in container helpers.
"""


def seq_len(sequence) -> int:
    """Computes the length of a sequence without calling built-in len()."""
    count = 0
    for _ in sequence:
        count += 1
    return count


class ByteBuffer:
    """Dynamic byte buffer without using .append() or .extend()."""

    def __init__(self, capacity=256):
        if capacity < 16:
            capacity = 16
        self.data = bytearray(capacity)
        self.capacity = capacity
        self.size = 0

    def add(self, byte):
        """Appends a single byte (low 8 bits), doubling capacity when full."""
        if self.size == self.capacity:
            new_capacity = self.capacity * 2
            new_data = bytearray(new_capacity)
            i = 0
            while i < self.size:
                new_data[i] = self.data[i]
                i += 1
            self.data = new_data
            self.capacity = new_capacity
        self.data[self.size] = byte & 0xFF
        self.size += 1

    def to_bytes(self):
        """Returns an immutable bytes copy of the written buffer contents."""
        result = bytearray(self.size)
        i = 0
        while i < self.size:
            result[i] = self.data[i]
            i += 1
        return bytes(result)


class BitWriter:
    """Packs individual bits and bit fields into a ByteBuffer (MSB-first)."""

    def __init__(self, buffer):
        self.buffer = buffer
        self.current_byte = 0
        self.bit_count = 0

    def write_bit(self, bit):
        """Writes a single bit (0 or 1) to the stream."""
        self.current_byte = (self.current_byte << 1) | (bit & 1)
        self.bit_count += 1
        if self.bit_count == 8:
            self.buffer.add(self.current_byte)
            self.current_byte = 0
            self.bit_count = 0

    def write_bits(self, value, count):
        """Writes the lowest `count` bits of `value` in MSB-first order."""
        i = count - 1
        while i >= 0:
            self.write_bit((value >> i) & 1)
            i -= 1

    def flush(self):
        """Pads any remaining partial byte with zero bits and flushes it."""
        if self.bit_count > 0:
            self.current_byte = self.current_byte << (8 - self.bit_count)
            self.buffer.add(self.current_byte)
            self.current_byte = 0
            self.bit_count = 0


class BitReader:
    """Reads individual bits and bit fields from a byte sequence (MSB-first)."""

    def __init__(self, data, start_index=0):
        self.data = data
        self.data_len = seq_len(data)
        self.byte_index = start_index
        self.current_byte = 0
        self.remaining_bits = 0

    def read_bit(self):
        """Reads and returns the next bit (0 or 1) from the stream."""
        if self.remaining_bits == 0:
            if self.byte_index >= self.data_len:
                raise ValueError("Unexpected end of bit stream.")
            self.current_byte = self.data[self.byte_index]
            self.byte_index += 1
            self.remaining_bits = 8
        self.remaining_bits -= 1
        return (self.current_byte >> self.remaining_bits) & 1

    def read_bits(self, count):
        """Reads `count` bits in MSB-first order and returns them as an int."""
        value = 0
        i = 0
        while i < count:
            value = (value << 1) | self.read_bit()
            i += 1
        return value


def write_vlq(buffer, value):
    """Encodes a non-negative integer in variable-length quantity (base-128) format."""
    if value < 0:
        raise ValueError("VLQ value must be non-negative.")
    while True:
        byte = value & 0x7F
        value = value >> 7
        if value > 0:
            buffer.add(byte | 0x80)
        else:
            buffer.add(byte)
            break


def read_vlq(data, index):
    """Decodes a base-128 VLQ integer starting at `index`. Returns (value, new_index)."""
    value = 0
    shift = 0
    size = seq_len(data)
    while True:
        if index >= size:
            raise ValueError("Corrupted VLQ header.")
        byte = data[index]
        index += 1
        value = value | ((byte & 0x7F) << shift)
        if (byte & 0x80) == 0:
            return value, index
        shift += 7
        if shift > 63:
            raise ValueError("VLQ header overflow.")
