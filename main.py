import os
import sys
import shutil
import threading
from pathlib import Path
from datetime import datetime

from PySide6.QtCore import Qt, QUrl, QThread, Signal, QTimer
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QLabel,
    QPushButton, QFileDialog, QMessageBox, QLineEdit, QTreeWidget, QTreeWidgetItem,
    QHeaderView, QFrame, QStyle, QProgressDialog, QDialog, QMenu
)
from cli_wrapper import make_backend, CliConfigError, OperationCancelled

BASE_DIR = Path(__file__).resolve().parent


class ArchiveTask(QThread):
    """Archive operations run off the GUI thread; CLI processes can be cancelled."""
    succeeded = Signal(object)
    failed = Signal(str)
    cancelled = Signal()
    progress_updated = Signal(int, str)

    def __init__(self, backend, operation, args, parent=None):
        super().__init__(parent)
        self.backend = backend
        self.operation = operation
        self.arguments = args
        self.cancel_event = threading.Event()

    def cancel(self):
        self.cancel_event.set()

    def report_progress(self, percent, message):
        self.progress_updated.emit(-1 if percent is None else int(percent), str(message))

    def run(self):
        try:
            result = getattr(self.backend, self.operation)(
                *self.arguments, cancel_event=self.cancel_event, progress=self.report_progress
            )
            if self.cancel_event.is_set():
                self.cancelled.emit()
            else:
                self.succeeded.emit(result)
        except OperationCancelled:
            self.cancelled.emit()
        except Exception as exc:
            self.failed.emit(str(exc))


class ArchiveWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('SARD.INE')
        self.resize(1240, 790)
        self.setMinimumSize(1080, 590)
        self.folder = Path.home()
        self.expanded = True
        self.backend_error = None
        try:
            self.archive_backend = make_backend(BASE_DIR / 'cli_config.json')
        except CliConfigError as exc:
            self.backend_error = str(exc)
            from archive_backend import ZipArchiveBackend
            self.archive_backend = ZipArchiveBackend()
        self.archive_task = None
        self.operation_dialog = None
        self.setup_ui()
        self.refresh()
        if self.backend_error:
            QTimer.singleShot(0, lambda: QMessageBox.warning(
                self, 'Konfiguracja CLI',
                'Konfiguracja CLI zawiera błąd. Do czasu poprawienia działa tryb ZIP.\n\n'
                + self.backend_error
            ))

    def setup_ui(self):
        root = QWidget(objectName='root')
        self.setCentralWidget(root)
        outer = QHBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # Navigator retains its own sidebar. No duplicated archive action buttons here.
        self.sidebar = QFrame(objectName='sidebar')
        self.sidebar.setFixedWidth(220)
        side = QVBoxLayout(self.sidebar)
        side.setContentsMargins(14, 18, 14, 16)
        side.setSpacing(10)

        brand = QHBoxLayout()
        brand.setSpacing(8)
        self.brand_title = QLabel('SARD.INE')
        self.brand_title.setObjectName('brandTitle')
        brand.addWidget(self.brand_title, 1)
        side.addLayout(brand)

        side.addSpacing(12)
        self.nav_title = QLabel('SZYBKI DOSTĘP', objectName='navTitle')
        side.addWidget(self.nav_title)
        self.nav_buttons = []
        shortcuts = [
            ('Folder domowy', self.folder_home, 'Dom'),
            ('Pulpit', self.folder_desktop, 'Pulpit'),
            ('Dokumenty', self.folder_documents, 'Dok.'),
            ('Pobrane', self.folder_downloads, 'Pobr.'),
            ('Wyżej', self.up, 'Wyżej'),
            ('Wybierz folder...', self.select_folder, 'Folder'),
        ]
        for name, callback, short_label in shortcuts:
            btn = QPushButton(name, objectName='navButton')
            btn.setCursor(Qt.PointingHandCursor)
            btn.setToolTip(name)
            btn.clicked.connect(callback)
            side.addWidget(btn)
            self.nav_buttons.append((btn, name, short_label))

        side.addStretch(1)
        self.toggle = QPushButton('Zwiń panel', objectName='toggle')
        self.toggle.clicked.connect(self.toggle_sidebar)
        side.addWidget(self.toggle)
        outer.addWidget(self.sidebar)

        main = QWidget(objectName='main')
        content = QVBoxLayout(main)
        content.setContentsMargins(16, 16, 16, 12)
        content.setSpacing(12)

        header = QHBoxLayout()
        title = QLabel('Pliki i foldery', objectName='title')
        header.addWidget(title)
        header.addStretch(1)
        content.addLayout(header)

        # Zachowujemy oryginalny, poziomy układ: ścieżka + działania (bez ozdobnych ikon).
        tools = QFrame(objectName='tools')
        tools_row = QHBoxLayout(tools)
        tools_row.setContentsMargins(10, 10, 10, 10)
        tools_row.setSpacing(7)
        path_box = QWidget()
        path_layout = QVBoxLayout(path_box)
        path_layout.setContentsMargins(0, 0, 0, 0)
        path_layout.setSpacing(5)
        path_layout.addWidget(QLabel('Ścieżka folderu', objectName='sectionLabel'))
        self.path_edit = QLineEdit()
        self.path_edit.setMinimumWidth(150)
        self.path_edit.returnPressed.connect(self.open_path)
        path_layout.addWidget(self.path_edit)
        tools_row.addWidget(path_box, 1)

        for name, callback in [
            ('Dodaj', self.add_file),
            ('Spakuj', self.create_zip),
            ('Wypakuj', self.extract_zip),
            ('Otwórz', self.preview),
            ('Usuń', self.delete_item),
            ('Odśwież', self.refresh),
        ]:
            btn = QPushButton(name, objectName='actionButton')
            btn.setCursor(Qt.PointingHandCursor)
            btn.setToolTip(name)
            btn.clicked.connect(callback)
            tools_row.addWidget(btn, 0, Qt.AlignBottom)
        content.addWidget(tools)

        self.tree = QTreeWidget()
        self.tree.setColumnCount(4)
        self.tree.setHeaderLabels(['Nazwa', 'Typ', 'Rozmiar', 'Zmodyfikowany'])
        self.tree.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for col in (1, 2, 3):
            self.tree.header().setSectionResizeMode(col, QHeaderView.ResizeMode.ResizeToContents)
        self.tree.setSelectionMode(QTreeWidget.SelectionMode.ExtendedSelection)
        self.tree.setAlternatingRowColors(True)
        self.tree.itemDoubleClicked.connect(self.activate_item)
        self.tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self.tree_context_menu)
        content.addWidget(self.tree, 1)

        bottom = QHBoxLayout()
        self.status = QLabel()
        self.status.setObjectName('status')
        bottom.addWidget(self.status)
        bottom.addStretch()
        content.addLayout(bottom)
        outer.addWidget(main, 1)

        self.setStyleSheet('''
            QWidget { font: 10pt "Segoe UI"; color: #29445b; }
            QWidget#root, QWidget#main { background: #fbf8f4; }
            QFrame#sidebar {
                background: #fff4e7;
                border-right: 1px solid #e7d3bd;
            }
            QLabel#brandTitle {
                background: transparent;
                font-size: 20px;
                font-weight: 800;
                color: #874a1a;
            }
            QLabel#navTitle {
                background: transparent;
                color: #986841;
                font-size: 9pt;
                font-weight: 700;
                padding: 6px 5px;
            }
            QLabel#title {
                font-size: 21px;
                font-weight: 750;
                color: #874a1a;
            }
            QLabel#sectionLabel { font-weight: 650; color: #895322; }
            QFrame#tools {
                background: #fffdf9;
                border: 1px solid #dccbb8;
                border-radius: 12px;
            }
            QPushButton#navButton, QPushButton#toggle {
                background: transparent;
                text-align: left;
                border: 0;
                border-radius: 8px;
                padding: 9px 10px;
                min-height: 24px;
            }
            QPushButton#navButton:hover, QPushButton#toggle:hover { background: #ffe6ca; }
            QPushButton#toggle { color: #976035; border: 1px solid #ead2b8; }
            QPushButton#actionButton {
                background: white;
                border: 1px solid #e0cdb8;
                border-radius: 9px;
                min-width: 65px;
                min-height: 40px;
                padding: 6px 7px;
                font-weight: 600;
            }
            QPushButton#actionButton:hover { background: #fff1df; border-color: #eab17d; }
            QPushButton#actionButton:pressed { background: #ffe2bb; }
            QLineEdit {
                background: white;
                padding: 9px 10px;
                border: 1px solid #d6c4b2;
                border-radius: 8px;
                min-height: 20px;
            }
            QTreeWidget {
                background: white;
                border: 1px solid #deceb9;
                border-radius: 10px;
                alternate-background-color: #fffaf4;
                outline: none;
                selection-background-color: #ffe0bb;
                selection-color: #50351c;
            }
            QTreeWidget::item { padding: 5px 4px; min-height: 26px; }
            QHeaderView::section {
                background: #fff2e3;
                border: 0;
                border-bottom: 1px solid #e5d2bf;
                padding: 9px;
                color: #76451c;
                font-weight: 600;
            }
            QLabel#status { color: #896d53; padding: 3px 2px; }
        ''')

    def toggle_sidebar(self):
        self.expanded = not self.expanded
        self.sidebar.setFixedWidth(220 if self.expanded else 80)
        self.brand_title.setText('SARD.INE' if self.expanded else 'S.')
        self.nav_title.setVisible(self.expanded)
        self.toggle.setText('Zwiń panel' if self.expanded else 'Rozwiń')
        self.toggle.setToolTip('Zwiń lub rozwiń boczny panel')
        for button, name, short_label in self.nav_buttons:
            button.setText(name if self.expanded else short_label)

    def folder_home(self):
        self.set_folder(Path.home())

    def folder_desktop(self):
        self.set_folder(Path.home() / 'Desktop')

    def folder_documents(self):
        self.set_folder(Path.home() / 'Documents')

    def folder_downloads(self):
        self.set_folder(Path.home() / 'Downloads')

    def set_folder(self, path):
        path = Path(path)
        if not path.is_dir():
            QMessageBox.information(self, 'Folder niedostępny', f'Nie znaleziono folderu:\n{path}')
            return
        self.folder = path
        self.refresh()

    def refresh(self):
        self.path_edit.setText(str(self.folder))
        self.tree.clear()
        try:
            entries = sorted(self.folder.iterdir(), key=lambda p: (not p.is_dir(), p.name.casefold()))
        except OSError as exc:
            QMessageBox.warning(self, 'Błąd', f'Nie można odczytać folderu:\n{exc}')
            return
        for path in entries:
            try:
                is_dir = path.is_dir()
                stat = path.stat()
                kind = 'Folder' if is_dir else ('Archiwum ' + self.archive_backend.extension if path.suffix.lower() == self.archive_backend.extension else 'Plik')
                size = '—' if is_dir else self.size_text(stat.st_size)
                date = datetime.fromtimestamp(stat.st_mtime).strftime('%d.%m.%Y %H:%M')
                item = QTreeWidgetItem([path.name, kind, size, date])
                item.setIcon(0, self.style().standardIcon(QStyle.SP_DirIcon if is_dir else QStyle.SP_FileIcon))
                item.setData(0, Qt.ItemDataRole.UserRole, str(path))
                self.tree.addTopLevelItem(item)
            except OSError:
                continue
        self.status.setText(f'Elementów: {self.tree.topLevelItemCount()}  |  Folder: {self.folder}')

    @staticmethod
    def size_text(n):
        for unit in ('B', 'KB', 'MB', 'GB'):
            if n < 1024 or unit == 'GB':
                return f'{n:.1f} {unit}' if unit != 'B' else f'{n} B'
            n /= 1024

    def selected_paths(self):
        return [Path(item.data(0, Qt.ItemDataRole.UserRole)) for item in self.tree.selectedItems()]

    def select_folder(self):
        selected = QFileDialog.getExistingDirectory(self, 'Wybierz folder', str(self.folder))
        if selected:
            self.folder = Path(selected)
            self.refresh()

    def open_path(self):
        path = Path(self.path_edit.text().strip().strip('"')).expanduser()
        if path.is_dir():
            self.folder = path
            self.refresh()
        else:
            QMessageBox.warning(self, 'Nie znaleziono', 'Podana ścieżka nie jest folderem.')
            self.path_edit.setText(str(self.folder))

    def up(self):
        self.folder = self.folder.parent
        self.refresh()

    def activate_item(self, item, column):
        path = Path(item.data(0, Qt.ItemDataRole.UserRole))
        if path.is_dir():
            self.folder = path
            self.refresh()
        elif self.is_archive(path):
            self.run_archive_task('list_files', (path,), 'Odczyt zawartości', path)
        else:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def is_archive(self, path):
        return path.is_file() and path.suffix.lower() == self.archive_backend.extension

    def tree_context_menu(self, pos):
        item = self.tree.itemAt(pos)
        if item is None:
            return
        path = Path(item.data(0, Qt.ItemDataRole.UserRole))
        if not self.is_archive(path):
            return
        menu = QMenu(self)
        listing = menu.addAction('Pokaż zawartość archiwum')
        verifying = menu.addAction('Testuj integralność archiwum')
        selected_action = menu.exec(self.tree.viewport().mapToGlobal(pos))
        if selected_action == listing:
            self.run_archive_task('list_files', (path,), 'Odczyt zawartości', path)
        elif selected_action == verifying:
            self.run_archive_task('verify', (path,), 'Test integralności', path)

    def preview(self):
        paths = self.selected_paths()
        if not paths:
            QMessageBox.information(self, 'Podgląd', 'Najpierw zaznacz plik lub folder.')
            return
        if self.is_archive(paths[0]):
            self.run_archive_task('list_files', (paths[0],), 'Odczyt zawartości', paths[0])
        else:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(paths[0])))

    def add_file(self):
        files, _ = QFileDialog.getOpenFileNames(self, 'Wybierz pliki do skopiowania')
        if not files:
            return
        copied = 0
        for src in files:
            src_path = Path(src)
            target = self.folder / src_path.name
            if src_path.resolve() == target.resolve():
                continue
            if target.exists():
                answer = QMessageBox.question(self, 'Plik istnieje', f'Nadpisać {target.name}?')
                if answer != QMessageBox.StandardButton.Yes:
                    continue
            try:
                shutil.copy2(src_path, target)
                copied += 1
            except OSError as exc:
                QMessageBox.warning(self, 'Błąd kopiowania', str(exc))
        self.refresh()
        if copied:
            QMessageBox.information(self, 'Gotowe', f'Skopiowano plików: {copied}')

    def create_zip(self):
        paths = self.selected_paths()
        if not paths:
            QMessageBox.information(self, 'Spakuj', 'Zaznacz pliki lub foldery na liście (Ctrl + klik).')
            return
        ext = self.archive_backend.extension
        destination, _ = QFileDialog.getSaveFileName(
            self, 'Zapisz archiwum', str(self.folder / ('archiwum' + ext)),
            self.archive_backend.file_filter
        )
        if not destination:
            return
        dest_path = Path(destination)
        if dest_path.suffix.lower() != ext:
            dest_path = dest_path.with_suffix(ext)
        if any(p.resolve() == dest_path.resolve() for p in paths):
            QMessageBox.warning(self, 'Błąd', 'Nie można zapisać archiwum w pliku, który jest pakowany.')
            return
        if dest_path.exists() and QMessageBox.question(
            self, 'Nadpisanie archiwum', f'Plik już istnieje:\n{dest_path}\n\nNadpisać go?',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        ) != QMessageBox.StandardButton.Yes:
            return
        self.run_archive_task('pack', (paths, dest_path), 'Pakowanie archiwum', dest_path)

    def extract_zip(self):
        paths = [p for p in self.selected_paths() if self.is_archive(p)]
        if paths:
            source = paths[0]
        else:
            filename, _ = QFileDialog.getOpenFileName(
                self, 'Wybierz archiwum', str(self.folder), self.archive_backend.file_filter
            )
            if not filename:
                return
            source = Path(filename)
        target = QFileDialog.getExistingDirectory(self, 'Gdzie wypakować?', str(self.folder))
        if not target:
            return
        self.run_archive_task('unpack', (source, Path(target)), 'Wypakowywanie archiwum', source)

    def run_archive_task(self, operation, arguments, label, subject):
        if self.archive_task is not None:
            QMessageBox.information(self, 'Operacja w toku', 'Najpierw zakończ bieżącą operację.')
            return
        task = ArchiveTask(self.archive_backend, operation, arguments, self)
        self.archive_task = task
        dialog = QProgressDialog(label + '...', 'Anuluj', 0, 0, self)
        dialog.setWindowTitle('SARD.INE')
        dialog.setMinimumDuration(0)
        dialog.setAutoClose(False)
        dialog.setAutoReset(False)
        dialog.setWindowModality(Qt.WindowModal)
        self.operation_dialog = dialog
        dialog.canceled.connect(task.cancel)
        task.progress_updated.connect(self.update_operation_progress)
        task.succeeded.connect(lambda result: self.operation_success(operation, subject, result))
        task.failed.connect(self.operation_failed)
        task.cancelled.connect(self.operation_cancelled)
        task.finished.connect(self.operation_finished)
        dialog.show()
        task.start()

    def update_operation_progress(self, percent, message):
        dlg = self.operation_dialog
        if dlg is None or self.archive_task is None:
            return
        if percent >= 0:
            if dlg.maximum() == 0:
                dlg.setRange(0, 100)
            dlg.setValue(max(0, min(100, percent)))
        if message:
            dlg.setLabelText('Przetwarzanie: ' + message[:110])

    def hide_operation_dialog(self):
        if self.operation_dialog is not None:
            self.operation_dialog.hide()

    def operation_failed(self, message):
        self.hide_operation_dialog()
        QMessageBox.critical(self, 'Błąd operacji', message)

    def operation_cancelled(self):
        self.hide_operation_dialog()
        QMessageBox.information(self, 'Anulowano', 'Operacja została anulowana.')

    def operation_success(self, operation, subject, result):
        self.hide_operation_dialog()
        if operation == 'list_files':
            self.show_archive_listing(subject, result)
        elif operation == 'verify':
            QMessageBox.information(self, 'Test archiwum', str(result))
        elif operation == 'pack':
            self.refresh()
            QMessageBox.information(self, 'Gotowe', f'Utworzono archiwum:\n{subject}')
        elif operation == 'unpack':
            self.refresh()
            QMessageBox.information(self, 'Gotowe', f'Wypakowano archiwum:\n{subject}')

    def show_archive_listing(self, archive, entries):
        dialog = QDialog(self)
        dialog.setWindowTitle('Zawartość: ' + archive.name)
        dialog.resize(760, 480)
        layout = QVBoxLayout(dialog)
        tree = QTreeWidget()
        tree.setHeaderLabels(['Ścieżka w archiwum', 'Rozmiar (B)', 'Algorytm'])
        tree.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for entry in entries:
            tree.addTopLevelItem(QTreeWidgetItem([
                str(entry.get('path', '')),
                str(entry.get('size', '')),
                str(entry.get('method', '')),
            ]))
        layout.addWidget(tree)
        dialog.exec()

    def operation_finished(self):
        if self.operation_dialog is not None:
            self.operation_dialog.hide()
            self.operation_dialog.deleteLater()
            self.operation_dialog = None
        if self.archive_task is not None:
            self.archive_task.deleteLater()
            self.archive_task = None

    def closeEvent(self, event):
        if self.archive_task is not None and self.archive_task.isRunning():
            QMessageBox.information(
                self, 'Operacja w toku', 'Anuluj operację i zaczekaj na jej zakończenie przed zamknięciem okna.'
            )
            event.ignore()
            return
        super().closeEvent(event)

    def delete_item(self):
        paths = self.selected_paths()
        if not paths:
            QMessageBox.information(self, 'Usuń', 'Zaznacz pliki do usunięcia.')
            return
        if QMessageBox.question(self, 'Potwierdzenie', f'Przenieść do Kosza elementów: {len(paths)}?') != QMessageBox.StandardButton.Yes:
            return
        try:
            from send2trash import send2trash
            for path in paths:
                send2trash(str(path))
            self.refresh()
        except Exception as exc:
            QMessageBox.warning(self, 'Błąd', str(exc))

    def about(self):
        QMessageBox.information(
            self, 'Informacje',
            'SARD.INE — Navigator.\n\n'
            'Zachowano oryginalny układ GUI 2.\n'
            'Archiwizacja korzysta z wrappera CLI po ustawieniu cli_config.json.\n'
            'Bez podłączonego CLI działa prawdziwy ZIP. Pliki .sard wymagają silnika CLI.'
        )


if __name__ == '__main__':
    app = QApplication(sys.argv)
    window = ArchiveWindow()
    window.show()
    sys.exit(app.exec())
