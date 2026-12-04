
"""Testy walidacji GUI SARD.INE beta 0.1."""

from unittest.mock import patch

import pytest
from PySide6.QtCore import QProcess
from PySide6.QtWidgets import QApplication

from sardine_GUI import ArchiveWindow


@pytest.fixture
def qapp():
    """Aplikacja Qt potrzebna do testowania GUI."""
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def test_pack_without_selection_shows_message(tmp_path, qapp):
    """Pakowanie bez wybranych plików pokazuje ostrzeżenie."""
    window = ArchiveWindow(initial_folder=tmp_path)
    try:
        with patch.object(window, "selected_paths", return_value=[]):
            with patch("sardine_GUI.QMessageBox.information") as message:
                window.pack_archive()

        message.assert_called_once()
        assert "Zaznacz pliki" in message.call_args.args[2]
    finally:
        window.close()


def test_open_nonexistent_folder_shows_warning(tmp_path, qapp):
    """Nieistniejący folder nie powinien zmieniać bieżącego katalogu."""
    window = ArchiveWindow(initial_folder=tmp_path)
    try:
        missing_folder = tmp_path / "nieistniejacy_folder"

        with patch("sardine_GUI.QMessageBox.information") as message:
            window.set_folder(missing_folder)

        message.assert_called_once()
        assert "Nie znaleziono folderu" in message.call_args.args[2]
        assert window.folder == tmp_path
    finally:
        window.close()


def test_pack_cancelled_save_dialog_does_not_run_cli(tmp_path, qapp):
    """Anulowanie okna zapisu nie uruchamia procesu CLI."""
    source = tmp_path / "test.txt"
    source.write_text("Dane testowe", encoding="utf-8")

    window = ArchiveWindow(initial_folder=tmp_path)
    try:
        with patch.object(window, "selected_paths", return_value=[source]):
            with patch(
                "sardine_GUI.QFileDialog.getSaveFileName",
                return_value=("", ""),
            ):
                with patch.object(window, "run_cli") as run_cli:
                    window.pack_archive()

        run_cli.assert_not_called()
    finally:
        window.close()


def test_compress_rejects_overwriting_source(tmp_path, qapp):
    """GUI nie pozwala nadpisać istniejącego pliku archiwum."""
    source = tmp_path / "test.sard.lzw"
    original_content = b"Wazne dane testowe"
    source.write_bytes(original_content)

    window = ArchiveWindow(initial_folder=tmp_path)
    try:
        with patch(
            "sardine_GUI.QFileDialog.getSaveFileName",
            return_value=(str(source), ""),
        ):
            with patch("sardine_GUI.QMessageBox.warning") as warning:
                with patch.object(window, "run_cli") as run_cli:
                    window.pack_compressed([source], algorithm="lzw")

        warning.assert_called_once()
        assert "Plik" in warning.call_args.args[2]
        run_cli.assert_not_called()
        assert source.read_bytes() == original_content
    finally:
        window.close()


def test_gui_blocks_second_cli_operation(tmp_path, qapp):
    """GUI nie uruchamia drugiego procesu, gdy pierwszy nadal trwa."""
    window = ArchiveWindow(initial_folder=tmp_path)
    try:
        window.process = QProcess(window)

        with patch("sardine_GUI.QMessageBox.information") as message:
            with patch("sardine_GUI.cli_program") as cli_program:
                window.run_cli("pack", sources=[], archive=tmp_path / "test.sard")

        message.assert_called_once()
        assert "Poczekaj na zakończenie" in message.call_args.args[2]
        cli_program.assert_not_called()
    finally:
        window.process = None
        window.close()


def test_gui_shows_cli_error_instead_of_success(tmp_path, qapp):
    """Nieudana operacja pokazuje błąd, a nie komunikat sukcesu."""
    window = ArchiveWindow(initial_folder=tmp_path)
    try:
        window.operation = "pack"
        window.output_stdout = ""
        window.output_stderr = "Uszkodzone dane archiwum"
        window.finished_handled = False

        with patch.object(window, "refresh"):
            with patch("sardine_GUI.QMessageBox.critical") as error_message:
                with patch("sardine_GUI.QMessageBox.information") as info_message:
                    window.finish_operation(False, "Kod wyjścia: 1")

        error_message.assert_called_once()
        assert "Uszkodzone dane archiwum" in error_message.call_args.args[2]
        info_message.assert_not_called()

        assert window.operation is None
        assert window.process is None
        assert window.finished_handled is True
    finally:
        window.close()


def test_gui_handles_cancelled_operation(tmp_path, qapp):
    """Anulowana operacja nie jest uznawana za sukces."""
    window = ArchiveWindow(initial_folder=tmp_path)
    try:
        window.operation = "pack"
        window.was_cancelled = True
        window.finished_handled = False
        window.output_stdout = ""
        window.output_stderr = ""

        with patch.object(window, "refresh"):
            with patch("sardine_GUI.QMessageBox.information") as info:
                with patch("sardine_GUI.QMessageBox.critical") as error:
                    window.finish_operation(False, "Kod wyjścia: 1")

        info.assert_called_once()
        assert info.call_args.args[1] == "Anulowano"
        error.assert_not_called()

        assert window.operation is None
        assert window.process is None
        assert window.finished_handled is True
    finally:
        window.close()


def test_gui_handles_cli_failed_to_start(tmp_path, qapp):
    """GUI pokazuje błąd, gdy procesu CLI nie da się uruchomić."""
    window = ArchiveWindow(initial_folder=tmp_path)
    try:
        window.process = QProcess(window)
        window.operation = "pack"
        window.finished_handled = False

        with patch.object(window, "refresh"):
            with patch("sardine_GUI.QMessageBox.critical") as error_message:
                window.process_error(QProcess.ProcessError.FailedToStart)

        error_message.assert_called_once()
        assert "Nie udało się uruchomić programu CLI" in (
            error_message.call_args.args[2]
        )

        assert window.process is None
        assert window.operation is None
        assert window.finished_handled is True
    finally:
        window.close()
