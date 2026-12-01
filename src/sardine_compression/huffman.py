"""
Lossless Huffman compression implemented from scratch in Python.
Does not use built-in compression or helper shortcuts (such as heapq, Counter,
sorted, dict, len, range, or .append inside the core algorithm logic).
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


class HuffmanNode:
    """Single node of a Huffman tree (leaf has symbol 0..255, internal node -1)."""

    def __init__(self, frequency, symbol=-1, left=None, right=None, order=0):
        self.frequency = frequency
        self.symbol = symbol
        self.left = left
        self.right = right
        self.order = order


class MinHeap:
    """Custom binary min-heap priority queue for Huffman tree construction."""

    def __init__(self, capacity=512):
        self.items = [None] * capacity
        self.size = 0

    def _is_smaller(self, a, b):
        if a.frequency != b.frequency:
            return a.frequency < b.frequency
        return a.order < b.order

    def insert(self, node):
        """Inserts a node and restores the min-heap invariant."""
        self.items[self.size] = node
        self._sift_up(self.size)
        self.size += 1

    def extract_min(self):
        """Removes and returns the node with the smallest frequency/order."""
        if self.size == 0:
            raise IndexError("Heap is empty.")
        minimum = self.items[0]
        self.size -= 1
        if self.size > 0:
            self.items[0] = self.items[self.size]
            self.items[self.size] = None
            self._sift_down(0)
        else:
            self.items[0] = None
        return minimum

    def _sift_up(self, index):
        while index > 0:
            parent = (index - 1) >> 1
            if self._is_smaller(self.items[index], self.items[parent]):
                tmp = self.items[index]
                self.items[index] = self.items[parent]
                self.items[parent] = tmp
                index = parent
            else:
                break

    def _sift_down(self, index):
        while True:
            left = (index << 1) + 1
            right = left + 1
            smallest = index

            if left < self.size and self._is_smaller(
                self.items[left], self.items[smallest]
            ):
                smallest = left
            if right < self.size and self._is_smaller(
                self.items[right], self.items[smallest]
            ):
                smallest = right

            if smallest != index:
                tmp = self.items[index]
                self.items[index] = self.items[smallest]
                self.items[smallest] = tmp
                index = smallest
            else:
                break


def _build_huffman_tree(data):
    """Builds a deterministic Huffman tree from byte frequencies."""
    frequencies = [0] * 256
    for byte in data:
        frequencies[byte] += 1

    heap = MinHeap(512)
    order = 0
    byte = 0
    while byte < 256:
        if frequencies[byte] > 0:
            heap.insert(HuffmanNode(frequencies[byte], byte, None, None, order))
            order += 1
        byte += 1

    while heap.size > 1:
        left = heap.extract_min()
        right = heap.extract_min()
        total = left.frequency + right.frequency
        parent = HuffmanNode(total, -1, left, right, order)
        order += 1
        heap.insert(parent)

    return heap.extract_min()


def _generate_codes(root):
    """Generates bit code and bit length lookup tables without dictionaries."""
    code_bits = [0] * 256
    code_lengths = [0] * 256

    if root.symbol != -1:
        code_bits[root.symbol] = 0
        code_lengths[root.symbol] = 1
        return code_bits, code_lengths

    # Iterative DFS with manual stacks (at most 511 nodes in a 256-leaf tree)
    stack_nodes = [None] * 512
    stack_codes = [0] * 512
    stack_lengths = [0] * 512

    stack_nodes[0] = root
    stack_codes[0] = 0
    stack_lengths[0] = 0
    top = 1

    while top > 0:
        top -= 1
        node = stack_nodes[top]
        code = stack_codes[top]
        length = stack_lengths[top]

        if node.symbol != -1:
            code_bits[node.symbol] = code
            code_lengths[node.symbol] = length
        else:
            stack_nodes[top] = node.right
            stack_codes[top] = (code << 1) | 1
            stack_lengths[top] = length + 1
            top += 1

            stack_nodes[top] = node.left
            stack_codes[top] = code << 1
            stack_lengths[top] = length + 1
            top += 1

    return code_bits, code_lengths


def _serialize_tree(root, writer):
    """Serializes the Huffman tree in pre-order to the bit stream."""
    stack = [None] * 512
    stack[0] = root
    top = 1

    while top > 0:
        top -= 1
        node = stack[top]
        if node.symbol != -1:
            writer.write_bit(1)
            writer.write_bits(node.symbol, 8)
        else:
            writer.write_bit(0)
            stack[top] = node.right
            top += 1
            stack[top] = node.left
            top += 1


def _deserialize_tree(reader):
    """Iteratively reconstructs a Huffman tree from a pre-order bit stream."""
    marker = reader.read_bit()
    if marker == 1:
        symbol = reader.read_bits(8)
        return HuffmanNode(0, symbol, None, None, 0)

    root = HuffmanNode(0, -1, None, None, 0)
    internal_count = 1
    stack_nodes = [None] * 512
    stack_side = [0] * 512

    # Push right (1) first, then left (0), so left child is populated first
    stack_nodes[0] = root
    stack_side[0] = 1
    stack_nodes[1] = root
    stack_side[1] = 0
    top = 2

    while top > 0:
        top -= 1
        parent = stack_nodes[top]
        side = stack_side[top]

        marker = reader.read_bit()
        if marker == 1:
            symbol = reader.read_bits(8)
            node = HuffmanNode(0, symbol, None, None, 0)
        else:
            internal_count += 1
            if internal_count > 255:
                raise ValueError(
                    "Corrupted Huffman tree: too many internal nodes."
                )
            node = HuffmanNode(0, -1, None, None, 0)

        if side == 0:
            parent.left = node
        else:
            parent.right = node

        if marker == 0:
            stack_nodes[top] = node
            stack_side[top] = 1
            top += 1
            stack_nodes[top] = node
            stack_side[top] = 0
            top += 1

    return root


class HuffmanCompressor(Compressor):
    """Lossless compressor using canonical static Huffman coding per payload."""

    name: str = "huffman"

    def compress(self, data: bytes) -> bytes:
        self._validate_bytes(data)

        size = seq_len(data)
        if size == 0:
            return b""

        root = _build_huffman_tree(data)
        code_bits, code_lengths = _generate_codes(root)

        buffer = ByteBuffer()
        write_vlq(buffer, size)

        writer = BitWriter(buffer)
        _serialize_tree(root, writer)

        # Only emit payload bits when there are at least two distinct byte symbols
        if root.symbol == -1:
            i = 0
            while i < size:
                byte = data[i]
                writer.write_bits(code_bits[byte], code_lengths[byte])
                i += 1

        writer.flush()
        return buffer.to_bytes()

    def decompress(self, data: bytes) -> bytes:
        self._validate_bytes(data)

        if seq_len(data) == 0:
            return b""

        original_size, index = read_vlq(data, 0)
        reader = BitReader(data, index)
        root = _deserialize_tree(reader)

        # Cap initial allocation so malformed VLQ lengths cannot trigger MemoryError
        initial_capacity = original_size if original_size < 65536 else 65536
        result = ByteBuffer(initial_capacity)

        if root.symbol != -1:
            i = 0
            while i < original_size:
                result.add(root.symbol)
                i += 1
            return result.to_bytes()

        i = 0
        while i < original_size:
            node = root
            while node.symbol == -1:
                bit = reader.read_bit()
                if bit == 0:
                    node = node.left
                else:
                    node = node.right
            result.add(node.symbol)
            i += 1

        return result.to_bytes()


_COMPRESSOR = HuffmanCompressor()


def compress(data: bytes) -> bytes:
    """Compresses `data` using the Huffman algorithm."""
    return _COMPRESSOR.compress(data)


def decompress(data: bytes) -> bytes:
    """Decompresses `data` produced by Huffman compression."""
    return _COMPRESSOR.decompress(data)
