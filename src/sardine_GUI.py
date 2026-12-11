#!/usr/bin/env python3
"""SARDINE desktop GUI - graphical wrapper around the sardine CLI (src/sardine.py)."""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

CLI_FLAG = "--cli"


def run_embedded_cli(arguments: list[str]) -> int:
    """Runs the bundled sardine CLI in this process (used by the GUI as a child process)."""
    import sardine

    sys.argv = ["sardine", *arguments]
    try:
        sardine.main()
    except SystemExit as exc:
        return exc.code if isinstance(exc.code, int) else (0 if exc.code is None else 1)
    return 0


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == CLI_FLAG:
    sys.exit(run_embedded_cli(sys.argv[2:]))

from sardine import ARCHIVE_EXT, COMPRESSED_ARCHIVE_EXTS

from PySide6.QtCore import QEvent, QFileInfo, QStandardPaths, QProcess, QRectF, QSettings, QSize, Qt, QTimer, QUrl
from PySide6.QtGui import (
    QColor, QDesktopServices, QIcon, QKeySequence, QPainter, QPainterPath, QPalette, QPen,
    QPixmap, QShortcut,
)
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

if getattr(sys, "frozen", False):
    BASE_DIR = Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
else:
    BASE_DIR = SRC_DIR.parent
ASSETS_DIR = BASE_DIR / "assets"
LOGO_PATH = ASSETS_DIR / "logo.png"

COMPRESSION_OPTIONS = [
    ("Huffman + LZW (.sard.ine)", "huffman+lzw"),
    ("LZW (.sard.lzw)", "lzw"),
    ("Huffman (.sard.huff)", "huffman"),
    ("Brak — archiwum (.sard)", "none"),
]

# Rozszerzenia od najdłuższego, aby .sard.ine nie zostało rozpoznane jako .sard
ARCHIVE_EXTS = (*COMPRESSED_ARCHIVE_EXTS.values(), ARCHIVE_EXT)

ARCHIVE_KIND_LABELS = {ext: f"Archiwum {ext}" for ext in ARCHIVE_EXTS}

ARCHIVE_FILE_FILTER = (
    "Archiwa SARDINE (" + " ".join(f"*{ext}" for ext in ARCHIVE_EXTS) + ")"
)


