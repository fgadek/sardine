
"""Testy walidacji GUI -> CLI dla SARD.INE beta 0.1."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from sardine_GUI import cli_arguments


CLI = Path(__file__).resolve().parents[1] / "src" / "sardine.py"


def run_cli(*args):
    """Uruchamia rzeczywiste CLI archiwizatora."""
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"

    return subprocess.run(
        [sys.executable, str(CLI), *(str(arg) for arg in args)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
    )


def test_pack_requires_sources(tmp_path):
    """Pakowanie wymaga listy plikow."""
    with pytest.raises(KeyError):
        cli_arguments(
            "pack",
            archive=tmp_path / "test.sard",
        )


def test_pack_requires_archive(tmp_path):
    """Pakowanie wymaga nazwy archiwum."""
    with pytest.raises(KeyError):
        cli_arguments(
            "pack",
            sources=[tmp_path / "plik.txt"],
        )


def test_unpack_requires_archive(tmp_path):
    """Rozpakowywanie wymaga sciezki archiwum."""
    with pytest.raises(KeyError):
        cli_arguments(
            "unpack",
            destination=tmp_path / "wynik",
        )


def test_unpack_requires_destination(tmp_path):
    """Rozpakowywanie wymaga katalogu docelowego."""
    with pytest.raises(KeyError):
        cli_arguments(
            "unpack",
            archive=tmp_path / "test.sard",
        )


def test_list_requires_archive():
    """Odczyt metadanych wymaga archiwum."""
    with pytest.raises(KeyError):
        cli_arguments("list")


def test_unknown_operation_rejected():
    """GUI nie akceptuje nieznanej operacji."""
    with pytest.raises(ValueError, match="Nieznana operacja"):
        cli_arguments("usun_wszystko")


def test_cli_rejects_invalid_algorithm(tmp_path):
    """CLI odrzuca nieznany algorytm kompresji."""
    source = tmp_path / "plik.txt"
    source.write_bytes(b"TEST")

    archive = tmp_path / "test.sard"
    result = run_cli(
        "-p", "-a", "nieznany",
        source, archive,
    )

    assert result.returncode != 0
    assert not archive.exists()


def test_cli_rejects_unpack_without_archive():
    """CLI nie pozwala rozpakowywac bez podania archiwum."""
    result = run_cli("-u")

    assert result.returncode != 0
    assert "No archive file specified" in result.stdout


def test_cli_rejects_metadata_without_archive():
    """CLI wymaga nazwy archiwum do odczytu metadanych."""
    result = run_cli("-m")

    assert result.returncode != 0
    assert "No archive file specified" in result.stdout


def test_cli_rejects_nonexistent_source(tmp_path):
    """CLI odrzuca probe pakowania nieistniejacego pliku."""
    source = tmp_path / "nieistniejacy.txt"
    archive = tmp_path / "test.sard"

    result = run_cli("-p", source, archive)

    assert result.returncode != 0
    assert not archive.exists()


def test_cli_does_not_overwrite_existing_archive(tmp_path):
    """Istniejace archiwum nie moze zostac nadpisane."""
    source = tmp_path / "plik.txt"
    source.write_bytes(b"Wazne dane")

    archive = tmp_path / "test.sard"
    original = b"ISTNIEJACE ARCHIWUM"
    archive.write_bytes(original)

    result = run_cli("-p", "-a", "none", source, archive)

    assert result.returncode != 0
    assert archive.read_bytes() == original
