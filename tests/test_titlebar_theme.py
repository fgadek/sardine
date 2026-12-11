
"""Tests for native title bar theme support."""

import pytest

from PySide6.QtWidgets import QApplication, QMainWindow
from sardine_GUI import set_native_title_bar_theme


@pytest.mark.parametrize("dark", [True, False])
def test_titlebar_theme_does_not_crash(dark):
    """Changing the native title bar setting must not crash."""
    app = QApplication.instance() or QApplication([])

    window = QMainWindow()

    try:
        set_native_title_bar_theme(window, dark)
    finally:
        window.close()
