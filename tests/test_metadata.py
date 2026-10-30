
import json

from xyz import create_archive


def read_archive_header(archive_path):
    """Odczytuje metadane z naglowka archiwum .xyz."""
    with open(archive_path, "rb") as archive:
        length_bytes = archive.read(4)
        header_length = int.from_bytes(length_bytes, "big")
        header_bytes = archive.read(header_length)

    return header_length, header_bytes, json.loads(header_bytes)


# UT-05: Poprawna struktura metadanych pojedynczego pliku
def test_filename_in_metadata(tmp_path):
    input_file = tmp_path / "example.txt"
    input_file.write_text("Hello", encoding="utf-8")
    archive = tmp_path / "test.xyz"

    create_archive([str(input_file)], str(archive))

    _, _, metadata = read_archive_header(archive)

    assert metadata == [
        {
            "name": "example.txt",
            "size": 5,
            "offset": 0,
        }
    ]


# UT-06: Poprawny rozmiar pliku w metadanych
def test_file_size_in_metadata(tmp_path):
    input_file = tmp_path / "data.bin"
    input_file.write_bytes(b"\x00\x01\x02\xff")
    archive = tmp_path / "test.xyz"

    create_archive([str(input_file)], str(archive))

    _, _, metadata = read_archive_header(archive)

    assert metadata[0]["size"] == 4


# UT-07: Poprawne offsety dla wielu plikow
def test_offsets_in_metadata(tmp_path):
    file_a = tmp_path / "a.txt"
    file_b = tmp_path / "b.txt"
    file_c = tmp_path / "c.txt"

    file_a.write_bytes(b"ABC")
    file_b.write_bytes(b"12345")
    file_c.write_bytes(b"XY")

    archive = tmp_path / "test.xyz"

    create_archive(
        [str(file_a), str(file_b), str(file_c)],
        str(archive),
    )

    _, _, metadata = read_archive_header(archive)

    assert [item["offset"] for item in metadata] == [0, 3, 8]


# UT-08: Poprawna dlugosc naglowka JSON
def test_header_length(tmp_path):
    input_file = tmp_path / "sample.txt"
    input_file.write_bytes(b"Test")
    archive = tmp_path / "test.xyz"

    create_archive([str(input_file)], str(archive))

    header_length, header_bytes, metadata = read_archive_header(archive)

    assert header_length == len(header_bytes)
    assert len(metadata) == 1

    with open(archive, "rb") as file:
        assert file.read(4) == len(header_bytes).to_bytes(4, "big")
