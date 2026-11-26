"""Tests for the three-layer .sard / .ine / .sard.ine container model."""

import hashlib
import os
import random
import subprocess
import sys
from pathlib import Path

import pytest

import xyz

REPO_ROOT = Path(__file__).resolve().parent.parent


def _run_cli(*args):
    return subprocess.run(
        [sys.executable, str(REPO_ROOT / "xyz.py"), *args],
        capture_output=True,
        text=True,
    )


def test_sard_archive_roundtrip_verify_and_metadata(tmp_path):
    src_dir = tmp_path / "paczka"
    src_dir.mkdir()
    (src_dir / "pusty").mkdir()
    (src_dir / "a.txt").write_bytes(b"Ala ma kota. " * 20)
    (src_dir / "b.bin").write_bytes(bytes(range(64)))

    sard_path = tmp_path / "paczka.sard"
    res = _run_cli("-p", "-v", str(src_dir), "-o", str(sard_path))
    assert res.returncode == 0, res.stderr
    assert sard_path.is_file()
    assert xyz.is_sard_file(str(sard_path))
    assert not xyz.is_ine_file(str(sard_path))

    res_meta = _run_cli("-m", str(sard_path))
    assert res_meta.returncode == 0
    assert "Container:" not in res_meta.stdout
    assert "a.txt" in res_meta.stdout

    res_verify = _run_cli("-t", "-v", str(sard_path))
    assert res_verify.returncode == 0
    assert "Archive verified OK" in res_verify.stdout

    out_dir = tmp_path / "extracted"
    res_unpack = _run_cli("-u", str(sard_path), "-o", str(out_dir))
    assert res_unpack.returncode == 0
    assert (out_dir / "paczka" / "a.txt").read_bytes() == b"Ala ma kota. " * 20
    assert (out_dir / "paczka" / "b.bin").read_bytes() == bytes(range(64))
    assert (out_dir / "paczka" / "pusty").is_dir()


@pytest.mark.parametrize("algorithm", ["huffman", "lzw", "huffman+lzw"])
def test_single_file_ine_compress_metadata_verify_and_decompress(tmp_path, algorithm):
    src_file = tmp_path / "raport.txt"
    payload = ("Powtarzalny tekst raportu SARD.INE. " * 40).encode("utf-8")
    src_file.write_bytes(payload)

    res_comp = _run_cli("-z", "-c", algorithm, "-v", str(src_file))
    assert res_comp.returncode == 0, res_comp.stderr
    ine_file = tmp_path / "raport.txt.ine"
    assert ine_file.is_file()
    assert xyz.is_ine_file(str(ine_file))
    assert not xyz.is_sard_file(str(ine_file))
    assert ine_file.stat().st_size < src_file.stat().st_size

    res_meta = _run_cli("-m", str(ine_file))
    assert res_meta.returncode == 0
    assert "raport.txt" in res_meta.stdout
    assert f"Compression: {algorithm}" in res_meta.stdout

    res_verify = _run_cli("-t", str(ine_file))
    assert res_verify.returncode == 0
    assert "Archive verified OK" in res_verify.stdout

    # Decompress -d into explicit output file
    restored = tmp_path / "restored.txt"
    res_decomp = _run_cli("-d", str(ine_file), "-o", str(restored))
    assert res_decomp.returncode == 0, res_decomp.stderr
    assert restored.read_bytes() == payload

    # Unpack -u into directory
    unpack_dir = tmp_path / "unpacked_single"
    res_unpack = _run_cli("-u", str(ine_file), "-o", str(unpack_dir))
    assert res_unpack.returncode == 0, res_unpack.stderr
    assert (unpack_dir / "raport.txt").read_bytes() == payload


def test_ine_incompressible_fallback_to_none(tmp_path):
    rng = random.Random(12345)
    raw = rng.randbytes(256)
    src = tmp_path / "losowe.bin"
    src.write_bytes(raw)
    ine_out = tmp_path / "losowe.bin.ine"

    res = _run_cli("-z", "-c", "huffman+lzw", "-v", str(src), "-o", str(ine_out))
    assert res.returncode == 0, res.stderr
    assert "Compression: none" in res.stdout

    restored = tmp_path / "losowe_restored.bin"
    res_dec = _run_cli("-d", str(ine_out), "-o", str(restored))
    assert res_dec.returncode == 0
    assert restored.read_bytes() == raw


