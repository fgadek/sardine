
"""Testy bezpieczenstwa rozpakowywania archiwow SARD.INE."""

import json
from pathlib import Path

import pytest

from sardine import _safe_extract_path, extract_archive


def test_extraction_rejects_path_traversal(tmp_path):
    """Zlosliwe archiwum nie moze zapisac pliku poza folderem docelowym."""
    destination = tmp_path / "bezpieczny_folder"
    outside_file = tmp_path / "poza_folderem.txt"
    archive = tmp_path / "zlosliwe.sard"

    payload = b"TEST"
    metadata = [
        {
            "name": "../poza_folderem.txt",
            "size": len(payload),
            "offset": 0,
        }
    ]

    header = json.dumps(metadata).encode("utf-8")
    archive.write_bytes(
        len(header).to_bytes(4, byteorder="big") + header + payload
    )

    with pytest.raises(ValueError, match="Unsafe archive path"):
        extract_archive(str(archive), str(destination))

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
    """Niebezpieczne sciezki musza zostac odrzucone."""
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
        "folder z odstepami/plik.txt",
    ],
)
def test_safe_extract_path_accepts_valid_names(tmp_path, filename):
    """Zwykle pliki powinny byc zapisywane wewnatrz folderu."""
    destination = tmp_path / "bezpieczny_folder"

    result = Path(_safe_extract_path(str(destination), filename))
    expected = destination.joinpath(*filename.split("/"))

    assert result == expected.resolve()
    assert result.is_relative_to(destination.resolve())
