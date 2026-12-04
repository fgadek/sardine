
"""Testy funkcji pomocniczych GUI SARD.INE beta 0.1."""

from pathlib import Path

import pytest

from sardine_GUI import ArchiveWindow, format_size


@pytest.mark.parametrize(
    "size, expected",
    [
        (0, "0 B"),
        (1, "1 B"),
        (512, "512 B"),
        (1023, "1023 B"),
        (1024, "1.0 KB"),
        (1536, "1.5 KB"),
        (1048576, "1.0 MB"),
        (1073741824, "1.0 GB"),
    ],
)
def test_format_size(size, expected):
    """GUI powinno poprawnie formatować rozmiary plików."""
    assert format_size(size) == expected


@pytest.mark.parametrize(
    "filename, expected",
    [
        ("plik.sard", ".sard"),
        ("plik.ine", None),
        ("plik.sard.ine", ".sard.ine"),
        ("plik.xyz", None),
        ("plik.SARD.INE", ".sard.ine"),
        ("plik.SARD", ".sard"),
        ("plik.txt", None),
        ("plik.zip", None),
    ],
)
def test_archive_kind(filename, expected):
    """GUI rozpoznaje obsługiwane formaty archiwów."""
    result = ArchiveWindow._archive_kind(Path(filename))
    assert result == expected


@pytest.mark.parametrize(
    "filename, expected",
    [
        ("plik.txt", "plik"),
        ("archiwum.sard", "archiwum"),
        ("archiwum.ine", "archiwum"),
        ("archiwum.sard.ine", "archiwum"),
        ("archiwum.xyz", "archiwum"),
        ("archiwum.SARD.INE", "archiwum"),
        ("moj.plik.txt", "moj.plik"),
    ],
)
def test_clean_stem(filename, expected):
    """GUI poprawnie wyznacza nazwę bez rozszerzenia."""
    result = ArchiveWindow._clean_stem(Path(filename))
    assert result == expected


@pytest.mark.parametrize(
    "filename, suffix, expected",
    [
        ("plik", ".sard", "plik.sard"),
        ("plik.sard", ".sard", "plik.sard"),
        ("plik.sard", ".sard.ine", "plik.sard.ine"),
        ("plik.ine", ".sard.ine", "plik.ine.sard.ine"),
        ("plik.sard.ine", ".sard.ine", "plik.sard.ine"),
        ("plik.sard.ine", ".sard", "plik.sard"),
        ("plik.SARD.INE", ".sard.ine", "plik.sard.ine"),
    ],
)
def test_ensure_suffix(filename, suffix, expected):
    """GUI poprawnie ustala wymagane rozszerzenie archiwum."""
    result = ArchiveWindow._ensure_suffix(Path(filename), suffix)
    assert result.name == expected
