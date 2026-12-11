"""Testy integracji natywnego paska Windows z przelacznikiem dark mode.

Wymagaja poprawki paska tytulowego dodanej w commicie a004e4c.
Nie zmieniaja rzeczywistego paska systemowego - API jest mockowane.
"""

import ctypes
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

import sardine_GUI as gui


@pytest.mark.parametrize("dark, expected", [(True, 1), (False, 0)])
def test_windows_titlebar_uses_expected_dwm_attribute(monkeypatch, dark, expected):
    captured = []

    def fake_dwm(hwnd, attribute, value_ptr, value_size):
        captured.append(
            (
                hwnd.value,
                attribute,
                ctypes.cast(value_ptr, ctypes.POINTER(ctypes.c_int)).contents.value,
                value_size,
            )
        )
        return 0

    func = Mock(side_effect=fake_dwm)
    library = SimpleNamespace(dwmapi=SimpleNamespace(DwmSetWindowAttribute=func))
    monkeypatch.setattr(ctypes, "windll", library, raising=False)
    monkeypatch.setattr(gui.sys, "platform", "win32")

    fake_window = Mock()
    fake_window.winId.return_value = 12345
    gui.set_native_title_bar_theme(fake_window, dark)

    assert captured == [(12345, 20, expected, ctypes.sizeof(ctypes.c_int))]


@pytest.mark.parametrize("platform", ["linux", "darwin"])
def test_non_windows_platform_does_not_call_windows_api(monkeypatch, platform):
    monkeypatch.setattr(gui.sys, "platform", platform)
    fake_window = Mock()

    gui.set_native_title_bar_theme(fake_window, True)

    fake_window.winId.assert_not_called()


def test_missing_windows_api_does_not_crash_gui(monkeypatch):
    monkeypatch.setattr(gui.sys, "platform", "win32")
    monkeypatch.setattr(
        ctypes, "windll", SimpleNamespace(dwmapi=SimpleNamespace()), raising=False
    )

    gui.set_native_title_bar_theme(Mock(), True)
