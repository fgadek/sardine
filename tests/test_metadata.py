
import json
import hashlib
from sardine import create_archive
from sardine import list_archive, print_metadata


def read_archive_header(archive_path):
    """Odczytuje metadane z naglowka archiwum .sardine."""
    with open(archive_path, "rb") as archive:
        length_bytes = archive.read(4)
        header_length = int.from_bytes(length_bytes, "big")
        header_bytes = archive.read(header_length)

    return header_length, header_bytes, json.loads(header_bytes)



# UT-09: Poprawna nazwa pliku w metadanych
def test_filename_in_metadata(tmp_path):
    input_file = tmp_path / "example.txt"
    input_file.write_text("Hello", encoding="utf-8")
    archive = tmp_path / "test.xyz"

    create_archive([str(input_file)], str(archive))

    _, _, metadata = read_archive_header(archive)

    assert len(metadata) == 1
    assert metadata[0]["name"] == "example.txt"
    assert metadata[0]["size"] == 5
    assert metadata[0]["offset"] == 0
    assert metadata[0]["sha256"] == hashlib.sha256(b"Hello").hexdigest()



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


# UT-26: Wyswietlanie listy plikow w archiwum
def test_list_archive(tmp_path, capsys):
    input_file = tmp_path / "test.txt"
    input_file.write_bytes(b"Hello")

    archive = tmp_path / "archive.xyz"
    create_archive([str(input_file)], str(archive))

    list_archive(str(archive))

    output = capsys.readouterr().out

    assert "test.txt" in output
    assert "Size:" not in output
    assert "Offset:" not in output


# UT-27: Wyswietlanie metadanych archiwum
def test_print_metadata(tmp_path, capsys):
    input_file = tmp_path / "test.txt"
    input_file.write_bytes(b"Hello")

    archive = tmp_path / "archive.xyz"
    create_archive([str(input_file)], str(archive))

    print_metadata(str(archive))

    output = capsys.readouterr().out

    assert "test.txt" in output
    assert '"size": 5' in output
    assert '"offset": 0' in output


# UT-28: Poprawne offsety dla wielu plikow
def test_multiple_files_offsets(tmp_path):
    file_a = tmp_path / "a.txt"
    file_b = tmp_path / "b.txt"
    file_c = tmp_path / "c.txt"

    file_a.write_bytes(b"ABC")
    file_b.write_bytes(b"12345")
    file_c.write_bytes(b"XY")

    archive = tmp_path / "archive.xyz"

    create_archive(
        [str(file_a), str(file_b), str(file_c)],
        str(archive)
    )

    with open(archive, "rb") as f:
        header_length = int.from_bytes(f.read(4), "big")
        metadata = json.loads(f.read(header_length).decode("utf-8"))

    assert len(metadata) == 3

    assert metadata[0]["name"] == "a.txt"
    assert metadata[0]["size"] == 3
    assert metadata[0]["offset"] == 0

    assert metadata[1]["name"] == "b.txt"
    assert metadata[1]["size"] == 5
    assert metadata[1]["offset"] == 3

    assert metadata[2]["name"] == "c.txt"
    assert metadata[2]["size"] == 2
    assert metadata[2]["offset"] == 8
