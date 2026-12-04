
from sardine_compression.bitstream import ByteBuffer, BitWriter, BitReader


def test_bitwriter_bitreader_roundtrip():
    """Zapisane bity powinny zostaÄ‡ odczytane w tej samej kolejnoĹ›ci."""
    buffer = ByteBuffer()
    writer = BitWriter(buffer)

    writer.write_bits(0b101, 3)
    writer.write_bits(0b1100, 4)
    writer.flush()

    data = buffer.to_bytes()

    reader = BitReader(data)
    assert reader.read_bits(3) == 0b101
    assert reader.read_bits(4) == 0b1100


def test_bytebuffer_expands_when_full():
    """Bufor powinien automatycznie zwiÄ™kszaÄ‡ pojemnoĹ›Ä‡ bez utraty danych."""
    buffer = ByteBuffer(capacity=16)

    for i in range(100):
        buffer.add(i)

    assert buffer.size == 100
    assert buffer.capacity >= 100
    assert buffer.to_bytes() == bytes(range(100))

def test_bitreader_rejects_read_past_end():
    """Odczyt poza koĹ„cem strumienia powinien zgĹ‚osiÄ‡ ValueError."""
    import pytest

    reader = BitReader(bytes([0b10101010]))

    assert reader.read_bits(8) == 0b10101010

    with pytest.raises(ValueError, match="Unexpected end of bit stream"):
        reader.read_bit()


import pytest
from sardine_compression.bitstream import write_vlq, read_vlq


@pytest.mark.parametrize(
    "value",
    [0, 1, 127, 128, 255, 16383, 16384, 1000000],
)
def test_vlq_roundtrip(value):
    """Liczba po zakodowaniu i odkodowaniu musi pozostaÄ‡ identyczna."""
    buffer = ByteBuffer()

    write_vlq(buffer, value)
    encoded = buffer.to_bytes()

    decoded, next_index = read_vlq(encoded, 0)

    assert decoded == value
    assert next_index == len(encoded)


def test_vlq_rejects_negative_number():
    """VLQ nie powinno pozwalaÄ‡ na kodowanie liczb ujemnych."""
    buffer = ByteBuffer()

    with pytest.raises(ValueError, match="non-negative"):
        write_vlq(buffer, -1)


def test_vlq_rejects_truncated_data():
    """Niekompletna liczba VLQ powinna zgĹ‚osiÄ‡ bĹ‚Ä…d."""
    # Bit 0x80 oznacza, ĹĽe powinien wystÄ…piÄ‡ kolejny bajt.
    corrupted_data = bytes([0x80])

    with pytest.raises(ValueError, match="Corrupted VLQ header"):
        read_vlq(corrupted_data, 0)


def test_vlq_rejects_overflow():
    """Zbyt dĹ‚uga liczba VLQ powinna zostaÄ‡ odrzucona."""
    corrupted_data = bytes([0x80] * 10)

    with pytest.raises(ValueError, match="VLQ header overflow"):
        read_vlq(corrupted_data, 0)


def test_bytebuffer_keeps_lowest_eight_bits():
    """Bufor zapisuje tylko 8 najmĹ‚odszych bitĂłw kaĹĽdej liczby."""
    buffer = ByteBuffer()

    buffer.add(0x123)
    buffer.add(0x1FF)
    buffer.add(0x100)

    assert buffer.to_bytes() == bytes([0x23, 0xFF, 0x00])


from sardine_compression.huffman import MinHeap, HuffmanNode


def test_minheap_extracts_smallest_frequency_first():
    """MinHeap powinien zwracaÄ‡ elementy od najmniejszej czÄ™stotliwoĹ›ci."""
    heap = MinHeap()

    heap.insert(HuffmanNode(10, 65, None, None, 0))
    heap.insert(HuffmanNode(3, 66, None, None, 1))
    heap.insert(HuffmanNode(7, 67, None, None, 2))
    heap.insert(HuffmanNode(1, 68, None, None, 3))

    frequencies = [
        heap.extract_min().frequency
        for _ in range(4)
    ]

    assert frequencies == [1, 3, 7, 10]
    assert heap.size == 0


