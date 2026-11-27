
import io
from unittest.mock import patch

import pytest

from xyz import _extract_sard_stream



def test_extraction_rejects_path_traversal(tmp_path):
    """Archiwum nie może zapisywać plików poza katalogem docelowym."""
    destination = tmp_path / "bezpieczny_folder"
    outside_file = tmp_path / "poza_folderem.txt"

    malicious_entry = {
        "name": "../poza_folderem.txt",
        "size": 4,
        "compressed_size": 4,
        "compression": "none",
    }

    with patch("xyz._read_sard_header", return_value=[malicious_entry]):
        with patch(
            "xyz._read_and_verify_entry",
            return_value=("../poza_folderem.txt", False, b"TEST"),
        ):
            with pytest.raises(ValueError, match="Unsafe archive path"):
                _extract_sard_stream(
                    io.BytesIO(b""),
                    output_dir=str(destination),
                )

    # Sprawdzamy, że niebezpieczny plik nie został utworzony.
    assert not outside_file.exists()


@pytest.mark.parametrize(
    "filename",
    [
        "../sekret.txt",
        "../../sekret.txt",
        r"..\sekret.txt",
        r"C:\Windows\sekret.txt",
        r"C:sekret.txt",
        "/tmp/sekret.txt",
        r"\\server\share\sekret.txt",
    ],
)
def test_safe_extract_path_rejects_unsafe_names(tmp_path, filename):
    """Rozpakowywanie powinno odrzucać niebezpieczne ścieżki."""
    from xyz import _safe_extract_path

    destination = tmp_path / "bezpieczny_folder"

    with pytest.raises(ValueError, match="Unsafe archive path"):
        _safe_extract_path(str(destination), filename)


@pytest.mark.parametrize(
    "filename",
    [
        "test.txt",
        "podfolder/test.txt",
        "podfolder/glebiej/test.txt",
        "zażółć gęślą jaźń.txt",
        "folder z odstępami/plik.txt",
    ],
)
def test_safe_extract_path_accepts_valid_names(tmp_path, filename):
    """Poprawne ścieżki powinny pozostać wewnątrz katalogu docelowego."""
    from xyz import _safe_extract_path

    destination = tmp_path / "bezpieczny_folder"

    result = _safe_extract_path(str(destination), filename)

    # Rozwiązana ścieżka musi należeć do katalogu docelowego.
    assert result == str((destination / filename).resolve())
