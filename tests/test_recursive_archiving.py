
import json

from sardine import create_archive, extract_archive


def read_metadata(archive_path):
    """Odczytuje metadane archiwum sardine."""
    with open(archive_path, "rb") as f:
        header_length = int.from_bytes(f.read(4), "big")
        return json.loads(f.read(header_length).decode("utf-8"))


def create_test_directory(tmp_path):
    """Tworzy strukture katalogow do testow."""
    root = tmp_path / "folder"
    root.mkdir()

    (root / "plik1.txt").write_bytes(b"ABC")

    subfolder = root / "podfolder"
    subfolder.mkdir()
    (subfolder / "plik2.txt").write_bytes(b"12345")

    nested = subfolder / "glebiej"
    nested.mkdir()
    (nested / "plik3.txt").write_bytes(b"XY")

    (root / "pusty_folder").mkdir()

    return root


# UT-17: Rekurencyjne zbieranie plikow
def test_recursive_file_collection(tmp_path):
    root = create_test_directory(tmp_path)
    archive = tmp_path / "test.xyz"

    create_archive([str(root)], str(archive))

    metadata = read_metadata(archive)
    names = {item["name"] for item in metadata}

    assert "folder/plik1.txt" in names
    assert "folder/podfolder/plik2.txt" in names
    assert "folder/podfolder/glebiej/plik3.txt" in names


# UT-18: Zachowanie sciezek katalogow
def test_recursive_paths(tmp_path):
    root = create_test_directory(tmp_path)
    archive = tmp_path / "test.xyz"

    create_archive([str(root)], str(archive))

    metadata = read_metadata(archive)

    file_entries = [
        item for item in metadata
        if not item.get("is_dir", False)
    ]

    assert len(file_entries) == 3

    assert {
        item["name"] for item in file_entries
    } == {
        "folder/plik1.txt",
        "folder/podfolder/plik2.txt",
        "folder/podfolder/glebiej/plik3.txt",
    }


# UT-19: Zachowanie pustego katalogu
def test_empty_directory_in_archive(tmp_path):
    root = create_test_directory(tmp_path)
    archive = tmp_path / "test.xyz"

    create_archive([str(root)], str(archive))

    metadata = read_metadata(archive)

    empty_dir = next(
        item for item in metadata
        if item["name"] == "folder/pusty_folder/"
    )

    assert empty_dir["is_dir"] is True
    assert empty_dir["size"] == 0


# UT-20: Rekurencyjne rozpakowywanie katalogow
def test_recursive_extraction(tmp_path):
    archive = tmp_path / "test.xyz"
    output_dir = tmp_path / "extracted"

    contents = [
        ("folder/plik1.txt", b"ABC"),
        ("folder/podfolder/plik2.txt", b"12345"),
        ("folder/podfolder/glebiej/plik3.txt", b"XY"),
    ]

    metadata = []
    payload = b""
    offset = 0

    for name, data in contents:
        metadata.append({
            "name": name,
            "size": len(data),
            "offset": offset,
        })
        payload += data
        offset += len(data)

    metadata.append({
        "name": "folder/pusty_folder/",
        "size": 0,
        "offset": offset,
        "is_dir": True,
    })

    header = json.dumps(metadata).encode("utf-8")

    archive.write_bytes(
        len(header).to_bytes(4, "big") + header + payload
    )

    extract_archive(str(archive), str(output_dir))

    assert (output_dir / "folder/plik1.txt").read_bytes() == b"ABC"
    assert (
        output_dir / "folder/podfolder/plik2.txt"
    ).read_bytes() == b"12345"
    assert (
        output_dir / "folder/podfolder/glebiej/plik3.txt"
    ).read_bytes() == b"XY"

    assert (output_dir / "folder/pusty_folder").is_dir()

    # UT-29: Archiwizacja calkowicie pustego katalogu
def test_completely_empty_directory(tmp_path):
    directory = tmp_path / "empty_folder"
    directory.mkdir()

    archive = tmp_path / "archive.xyz"

    create_archive([str(directory)], str(archive))

    assert archive.is_file()

    metadata = read_metadata(archive)

    assert len(metadata) == 1
    assert metadata[0]["name"] == "empty_folder/"
    assert metadata[0]["size"] == 0
    assert metadata[0]["offset"] == 0
    assert metadata[0]["is_dir"] is True
