"""SARD.INE desktop GUI frontend backed by xyz.py CLI."""

from __future__ import annotations

import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QFileInfo, QProcess, QSize, Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFileIconProvider,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QProgressDialog,
    QPushButton,
    QStyle,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from cli_bridge import CliBridge, CliConfigurationError

BASE_DIR = Path(__file__).resolve().parent
ASSETS_DIR = BASE_DIR / "assets"
LOGO_PATH = ASSETS_DIR / "logo.png"

CONTAINER_LINE_RE = re.compile(
    r"^\s*Container:\s*(?P<name>.+?)\s+\("
    r"Format:\s*(?P<format>[^,)]+),\s*"
    r"Compression:\s*(?P<compression>[^,)]+),\s*"
    r"SardSize:\s*(?P<sard_size>\d+)\s*bytes,\s*"
    r"Stored:\s*(?P<stored>\d+)\s*bytes"
    r"(?:,\s*SHA256:\s*(?P<sha256>[0-9a-fA-F]+))?"
    r"\)\s*$"
)

METADATA_LINE_RE = re.compile(
    r"^\s*-\s+(?P<name>.+?)\s+\("
    r"Size:\s*(?P<size>\d+)\s*bytes,\s*"
    r"Offset:\s*(?P<offset>\d+)"
    r"(?:,\s*Compression:\s*(?P<compression>[^,)]+))?"
    r"(?:,\s*Stored:\s*(?P<stored>\d+)\s*bytes)?"
    r"(?:,\s*SHA256:\s*(?P<sha256>[0-9a-fA-F]+))?"
    r"\)\s*$"
)

COMPRESSION_OPTIONS = [
    ("Huffman + LZW (.sard.ine)", "huffman+lzw"),
    ("LZW (.sard.ine)", "lzw"),
    ("Huffman (.sard.ine)", "huffman"),
    ("Brak — archiwum (.sard)", "none"),
]

ARCHIVE_KIND_LABELS = {
    "sard.ine": "Archiwum .sard.ine",
    "sard": "Archiwum .sard",
    "ine": "Kompresja .ine",
    "xyz": "Archiwum .xyz",
}

PIXEL_GLYPHS = {
    "up": [
        "00100",
        "01110",
        "10101",
        "00100",
        "00100",
    ],
    "folder": [
        "11000",
        "11111",
        "10001",
        "10001",
        "11111",
    ],
    "add": [
        "00100",
        "00100",
        "11111",
        "00100",
        "00100",
    ],
    "pack": [
        "10101",
        "10101",
        "01110",
        "00100",
        "11111",
    ],
    "unpack": [
        "00100",
        "00100",
        "10101",
        "01110",
        "00100",
    ],
    "open": [
        "00000",
        "01110",
        "00000",
        "11111",
        "00000",
    ],
    "delete": [
        "10001",
        "01010",
        "00100",
        "01010",
        "10001",
    ],
    "refresh": [
        "01110",
        "10001",
        "10011",
        "10000",
        "01110",
    ],
}

APP_STYLESHEET = """
    QWidget { font: 10pt "Segoe UI"; color: #29445b; }
    QWidget#root, QWidget#main, QDialog { background: #fbf8f4; }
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
        min-width: 72px;
        min-height: 40px;
        padding: 6px 9px;
        font-weight: 600;
    }
    QPushButton#actionButton:hover { background: #fff1df; border-color: #eab17d; }
    QPushButton#actionButton:pressed { background: #ffe2bb; }
    QLineEdit, QComboBox#compressionCombo {
        background: white;
        padding: 7px 10px;
        border: 1px solid #d6c4b2;
        border-radius: 8px;
        min-height: 22px;
    }
    QComboBox#compressionCombo {
        min-width: 215px;
        font-weight: 600;
        color: #6b3d17;
    }
    QComboBox#compressionCombo:hover {
        border-color: #eab17d;
        background: #fffdf9;
    }
    QComboBox#compressionCombo QAbstractItemView {
        background: white;
        border: 1px solid #d6c4b2;
        selection-background-color: #ffe0bb;
        selection-color: #50351c;
    }
    QTreeWidget, QPlainTextEdit {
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
"""


def build_sardine_action_icon(action_key: str) -> QIcon:
    """Draws a crisp pixel-art sardine-tin icon with a color badge for actions."""
    pixmap = QPixmap(24, 24)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)

    painter.fillRect(1, 3, 20, 15, QColor("#542e12"))
    painter.fillRect(2, 4, 18, 13, QColor("#d9a26c"))
    painter.fillRect(3, 5, 16, 11, QColor("#964319"))

    painter.fillRect(5, 7, 9, 4, QColor("#4d8ed4"))
    painter.fillRect(5, 10, 8, 2, QColor("#f7eed6"))
    painter.fillRect(14, 7, 2, 1, QColor("#2a5f9e"))
    painter.fillRect(14, 10, 2, 1, QColor("#2a5f9e"))
    painter.fillRect(13, 8, 2, 2, QColor("#2a5f9e"))
    painter.fillRect(6, 8, 1, 1, QColor("#221710"))

    painter.fillRect(3, 14, 16, 2, QColor("#d97724"))

    badge_x, badge_y = 13, 13
    painter.fillRect(badge_x, badge_y, 10, 10, QColor("#542e12"))
    painter.fillRect(badge_x + 1, badge_y + 1, 8, 8, QColor("#e87b22"))

    glyph = PIXEL_GLYPHS.get(action_key, PIXEL_GLYPHS["open"])
    white = QColor("#ffffff")
    for row_idx, row in enumerate(glyph):
        for col_idx, bit in enumerate(row):
            if bit == "1":
                painter.fillRect(
                    badge_x + 2 + col_idx, badge_y + 2 + row_idx, 1, 1, white
                )

    painter.end()
    return QIcon(pixmap)


