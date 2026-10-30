
import pytest

from xyz import create_archive, extract_archive


# UT-01: Brak plików wejściowych
def test_no_input_files(tmp_path, capsys):
    output = tmp_path / "archive.xyz"

    with pytest.raises(SystemExit) as error:
        create_archive([], str(output))

    assert error.value.code == 1
    assert "No input files specified" in capsys.readouterr().out
    assert not output.exists()


# UT-02: Nieistniejący plik wejściowy
def test_nonexistent_input_file(tmp_path, capsys):
    missing_file = tmp_path / "missing.txt"
    output = tmp_path / "archive.xyz"

    with pytest.raises(SystemExit) as error:
        create_archive([str(missing_file)], str(output))

    assert error.value.code == 1
    assert "does not exist" in capsys.readouterr().out
    assert not output.exists()


# UT-03: Katalog zamiast pliku
def test_directory_as_input(tmp_path, capsys):
    directory = tmp_path / "folder"
    directory.mkdir()
    output = tmp_path / "archive.xyz"

    with pytest.raises(SystemExit) as error:
        create_archive([str(directory)], str(output))

    assert error.value.code == 1
    assert "is a directory" in capsys.readouterr().out
    assert not output.exists()


# UT-04: Nieistniejące archiwum do rozpakowania
def test_nonexistent_archive(tmp_path, capsys):
    missing_archive = tmp_path / "missing.xyz"
    output_dir = tmp_path / "extracted"

    with pytest.raises(SystemExit) as error:
        extract_archive(str(missing_archive), str(output_dir))

    assert error.value.code == 1
    assert "does not exist or is not a file" in capsys.readouterr().out
    assert not output_dir.exists()
