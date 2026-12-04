
import json
import pytest

from sardine import create_archive, extract_archive


# UT-01: Brak plikĂłw wejĹ›ciowych
def test_no_input_files(tmp_path, capsys):
    output = tmp_path / "archive.xyz"

    with pytest.raises(SystemExit) as error:
        create_archive([], str(output))

    assert error.value.code == 1
    assert "No input files specified" in capsys.readouterr().out
    assert not output.exists()


# UT-02: NieistniejÄ…cy plik wejĹ›ciowy
def test_nonexistent_input_file(tmp_path, capsys):
    missing_file = tmp_path / "missing.txt"
    output = tmp_path / "archive.xyz"

    with pytest.raises(SystemExit) as error:
        create_archive([str(missing_file)], str(output))

    assert error.value.code == 1
    assert "does not exist" in capsys.readouterr().out
    assert not output.exists()


# UT-03: Poprawna obsĹ‚uga katalogu jako wejĹ›cia
def test_directory_as_input(tmp_path):
    directory = tmp_path / "folder"
    directory.mkdir()

    # Tworzymy plik wewnÄ…trz katalogu
    (directory / "test.txt").write_bytes(b"Hello")

    output = tmp_path / "archive.xyz"

    create_archive([str(directory)], str(output))

    # Sprawdzamy, czy archiwum zostaĹ‚o utworzone
    assert output.is_file()

    # Odczytujemy metadane archiwum
    with open(output, "rb") as f:
        header_length = int.from_bytes(f.read(4), "big")
        metadata = json.loads(f.read(header_length).decode("utf-8"))

    # Sprawdzamy poprawnoĹ›Ä‡ metadanych
    assert len(metadata) == 1
    assert metadata[0]["name"] == "folder/test.txt"
    assert metadata[0]["size"] == 5
    assert metadata[0]["offset"] == 0


# UT-04: NieistniejÄ…ce archiwum do rozpakowania
def test_nonexistent_archive(tmp_path, capsys):
    missing_archive = tmp_path / "missing.xyz"
    output_dir = tmp_path / "extracted"

    with pytest.raises(SystemExit) as error:
        extract_archive(str(missing_archive), str(output_dir))

    assert error.value.code == 1
    assert "does not exist or is not a file" in capsys.readouterr().out
    assert not output_dir.exists()


# UT-21: Proba nadpisania istniejacego archiwum
def test_archive_already_exists(tmp_path, capsys):
    input_file = tmp_path / "test.txt"
    input_file.write_bytes(b"Hello")

    output = tmp_path / "archive.xyz"
    output.write_bytes(b"Existing archive")

    with pytest.raises(SystemExit) as error:
        create_archive([str(input_file)], str(output))

    assert error.value.code == 1
    assert "already exists" in capsys.readouterr().out
    assert output.read_bytes() == b"Existing archive"


# UT-22: Archiwum z niepoprawnym naglowkiem JSON
def test_invalid_archive_header(tmp_path, capsys):
    archive = tmp_path / "invalid.xyz"

    invalid_header = b"not valid json"
    archive.write_bytes(
        len(invalid_header).to_bytes(4, "big") + invalid_header
    )

    with pytest.raises(SystemExit) as error:
        extract_archive(str(archive), str(tmp_path / "output"))

    assert error.value.code == 1
    assert "Invalid archive format" in capsys.readouterr().out


# UT-23: Archiwum krotsze niz 4 bajty
def test_archive_too_short(tmp_path, capsys):
    archive = tmp_path / "short.xyz"
    archive.write_bytes(b"\x00\x01")

    with pytest.raises(SystemExit) as error:
        extract_archive(str(archive), str(tmp_path / "output"))

    assert error.value.code == 1
    assert "Invalid archive format" in capsys.readouterr().out
