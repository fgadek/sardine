"""Local ZIP backend kept functional until the real .sard CLI arrives.

This backend creates actual ZIP files. It never writes ZIP data under .sard.
It implements the same methods as CliArchiveBackend.
"""
from __future__ import annotations

import os
import tempfile
import threading
import zipfile
from pathlib import Path
from typing import Callable, Protocol, Sequence


ProgressFn = Callable[[int | None, str], None]


class ArchiveBackend(Protocol):
    extension: str
    file_filter: str

    def pack(self, sources: Sequence[Path], destination: Path, *,
             cancel_event: threading.Event | None = None, progress: ProgressFn | None = None) -> None: ...

    def unpack(self, archive: Path, destination: Path, *,
               cancel_event: threading.Event | None = None, progress: ProgressFn | None = None) -> None: ...

    def list_files(self, archive: Path, *, cancel_event: threading.Event | None = None,
                   progress: ProgressFn | None = None) -> list[dict]: ...

    def verify(self, archive: Path, *, cancel_event: threading.Event | None = None,
               progress: ProgressFn | None = None) -> str: ...


class ZipArchiveBackend:
    extension = '.zip'
    file_filter = 'Archiwa ZIP (*.zip)'

    @staticmethod
    def _check_cancel(cancel_event):
        if cancel_event is not None and cancel_event.is_set():
            from cli_wrapper import OperationCancelled
            raise OperationCancelled("Operacja została anulowana.")

    @staticmethod
    def _notify(progress, position, count, label):
        if progress:
            progress(int(100 * position / max(count, 1)), label)

    def _enumerate(self, sources: Sequence[Path], destination: Path) -> list[tuple[Path, str]]:
        files = []
        for source in (Path(s).resolve() for s in sources):
            if not source.exists():
                raise FileNotFoundError(f"Nie znaleziono: {source}")
            if source == destination:
                raise ValueError("Nie można spakować archiwum do niego samego.")
            if source.is_file():
                files.append((source, source.name))
            elif source.is_dir():
                for root, dirs, names in os.walk(source):
                    dirs.sort()
                    names.sort()
                    root_path = Path(root)
                    if not dirs and not names:
                        files.append((root_path, str(root_path.relative_to(source.parent)).replace('\\', '/') + '/'))
                    for name in names:
                        child = root_path / name
                        if child.resolve() != destination:
                            files.append((child, str(child.relative_to(source.parent)).replace('\\', '/')))
        archive_names = [name for _, name in files]
        if len(archive_names) != len(set(archive_names)):
            raise ValueError("Wybrano pliki o takich samych ścieżkach wewnątrz archiwum.")
        return files

    def pack(self, sources: Sequence[Path], destination: Path, *, cancel_event=None, progress=None) -> None:
        destination = Path(destination).resolve()
        files = self._enumerate(sources, destination)
        if not files:
            raise ValueError("Nie znaleziono plików ani folderów do spakowania.")
        destination.parent.mkdir(parents=True, exist_ok=True)
        self._check_cancel(cancel_event)
        handle, tmp_name = tempfile.mkstemp(prefix='.sardine-', suffix='.zip.tmp', dir=destination.parent)
        os.close(handle)
        temp_path = Path(tmp_name)
        try:
            with zipfile.ZipFile(temp_path, 'w', zipfile.ZIP_DEFLATED) as zf:
                for i, (path, arcname) in enumerate(files, 1):
                    self._check_cancel(cancel_event)
                    zf.write(path, arcname=arcname)
                    self._notify(progress, i, len(files), arcname)
            self._check_cancel(cancel_event)
            os.replace(temp_path, destination)
        finally:
            temp_path.unlink(missing_ok=True)

    def unpack(self, archive: Path, destination: Path, *, cancel_event=None, progress=None) -> None:
        archive = Path(archive).resolve()
        destination = Path(destination).resolve()
        self._check_cancel(cancel_event)
        with zipfile.ZipFile(archive) as zf:
            members = zf.infolist()
            for member in members:
                member_path = (destination / member.filename).resolve()
                if not member_path.is_relative_to(destination):
                    raise ValueError("Archiwum zawiera niebezpieczną ścieżkę.")
            destination.mkdir(parents=True, exist_ok=True)
            for i, member in enumerate(members, 1):
                self._check_cancel(cancel_event)
                zf.extract(member, destination)
                self._notify(progress, i, len(members), member.filename)

    def list_files(self, archive: Path, *, cancel_event=None, progress=None) -> list[dict]:
        self._check_cancel(cancel_event)
        with zipfile.ZipFile(archive) as zf:
            return [
                {'path': x.filename, 'size': str(x.file_size), 'method': 'Deflate' if x.compress_type == zipfile.ZIP_DEFLATED else 'Inny'}
                for x in zf.infolist()
            ]

    def verify(self, archive: Path, *, cancel_event=None, progress=None) -> str:
        self._check_cancel(cancel_event)
        with zipfile.ZipFile(archive) as zf:
            broken = zf.testzip()
        self._check_cancel(cancel_event)
        if broken:
            raise ValueError(f"Archiwum jest uszkodzone: {broken}")
        return "Archiwum ZIP jest poprawne (test CRC32)."
