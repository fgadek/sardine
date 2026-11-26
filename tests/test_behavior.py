
import json
from datetime import datetime

import xyz
from xyz import create_archive, extract_archive


# UT-13: Domyslna nazwa archiwum
def test_default_archive_name(tmp_path, monkeypatch):
    class FixedDatetime:
        @staticmethod
        def now():
            return datetime(2026, 10, 30)

    monkeypatch.setattr(xyz, "datetime", FixedDatetime)
    monkeypatch.chdir(tmp_path)

    source = tmp_path / "test.txt"
    source.write_bytes(b"Test")

    create_archive([str(source)], None)
    assert (tmp_path / "2026-10-30.sard").is_file()

    create_archive([str(source)], None, compression="lzw")
    assert (tmp_path / "2026-10-30.sard.ine").is_file()


# UT-14: Tryb verbose podczas pakowania
def test_verbose_pack(tmp_path, capsys):
    source = tmp_path / "test.txt"
    source.write_bytes(b"Hello")
    archive = tmp_path / "test.xyz"

    create_archive([str(source)], str(archive), verbose=True)

    output = capsys.readouterr().out

    assert "Archive successfully created" in output
    assert "Archived 1 file(s)" in output
    assert "test.txt" in output


# UT-15: Brak komunikatow bez verbose
def test_silent_pack(tmp_path, capsys):
    source = tmp_path / "test.txt"
    source.write_bytes(b"Hello")
    archive = tmp_path / "test.xyz"

    create_archive([str(source)], str(archive), verbose=False)

    assert capsys.readouterr().out == ""
    assert archive.is_file()


# UT-16: Tryb verbose podczas rozpakowywania
def test_verbose_extract(tmp_path, capsys):
    archive = tmp_path / "test.xyz"
    output_dir = tmp_path / "extracted"

    # Przygotowanie kontrolowanego archiwum
    # bez wywolywania create_archive()
    content = b"Hello"

    metadata = [
        {
            "name": "test.txt",
            "size": len(content),
            "offset": 0,
        }
    ]

    header = json.dumps(metadata).encode("utf-8")

    archive.write_bytes(
        len(header).to_bytes(4, byteorder="big")
        + header
        + content
    )

    # Testujemy funkcje extract_archive()
    extract_archive(str(archive), str(output_dir), verbose=True)

    output = capsys.readouterr().out

    assert "Extracting archive" in output
    assert "Extracted:" in output
    assert "Extraction completed successfully" in output

    # Sprawdzenie rozpakowanej zawartosci
    assert (output_dir / "test.txt").read_bytes() == content


# UT-30: Nadanie kolejnej nazwy, gdy domyslne archiwum juz istnieje
def test_default_name_collision(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    input_file = tmp_path / "test.txt"
    input_file.write_bytes(b"Hello")

    # Tworzymy archiwum o dzisiejszej nazwie
    from datetime import datetime

    base_name = datetime.now().strftime("%Y-%m-%d")

    first_archive = tmp_path / f"{base_name}.sard"
    first_archive.write_bytes(b"Existing archive")

    # Tworzymy kolejne archiwum bez podawania nazwy
    create_archive([str(input_file)], None)

    second_archive = tmp_path / f"{base_name}(1).sard"

    # Sprawdzamy nowa nazwe
    assert second_archive.is_file()

    # Sprawdzamy, czy pierwsze archiwum nie zostalo nadpisane
    assert first_archive.read_bytes() == b"Existing archive"