def extension_for(compression: str) -> str:
    return COMPRESSED_ARCHIVE_EXTS.get(compression, ARCHIVE_EXT)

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
    QWidget { font: 11pt "Segoe UI"; color: #29445b; }
    QWidget#root, QWidget#main, QDialog { background: #fbf8f4; }
    QFrame#sidebar {
        background: #fff4e7;
        border-right: 1px solid #e7d3bd;
    }
    QLabel#brandTitle {
        background: transparent;
        font-size: 22px;
        font-weight: 800;
        color: #874a1a;
    }
    QLabel#navTitle {
        background: transparent;
        color: #986841;
        font-size: 10pt;
        font-weight: 700;
        padding: 6px 5px;
    }
    QLabel#title {
        font-size: 23px;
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
    QPushButton#themeButton {
        background: white;
        border: 1px solid #e0cdb8;
        border-radius: 8px;
    }
    QPushButton#themeButton:hover { background: #fff1df; border-color: #eab17d; }
    QPushButton#themeButton:pressed { background: #ffe2bb; }
    QPushButton#themeButton:focus { border: 2px solid #a15b21; }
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
    QPushButton#historyButton {
        background: white;
        border: 1px solid #e0cdb8;
        border-radius: 8px;
        font-size: 15pt;
        font-weight: 700;
        color: #895322;
    }
    QPushButton#historyButton:hover { background: #fff1df; border-color: #eab17d; }
    QPushButton#historyButton:pressed { background: #ffe2bb; }
    QPushButton#historyButton:disabled { color: #d6c4b2; border-color: #eee1d3; }
    QLineEdit, QComboBox#compressionCombo {
        background: white;
        padding: 7px 10px;
        border: 1px solid #d6c4b2;
        border-radius: 8px;
        min-height: 22px;
    }
    QComboBox#compressionCombo {
        padding-right: 36px;
        min-width: 215px;
        font-weight: 600;
        color: #6b3d17;
    }
    QComboBox#compressionCombo::drop-down {
        subcontrol-origin: padding;
        subcontrol-position: top right;
        width: 30px;
        border: none;
        background: transparent;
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
    QDialog QPushButton {
        background: #2f7de1;
        color: #ffffff;
        border: 0;
        border-radius: 7px;
        padding: 6px 16px;
        min-width: 70px;
        min-height: 22px;
        font-weight: 600;
    }
    QDialog QPushButton:hover { background: #2569c4; }
    QDialog QPushButton:pressed { background: #1d56a3; }
    QDialog QPushButton:disabled { background: #a9c4e8; color: #f3f7fc; }
    QMenu {
        background: #fffdf9;
        color: #29445b;
        border: 1px solid #dccbb8;
        border-radius: 8px;
        padding: 5px;
    }
    QMenu::item {
        background: transparent;
        padding: 7px 22px 7px 14px;
        border-radius: 6px;
    }
    QMenu::item:selected { background: #ffe6ca; color: #50351c; }
    QMenu::item:disabled { color: #b8a594; }
    QMenu::separator {
        height: 1px;
        background: #e7d3bd;
        margin: 5px 8px;
    }
"""


# Only color overrides; layout and dimensions are shared with the light theme.
DARK_STYLESHEET = APP_STYLESHEET + """
    QWidget { color: #e4e9ef; }
    QWidget#root, QWidget#main, QDialog { background: #171b21; }
    QFrame#sidebar { background: #20252d; border-right-color: #39414c; }
    QLabel#brandTitle, QLabel#title { color: #ffba79; }
    QLabel#navTitle, QLabel#sectionLabel { color: #e4ae7d; }
    QFrame#tools { background: #20252d; border-color: #39414c; }
    QPushButton#navButton:hover, QPushButton#toggle:hover { background: #34313a; }
    QPushButton#toggle { color: #ffba79; border-color: #51505a; }
    QPushButton#actionButton, QPushButton#themeButton {
        background: #2a3039; border-color: #46505e;
    }
    QPushButton#actionButton:hover, QPushButton#themeButton:hover {
        background: #39343a; border-color: #d9975c;
    }
    QPushButton#actionButton:pressed, QPushButton#themeButton:pressed {
        background: #49382d;
    }
    QPushButton#themeButton:focus { border-color: #ffba79; }
    QPushButton#historyButton {
        background: #2a3039; border-color: #46505e; color: #ffba79;
    }
    QPushButton#historyButton:hover { background: #39343a; border-color: #d9975c; }
    QPushButton#historyButton:pressed { background: #49382d; }
    QPushButton#historyButton:disabled { color: #4f5763; border-color: #39414c; }
    QLineEdit, QComboBox#compressionCombo {
        background: #222830; border-color: #46505e; color: #e4e9ef;
        selection-background-color: #684728; selection-color: #fff3e5;
    }
    QComboBox#compressionCombo { color: #ffba79; }
    QComboBox#compressionCombo:hover { background: #2a3039; border-color: #d9975c; }
    QComboBox#compressionCombo QAbstractItemView {
        background: #222830; border-color: #46505e;
        selection-background-color: #684728; selection-color: #fff3e5;
    }
    QTreeWidget, QPlainTextEdit {
        background: #20252d; border-color: #39414c;
        alternate-background-color: #252b34;
        selection-background-color: #684728; selection-color: #fff3e5;
    }
    QHeaderView::section {
        background: #30343c; border-bottom-color: #46505e; color: #ffba79;
    }
    QLabel#status { color: #aeb8c4; }
    QDialog QPushButton { background: #2f65a5; color: #ffffff; }
    QDialog QPushButton:hover { background: #3878bf; }
    QDialog QPushButton:pressed { background: #24538c; }
    QDialog QPushButton:disabled { background: #353d49; color: #aeb8c4; }
    QMenu { background: #252b34; color: #e4e9ef; border-color: #46505e; }
    QMenu::item:selected { background: #684728; color: #fff3e5; }
    QMenu::item:disabled, QWidget:disabled { color: #929daa; }
    QMenu::separator { background: #46505e; }
    QToolTip { background: #30343c; color: #e4e9ef; border: 1px solid #46505e; }
"""


def theme_palette(dark: bool) -> QPalette:
    """Set native Qt colors too (e.g. scrollbars and standard dialog controls)."""
    palette = QPalette()
    colors = {
        QPalette.ColorRole.Window: "#171b21" if dark else "#fbf8f4",
        QPalette.ColorRole.WindowText: "#e4e9ef" if dark else "#29445b",
        QPalette.ColorRole.Base: "#20252d" if dark else "#ffffff",
        QPalette.ColorRole.AlternateBase: "#252b34" if dark else "#fffaf4",
        QPalette.ColorRole.Text: "#e4e9ef" if dark else "#29445b",
        QPalette.ColorRole.Button: "#2a3039" if dark else "#ffffff",
        QPalette.ColorRole.ButtonText: "#e4e9ef" if dark else "#29445b",
        QPalette.ColorRole.Highlight: "#684728" if dark else "#ffe0bb",
        QPalette.ColorRole.HighlightedText: "#fff3e5" if dark else "#50351c",
        QPalette.ColorRole.ToolTipBase: "#30343c" if dark else "#fffdf9",
        QPalette.ColorRole.ToolTipText: "#e4e9ef" if dark else "#29445b",
        QPalette.ColorRole.PlaceholderText: "#aeb8c4" if dark else "#896d53",
        QPalette.ColorRole.Link: "#8abfff" if dark else "#2569c4",
    }
    for role, color in colors.items():
        palette.setColor(role, QColor(color))
    for role in (QPalette.ColorRole.WindowText, QPalette.ColorRole.Text,
                 QPalette.ColorRole.ButtonText):
        palette.setColor(QPalette.ColorGroup.Disabled, role, QColor("#929daa" if dark else "#9b9288"))
    return palette


def build_theme_icon(dark: bool) -> QIcon:
    """A sun in dark mode and a moon in light mode, without font dependencies."""
    pixmap = QPixmap(24, 24)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    color = QColor("#ffba79" if dark else "#874a1a")
    if dark:
        painter.setPen(QPen(color, 1.8))
        painter.drawEllipse(QRectF(8, 8, 8, 8))
        for x1, y1, x2, y2 in ((12, 2, 12, 5), (12, 19, 12, 22),
                                (2, 12, 5, 12), (19, 12, 22, 12),
                                (5, 5, 7, 7), (17, 17, 19, 19),
                                (5, 19, 7, 17), (17, 7, 19, 5)):
            painter.drawLine(x1, y1, x2, y2)
    else:
        outer = QPainterPath()
        outer.addEllipse(QRectF(3, 3, 18, 18))
        cutout = QPainterPath()
        cutout.addEllipse(QRectF(10, 0, 15, 15))
        painter.fillPath(outer.subtracted(cutout), color)
    painter.end()
    return QIcon(pixmap)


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


def cli_program() -> tuple[str, list[str]]:
    """Returns the program and leading arguments that start the sardine CLI."""
    if getattr(sys, "frozen", False):
        return sys.executable, [CLI_FLAG]
    return sys.executable, [str(Path(__file__).resolve()), CLI_FLAG]


def cli_arguments(operation: str, **kwargs) -> list[str]:
    """Translates a GUI operation into sardine CLI arguments."""
    if operation == "pack":
        args = ["-p", "-v"]
        compression = kwargs.get("compression", "none")
        if compression and compression != "none":
            args += ["-c", "-a", compression]
        args += [str(p) for p in kwargs["sources"]]
        args.append(str(kwargs["archive"]))
        return args
    if operation == "unpack":
        return ["-u", "-v", str(kwargs["archive"]), str(kwargs["destination"])]
    if operation == "list":
        return ["-m", str(kwargs["archive"])]
    raise ValueError(f"Nieznana operacja: {operation}")


class ArchiveMetadataDialog(QDialog):
    """Displays .sard / .sard.ine / .sard.lzw / .sard.huff metadata entries (raw JSON header from `sardine -m`)."""

    def __init__(self, archive_path: Path, raw_output: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Zawartość — {archive_path.name}")
        self.resize(860, 500)
        if parent is not None:
            self.setPalette(parent.palette())
            self.setStyleSheet(parent.styleSheet())
        else:
            self.setPalette(theme_palette(False))
            self.setStyleSheet(APP_STYLESHEET)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 14)
        layout.setSpacing(10)

        header = QLabel(f"Archiwum: {archive_path}", objectName="sectionLabel")
        header.setWordWrap(True)
        layout.addWidget(header)

        entries = self._parse_entries(raw_output)
        if entries is not None:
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
            compressed = False
            for entry in entries:
                is_dir = entry.get("is_dir", False) or entry["name"].endswith("/")
                size = int(entry.get("size", 0))
                algorithm = entry.get("compression")
                stored = int(entry.get("stored", size)) if algorithm else size
                compressed = compressed or bool(algorithm)
                total_raw += size
                total_stored += stored
                sha = entry.get("sha256") or ""
                sha_short = sha[:16] + "…" if len(sha) > 16 else (sha or "—")
                item = QTreeWidgetItem(
                    [
                        entry["name"],
                        "—" if is_dir else format_size(size),
                        "—" if is_dir else format_size(stored),
                        "—" if is_dir else (algorithm or "brak (.sard)"),
                        "—" if is_dir else sha_short,
                    ]
                )
                if sha:
                    item.setToolTip(4, sha)
                tree.addTopLevelItem(item)
            layout.addWidget(tree, 1)

            if compressed and total_raw > 0:
                saved_pct = (1.0 - total_stored / total_raw) * 100.0
                summary_text = (
                    f"Wpisów: {len(entries)}  |  Oryginał: {format_size(total_raw)}  |  "
                    f"Zapisano: {format_size(total_stored)}  |  Oszczędność: {saved_pct:.1f}%"
                )
            else:
                summary_text = (
                    f"Wpisów: {len(entries)}  |  Łączny rozmiar danych: {format_size(total_raw)}"
                )
            layout.addWidget(QLabel(summary_text, objectName="status"))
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
    def _parse_entries(raw_output: str):
        try:
            data = json.loads(raw_output)
        except (ValueError, TypeError):
            return None
        if not isinstance(data, list):
            return None
        if not all(isinstance(e, dict) and "name" in e for e in data):
            return None
        return data



def set_native_title_bar_theme(window, dark: bool) -> None:
    """Apply the Windows title bar theme, preserving native behavior elsewhere."""
    if sys.platform != "win32":
        return

    try:
        import ctypes

        function = ctypes.windll.dwmapi.DwmSetWindowAttribute
        function.argtypes = [
            ctypes.c_void_p,
            ctypes.c_uint,
            ctypes.POINTER(ctypes.c_int),
            ctypes.c_uint,
        ]
        function.restype = ctypes.c_long

        enabled = ctypes.c_int(int(dark))
        function(
            ctypes.c_void_p(int(window.winId())),
            20,
            ctypes.byref(enabled),
            ctypes.sizeof(enabled),
        )
    except (OSError, AttributeError, ValueError):
        pass


def standard_user_folder(location: QStandardPaths.StandardLocation) -> Path:
    """Use redirected OS paths (e.g. OneDrive Desktop), not hardcoded names."""
    value = QStandardPaths.writableLocation(location)
    return Path(value) if value else Path.home()



class CompressionComboBox(QComboBox):
    """Draw a centered dropdown arrow in dark and light mode."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.dark_arrow = False

    def paintEvent(self, event):
        super().paintEvent(event)

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        color = "#ffba79" if self.dark_arrow else "#6b3d17"
        pen = QPen(QColor(color))
        pen.setWidth(2)
        painter.setPen(pen)

        x = self.width() - 15
        y = self.height() // 2

        painter.drawLine(x - 5, y - 2, x, y + 3)
        painter.drawLine(x, y + 3, x + 5, y - 2)
        painter.end()


class ArchiveWindow(QMainWindow):
    """Main SARDINE file navigator and archive GUI window."""

    def __init__(self, initial_folder: Path | None = None):
        super().__init__()
        self.setWindowTitle("SARDINE")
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
        # Historia nawigacji (jak w przeglądarce): "Wstecz" i "Dalej"
        self.back_history: list[Path] = []
        self.forward_history: list[Path] = []
        self.settings = QSettings("SARDINE", "SARDINE")
        self.dark_mode = self.settings.value("gui/dark_mode", False, type=bool)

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

        self.brand_title = QLabel("SARDINE", objectName="brandTitle")
        self.brand_row.addWidget(self.brand_title, 1)
        side.addLayout(self.brand_row)

        side.addSpacing(12)
        self.nav_title = QLabel("SZYBKI DOSTĘP", objectName="navTitle")
        side.addWidget(self.nav_title)

        self.nav_buttons = []
        shortcuts = [
            ("Folder domowy", self.folder_home, "Dom", self._folder_icon(Path.home())),
            ("Pulpit", self.folder_desktop, "Pulpit", self._folder_icon(standard_user_folder(QStandardPaths.StandardLocation.DesktopLocation))),
            ("Dokumenty", self.folder_documents, "Dok.", self._folder_icon(standard_user_folder(QStandardPaths.StandardLocation.DocumentsLocation))),
            ("Pobrane", self.folder_downloads, "Pobr.", self._folder_icon(standard_user_folder(QStandardPaths.StandardLocation.DownloadLocation))),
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
        self.compression_combo = CompressionComboBox(objectName="compressionCombo")
        self.compression_combo.setCursor(Qt.CursorShape.PointingHandCursor)
        self.compression_combo.setToolTip(
            "Algorytm kompresji: .sard bez kompresji, .sard.ine (Huffman + LZW), "
            ".sard.lzw (LZW) lub .sard.huff (Huffman)"
        )
        for label, value in COMPRESSION_OPTIONS:
            self.compression_combo.addItem(label, value)
        header.addWidget(self.compression_combo)

        self.theme_button = QPushButton(objectName="themeButton")
        self.theme_button.setFixedSize(38, 38)
        self.theme_button.setIconSize(QSize(20, 20))
        self.theme_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.theme_button.clicked.connect(self.toggle_theme)
        header.addWidget(self.theme_button)
        content.addLayout(header)

        tools = QFrame(objectName="tools")
        tools_row = QHBoxLayout(tools)
        tools_row.setContentsMargins(10, 10, 10, 10)
        tools_row.setSpacing(7)

        self.back_button = self._history_button("←", "Wstecz (Alt+←)", self.go_back)
        self.forward_button = self._history_button("→", "Dalej (Alt+→)", self.go_forward)
        tools_row.addWidget(self.back_button, 0, Qt.AlignmentFlag.AlignBottom)
        tools_row.addWidget(self.forward_button, 0, Qt.AlignmentFlag.AlignBottom)
        for sequence, callback in (
            (QKeySequence.StandardKey.Back, self.go_back),
            (QKeySequence.StandardKey.Forward, self.go_forward),
        ):
            QShortcut(QKeySequence(sequence), self, activated=callback)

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
        self.tree.viewport().installEventFilter(self)
        content.addWidget(self.tree, 1)

        bottom = QHBoxLayout()
        self.status = QLabel(objectName="status")
        bottom.addWidget(self.status)
        bottom.addStretch()
        content.addLayout(bottom)
        outer.addWidget(main, 1)

        self.apply_theme()

    def _history_button(self, text: str, tooltip: str, callback) -> QPushButton:
        btn = QPushButton(text, objectName="historyButton")
        btn.setFixedSize(40, 38)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setToolTip(tooltip)
        btn.setAccessibleName(tooltip.split(" (")[0])
        btn.setEnabled(False)
        btn.clicked.connect(callback)
        return btn

    def apply_theme(self):
        self.setPalette(theme_palette(self.dark_mode))
        self.setStyleSheet(DARK_STYLESHEET if self.dark_mode else APP_STYLESHEET)
        self.theme_button.setIcon(build_theme_icon(self.dark_mode))
        label = "Włącz tryb jasny" if self.dark_mode else "Włącz tryb ciemny"
        self.theme_button.setToolTip(label)
        self.theme_button.setAccessibleName(label)
        self.compression_combo.dark_arrow = self.dark_mode
        self.compression_combo.update()
        set_native_title_bar_theme(self, self.dark_mode)

    def toggle_theme(self):
        self.dark_mode = not self.dark_mode
        self.apply_theme()
        self.settings.setValue("gui/dark_mode", self.dark_mode)

    @staticmethod
    def _archive_kind(path: Path) -> str | None:
        name_lower = path.name.lower()
        for ext in ARCHIVE_EXTS:
            if name_lower.endswith(ext):
                return ext
        return None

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

    def _effective_compression(self) -> str:
        alg = self.selected_compression()
        return "huffman+lzw" if alg == "none" else alg

    def toggle_sidebar(self):
        self.expanded = not self.expanded
        self.sidebar.setFixedWidth(220 if self.expanded else 80)
        self.brand_title.setVisible(self.expanded)
        self.nav_title.setVisible(self.expanded)
        self.toggle.setText("Zwiń panel" if self.expanded else "›")
        label = "Zwiń panel" if self.expanded else "Rozwiń panel"
        self.toggle.setToolTip(label)
        self.toggle.setAccessibleName(label)
        for button, name, short_label in self.nav_buttons:
            button.setText(name if self.expanded else "")
            if not self.expanded:
                button.setToolTip(f"{name} ({short_label})")
            else:
                button.setToolTip(name)

    def folder_home(self):
        self.set_folder(Path.home())

    def folder_desktop(self):
        self.set_folder(standard_user_folder(QStandardPaths.StandardLocation.DesktopLocation))

    def folder_documents(self):
        self.set_folder(standard_user_folder(QStandardPaths.StandardLocation.DocumentsLocation))

    def folder_downloads(self):
        self.set_folder(standard_user_folder(QStandardPaths.StandardLocation.DownloadLocation))

    def set_folder(self, path: Path):
        path = Path(path)
        if not path.is_dir():
            QMessageBox.information(
                self, "Folder niedostępny", f"Nie znaleziono folderu:\n{path}"
            )
            return
        self._navigate_to(path)

    def _navigate_to(self, path: Path):
        """Przechodzi do folderu, zapisując bieżący w historii "Wstecz"."""
        path = Path(path)
        if path != self.folder:
            self.back_history.append(self.folder)
            self.forward_history.clear()
            self.folder = path
        self.refresh()

    def _go_through_history(self, source: list[Path], target: list[Path]):
        # Pomija foldery, które w międzyczasie usunięto lub stały się niedostępne
        while source:
            path = source.pop()
            if path.is_dir():
                target.append(self.folder)
                self.folder = path
                break
        self.refresh()

    def go_back(self):
        self._go_through_history(self.back_history, self.forward_history)

    def go_forward(self):
        self._go_through_history(self.forward_history, self.back_history)

    def _update_history_buttons(self):
        self.back_button.setEnabled(bool(self.back_history))
        self.forward_button.setEnabled(bool(self.forward_history))

    def _handle_history_mouse_button(self, event) -> bool:
        # Boczne przyciski myszy "Wstecz" / "Dalej"
        if event.button() == Qt.MouseButton.BackButton:
            self.go_back()
            return True
        if event.button() == Qt.MouseButton.ForwardButton:
            self.go_forward()
            return True
        return False

    def mousePressEvent(self, event):
        if not self._handle_history_mouse_button(event):
            super().mousePressEvent(event)

    def eventFilter(self, watched, event):
        # Lista plików przechwytuje kliknięcia, więc boczne przyciski myszy
        # obsługujemy także na jej obszarze
        if (
            watched is self.tree.viewport()
            and event.type() == QEvent.Type.MouseButtonPress
            and self._handle_history_mouse_button(event)
        ):
            return True
        return super().eventFilter(watched, event)

    def refresh(self):
        self._update_history_buttons()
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

    def select_path(self, path: Path):
        """Selects and scrolls to `path` in the list (e.g. a newly created archive)."""
        target = str(path)
        for i in range(self.tree.topLevelItemCount()):
            item = self.tree.topLevelItem(i)
            if item.data(0, Qt.ItemDataRole.UserRole) == target:
                self.tree.clearSelection()
                self.tree.setCurrentItem(item)
                self.tree.scrollToItem(item, QTreeWidget.ScrollHint.PositionAtCenter)
                return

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
            self._navigate_to(Path(selected))

    def open_path(self):
        path = Path(self.path_edit.text().strip().strip('"')).expanduser()
        if path.is_dir():
            self._navigate_to(path)
        else:
            QMessageBox.warning(
                self, "Nie znaleziono", "Podana ścieżka nie jest folderem."
            )
            self.path_edit.setText(str(self.folder))

    def up(self):
        self._navigate_to(self.folder.parent)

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

    @staticmethod
    def _clean_stem(path: Path) -> str:
        name = path.name
        lower = name.lower()
        for ext in ARCHIVE_EXTS:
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
            ext = next((e for e in ARCHIVE_EXTS if lower.endswith(e)), None)
            if ext is None:
                break
            raw = raw[: -len(ext)]
            lower = raw.lower()
        return Path(f"{raw}{suffix}")

    def pack_archive(self):
        """Packs selection into .sard (no compression) or .sard.ine/.sard.lzw/.sard.huff via CLI."""
        sources = self.selected_paths()
        if not sources:
            QMessageBox.information(
                self, "Spakuj", "Zaznacz pliki lub foldery na liście (Ctrl + klik)."
            )
            return
        alg = self.selected_compression()
        if alg == "none":
            self.pack_as_sard_only(sources)
        else:
            self.pack_compressed(sources, alg)

    def _ask_destination(self, sources: list[Path], title: str, suffix: str, file_filter: str):
        default_base = self._default_archive_stem(sources)
        destination, _ = QFileDialog.getSaveFileName(
            self,
            title,
            str(self.folder / f"{default_base}{suffix}"),
            file_filter,
            options=QFileDialog.Option.DontConfirmOverwrite,
        )
        if not destination:
            return None
        dest = self._ensure_suffix(Path(destination), suffix)
        if dest.exists():
            QMessageBox.warning(
                self, "Spakuj", f"Plik już istnieje:\n{dest}\nWybierz inną nazwę."
            )
            return None
        return dest

    def pack_as_sard_only(self, sources: list[Path]):
        dest = self._ask_destination(
            sources, "Zapisz archiwum .sard", ".sard", "Archiwum SARD (*.sard)"
        )
        if dest is not None:
            self.run_cli("pack", sources=sources, archive=dest, compression="none")

    def pack_compressed(self, sources: list[Path], algorithm: str | None = None):
        alg = algorithm or self._effective_compression()
        ext = extension_for(alg)
        dest = self._ask_destination(
            sources,
            f"Zapisz archiwum {ext}",
            ext,
            f"Archiwum skompresowane (*{ext})",
        )
        if dest is not None:
            self.run_cli("pack", sources=sources, archive=dest, compression=alg)

    def _unpack_to_chosen_folder(self, archive: Path):
        target = QFileDialog.getExistingDirectory(
            self, "Gdzie wypakować?", str(self.folder)
        )
        if target:
            self.run_cli("unpack", archive=archive, destination=Path(target))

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
                "Wybierz archiwum",
                str(self.folder),
                ARCHIVE_FILE_FILTER,
            )
            if not filename:
                return
            archive = Path(filename)
        self._unpack_to_chosen_folder(archive)

    def archive_context_menu(self, point):
        item = self.tree.itemAt(point)
        if not item:
            return
        path = Path(item.data(0, Qt.ItemDataRole.UserRole))
        kind = self._archive_kind(path) if path.is_file() else None
        selected = self.selected_paths()
        if path not in selected:
            selected = [path]
        menu = QMenu(self)

        if kind is not None:
            action_list = menu.addAction("Pokaż zawartość i metadane")
            action_unpack = menu.addAction("Wypakuj archiwum...")
            menu.addSeparator()
            action_delete = menu.addAction("Usuń")
            chosen = menu.exec(self.tree.viewport().mapToGlobal(point))
            if chosen == action_list:
                self.run_cli("list", archive=path)
            elif chosen == action_unpack:
                self._unpack_to_chosen_folder(path)
            elif chosen == action_delete:
                self.delete_paths(selected)
        else:
            action_open = menu.addAction("Otwórz")
            action_pack_compressed = menu.addAction(
                f"Archiwizuj i kompresuj ({extension_for(self._effective_compression())})..."
            )
            action_pack_sard = menu.addAction("Archiwizuj (.sard)...")
            menu.addSeparator()
            action_delete = menu.addAction("Usuń")
            chosen = menu.exec(self.tree.viewport().mapToGlobal(point))
            if chosen == action_open:
                self._open_single_path(path)
            elif chosen == action_pack_compressed:
                self.pack_compressed(selected)
            elif chosen == action_pack_sard:
                self.pack_as_sard_only(selected)
            elif chosen == action_delete:
                self.delete_paths(selected)

    def run_cli(self, operation: str, **kwargs):
        """Runs the sardine CLI as a child process without invoking a shell."""
        if self.process is not None:
            QMessageBox.information(
                self, "Trwa operacja", "Poczekaj na zakończenie obecnego polecenia."
            )
            return
        program, prefix = cli_program()
        arguments = prefix + cli_arguments(operation, **kwargs)

        self.operation = operation
        self.current_archive = Path(kwargs["archive"]) if "archive" in kwargs else None
        self.was_cancelled = False
        self.finished_handled = False
        self.output_stdout = ""
        self.output_stderr = ""

        self.process = QProcess(self)
        self.process.setWorkingDirectory(str(self.folder))
        self.process.setProgram(program)
        self.process.setArguments(arguments)
        self.process.setProcessChannelMode(QProcess.ProcessChannelMode.SeparateChannels)
        self.process.readyReadStandardOutput.connect(self.read_stdout)
        self.process.readyReadStandardError.connect(self.read_stderr)
        self.process.finished.connect(self.process_finished)
        self.process.errorOccurred.connect(self.process_error)

        self.progress_dialog = QProgressDialog(
            "Proszę czekać…", "Anuluj", 0, 0, self
        )
        self.progress_dialog.setWindowTitle(f"SARDINE — {operation}")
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
            self.refresh()
        elif not success:
            details = stderr or stdout or message
            QMessageBox.critical(self, "Błąd CLI", details[:5000])
            self.refresh()
        elif current == "list":
            dialog = ArchiveMetadataDialog(
                archive_path or (self.folder / "archiwum.sard"), stdout, parent=self
            )
            dialog.exec()
        else:
            if (
                current == "pack"
                and archive_path is not None
                and archive_path.parent.is_dir()
                and archive_path.parent.resolve() != self.folder.resolve()
            ):
                self._navigate_to(archive_path.parent)
            else:
                self.refresh()
            if current == "pack" and archive_path is not None:
                self.select_path(archive_path)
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
        self.delete_paths(self.selected_paths())

    def delete_paths(self, paths: list[Path]):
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
    """Starts the SARDINE Qt event loop and returns the exit status code."""
    app = QApplication.instance() or QApplication(sys.argv)
    if LOGO_PATH.is_file():
        app.setWindowIcon(QIcon(str(LOGO_PATH)))
    window = ArchiveWindow(initial_folder=initial_folder)
    window.show()
    set_native_title_bar_theme(window, window.dark_mode)
    return app.exec()


if __name__ == "__main__":
    folder_arg = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    sys.exit(launch_gui(folder_arg))