def format_size(n: int) -> str:
    """Formats byte size into human-readable units."""
    value = float(n)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            return f"{value:.1f} {unit}" if unit != "B" else f"{int(value)} B"
        value /= 1024


class ArchiveMetadataDialog(QDialog):
    """Displays parsed .sard / .ine / .sard.ine metadata entries or raw CLI output."""

    def __init__(self, archive_path: Path, raw_output: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Zawartość — {archive_path.name}")
        self.resize(860, 500)
        self.setStyleSheet(APP_STYLESHEET)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 14)
        layout.setSpacing(10)

        header = QLabel(f"Kontener: {archive_path}", objectName="sectionLabel")
        header.setWordWrap(True)
        layout.addWidget(header)

        container_info = self._parse_container(raw_output)
        if container_info is not None:
            sard_sz = container_info["sard_size"]
            stored_sz = container_info["stored"]
            pct = (1.0 - stored_sz / sard_sz) * 100.0 if sard_sz > 0 else 0.0
            banner = QLabel(
                f"Format: {container_info['format']}  |  "
                f"Kompresja: {container_info['compression']}  |  "
                f"Warstwa .sard: {format_size(sard_sz)} → Zapisano: {format_size(stored_sz)} "
                f"(redukcja: {pct:.1f}%)",
                objectName="status",
            )
            banner.setWordWrap(True)
            layout.addWidget(banner)

        entries = self._parse_entries(raw_output)
        if entries:
            tree = QTreeWidget()
            tree.setColumnCount(5)
            tree.setHeaderLabels(["Nazwa", "Rozmiar", "Zapisano", "Kompresja", "SHA-256"])
            tree.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
            for col in (1, 2, 3, 4):
                tree.header().setSectionResizeMode(
                    col, QHeaderView.ResizeMode.ResizeToContents
                )
            tree.setAlternatingRowColors(True)

            total_raw = 0
            total_stored = 0
            has_per_entry_stored = False
            for entry in entries:
                size = entry["size"]
                if entry["stored"] is not None:
                    has_per_entry_stored = True
                    stored = entry["stored"]
                else:
                    stored = size
                total_raw += size
                total_stored += stored
                sha_short = (
                    entry["sha256"][:16] + "…"
                    if entry["sha256"] and len(entry["sha256"]) > 16
                    else (entry["sha256"] or "—")
                )
                item = QTreeWidgetItem(
                    [
                        entry["name"],
                        format_size(size),
                        format_size(stored) if entry["stored"] is not None else "—",
                        entry["compression"] or ("brak (.sard)" if container_info else "—"),
                        sha_short,
                    ]
                )
                if entry["sha256"]:
                    item.setToolTip(4, entry["sha256"])
                tree.addTopLevelItem(item)

            layout.addWidget(tree, 1)
            if container_info is not None:
                summary_text = (
                    f"Wpisów w .sard: {len(entries)}  |  "
                    f"Suma plików: {format_size(total_raw)}  |  "
                    f"Rozmiar pliku .sard.ine: {format_size(container_info['stored'])}"
                )
            elif has_per_entry_stored and total_raw > 0:
                saved_pct = (1.0 - total_stored / total_raw) * 100.0
                summary_text = (
                    f"Wpisów: {len(entries)}  |  Oryginał: {format_size(total_raw)}  |  "
                    f"Zapisano: {format_size(total_stored)}  |  Oszczędność: {saved_pct:.1f}%"
                )
            else:
                summary_text = (
                    f"Wpisów: {len(entries)}  |  Łączny rozmiar danych: {format_size(total_raw)}"
                )
            summary = QLabel(summary_text, objectName="status")
            layout.addWidget(summary)
        else:
            text_box = QPlainTextEdit()
            text_box.setReadOnly(True)
            text_box.setPlainText(raw_output or "CLI nie zwróciło danych.")
            layout.addWidget(text_box, 1)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self.accept)
        layout.addWidget(buttons)

    @staticmethod
    def _parse_container(raw_output: str):
        for line in raw_output.splitlines():
            match = CONTAINER_LINE_RE.match(line)
            if match:
                return {
                    "name": match.group("name"),
                    "format": match.group("format").strip(),
                    "compression": match.group("compression").strip(),
                    "sard_size": int(match.group("sard_size")),
                    "stored": int(match.group("stored")),
                    "sha256": match.group("sha256"),
                }
        return None

    @staticmethod
    def _parse_entries(raw_output: str):
        parsed = []
        for line in raw_output.splitlines():
            match = METADATA_LINE_RE.match(line)
            if match:
                parsed.append(
                    {
                        "name": match.group("name"),
                        "size": int(match.group("size")),
                        "offset": int(match.group("offset")),
                        "compression": match.group("compression"),
                        "stored": (
                            int(match.group("stored"))
                            if match.group("stored") is not None
                            else None
                        ),
                        "sha256": match.group("sha256"),
                    }
                )
        return parsed


