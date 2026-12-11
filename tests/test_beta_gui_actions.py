"""Testy regresyjne nowego GUI SARD.INE: motyw, przyciski i nawigacja."""

import json
from pathlib import Path
from unittest.mock import patch

import pytest
from PySide6.QtCore import QSettings
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import QApplication

import sardine_GUI as gui
from sardine_GUI import ArchiveMetadataDialog, ArchiveWindow


@pytest.fixture
def window(tmp_path, monkeypatch):
    """Oddzielne ustawienia GUI dla kazdego testu (nie zmienia ustawien uzytkownika)."""
    app = QApplication.instance() or QApplication([])
    settings = QSettings(
        str(tmp_path / "test_settings.ini"), QSettings.Format.IniFormat
    )
    monkeypatch.setattr(gui, "QSettings", lambda *args, **kwargs: settings)
    widget = ArchiveWindow(initial_folder=tmp_path)
    try:
        yield widget
    finally:
        widget.close()


def test_theme_toggle_saves_new_value(window):
    before = window.dark_mode

    window.toggle_theme()

    assert window.dark_mode is (not before)
    assert window.settings.value("gui/dark_mode", type=bool) is window.dark_mode
    expected_label = "Włącz tryb jasny" if window.dark_mode else "Włącz tryb ciemny"
    assert window.theme_button.toolTip() == expected_label
    assert window.theme_button.accessibleName() == expected_label


def test_theme_can_be_toggled_back(window):
    original = window.dark_mode

    window.toggle_theme()
    window.toggle_theme()

    assert window.dark_mode is original
    assert window.theme_button.toolTip() == (
        "Włącz tryb jasny" if original else "Włącz tryb ciemny"
    )


@pytest.mark.parametrize("dark", [False, True])
def test_theme_palette_matches_mode(window, dark):
    palette = gui.theme_palette(dark)

    expected = "#171b21" if dark else "#fbf8f4"
    assert palette.color(QPalette.ColorRole.Window).name() == expected


@pytest.mark.parametrize("algorithm", ["none", "huffman", "lzw", "huffman+lzw"])
def test_pack_button_calls_expected_action(window, tmp_path, algorithm):
    source = tmp_path / "plik testowy.txt"
    source.write_text("Dane", encoding="utf-8")
    index = window.compression_combo.findData(algorithm)
    assert index >= 0
    window.compression_combo.setCurrentIndex(index)

    with patch.object(window, "selected_paths", return_value=[source]):
        with patch.object(window, "pack_as_sard_only") as plain:
            with patch.object(window, "pack_compressed") as compressed:
                window.pack_archive()

    if algorithm == "none":
        plain.assert_called_once_with([source])
        compressed.assert_not_called()
    else:
        plain.assert_not_called()
        compressed.assert_called_once_with([source], algorithm)


@pytest.mark.parametrize("extension", [".sard", ".sard.ine", ".sard.lzw", ".sard.huff"])
def test_open_archive_routes_to_metadata(window, tmp_path, extension):
    archive = tmp_path / ("archiwum" + extension)
    archive.write_bytes(b"not a real archive - only routing is tested")

    with patch.object(window, "selected_paths", return_value=[archive]):
        with patch.object(window, "run_cli") as run_cli:
            window.preview()

    run_cli.assert_called_once_with("list", archive=archive)


@pytest.mark.parametrize("extension", [".sard", ".sard.ine", ".sard.lzw", ".sard.huff"])
def test_unpack_selected_archive_uses_correct_file(window, tmp_path, extension):
    archive = tmp_path / ("archiwum" + extension)
    archive.write_bytes(b"archive routing fixture")

    with patch.object(window, "selected_paths", return_value=[archive]):
        with patch.object(window, "_unpack_to_chosen_folder") as unpack:
            window.unpack_archive()

    unpack.assert_called_once_with(archive)


def test_double_clicking_folder_opens_it(window, tmp_path):
    child = tmp_path / "Podfolder"
    child.mkdir()

    window._open_single_path(child)

    assert window.folder == child
    assert window.path_edit.text() == str(child)


def test_file_list_displays_folders_before_files(window, tmp_path):
    (tmp_path / "z_folder").mkdir()
    (tmp_path / "a_plik.txt").write_bytes(b"123")

    window.refresh()

    names = [
        window.tree.topLevelItem(i).text(0)
        for i in range(window.tree.topLevelItemCount())
    ]
    assert names.index("z_folder") < names.index("a_plik.txt")


def test_sidebar_can_be_collapsed_and_expanded(window):
    assert window.expanded is True

    window.toggle_sidebar()
    assert window.expanded is False
    assert window.toggle.text() == "\u203a"

    window.toggle_sidebar()
    assert window.expanded is True
    assert window.toggle.text() == "Zwiń panel"


@pytest.mark.parametrize(
    "text, expected_names",
    [
        (json.dumps([{"name": "a.txt"}, {"name": "b.txt"}]), ["a.txt", "b.txt"]),
        ("not-json", None),
        (json.dumps({"name": "a.txt"}), None),
        (json.dumps([123]), None),
    ],
)
def test_metadata_parser_handles_valid_and_invalid_output(text, expected_names):
    result = ArchiveMetadataDialog._parse_entries(text)
    if expected_names is None:
        assert result is None
    else:
        assert [entry["name"] for entry in result] == expected_names

def test_gui_displays_error_after_failed_extraction(window, monkeypatch):
    """GUI powinno wyswietlic blad, gdy rozpakowywanie sie nie powiedzie."""
    from PySide6.QtWidgets import QMessageBox

    messages = []

    monkeypatch.setattr(
        QMessageBox,
        "critical",
        lambda parent, title, text: messages.append(
            ("critical", title, text)
        ),
    )
    monkeypatch.setattr(
        QMessageBox,
        "information",
        lambda parent, title, text: messages.append(
            ("information", title, text)
        ),
    )

    window.operation = "unpack"
    window.output_stdout = "Error: File already exists: dane.txt"
    window.output_stderr = ""
    window.finished_handled = False
    window.was_cancelled = False
    window.progress_dialog = None
    window.process = None

    window.finish_operation(False, "Kod wyjścia: 1")

    assert len(messages) == 1
    assert messages[0][0] == "critical"
    assert "File already exists" in messages[0][2]
    assert window.finished_handled is True
