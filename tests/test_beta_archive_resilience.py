"""Dodatkowe testy odpornosci archiwow SARD.INE beta."""

import hashlib
import json
from pathlib import Path

import pytest

from sardine import (
    _safe_extract_path,
    create_archive,
    extract_archive,
    is_archive,
    read_archive_raw_header,
)


@pytest.mark.parametrize("header", [b"", b"\x00", b"\x00\x01\x02"])
def test_short_header_is_rejected_without_writing_files(tmp_path, header):
    archive = tmp_path / "broken.sard"
    archive.write_bytes(header)
    output = tmp_path / "result"

    assert not is_archive(str(archive))
    with pytest.raises(SystemExit) as exc:
        extract_archive(str(archive), str(output))
    assert exc.value.code == 1
    if output.exists():
        assert not list(output.rglob("*"))


@pytest.mark.parametrize("header", [b"{broken json", b"[]x", b"\xff\xfe"])
def test_invalid_metadata_is_rejected_by_reader(tmp_path, header):
    archive = tmp_path / "bad_metadata.sard"
    archive.write_bytes(len(header).to_bytes(4, "big") + header)

    assert not is_archive(str(archive))
    with pytest.raises(SystemExit) as exc:
        read_archive_raw_header(str(archive))
    assert exc.value.code == 1


@pytest.mark.parametrize("algorithm", ["huffman", "lzw", "huffman+lzw"])
def test_truncated_compressed_file_is_rejected(tmp_path, algorithm):
    source = tmp_path / "payload.bin"
    source.write_bytes(b"To sa dane dla algorytmu kompresji! " * 30)
    archive = tmp_path / "original.sard"
    create_archive([str(source)], str(archive), compression=algorithm)

    archive_data = archive.read_bytes()
    archive.write_bytes(archive_data[:-1])
    destination = tmp_path / "output"

    with pytest.raises(SystemExit) as exc:
        extract_archive(str(archive), str(destination))
    assert exc.value.code == 1
    assert not (destination / source.name).exists()


def test_bad_checksum_does_not_replace_preexisting_file(tmp_path):
    """Niezgodna suma kontrolna musi zatrzymac zapis przed nadpisaniem pliku."""
    source = tmp_path / "dane.txt"
    source.write_bytes(b"Zawartosc archiwum")
    archive = tmp_path / "checksum.sard"
    create_archive([str(source)], str(archive), compression=None)

    raw = archive.read_bytes()
    header_length = int.from_bytes(raw[:4], "big")
    header = json.loads(raw[4:4 + header_length].decode("utf-8"))
    header[0]["sha256"] = hashlib.sha256(b"INNA WARTOSC").hexdigest()
    replacement = json.dumps(header).encode("utf-8")
    archive.write_bytes(len(replacement).to_bytes(4, "big") + replacement + raw[4 + header_length:])

    destination = tmp_path / "output"
    destination.mkdir()
    existing = destination / source.name
    existing.write_bytes(b"WAZNE ISTNIEJACE DANE")

    with pytest.raises(SystemExit) as exc:
        extract_archive(str(archive), str(destination))
    assert exc.value.code == 1
    assert existing.read_bytes() == b"WAZNE ISTNIEJACE DANE"


@pytest.mark.parametrize(
    "name",
    ["", "\x00", "folder/plik\x00.txt", "folder/../sekret.txt", r"folder\..\sekret.txt"],
)
def test_additional_unsafe_archive_paths_are_rejected(tmp_path, name):
    with pytest.raises(ValueError, match="Unsafe archive path"):
        _safe_extract_path(str(tmp_path / "out"), name)


def test_symlink_cannot_escape_extraction_folder(tmp_path):
    destination = tmp_path / "out"
    destination.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    link = destination / "link"
    try:
        link.symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("System nie pozwala na tworzenie dowiazan symbolicznych.")

    with pytest.raises(ValueError, match="Unsafe archive path"):
        _safe_extract_path(str(destination), "link/secret.txt")


def test_extraction_should_not_silently_overwrite_existing_file(tmp_path):
    """Istniejacy plik nie moze zostac nadpisany podczas rozpakowywania."""
    source = tmp_path / "dane.txt"
    source.write_bytes(b"Z ARCHIWUM")

    archive = tmp_path / "dane.sard"
    create_archive([str(source)], str(archive))

    target = tmp_path / "out"
    target.mkdir()

    existing = target / source.name
    existing.write_bytes(b"WAZNE")

    with pytest.raises(SystemExit) as exc:
        extract_archive(str(archive), str(target))

    assert exc.value.code == 1
    assert existing.read_bytes() == b"WAZNE"

def test_extraction_conflict_does_not_partially_extract(tmp_path):
    """Konflikt przy ostatnim pliku blokuje rozpakowanie calego archiwum."""
    source_dir = tmp_path / "source"
    source_dir.mkdir()

    first = source_dir / "pierwszy.txt"
    second = source_dir / "drugi.txt"
    third = source_dir / "trzeci.txt"

    first.write_bytes(b"PLIK PIERWSZY")
    second.write_bytes(b"PLIK DRUGI")
    third.write_bytes(b"PLIK TRZECI")

    archive = tmp_path / "test.sard"

    create_archive(
        [str(first), str(second), str(third)],
        str(archive),
    )

    target = tmp_path / "output"
    target.mkdir()

    # Konflikt wystepuje dopiero przy trzecim pliku.
    existing = target / "trzeci.txt"
    existing.write_bytes(b"WAZNE DANE UZYTKOWNIKA")

    with pytest.raises(SystemExit) as exc:
        extract_archive(str(archive), str(target))

    assert exc.value.code == 1

    # Istniejacy plik pozostaje nienaruszony.
    assert existing.read_bytes() == b"WAZNE DANE UZYTKOWNIKA"

    # Zaden z poprzednich plikow nie zostal rozpakowany.
    assert not (target / "pierwszy.txt").exists()
    assert not (target / "drugi.txt").exists()

def test_corrupted_archive_does_not_leave_partially_extracted_files(tmp_path):
    """Uszkodzone archiwum nie powinno pozostawiac czesciowych danych."""
    source_dir = tmp_path / "source"
    source_dir.mkdir()

    first = source_dir / "pierwszy.txt"
    second = source_dir / "drugi.txt"

    first.write_bytes(b"PIERWSZY PLIK")
    second.write_bytes(b"DRUGI PLIK")

    archive = tmp_path / "test.sard"
    create_archive([str(first), str(second)], str(archive))

    # Uszkadzamy koniec archiwum, czyli dane ostatniego pliku.
    data = archive.read_bytes()
    archive.write_bytes(data[:-5])

    target = tmp_path / "output"

    with pytest.raises(SystemExit) as exc:
        extract_archive(str(archive), str(target))

    assert exc.value.code == 1

    # Rozpakowywanie powinno byc operacja bez pozostawiania
    # czesciowo wypakowanych plikow przy bledzie archiwum.
    assert not (target / "pierwszy.txt").exists()
    assert not (target / "drugi.txt").exists()