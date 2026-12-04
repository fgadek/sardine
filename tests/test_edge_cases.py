
import json

import pytest

from sardine import create_archive, extract_archive


def read_archive(archive_path):
    """Odczytuje naglowek i dane archiwum .sardine."""
    with open(archive_path, "rb") as f:
        header_length = int.from_bytes(f.read(4), "big")
        metadata = json.loads(f.read(header_length).decode("utf-8"))
        payload = f.read()

    return metadata, payload


# UT-09: Pakowanie pustego pliku
def test_empty_file(tmp_path):
    source = tmp_path / "empty.txt"
    source.write_bytes(b"")
    archive = tmp_path / "empty.xyz"

    create_archive([str(source)], str(archive))

    metadata, payload = read_archive(archive)

    assert metadata[0]["name"] == "empty.txt"
    assert metadata[0]["size"] == 0
    assert metadata[0]["offset"] == 0
    assert payload == b""


# UT-10: Zachowanie danych binarnych
def test_binary_file(tmp_path):
    data = bytes(range(256))
    source = tmp_path / "binary.bin"
    source.write_bytes(data)
    archive = tmp_path / "binary.xyz"

    create_archive([str(source)], str(archive))

    metadata, payload = read_archive(archive)

    assert metadata[0]["size"] == len(data)
    assert payload == data


# UT-11: Polskie znaki w nazwie pliku
def test_polish_filename(tmp_path):
    filename = "zaĹĽĂłĹ‚Ä‡_gÄ™Ĺ›lÄ…_jaĹşĹ„.txt"
    source = tmp_path / filename
    source.write_text("PrzykĹ‚adowy tekst", encoding="utf-8")
    archive = tmp_path / "polish.xyz"

    create_archive([str(source)], str(archive))

    metadata, _ = read_archive(archive)

    assert metadata[0]["name"] == filename


# UT-12: PrĂłba odczytu pustego archiwum
def test_empty_archive(tmp_path, capsys):
    archive = tmp_path / "invalid.xyz"
    archive.write_bytes(b"")

    with pytest.raises(SystemExit) as error:
        extract_archive(str(archive))

    assert error.value.code == 1
    assert "Invalid archive format" in capsys.readouterr().out
