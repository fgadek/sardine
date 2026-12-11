"""Regressions for sidebar, special folders and file navigation."""

from pathlib import Path
from unittest.mock import patch

import pytest
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication, QMessageBox

import sardine_GUI as gui
from sardine_GUI import ArchiveWindow


@pytest.fixture
def window(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    monkeypatch.setattr(gui, "QSettings", lambda *args, **kwargs: settings)
    widget = ArchiveWindow(initial_folder=tmp_path)
    try:
        yield widget
    finally:
        widget.close()


def test_collapsed_sidebar_has_icon_not_clipped_word(window):
    window.toggle_sidebar()
    assert window.expanded is False
    assert window.sidebar.width() == 80
    assert window.toggle.text() == "›"
    assert window.toggle.toolTip() == "Rozwiń panel"
    assert window.toggle.accessibleName() == "Rozwiń panel"
    assert all(button.text() == "" for button, _, _ in window.nav_buttons)


def test_sidebar_can_expand_again(window):
    window.toggle_sidebar()
    window.toggle_sidebar()
    assert window.expanded is True
    assert window.sidebar.width() == 220
    assert window.toggle.text() == "Zwiń panel"


@pytest.mark.parametrize("method", ["folder_desktop", "folder_documents", "folder_downloads"])
def test_shortcut_uses_system_folder_not_hardcoded_home(window, tmp_path, method):
    folder = tmp_path / "przeniesiony folder"
    folder.mkdir()
    with patch.object(gui, "standard_user_folder", return_value=folder) as resolver:
        with patch.object(window, "set_folder") as setter:
            getattr(window, method)()
    resolver.assert_called_once()
    setter.assert_called_once_with(folder)


def test_address_field_accepts_another_existing_directory(window, tmp_path):
    other = tmp_path / "inny dysk lub folder"
    other.mkdir()
    window.path_edit.setText(str(other))
    window.open_path()
    assert window.folder == other
    assert window.path_edit.text() == str(other)


def test_explicit_delete_paths_uses_supplied_paths(window, tmp_path):
    target = tmp_path / "wskazany.txt"
    target.write_text("test", encoding="utf-8")
    with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
        with patch("send2trash.send2trash") as trash:
            window.delete_paths([target])
    trash.assert_called_once_with(str(target))
    assert target.exists()  # mock: never touch user's real files