def test_minheap_uses_order_when_frequencies_are_equal():
    """Przy jednakowej czÄ™stotliwoĹ›ci decyduje mniejsza wartoĹ›Ä‡ order."""
    heap = MinHeap()

    heap.insert(HuffmanNode(5, 65, None, None, 3))
    heap.insert(HuffmanNode(5, 66, None, None, 1))
    heap.insert(HuffmanNode(5, 67, None, None, 2))

    orders = [heap.extract_min().order for _ in range(3)]

    assert orders == [1, 2, 3]
    assert heap.size == 0


def test_minheap_rejects_extract_from_empty_heap():
    """Pobranie elementu z pustej kolejki powinno zgĹ‚osiÄ‡ IndexError."""
    heap = MinHeap()

    with pytest.raises(IndexError, match="Heap is empty"):
        heap.extract_min()


from sardine_compression.lzw import LZWCompressionDict, FIRST_FREE_CODE


def test_lzw_dictionary_add_and_find():
    """SĹ‚ownik LZW powinien zapisywaÄ‡ i odnajdywaÄ‡ nowe sekwencje."""
    dictionary = LZWCompressionDict()

    # Dodajemy sekwencjÄ™ AB: rodzic A (65), kolejny bajt B (66).
    code = dictionary.add(65, 66)

    assert code == FIRST_FREE_CODE
    assert dictionary.find(65, 66) == code

    # Sekwencja AC nie zostaĹ‚a jeszcze dodana.
    assert dictionary.find(65, 67) == -1

    # Nowy wpis otrzymuje kolejny kod.
    next_code = dictionary.add(65, 67)

    assert next_code == FIRST_FREE_CODE + 1
    assert dictionary.find(65, 67) == next_code

    # WczeĹ›niejszy wpis nadal istnieje.
    assert dictionary.find(65, 66) == code


def test_lzw_dictionary_reset():
    """Reset powinien usunÄ…Ä‡ dodane sekwencje i przywrĂłciÄ‡ poczÄ…tkowy kod."""
    dictionary = LZWCompressionDict()

    code_ab = dictionary.add(65, 66)
    code_ac = dictionary.add(65, 67)

    assert dictionary.find(65, 66) == code_ab
    assert dictionary.find(65, 67) == code_ac

    dictionary.reset()

    # Dodane sekwencje powinny zniknÄ…Ä‡.
    assert dictionary.find(65, 66) == -1
    assert dictionary.find(65, 67) == -1

    # Numeracja kodĂłw powinna zaczÄ…Ä‡ siÄ™ od poczÄ…tku.
    assert dictionary.next_code == FIRST_FREE_CODE

    # Po resecie moĹĽna ponownie dodawaÄ‡ sekwencje.
    new_code = dictionary.add(65, 68)

    assert new_code == FIRST_FREE_CODE
    assert dictionary.find(65, 68) == new_code


def test_lzw_dictionary_nested_sequences():
    """SĹ‚ownik LZW powinien obsĹ‚ugiwaÄ‡ sekwencje wielobajtowe."""
    dictionary = LZWCompressionDict()

    # Najpierw tworzymy sekwencjÄ™ AB.
    code_ab = dictionary.add(65, 66)

    # NastÄ™pnie ABC, wykorzystujÄ…c kod wczeĹ›niejszej sekwencji AB.
    code_abc = dictionary.add(code_ab, 67)

    assert code_abc == FIRST_FREE_CODE + 1
    assert dictionary.find(65, 66) == code_ab
    assert dictionary.find(code_ab, 67) == code_abc

    # ABC i ABD to rĂłĹĽne sekwencje.
    assert dictionary.find(code_ab, 68) == -1

    # Sprawdzamy, czy reset usuwa takĹĽe zagnieĹĽdĹĽone wpisy.
    dictionary.reset()

    assert dictionary.find(65, 66) == -1
    assert dictionary.find(code_ab, 67) == -1
    assert dictionary.next_code == FIRST_FREE_CODE
