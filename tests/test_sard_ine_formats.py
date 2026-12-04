
"""Tests for archive formats supported by SARDINE beta 0.1 CLI."""

import hashlib
import json
import os
import random
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pytest
import sardine

CLI = Path(__file__).resolve().parents[1] / "src" / "sardine.py"


def run_cli(*args):
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    return subprocess.run(
        [sys.executable, str(CLI), *(str(arg) for arg in args)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
    )


def assert_ok(result):
    assert result.returncode == 0, (
        f"returncode={result.returncode}\nstdout={result.stdout}\nstderr={result.stderr}"
    )


def test_plain_sard_roundtrip_and_metadata(tmp_path):
    source = tmp_path / "test.txt"
    data = b"Ala ma kota\n" * 20
    source.write_bytes(data)
    archive = tmp_path / "test.sard"

    assert_ok(run_cli("-p", "-a", "none", source, archive))
    assert archive.is_file()
    assert sardine.is_archive(str(archive))

    metadata_result = run_cli("-m", archive)
    assert_ok(metadata_result)
    entries = json.loads(metadata_result.stdout)
    entry = next(item for item in entries if item["name"] == "test.txt")

    assert entry["size"] == len(data)
    assert entry["sha256"] == hashlib.sha256(data).hexdigest()

    destination = tmp_path / "restored"
    assert_ok(run_cli("-u", archive, destination))
    assert (destination / "test.txt").read_bytes() == data


@pytest.mark.parametrize(
    "algorithm, extension",
    [
        ("huffman", ".sard.huff"),
        ("lzw", ".sard.lzw"),
        ("huffman+lzw", ".sard.ine"),
    ],
)
def test_compressed_file_roundtrip(tmp_path, algorithm, extension):
    source = tmp_path / "raport.txt"
    data = ("Zażółć gęślą jaźń. Powtarzalny raport.\n" * 40).encode("utf-8")
    source.write_bytes(data)
    archive = tmp_path / f"raport{extension}"

    assert_ok(run_cli("-p", "-a", algorithm, source, archive))
    assert archive.is_file()
    assert sardine.is_archive(str(archive))

    metadata_result = run_cli("-m", archive)
    assert_ok(metadata_result)
    entries = json.loads(metadata_result.stdout)
    entry = next(item for item in entries if item["name"] == "raport.txt")

    assert entry["size"] == len(data)
    assert entry["sha256"] == hashlib.sha256(data).hexdigest()

    destination = tmp_path / "restored"
    assert_ok(run_cli("-u", archive, destination))
    assert (destination / "raport.txt").read_bytes() == data


def test_random_binary_roundtrip(tmp_path):
    data = random.Random(12345).randbytes(256)
    source = tmp_path / "losowe.bin"
    source.write_bytes(data)
    archive = tmp_path / "losowe.sard.ine"

    assert_ok(run_cli("-p", "-a", "huffman+lzw", source, archive))

    destination = tmp_path / "restored"
    assert_ok(run_cli("-u", archive, destination))

    assert (destination / "losowe.bin").read_bytes() == data


def test_directory_tree_roundtrip(tmp_path):
    folder = tmp_path / "projekt"
    folder.mkdir()
    (folder / "pusty").mkdir()
    (folder / "podfolder").mkdir()

    text = "Zażółć gęślą jaźń\n".encode("utf-8")
    (folder / "podfolder" / "dane.txt").write_bytes(text)
    (folder / "a.bin").write_bytes(bytes(range(128)))

    archive = tmp_path / "projekt.sard.ine"
    assert_ok(run_cli("-p", "-a", "huffman+lzw", folder, archive))

    destination = tmp_path / "restored"
    assert_ok(run_cli("-u", archive, destination))

    assert (destination / "projekt" / "pusty").is_dir()
    assert (destination / "projekt" / "podfolder" / "dane.txt").read_bytes() == text
    assert (destination / "projekt" / "a.bin").read_bytes() == bytes(range(128))


def test_corrupted_archive_is_rejected(tmp_path):
    source = tmp_path / "dane.bin"
    source.write_bytes(b"To sa dane do weryfikacji. " * 100)

    archive = tmp_path / "dane.sard"
    assert_ok(run_cli("-p", "-a", "none", source, archive))

    raw = bytearray(archive.read_bytes())
    raw[-1] ^= 0xFF

    corrupted = tmp_path / "uszkodzone.sard"
    corrupted.write_bytes(raw)

    result = run_cli("-u", corrupted, tmp_path / "restored")

    assert result.returncode != 0, (
        "Rozpakowanie uszkodzonego archiwum zakonczylo sie sukcesem, "
        "chociaz dane zostaly zmienione."
    )


def test_invalid_compression_algorithm_is_rejected(tmp_path):
    source = tmp_path / "plik.txt"
    source.write_bytes(b"test")

    archive = tmp_path / "plik.sard"
    result = run_cli("-p", "-a", "nieznany", source, archive)

    assert result.returncode != 0
    assert not archive.exists()


def test_default_lzw_archive_name_collision(tmp_path, monkeypatch):
    class FixedDatetime:
        @staticmethod
        def now():
            return datetime(2026, 11, 26)

    monkeypatch.setattr(sardine, "datetime", FixedDatetime)
    monkeypatch.chdir(tmp_path)

    source = tmp_path / "a.txt"
    source.write_bytes(b"Test " * 20)

    sardine.create_archive([str(source)], None, compression="lzw")
    assert (tmp_path / "2026-11-26.sard.lzw").is_file()

    sardine.create_archive([str(source)], None, compression="lzw")
    assert (tmp_path / "2026-11-26(1).sard.lzw").is_file()