class ArchiveWindow(QMainWindow):
    """Main SARD.INE file navigator and archive GUI window."""

    def __init__(self, initial_folder: Path | None = None):
        super().__init__()
        self.setWindowTitle("SARD.INE")
        self.resize(1240, 790)
        self.setMinimumSize(1080, 590)

        self.logo_pixmap = QPixmap(str(LOGO_PATH)) if LOGO_PATH.is_file() else QPixmap()
        self.archive_icon = (
            QIcon(self.logo_pixmap)
            if not self.logo_pixmap.isNull()
            else build_sardine_action_icon("pack")
        )
        if not self.logo_pixmap.isNull():
            self.setWindowIcon(self.archive_icon)

        self.icon_provider = QFileIconProvider()
        self.folder = (
            Path(initial_folder)
            if initial_folder and Path(initial_folder).is_dir()
            else Path.home()
        )
        self.expanded = True
        self.cli_error = None
        try:
            self.cli = CliBridge(BASE_DIR / "cli_config.json")
        except CliConfigurationError as exc:
            self.cli = None
            self.cli_error = str(exc)

        self.process = None
        self.progress_dialog = None
        self.output_stdout = ""
        self.output_stderr = ""
        self.operation = None
        self.current_archive: Path | None = None
        self.was_cancelled = False
        self.finished_handled = False

        self.setup_ui()
        self.refresh()
        if self.cli_error:
            QTimer.singleShot(
                0,
                lambda: QMessageBox.warning(
                    self, "Konfiguracja CLI", self.cli_error
                ),
            )

    def setup_ui(self):
        root = QWidget(objectName="root")
        self.setCentralWidget(root)
        outer = QHBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self.sidebar = QFrame(objectName="sidebar")
        self.sidebar.setFixedWidth(220)
        side = QVBoxLayout(self.sidebar)
        side.setContentsMargins(14, 18, 14, 16)
        side.setSpacing(10)

        self.brand_row = QHBoxLayout()
        self.brand_row.setSpacing(10)
        self.brand_logo = QLabel()
        self.brand_logo.setFixedSize(44, 44)
        self.brand_logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        if not self.logo_pixmap.isNull():
            self.brand_logo.setPixmap(
                self.logo_pixmap.scaled(
                    44,
                    44,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
        self.brand_row.addWidget(self.brand_logo)

        self.brand_title = QLabel("SARD.INE", objectName="brandTitle")
        self.brand_row.addWidget(self.brand_title, 1)
        side.addLayout(self.brand_row)

        side.addSpacing(12)
        self.nav_title = QLabel("SZYBKI DOSTĘP", objectName="navTitle")
        side.addWidget(self.nav_title)

        self.nav_buttons = []
        shortcuts = [
            ("Folder domowy", self.folder_home, "Dom", self._folder_icon(Path.home())),
            ("Pulpit", self.folder_desktop, "Pulpit", self._folder_icon(Path.home() / "Desktop")),
            ("Dokumenty", self.folder_documents, "Dok.", self._folder_icon(Path.home() / "Documents")),
            ("Pobrane", self.folder_downloads, "Pobr.", self._folder_icon(Path.home() / "Downloads")),
            ("Wyżej", self.up, "Wyżej", build_sardine_action_icon("up")),
            ("Wybierz folder...", self.select_folder, "Folder", build_sardine_action_icon("folder")),
        ]
        for name, callback, short_label, icon in shortcuts:
            btn = QPushButton(name, objectName="navButton")
            btn.setIcon(icon)
            btn.setIconSize(QSize(20, 20))
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setToolTip(name)
            btn.clicked.connect(callback)
            side.addWidget(btn)
            self.nav_buttons.append((btn, name, short_label))

        side.addStretch(1)
        self.toggle = QPushButton("Zwiń panel", objectName="toggle")
        self.toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        self.toggle.clicked.connect(self.toggle_sidebar)
        side.addWidget(self.toggle)
        outer.addWidget(self.sidebar)

        main = QWidget(objectName="main")
        content = QVBoxLayout(main)
        content.setContentsMargins(16, 16, 16, 12)
        content.setSpacing(12)

        header = QHBoxLayout()
        title = QLabel("Pliki i foldery", objectName="title")
        header.addWidget(title)
        header.addStretch(1)

        compression_label = QLabel("Kompresja:", objectName="sectionLabel")
        header.addWidget(compression_label)
        self.compression_combo = QComboBox(objectName="compressionCombo")
        self.compression_combo.setCursor(Qt.CursorShape.PointingHandCursor)
        self.compression_combo.setToolTip(
            "Algorytm kompresji (.sard bez kompresji albo .sard.ine / .ine z kompresją)"
        )
        for label, value in COMPRESSION_OPTIONS:
            self.compression_combo.addItem(label, value)
        header.addWidget(self.compression_combo)
        content.addLayout(header)

        tools = QFrame(objectName="tools")
        tools_row = QHBoxLayout(tools)
        tools_row.setContentsMargins(10, 10, 10, 10)
        tools_row.setSpacing(7)

        path_box = QWidget()
        path_layout = QVBoxLayout(path_box)
        path_layout.setContentsMargins(0, 0, 0, 0)
        path_layout.setSpacing(5)
        path_layout.addWidget(QLabel("Ścieżka folderu", objectName="sectionLabel"))
        self.path_edit = QLineEdit()
        self.path_edit.setMinimumWidth(150)
        self.path_edit.returnPressed.connect(self.open_path)
        path_layout.addWidget(self.path_edit)
        tools_row.addWidget(path_box, 1)

        action_specs = [
            ("Dodaj", self.add_file, "add"),
            ("Spakuj", self.pack_archive, "pack"),
            ("Wypakuj", self.unpack_archive, "unpack"),
            ("Otwórz", self.preview, "open"),
            ("Usuń", self.delete_item, "delete"),
            ("Odśwież", self.refresh, "refresh"),
        ]
        for name, callback, icon_key in action_specs:
            btn = QPushButton(name, objectName="actionButton")
            btn.setIcon(build_sardine_action_icon(icon_key))
            btn.setIconSize(QSize(22, 22))
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setToolTip(name)
            btn.clicked.connect(callback)
            tools_row.addWidget(btn, 0, Qt.AlignmentFlag.AlignBottom)
        content.addWidget(tools)

        self.tree = QTreeWidget()
        self.tree.setColumnCount(4)
        self.tree.setHeaderLabels(["Nazwa", "Typ", "Rozmiar", "Zmodyfikowany"])
        self.tree.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for col in (1, 2, 3):
            self.tree.header().setSectionResizeMode(
                col, QHeaderView.ResizeMode.ResizeToContents
            )
        self.tree.setSelectionMode(QTreeWidget.SelectionMode.ExtendedSelection)
        self.tree.setAlternatingRowColors(True)
        self.tree.itemDoubleClicked.connect(self.activate_item)
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self.archive_context_menu)
        content.addWidget(self.tree, 1)

        bottom = QHBoxLayout()
        self.status = QLabel(objectName="status")
        bottom.addWidget(self.status)
        bottom.addStretch()
        content.addLayout(bottom)
        outer.addWidget(main, 1)

        self.setStyleSheet(APP_STYLESHEET)

    @staticmethod
    def _archive_kind(path: Path) -> str | None:
        name_lower = path.name.lower()
        if name_lower.endswith(".sard.ine"):
            return "sard.ine"
        if name_lower.endswith(".sard"):
            return "sard"
        if name_lower.endswith(".ine"):
            return "ine"
        if name_lower.endswith(".xyz"):
            return "xyz"
        return None

    def _open_file_filter(self) -> str:
        if self.cli:
            return self.cli.open_file_filter
        return "Kontenery SARD.INE (*.sard.ine *.sard *.ine *.xyz)"

    def _folder_icon(self, path: Path) -> QIcon:
        if path.exists():
            icon = self.icon_provider.icon(QFileInfo(str(path)))
            if not icon.isNull():
                return icon
        return self.style().standardIcon(QStyle.StandardPixmap.SP_DirIcon)

    def _entry_icon(self, path: Path, is_dir: bool) -> QIcon:
        if not is_dir and self._archive_kind(path) is not None:
            return self.archive_icon
        icon = self.icon_provider.icon(QFileInfo(str(path)))
        if not icon.isNull():
            return icon
        return self.style().standardIcon(
            QStyle.StandardPixmap.SP_DirIcon
            if is_dir
            else QStyle.StandardPixmap.SP_FileIcon
        )

    def selected_compression(self) -> str:
        return self.compression_combo.currentData() or "none"

    def _effective_ine_algorithm(self) -> str:
        alg = self.selected_compression()
        return "huffman+lzw" if alg == "none" else alg

    def toggle_sidebar(self):
        self.expanded = not self.expanded
        self.sidebar.setFixedWidth(220 if self.expanded else 80)
        self.brand_title.setVisible(self.expanded)
        self.nav_title.setVisible(self.expanded)
        self.toggle.setText("Zwiń panel" if self.expanded else "Rozwiń")
        self.toggle.setToolTip("Zwiń lub rozwiń boczny panel")
        for button, name, short_label in self.nav_buttons:
            button.setText(name if self.expanded else "")
            if not self.expanded:
                button.setToolTip(f"{name} ({short_label})")
            else:
                button.setToolTip(name)

    def folder_home(self):
        self.set_folder(Path.home())

    def folder_desktop(self):
        self.set_folder(Path.home() / "Desktop")

    def folder_documents(self):
        self.set_folder(Path.home() / "Documents")

    def folder_downloads(self):
        self.set_folder(Path.home() / "Downloads")

    def set_folder(self, path: Path):
        path = Path(path)
        if not path.is_dir():
            QMessageBox.information(
                self, "Folder niedostępny", f"Nie znaleziono folderu:\n{path}"
            )
            return
        self.folder = path
        self.refresh()

    def refresh(self):
        self.path_edit.setText(str(self.folder))
        self.tree.clear()
        try:
            entries = sorted(
                self.folder.iterdir(),
                key=lambda p: (not p.is_dir(), p.name.casefold()),
            )
        except OSError as exc:
            QMessageBox.warning(
                self, "Błąd", f"Nie można odczytać folderu:\n{exc}"
            )
            return
        for path in entries:
            try:
                is_dir = path.is_dir()
                stat = path.stat()
                archive_kind = None if is_dir else self._archive_kind(path)
                kind = (
                    "Folder"
                    if is_dir
                    else ARCHIVE_KIND_LABELS.get(archive_kind, "Plik")
                )
                size = "—" if is_dir else format_size(stat.st_size)
                date = datetime.fromtimestamp(stat.st_mtime).strftime(
                    "%d.%m.%Y %H:%M"
                )
                item = QTreeWidgetItem([path.name, kind, size, date])
                item.setIcon(0, self._entry_icon(path, is_dir))
                item.setData(0, Qt.ItemDataRole.UserRole, str(path))
                self.tree.addTopLevelItem(item)
            except OSError:
                continue
        self.status.setText(
            f"Elementów: {self.tree.topLevelItemCount()}  |  Folder: {self.folder}"
        )

    def selected_paths(self) -> list[Path]:
        return [
            Path(item.data(0, Qt.ItemDataRole.UserRole))
            for item in self.tree.selectedItems()
        ]

    def select_folder(self):
        selected = QFileDialog.getExistingDirectory(
            self, "Wybierz folder", str(self.folder)
        )
        if selected:
            self.folder = Path(selected)
            self.refresh()

    def open_path(self):
        path = Path(self.path_edit.text().strip().strip('"')).expanduser()
        if path.is_dir():
            self.folder = path
            self.refresh()
        else:
            QMessageBox.warning(
                self, "Nie znaleziono", "Podana ścieżka nie jest folderem."
            )
            self.path_edit.setText(str(self.folder))

    def up(self):
        self.folder = self.folder.parent
        self.refresh()

    def _open_single_path(self, path: Path):
        if path.is_dir():
            self.set_folder(path)
        elif path.is_file() and self._archive_kind(path) is not None:
            self.run_cli("list", archive=path)
        else:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def activate_item(self, item, _column):
        path = Path(item.data(0, Qt.ItemDataRole.UserRole))
        self._open_single_path(path)

    def preview(self):
        paths = self.selected_paths()
        if not paths:
            QMessageBox.information(
                self, "Otwórz", "Najpierw zaznacz plik lub folder."
            )
            return
        self._open_single_path(paths[0])

    def add_file(self):
        files, _ = QFileDialog.getOpenFileNames(
            self, "Wybierz pliki do skopiowania", str(self.folder)
        )
        if not files:
            return
        copied = 0
        for src in files:
            src_path = Path(src)
            target = self.folder / src_path.name
            if src_path.resolve() == target.resolve():
                continue
            if target.exists():
                answer = QMessageBox.question(
                    self, "Plik istnieje", f"Nadpisać {target.name}?"
                )
                if answer != QMessageBox.StandardButton.Yes:
                    continue
            try:
                shutil.copy2(src_path, target)
                copied += 1
            except OSError as exc:
                QMessageBox.warning(self, "Błąd kopiowania", str(exc))
        self.refresh()
        if copied:
            QMessageBox.information(self, "Gotowe", f"Skopiowano plików: {copied}")

    @staticmethod
    def _clean_stem(path: Path) -> str:
        name = path.name
        lower = name.lower()
        for ext in (".sard.ine", ".sard", ".ine", ".xyz"):
            if lower.endswith(ext) and len(name) > len(ext):
                return name[: -len(ext)]
        return path.stem

    @classmethod
    def _default_archive_stem(cls, sources: list[Path]) -> str:
        if len(sources) == 1:
            if sources[0].is_dir():
                return sources[0].name
            return cls._clean_stem(sources[0])
        return datetime.now().strftime("%Y-%m-%d")

    @staticmethod
    def _ensure_suffix(dest: Path, suffix: str) -> Path:
        raw = str(dest)
        lower = raw.lower()
        while True:
            if lower.endswith(".sard.ine"):
                raw = raw[:-9]
            elif lower.endswith(".sard") and suffix in (".sard", ".sard.ine"):
                raw = raw[:-5]
            elif lower.endswith(".ine") and suffix in (".ine", ".sard.ine"):
                raw = raw[:-4]
            else:
                break
            lower = raw.lower()
        return Path(f"{raw}{suffix}")

    def pack_archive(self):
        """Pack (.sard), compress (.ine), or archive+compress (.sard.ine) via CLI."""
        sources = self.selected_paths()
        if not sources:
            QMessageBox.information(
                self, "Spakuj", "Zaznacz pliki lub foldery na liście (Ctrl + klik)."
            )
            return

        alg = self.selected_compression()
        if alg == "none":
            self.pack_as_sard_only(sources)
            return

        if (
            len(sources) == 1
            and sources[0].is_file()
            and self._archive_kind(sources[0]) == "sard"
        ):
            self.compress_only_file(sources[0], algorithm=alg)
            return

        default_base = self._default_archive_stem(sources)
        single_regular_file = (
            len(sources) == 1
            and sources[0].is_file()
            and self._archive_kind(sources[0]) is None
        )
        if single_regular_file:
            filters = (
                "Archiwum + kompresja (*.sard.ine);;"
                "Sama kompresja pliku (*.ine);;"
                "Samo archiwum (*.sard)"
            )
        else:
            filters = "Archiwum + kompresja (*.sard.ine);;Samo archiwum (*.sard)"

        destination, chosen_filter = QFileDialog.getSaveFileName(
            self,
            "Zapisz archiwum / plik skompresowany",
            str(self.folder / f"{default_base}.sard.ine"),
            filters,
        )
        if not destination:
            return

        dest = Path(destination)
        dest_lower = dest.name.lower()

        if single_regular_file and (
            chosen_filter.startswith("Sama kompresja")
            or (dest_lower.endswith(".ine") and not dest_lower.endswith(".sard.ine"))
        ):
            if dest_lower.endswith(".sard.ine"):
                dest = sources[0].parent / f"{sources[0].name}.ine"
            else:
                dest = self._ensure_suffix(dest, ".ine")
            if sources[0].resolve() == dest.resolve():
                QMessageBox.warning(
                    self, "Kompresja", "Plik wynikowy nie może nadpisać źródła."
                )
                return
            self.run_cli("compress", source=sources[0], archive=dest, compression=alg)
            return

        if chosen_filter.startswith("Samo archiwum") or dest_lower.endswith(".sard"):
            dest = self._ensure_suffix(dest, ".sard")
            if any(path.resolve() == dest.resolve() for path in sources):
                QMessageBox.warning(
                    self, "Spakuj", "Nie można nadpisać jednego z pakowanych plików."
                )
                return
            self.run_cli("pack", sources=sources, archive=dest, compression="none")
            return

        dest = self._ensure_suffix(dest, ".sard.ine")
        if any(path.resolve() == dest.resolve() for path in sources):
            QMessageBox.warning(
                self, "Spakuj", "Nie można nadpisać jednego z pakowanych plików."
            )
            return
        self.run_cli("pack", sources=sources, archive=dest, compression=alg)

    def pack_as_sard_only(self, sources: list[Path]):
        default_base = self._default_archive_stem(sources)
        destination, _ = QFileDialog.getSaveFileName(
            self,
            "Zapisz archiwum .sard",
            str(self.folder / f"{default_base}.sard"),
            "Archiwum SARD (*.sard)",
        )
        if not destination:
            return
        dest = self._ensure_suffix(Path(destination), ".sard")
        if any(path.resolve() == dest.resolve() for path in sources):
            QMessageBox.warning(
                self, "Spakuj", "Nie można nadpisać jednego z pakowanych plików."
            )
            return
        self.run_cli("pack", sources=sources, archive=dest, compression="none")

    def pack_as_sard_ine(self, sources: list[Path]):
        alg = self._effective_ine_algorithm()
        default_base = self._default_archive_stem(sources)
        destination, _ = QFileDialog.getSaveFileName(
            self,
            "Zapisz archiwum .sard.ine",
            str(self.folder / f"{default_base}.sard.ine"),
            "Archiwum skompresowane (*.sard.ine)",
        )
        if not destination:
            return
        dest = self._ensure_suffix(Path(destination), ".sard.ine")
        if any(path.resolve() == dest.resolve() for path in sources):
            QMessageBox.warning(
                self, "Spakuj", "Nie można nadpisać jednego z pakowanych plików."
            )
            return
        self.run_cli("pack", sources=sources, archive=dest, compression=alg)

    def compress_only_file(self, source_path: Path, algorithm: str | None = None):
        alg = algorithm or self._effective_ine_algorithm()
        is_sard = self._archive_kind(source_path) == "sard"
        default_target = self.folder / f"{source_path.name}.ine"
        file_filter = (
            "Archiwum skompresowane (*.sard.ine)"
            if is_sard
            else "Plik skompresowany (*.ine)"
        )
        destination, _ = QFileDialog.getSaveFileName(
            self,
            "Kompresuj do .ine",
            str(default_target),
            file_filter,
        )
        if not destination:
            return
        dest = Path(destination)
        if is_sard:
            dest = self._ensure_suffix(dest, ".sard.ine")
        elif not dest.name.lower().endswith(".ine"):
            dest = Path(f"{dest}.ine")
        if source_path.resolve() == dest.resolve():
            QMessageBox.warning(
                self, "Kompresja", "Plik wynikowy nie może nadpisać źródła."
            )
            return
        self.run_cli("compress", source=source_path, archive=dest, compression=alg)

    def decompress_ine_layer(self, ine_path: Path):
        default_name = (
            ine_path.name[:-4]
            if ine_path.name.lower().endswith(".ine")
            else f"{ine_path.name}.out"
        )
        destination, _ = QFileDialog.getSaveFileName(
            self,
            "Dekompresuj warstwę .ine",
            str(self.folder / default_name),
            "Wszystkie pliki (*.*)",
        )
        if not destination:
            return
        dest = Path(destination)
        if ine_path.resolve() == dest.resolve():
            QMessageBox.warning(
                self, "Dekompresja", "Plik wynikowy nie może nadpisać pliku źródłowego."
            )
            return
        self.run_cli("decompress", archive=ine_path, destination=dest)

    def unpack_archive(self):
        files = [
            p
            for p in self.selected_paths()
            if p.is_file() and self._archive_kind(p) is not None
        ]
        if files:
            archive = files[0]
        else:
            filename, _ = QFileDialog.getOpenFileName(
                self,
                "Wybierz archiwum lub plik .ine",
                str(self.folder),
                self._open_file_filter(),
            )
            if not filename:
                return
            archive = Path(filename)
        target = QFileDialog.getExistingDirectory(
            self, "Gdzie wypakować?", str(self.folder)
        )
        if target:
            self.run_cli("unpack", archive=archive, destination=Path(target))

    def archive_context_menu(self, point):
        item = self.tree.itemAt(point)
        if not item:
            return
        path = Path(item.data(0, Qt.ItemDataRole.UserRole))
        kind = self._archive_kind(path) if path.is_file() else None
        selected = self.selected_paths() or [path]
        menu = QMenu(self)

        if kind == "sard":
            action_list = menu.addAction("Pokaż zawartość i metadane")
            action_compress = menu.addAction("Kompresuj do .sard.ine...")
            action_unpack = menu.addAction("Wypakuj archiwum...")
            action_verify = menu.addAction("Sprawdź integralność (SHA-256)")
            menu.addSeparator()
            action_delete = menu.addAction("Usuń")
            chosen = menu.exec(self.tree.viewport().mapToGlobal(point))
            if chosen == action_list:
                self.run_cli("list", archive=path)
            elif chosen == action_compress:
                self.compress_only_file(path)
            elif chosen == action_unpack:
                target = QFileDialog.getExistingDirectory(
                    self, "Gdzie wypakować?", str(self.folder)
                )
                if target:
                    self.run_cli("unpack", archive=path, destination=Path(target))
            elif chosen == action_verify:
                self.run_cli("verify", archive=path)
            elif chosen == action_delete:
                self.delete_item()
        elif kind == "sard.ine":
            action_list = menu.addAction("Pokaż zawartość i metadane")
            action_unpack = menu.addAction("Wypakuj wszystko...")
            action_decompress = menu.addAction("Dekompresuj do .sard...")
            action_verify = menu.addAction("Sprawdź integralność (SHA-256)")
            menu.addSeparator()
            action_delete = menu.addAction("Usuń")
            chosen = menu.exec(self.tree.viewport().mapToGlobal(point))
            if chosen == action_list:
                self.run_cli("list", archive=path)
            elif chosen == action_unpack:
                target = QFileDialog.getExistingDirectory(
                    self, "Gdzie wypakować?", str(self.folder)
                )
                if target:
                    self.run_cli("unpack", archive=path, destination=Path(target))
            elif chosen == action_decompress:
                self.decompress_ine_layer(path)
            elif chosen == action_verify:
                self.run_cli("verify", archive=path)
            elif chosen == action_delete:
                self.delete_item()
        elif kind == "ine":
            action_list = menu.addAction("Pokaż metadane kompresji")
            action_decompress = menu.addAction("Dekompresuj plik...")
            action_verify = menu.addAction("Sprawdź integralność (SHA-256)")
            menu.addSeparator()
            action_delete = menu.addAction("Usuń")
            chosen = menu.exec(self.tree.viewport().mapToGlobal(point))
            if chosen == action_list:
                self.run_cli("list", archive=path)
            elif chosen == action_decompress:
                self.decompress_ine_layer(path)
            elif chosen == action_verify:
                self.run_cli("verify", archive=path)
            elif chosen == action_delete:
                self.delete_item()
        elif kind == "xyz":
            action_list = menu.addAction("Pokaż zawartość i metadane")
            action_unpack = menu.addAction("Wypakuj archiwum...")
            action_verify = menu.addAction("Sprawdź integralność (SHA-256)")
            menu.addSeparator()
            action_delete = menu.addAction("Usuń")
            chosen = menu.exec(self.tree.viewport().mapToGlobal(point))
            if chosen == action_list:
                self.run_cli("list", archive=path)
            elif chosen == action_unpack:
                target = QFileDialog.getExistingDirectory(
                    self, "Gdzie wypakować?", str(self.folder)
                )
                if target:
                    self.run_cli("unpack", archive=path, destination=Path(target))
            elif chosen == action_verify:
                self.run_cli("verify", archive=path)
            elif chosen == action_delete:
                self.delete_item()
        else:
            action_open = menu.addAction("Otwórz")
            action_pack_sard_ine = menu.addAction("Archiwizuj i kompresuj (.sard.ine)...")
            action_pack_sard = menu.addAction("Archiwizuj (.sard)...")
            action_compress = None
            if len(selected) == 1 and selected[0].is_file():
                action_compress = menu.addAction("Kompresuj sam plik (.ine)...")
            menu.addSeparator()
            action_delete = menu.addAction("Usuń")
            chosen = menu.exec(self.tree.viewport().mapToGlobal(point))
            if chosen == action_open:
                self._open_single_path(path)
            elif chosen == action_pack_sard_ine:
                self.pack_as_sard_ine(selected)
            elif chosen == action_pack_sard:
                self.pack_as_sard_only(selected)
            elif action_compress is not None and chosen == action_compress:
                self.compress_only_file(selected[0])
            elif chosen == action_delete:
                self.delete_item()

    def run_cli(self, operation: str, **kwargs):
        """Runs the configured CLI as a child process without invoking a shell."""
        if self.process is not None:
            QMessageBox.information(
                self, "Trwa operacja", "Poczekaj na zakończenie obecnego polecenia."
            )
            return
        if self.cli is None:
            QMessageBox.warning(
                self, "Brak konfiguracji CLI", self.cli_error or "Brak cli_config.json."
            )
            return
        try:
            program, arguments, cwd = self.cli.command(operation, **kwargs)
        except CliConfigurationError as exc:
            QMessageBox.information(self, "CLI niepodłączone", str(exc))
            return

        self.operation = operation
        self.current_archive = Path(kwargs["archive"]) if "archive" in kwargs else None
        self.was_cancelled = False
        self.finished_handled = False
        self.output_stdout = ""
        self.output_stderr = ""

        self.process = QProcess(self)
        self.process.setWorkingDirectory(cwd)
        self.process.setProgram(program)
        self.process.setArguments(arguments)
        self.process.setProcessChannelMode(QProcess.ProcessChannelMode.SeparateChannels)
        self.process.readyReadStandardOutput.connect(self.read_stdout)
        self.process.readyReadStandardError.connect(self.read_stderr)
        self.process.finished.connect(self.process_finished)
        self.process.errorOccurred.connect(self.process_error)

        self.progress_dialog = QProgressDialog(
            "Trwa wykonywanie polecenia CLI…", "Anuluj", 0, 0, self
        )
        self.progress_dialog.setWindowTitle(f"SARD.INE — {operation}")
        self.progress_dialog.setWindowModality(Qt.WindowModality.WindowModal)
        self.progress_dialog.setMinimumDuration(0)
        self.progress_dialog.setAutoClose(False)
        self.progress_dialog.canceled.connect(self.cancel_operation)
        self.progress_dialog.show()
        self.process.start()

    def read_stdout(self):
        if self.process:
            data = bytes(self.process.readAllStandardOutput()).decode(
                "utf-8", errors="replace"
            )
            self.output_stdout = (self.output_stdout + data)[-200000:]

    def read_stderr(self):
        if self.process:
            data = bytes(self.process.readAllStandardError()).decode(
                "utf-8", errors="replace"
            )
            self.output_stderr = (self.output_stderr + data)[-200000:]

    def cancel_operation(self):
        self.was_cancelled = True
        if self.process and self.process.state() != QProcess.ProcessState.NotRunning:
            process = self.process
            process.terminate()
            QTimer.singleShot(
                2000,
                lambda: (
                    process.kill()
                    if process.state() != QProcess.ProcessState.NotRunning
                    else None
                ),
            )

    def process_error(self, error):
        if (
            self.process is not None
            and error == QProcess.ProcessError.FailedToStart
        ):
            self.finish_operation(
                False,
                "Nie udało się uruchomić programu CLI: " + self.process.errorString(),
            )

    def process_finished(self, code, status):
        self.read_stdout()
        self.read_stderr()
        success = (
            code == 0
            and status == QProcess.ExitStatus.NormalExit
            and not self.was_cancelled
        )
        self.finish_operation(success, f"Kod wyjścia: {code}")

    def finish_operation(self, success: bool, message: str):
        if self.finished_handled:
            return
        self.finished_handled = True
        current = self.operation
        archive_path = self.current_archive
        was_cancelled = self.was_cancelled
        stdout = self.output_stdout.strip()
        stderr = self.output_stderr.strip()

        if self.progress_dialog:
            self.progress_dialog.blockSignals(True)
            self.progress_dialog.close()
            self.progress_dialog.deleteLater()
            self.progress_dialog = None
        if self.process:
            self.process.deleteLater()
            self.process = None
        self.operation = None
        self.current_archive = None

        if was_cancelled:
            QMessageBox.information(
                self, "Anulowano", "Polecenie CLI zostało przerwane."
            )
        elif not success:
            details = stderr or stdout or message
            QMessageBox.critical(self, "Błąd CLI", details[:5000])
        elif current == "list":
            dialog = ArchiveMetadataDialog(
                archive_path or (self.folder / "archiwum.sard"), stdout, parent=self
            )
            dialog.exec()
        elif current == "verify":
            QMessageBox.information(
                self,
                "Weryfikacja archiwum",
                stdout[:5000] or "CLI zakończyło się kodem 0.",
            )
        else:
            self.refresh()
            QMessageBox.information(
                self,
                "Zakończono",
                stdout[:5000] or "CLI zakończyło operację pomyślnie.",
            )

    def closeEvent(self, event):
        if self.process is not None and self.process.state() != QProcess.ProcessState.NotRunning:
            answer = QMessageBox.question(
                self, "Trwa operacja", "Przerwać operację i zamknąć program?"
            )
            if answer != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
            self.process.kill()
            self.process.waitForFinished(1000)
        super().closeEvent(event)

    def delete_item(self):
        paths = self.selected_paths()
        if not paths:
            QMessageBox.information(self, "Usuń", "Zaznacz pliki do usunięcia.")
            return
        if (
            QMessageBox.question(
                self,
                "Potwierdzenie",
                f"Przenieść do Kosza elementów: {len(paths)}?",
            )
            != QMessageBox.StandardButton.Yes
        ):
            return
        try:
            from send2trash import send2trash

            for path in paths:
                send2trash(str(path))
            self.refresh()
        except Exception as exc:
            QMessageBox.warning(self, "Błąd", str(exc))


def launch_gui(initial_folder: Path | None = None) -> int:
    """Starts the SARD.INE Qt event loop and returns the exit status code."""
    app = QApplication.instance() or QApplication(sys.argv)
    if LOGO_PATH.is_file():
        app.setWindowIcon(QIcon(str(LOGO_PATH)))
    window = ArchiveWindow(initial_folder=initial_folder)
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(launch_gui())
