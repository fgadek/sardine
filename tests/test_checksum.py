
import hashlib
import json

import pytest

from sardine import create_archive, extract_archive


# UT-31: Zapis poprawnej sumy SHA256 w metadanych
def test_sha256_in_metadata(tmp_path):
    input_file = tmp_path / "test.txt"
    input_file.write_bytes(b"Hello")

    archive = tmp_path / "archive.xyz"
    create_archive([str(input_file)], str(archive))

    with open(archive, "rb") as f:
        header_length = int.from_bytes(f.read(4), "big")
        metadata = json.loads(f.read(header_length).decode("utf-8"))

    expected_sha256 = hashlib.sha256(b"Hello").hexdigest()

    assert len(metadata) == 1
    assert metadata[0]["sha256"] == expected_sha256


# UT-32: Poprawna weryfikacja SHA256 podczas rozpakowywania
def test_sha256_valid_extraction(tmp_path):
    input_file = tmp_path / "test.txt"
    input_file.write_bytes(b"Hello")

    archive = tmp_path / "archive.xyz"
    output_dir = tmp_path / "extracted"

    create_archive([str(input_file)], str(archive))
    extract_archive(str(archive), str(output_dir))

    extracted_file = output_dir / "test.txt"

    assert extracted_file.is_file()
    assert extracted_file.read_bytes() == b"Hello"


# UT-33: Wykrywanie zmodyfikowanych danych pliku
def test_sha256_corrupted_data(tmp_path, capsys):
    input_file = tmp_path / "test.txt"
    input_file.write_bytes(b"Hello")

    archive = tmp_path / "archive.xyz"
    output_dir = tmp_path / "extracted"

    create_archive([str(input_file)], str(archive))

    # Odczytujemy archiwum i lokalizujemy dane pliku
    archive_bytes = bytearray(archive.read_bytes())
    header_length = int.from_bytes(archive_bytes[:4], "big")
    payload_start = 4 + header_length

    # Zmieniamy jeden bajt danych bez zmiany rozmiaru pliku
    archive_bytes[payload_start] ^= 0xFF
    archive.write_bytes(archive_bytes)

    with pytest.raises(SystemExit) as error:
        extract_archive(str(archive), str(output_dir))

    assert error.value.code == 1
    assert "Checksum mismatch" in capsys.readouterr().out
    assert not (output_dir / "test.txt").exists()


# UT-34: Wykrywanie niekompletnych danych pliku
def test_sha256_truncated_data(tmp_path, capsys):
    input_file = tmp_path / "test.txt"
    input_file.write_bytes(b"Hello")

    archive = tmp_path / "archive.xyz"
    output_dir = tmp_path / "extracted"

    create_archive([str(input_file)], str(archive))

    # Usuwamy ostatni bajt danych archiwum
    archive.write_bytes(archive.read_bytes()[:-1])

    with pytest.raises(SystemExit) as error:
        extract_archive(str(archive), str(output_dir))

    assert error.value.code == 1
    assert "Incomplete data" in capsys.readouterr().out
    assert not (output_dir / "test.txt").exists()


# UT-35: Zgodnosc ze starszym archiwum bez SHA256
def test_extract_legacy_archive_without_sha256(tmp_path):
    archive = tmp_path / "legacy.xyz"
    output_dir = tmp_path / "extracted"

    metadata = [
        {
            "name": "test.txt",
            "size": 5,
            "offset": 0
        }
    ]

    header = json.dumps(metadata).encode("utf-8")

    archive.write_bytes(
        len(header).to_bytes(4, "big") + header + b"Hello"
    )

    extract_archive(str(archive), str(output_dir))

    assert (output_dir / "test.txt").read_bytes() == b"Hello"
