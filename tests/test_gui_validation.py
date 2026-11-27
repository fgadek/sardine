
from unittest.mock import patch

from main import ArchiveWindow


def test_pack_without_selection_shows_message(tmp_path, qapp):
    """GUI powinno ostrzec użytkownika, gdy nie wybrano plików."""
    window = ArchiveWindow(initial_folder=tmp_path)

    try:
        with patch.object(window, "selected_paths", return_value=[]):
            with patch("main.QMessageBox.information") as message:
                window.pack_archive()

        message.assert_called_once()
        assert "Zaznacz pliki" in message.call_args.args[2]
    finally:
        window.close()


import pytest
from PySide6.QtWidgets import QApplication


@pytest.fixture
def qapp():
    """Tworzy aplikację Qt potrzebną do testów GUI."""
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def test_open_nonexistent_folder_shows_warning(tmp_path, qapp):
    """GUI powinno ostrzec o nieistniejącym katalogu."""
    window = ArchiveWindow(initial_folder=tmp_path)

    try:
        missing_folder = tmp_path / "nieistniejacy_folder"
        window.path_edit.setText(str(missing_folder))

        with patch("main.QMessageBox.warning") as warning:
            window.open_path()

        warning.assert_called_once()
        assert "Podana ścieżka nie jest folderem" in warning.call_args.args[2]

        # Program powinien zachować dotychczasowy katalog.
        assert window.folder == tmp_path
        assert window.path_edit.text() == str(tmp_path)
    finally:
        window.close()


def test_pack_cancelled_save_dialog_does_not_run_cli(tmp_path, qapp):
    """Anulowanie wyboru miejsca zapisu nie powinno uruchamiać CLI."""
    source = tmp_path / "test.txt"
    source.write_text("Dane testowe", encoding="utf-8")

    window = ArchiveWindow(initial_folder=tmp_path)

    try:
        with patch.object(window, "selected_paths", return_value=[source]):
            with patch("main.QFileDialog.getSaveFileName", return_value=("", "")):
                with patch.object(window, "run_cli") as run_cli:
                    window.pack_archive()

        run_cli.assert_not_called()
        assert not (tmp_path / "test.sard.ine").exists()
    finally:
        window.close()



def test_compress_rejects_overwriting_source(tmp_path, qapp):
    """GUI nie powinno pozwalać na nadpisanie pliku źródłowego."""
    source = tmp_path / "test.ine"
    original_content = b"Wazne dane testowe"
    source.write_bytes(original_content)

    window = ArchiveWindow(initial_folder=tmp_path)

    try:
        with patch(
            "main.QFileDialog.getSaveFileName",
            return_value=(str(source), ""),
        ):
            with patch("main.QMessageBox.warning") as warning:
                with patch.object(window, "run_cli") as run_cli:
                    window.compress_only_file(source, algorithm="lzw")

        warning.assert_called_once()
        assert "nie może nadpisać" in warning.call_args.args[2]
        run_cli.assert_not_called()
        assert source.read_bytes() == original_content
    finally:
        window.close()


def test_gui_blocks_second_cli_operation(tmp_path, qapp):
    """GUI powinno blokować uruchomienie drugiej operacji CLI."""
    window = ArchiveWindow(initial_folder=tmp_path)

    try:
        # Symulujemy, że jedna operacja już trwa.
        window.process = object()

        with patch("main.QMessageBox.information") as message:
            with patch.object(window.cli, "command") as command:
                window.run_cli("verify", archive=tmp_path / "test.sard")

        message.assert_called_once()
        assert "Poczekaj na zakończenie" in message.call_args.args[2]

        # Nie powinno dojść do przygotowania drugiej komendy.
        command.assert_not_called()
    finally:
        window.process = None
        window.close()

def test_gui_shows_cli_error_instead_of_success(tmp_path, qapp):
    """Nieudana operacja CLI powinna wyświetlić błąd."""
    window = ArchiveWindow(initial_folder=tmp_path)

    try:
        # Symulujemy zakończenie operacji błędem.
        window.operation = "pack"
        window.output_stdout = ""
        window.output_stderr = "Uszkodzone dane archiwum"
        window.finished_handled = False

        with patch("main.QMessageBox.critical") as error_message:
            with patch("main.QMessageBox.information") as info_message:
                window.finish_operation(False, "Kod wyjścia: 1")

        error_message.assert_called_once()

        assert "Uszkodzone dane archiwum" in error_message.call_args.args[2]

        # Nie może pojawić się komunikat o sukcesie.
        info_message.assert_not_called()

        # Stan operacji powinien zostać wyczyszczony.
        assert window.operation is None
        assert window.process is None
        assert window.finished_handled is True
    finally:
        window.close()


def test_gui_handles_cancelled_operation(tmp_path, qapp):
    """Anulowana operacja nie powinna być uznana za sukces."""
    window = ArchiveWindow(initial_folder=tmp_path)

    try:
        window.operation = "pack"
        window.was_cancelled = True
        window.finished_handled = False
        window.output_stdout = ""
        window.output_stderr = ""

        with patch("main.QMessageBox.information") as info:
            with patch("main.QMessageBox.critical") as error:
                window.finish_operation(False, "Kod wyjścia: 1")

        info.assert_called_once()
        assert info.call_args.args[1] == "Anulowano"
        assert "przerwane" in info.call_args.args[2]

        error.assert_not_called()

        assert window.operation is None
        assert window.process is None
        assert window.finished_handled is True
    finally:
        window.close()


from PySide6.QtCore import QProcess


def test_gui_handles_cli_failed_to_start(tmp_path, qapp):
    """GUI powinno zgłosić błąd, gdy proces CLI nie może się uruchomić."""
    window = ArchiveWindow(initial_folder=tmp_path)

    try:
        # Symulujemy nieudaną próbę uruchomienia procesu.
        window.process = QProcess(window)
        window.operation = "pack"
        window.finished_handled = False

        with patch("main.QMessageBox.critical") as error_message:
            window.process_error(QProcess.ProcessError.FailedToStart)

        error_message.assert_called_once()
        assert "Nie udało się uruchomić programu CLI" in error_message.call_args.args[2]

        # Sprawdzamy, czy GUI wyczyściło stan operacji.
        assert window.process is None
        assert window.operation is None
        assert window.finished_handled is True
    finally:
        window.close()
