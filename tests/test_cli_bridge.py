
"""Testy integracji GUI z CLI w SARD.INE beta 0.1."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from sardine_GUI import cli_arguments, cli_program


def test_pack_without_compression(tmp_path):
    source = tmp_path / "plik.txt"
    archive = tmp_path / "plik.sard"

    args = cli_arguments(
        "pack",
        sources=[source],
        archive=archive,
        compression="none",
    )

    assert args == [
        "-p", "-v",
        str(source),
        str(archive),
    ]


@pytest.mark.parametrize(
    "algorithm",
    ["huffman", "lzw", "huffman+lzw"],
)
def test_pack_with_compression(tmp_path, algorithm):
    source = tmp_path / "plik.txt"
    archive = tmp_path / "plik.sard.ine"

    args = cli_arguments(
        "pack",
        sources=[source],
        archive=archive,
        compression=algorithm,
    )

    assert args == [
        "-p", "-v",
        "-c", "-a", algorithm,
        str(source),
        str(archive),
    ]


def test_pack_handles_paths_with_spaces(tmp_path):
    source = tmp_path / "moj plik.txt"
    archive = tmp_path / "moje archiwum.sard"

    args = cli_arguments(
        "pack",
        sources=[source],
        archive=archive,
        compression="none",
    )

    assert str(source) in args
    assert str(archive) in args
    assert len(args) == 4


def test_unpack_arguments(tmp_path):
    archive = tmp_path / "plik.sard"
    destination = tmp_path / "rozpakowane"

    args = cli_arguments(
        "unpack",
        archive=archive,
        destination=destination,
    )

    assert args == [
        "-u", "-v",
        str(archive),
        str(destination),
    ]


def test_list_arguments(tmp_path):
    archive = tmp_path / "plik.sard"

    args = cli_arguments("list", archive=archive)

    assert args == ["-m", str(archive)]


def test_unknown_operation_rejected():
    with pytest.raises(ValueError, match="Nieznana operacja"):
        cli_arguments("nieznana_operacja")


def test_pack_without_sources_rejected(tmp_path):
    with pytest.raises(KeyError):
        cli_arguments(
            "pack",
            archive=tmp_path / "plik.sard",
        )


def test_cli_program_uses_current_python():
    program, prefix = cli_program()

    assert program == sys.executable
    assert isinstance(prefix, list)
    assert prefix


@pytest.mark.parametrize(
    "algorithm, extension",
    [
        ("none", ".sard"),
        ("huffman", ".sard.huff"),
        ("lzw", ".sard.lzw"),
        ("huffman+lzw", ".sard.ine"),
    ],
)
def test_gui_cli_roundtrip(tmp_path, algorithm, extension):
    """GUI generuje polecenie, CLI pakuje i odzyskuje identyczne bajty."""
    source = tmp_path / "dane testowe.txt"
    original = (
        "Zażółć gęślą jaźń. Dane testowe.\n" * 30
    ).encode("utf-8")
    source.write_bytes(original)

    archive = tmp_path / f"archiwum{extension}"
    destination = tmp_path / "wynik"

    program, prefix = cli_program()

    pack_args = cli_arguments(
        "pack",
        sources=[source],
        archive=archive,
        compression=algorithm,
    )

    environment = os.environ.copy()
    environment["PYTHONUTF8"] = "1"
    environment["QT_QPA_PLATFORM"] = "offscreen"

    result = subprocess.run(
        [program, *prefix, *pack_args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=environment,
    )

    assert result.returncode == 0, (
        f"stdout: {result.stdout}\nstderr: {result.stderr}"
    )
    assert archive.is_file()

    unpack_args = cli_arguments(
        "unpack",
        archive=archive,
        destination=destination,
    )

    result = subprocess.run(
        [program, *prefix, *unpack_args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=environment,
    )

    assert result.returncode == 0, (
        f"stdout: {result.stdout}\nstderr: {result.stderr}"
    )

    restored = destination / source.name
    assert restored.is_file()
    assert restored.read_bytes() == original
