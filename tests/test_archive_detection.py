
import json

from xyz import is_archive


# UT-24: Rozpoznawanie poprawnego archiwum XYZ
def test_is_archive_valid(tmp_path):
    archive = tmp_path / "valid.xyz"

    metadata = [
        {"name": "test.txt", "size": 5, "offset": 0}
    ]

    header = json.dumps(metadata).encode("utf-8")
    content = b"Hello"

    archive.write_bytes(
        len(header).to_bytes(4, "big") + header + content
    )

    assert is_archive(str(archive)) is True


# UT-25: Odrzucanie niepoprawnego pliku jako archiwum
def test_is_archive_invalid(tmp_path):
    invalid_file = tmp_path / "invalid.xyz"
    invalid_file.write_bytes(b"This is not a valid XYZ archive")

    assert is_archive(str(invalid_file)) is False