def test_two_stage_sard_then_ine_to_sard_ine_and_back(tmp_path):
    folder = tmp_path / "projekt"
    folder.mkdir()
    (folder / "pusty_katalog").mkdir()
    text_bytes = ("Kod i dane testowe Sardine. Zażółć gęślą jaźń!\n" * 50).encode("utf-8")
    (folder / "dane.txt").write_bytes(text_bytes)

    sard_file = tmp_path / "projekt.sard"
    res_pack = _run_cli("-p", str(folder), "-o", str(sard_file))
    assert res_pack.returncode == 0, res_pack.stderr

    # Compress .sard -> .sard.ine using -z without explicit -o
    res_comp = _run_cli("-z", "-c", "huffman+lzw", "-v", str(sard_file))
    assert res_comp.returncode == 0, res_comp.stderr
    sard_ine_file = tmp_path / "projekt.sard.ine"
    assert sard_ine_file.is_file()
    assert sard_ine_file.stat().st_size < sard_file.stat().st_size

    # Verify and inspect .sard.ine
    res_meta = _run_cli("-m", str(sard_ine_file))
    assert res_meta.returncode == 0
    assert "Format: .sard.ine" in res_meta.stdout
    assert "projekt/dane.txt" in res_meta.stdout

    res_verify = _run_cli("-t", "-v", str(sard_ine_file))
    assert res_verify.returncode == 0
    assert "Archive verified OK" in res_verify.stdout

    # Stage 1: -d removes outer .ine layer -> .sard identical to original .sard
    sard_file.unlink()
    res_decomp = _run_cli("-d", str(sard_ine_file))
    assert res_decomp.returncode == 0, res_decomp.stderr
    assert sard_file.is_file()
    assert xyz.is_sard_file(str(sard_file))

    # Stage 2: -u directly on .sard.ine extracts original directory tree
    out_dir = tmp_path / "wyjscie"
    res_unpack = _run_cli("-u", str(sard_ine_file), "-o", str(out_dir))
    assert res_unpack.returncode == 0, res_unpack.stderr
    assert (out_dir / "projekt" / "dane.txt").read_bytes() == text_bytes
    assert (out_dir / "projekt" / "pusty_katalog").is_dir()


def test_one_step_sard_ine_and_corruption_detection(tmp_path):
    folder = tmp_path / "materialy"
    folder.mkdir()
    data = ("Powtarzany blok danych do testu .sard.ine! " * 30).encode("utf-8")
    (folder / "plik.txt").write_bytes(data)

    sard_ine = tmp_path / "materialy.sard.ine"
    res_pack = _run_cli("-p", "-c", "lzw", str(folder), "-o", str(sard_ine))
    assert res_pack.returncode == 0, res_pack.stderr
    assert xyz.is_ine_file(str(sard_ine))

    # Corrupt last payload byte of .sard.ine
    raw = bytearray(sard_ine.read_bytes())
    raw[-1] ^= 0xFF
    corrupted = tmp_path / "zepsute.sard.ine"
    corrupted.write_bytes(bytes(raw))

    res_verify = _run_cli("-t", str(corrupted))
    assert res_verify.returncode == 1
    assert (
        "Corrupted compressed data" in res_verify.stdout
        or "Checksum mismatch" in res_verify.stdout
        or "Incomplete data" in res_verify.stdout
    )

    out_dir = tmp_path / "should_not_exist"
    res_unpack = _run_cli("-u", str(corrupted), "-o", str(out_dir))
    assert res_unpack.returncode == 1
    assert not out_dir.exists()


def test_compress_rejects_directory_direct_to_ine(tmp_path):
    folder = tmp_path / "katalog"
    folder.mkdir()
    (folder / "a.txt").write_text("hi", encoding="utf-8")

    res = _run_cli("-z", str(folder))
    assert res.returncode == 1
    assert "Cannot compress directory" in res.stdout


def test_default_sard_ine_collision_keeps_double_suffix(tmp_path, monkeypatch):
    from datetime import datetime

    class FixedDatetime:
        @staticmethod
        def now():
            return datetime(2026, 11, 26)

    monkeypatch.setattr(xyz, "datetime", FixedDatetime)
    monkeypatch.chdir(tmp_path)

    src = tmp_path / "a.txt"
    src.write_bytes(b"Test " * 20)

    xyz.create_archive([str(src)], None, compression="lzw")
    assert (tmp_path / "2026-11-26.sard.ine").is_file()

    xyz.create_archive([str(src)], None, compression="lzw")
    assert (tmp_path / "2026-11-26(1).sard.ine").is_file()
