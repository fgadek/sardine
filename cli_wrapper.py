"""SARD.INE CLI wrapper (standard library only).

One stable Python API around a future CLI executable. No shell, no assumptions
about the implementation of compression, and no mislabelled ZIP as .sard.
"""
from __future__ import annotations

import copy
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional, Sequence


class CliConfigError(ValueError):
    """CLI settings are missing or invalid."""


class CliRunError(RuntimeError):
    """CLI returned a nonzero exit code or could not be launched."""


class OperationCancelled(RuntimeError):
    """The user cancelled the operation."""


DEFAULT_CONFIG = {
    "enabled": False,
    "program": "",
    "python_interpreter": "",
    "extension": ".sard",
    "commands": {
        "pack": ["pack", "--output", "{archive}", "{sources}"],
        "unpack": ["extract", "{archive}", "--output", "{destination}"],
        "list": ["list", "--json", "{archive}"],
        "verify": ["test", "{archive}"],
    },
}
OPERATIONS = {
    "pack": {"sources", "archive"},
    "unpack": {"archive", "destination"},
    "list": {"archive"},
    "verify": {"archive"},
}
PLACEHOLDERS = re.compile(r"\{([a-z_]+)\}")
ProgressFn = Callable[[int | None, str], None]


def read_config(config_file: Path) -> dict:
    """Read settings; disabled by default, retaining the existing ZIP backend."""
    data = copy.deepcopy(DEFAULT_CONFIG)
    if not config_file.exists():
        return data
    try:
        supplied = json.loads(config_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CliConfigError(f"Nie można odczytać {config_file.name}: {exc}") from exc
    if not isinstance(supplied, dict):
        raise CliConfigError("Konfiguracja CLI musi być obiektem JSON.")
    unknown = set(supplied) - set(data)
    if unknown:
        raise CliConfigError("Nieznane pola konfiguracji: " + ", ".join(sorted(unknown)))
    for key in ("enabled", "program", "python_interpreter", "extension"):
        if key in supplied:
            data[key] = supplied[key]
    if "commands" in supplied:
        if not isinstance(supplied["commands"], dict):
            raise CliConfigError("Pole commands musi być obiektem.")
        data["commands"].update(supplied["commands"])
    validate_config(data)
    return data


def validate_config(cfg: dict) -> None:
    if not isinstance(cfg["enabled"], bool):
        raise CliConfigError("Pole enabled musi być true/false.")
    if not all(isinstance(cfg[k], str) for k in ("program", "python_interpreter", "extension")):
        raise CliConfigError("Ścieżki i rozszerzenie muszą być tekstem.")
    if not re.fullmatch(r"\.[A-Za-z0-9]{1,12}", cfg["extension"]):
        raise CliConfigError("Rozszerzenie musi mieć postać np. .sard.")
    commands = cfg.get("commands")
    if not isinstance(commands, dict):
        raise CliConfigError("Brak pola commands.")
    for operation, required in OPERATIONS.items():
        tokens = commands.get(operation)
        if not isinstance(tokens, list) or not tokens or not all(isinstance(x, str) and x for x in tokens):
            raise CliConfigError(f"commands.{operation} musi być niepustą listą argumentów.")
        used = set()
        for token in tokens:
            names = PLACEHOLDERS.findall(token)
            if token.count("{") != len(names) or token.count("}") != len(names):
                raise CliConfigError(f"Niepoprawny placeholder w {operation}: {token}")
            for name in names:
                if name not in {"archive", "destination", "sources"}:
                    raise CliConfigError(f"Nieznana zmienna {{{name}}} w {operation}.")
                if name == "sources" and token != "{sources}":
                    raise CliConfigError("{sources} musi być osobnym argumentem.")
                used.add(name)
        if missing := required - used:
            raise CliConfigError(f"W {operation} brakuje: {', '.join('{' + x + '}' for x in sorted(missing))}.")


def _find_program(value: str, basedir: Path) -> Path:
    value = os.path.expandvars(value.strip().strip('"'))
    if not value:
        raise CliConfigError("CLI nie jest skonfigurowane. Ustaw pole program w cli_config.json.")
    source = Path(value).expanduser()
    if source.is_absolute() or os.path.sep in value or (os.path.altsep and os.path.altsep in value):
        path = source if source.is_absolute() else basedir / source
        path = path.resolve()
    else:
        path = Path(shutil.which(value) or (basedir / value)).resolve()
    if not path.is_file():
        raise CliConfigError(f"Nie znaleziono programu CLI: {path}")
    return path


def build_argv(config: dict, basedir: Path, operation: str, *,
               sources: Sequence[Path] = (), archive: Path | None = None,
               destination: Path | None = None) -> tuple[list[str], Path]:
    """Build argv with no shell interpretation. Supports .exe and .py CLIs."""
    validate_config(config)
    if operation not in OPERATIONS:
        raise CliConfigError(f"Nieznana operacja: {operation}")
    if not config["enabled"]:
        raise CliConfigError("CLI jest wyłączone w cli_config.json.")
    basedir = basedir.resolve()
    cli = _find_program(config["program"], basedir)
    if archive is None or (operation == "pack" and not sources) or (operation == "unpack" and destination is None):
        raise CliConfigError(f"Brak danych wymaganych przez operację {operation}.")
    values = {
        "archive": str(Path(archive).resolve()),
        "destination": str(Path(destination).resolve()) if destination is not None else "",
    }
    args = []
    for token in config["commands"][operation]:
        if token == "{sources}":
            args.extend(str(Path(s).resolve()) for s in sources)
        else:
            args.append(PLACEHOLDERS.sub(lambda m: values[m.group(1)], token))
    if cli.suffix.lower() == ".py":
        py = config["python_interpreter"].strip()
        interpreter = _find_program(py, basedir) if py else Path(sys.executable).resolve()
        return [str(interpreter), str(cli), *args], cli.parent
    if os.name == "nt" and cli.suffix.lower() not in (".exe", ".com"):
        raise CliConfigError("W systemie Windows ustaw program .exe lub skrypt .py.")
    return [str(cli), *args], cli.parent


@dataclass(frozen=True)
class CliResult:
    stdout: str
    stderr: str
    exit_code: int


def _parse_progress(line: str) -> int | None:
    """Optional protocol: PROGRESS 45 or JSON {\"progress\":45}."""
    match = re.search(r"(?:^|\s)PROGRESS\s*[:= ]\s*(100|[0-9]{1,2})(?:\s|$)", line, re.IGNORECASE)
    if match:
        return int(match.group(1))
    try:
        obj = json.loads(line)
        progress = obj.get("progress") if isinstance(obj, dict) else None
        if isinstance(progress, (int, float)) and not isinstance(progress, bool) and 0 <= progress <= 100:
            return int(progress)
    except (ValueError, TypeError):
        pass
    return None


def run_cli(argv: Sequence[str], cwd: Path, *, cancel_event: threading.Event | None = None,
            progress: ProgressFn | None = None) -> CliResult:
    """Capture stdout/stderr, support cancellation and simple progress messages."""
    if cancel_event and cancel_event.is_set():
        raise OperationCancelled("Przerwano operację przed uruchomieniem CLI.")
    options = {}
    if os.name == 'nt':
        options['creationflags'] = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
    try:
        process = subprocess.Popen(
            list(argv), cwd=str(cwd), shell=False, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding='utf-8', errors='replace', bufsize=1, **options
        )
    except OSError as exc:
        raise CliRunError(f"Nie można uruchomić CLI: {exc}") from exc

    events: queue.Queue[tuple[str, str | None]] = queue.Queue()

    def reader(stream, name):
        try:
            for line in iter(stream.readline, ''):
                events.put((name, line))
        finally:
            stream.close()
            events.put((name, None))

    threads = [
        threading.Thread(target=reader, args=(process.stdout, 'stdout'), daemon=True),
        threading.Thread(target=reader, args=(process.stderr, 'stderr'), daemon=True),
    ]
    for t in threads:
        t.start()
    outputs = {"stdout": [], "stderr": []}
    finished_streams = set()
    stopped = False
    try:
        while len(finished_streams) < 2 or process.poll() is None:
            if cancel_event is not None and cancel_event.is_set() and not stopped:
                stopped = True
                process.terminate()
            try:
                name, line = events.get(timeout=0.1)
            except queue.Empty:
                continue
            if line is None:
                finished_streams.add(name)
                continue
            outputs[name].append(line)
            if progress:
                percent = _parse_progress(line)
                if percent is not None:
                    progress(percent, line.strip()[:160])
        if stopped:
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
            raise OperationCancelled("Operacja została anulowana.")
        code = process.wait()
        result = CliResult(''.join(outputs['stdout']), ''.join(outputs['stderr']), code)
        if code != 0:
            detail = result.stderr.strip() or result.stdout.strip() or '(brak komunikatu)'
            raise CliRunError(f"CLI zakończyło pracę z kodem {code}:\n{detail[-3000:]}")
        return result
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()
        for t in threads:
            t.join(timeout=1)


class CliArchiveBackend:
    """Stable backend API called from the unchanged GUI 2 layout."""

    def __init__(self, config: dict, base_dir: Path):
        validate_config(config)
        self.config = copy.deepcopy(config)
        self.base_dir = base_dir.resolve()
        self.extension = config['extension'].lower()
        self.file_filter = f"Archiwa SARD.INE (*{self.extension})" if self.extension == '.sard' else f"Archiwa (*{self.extension})"

    def _call(self, operation: str, *, archive: Path, destination: Path | None = None,
              sources: Sequence[Path] = (), cancel_event: threading.Event | None = None,
              progress: ProgressFn | None = None) -> CliResult:
        argv, cwd = build_argv(self.config, self.base_dir, operation,
                               sources=sources, archive=archive, destination=destination)
        return run_cli(argv, cwd, cancel_event=cancel_event, progress=progress)

    def pack(self, sources: Sequence[Path], destination: Path, *,
             cancel_event: threading.Event | None = None, progress: ProgressFn | None = None) -> None:
        sources = [Path(p).resolve() for p in sources]
        destination = Path(destination).resolve()
        if any(p == destination for p in sources):
            raise ValueError("Plik archiwum jest również na liście źródeł.")
        self._call('pack', archive=destination, sources=sources,
                   cancel_event=cancel_event, progress=progress)
        if not destination.is_file():
            raise CliRunError("CLI zgłosiło sukces, ale nie utworzyło wskazanego archiwum.")

    def unpack(self, archive: Path, destination: Path, *,
               cancel_event: threading.Event | None = None, progress: ProgressFn | None = None) -> None:
        archive = Path(archive).resolve()
        if not archive.is_file():
            raise FileNotFoundError(f"Nie znaleziono archiwum: {archive}")
        destination = Path(destination).resolve()
        self._call('unpack', archive=archive, destination=destination,
                   cancel_event=cancel_event, progress=progress)

    def list_files(self, archive: Path, *, cancel_event: threading.Event | None = None,
                   progress: ProgressFn | None = None) -> list[dict]:
        result = self._call('list', archive=Path(archive), cancel_event=cancel_event, progress=progress)
        try:
            payload = json.loads(result.stdout)
        except json.JSONDecodeError as exc:
            raise CliRunError("Polecenie 'list' musi zwracać JSON. Dostosuj wrapper do faktycznego CLI.") from exc
        if isinstance(payload, dict):
            payload = payload.get('entries', payload.get('files'))
        if not isinstance(payload, list):
            raise CliRunError("Niepoprawny format listy plików — oczekiwano tablicy JSON.")
        entries = []
        for item in payload:
            if isinstance(item, str):
                entries.append({'path': item, 'size': '', 'method': ''})
            elif isinstance(item, dict):
                entries.append({
                    'path': str(item.get('path', item.get('name', ''))),
                    'size': str(item.get('size', item.get('original_size', ''))),
                    'method': str(item.get('method', item.get('algorithm', ''))),
                })
            else:
                raise CliRunError("Nieznany wpis w odpowiedzi 'list'.")
        return entries

    def verify(self, archive: Path, *, cancel_event: threading.Event | None = None,
               progress: ProgressFn | None = None) -> str:
        result = self._call('verify', archive=Path(archive), cancel_event=cancel_event, progress=progress)
        return result.stdout.strip() or "Archiwum przeszło test CLI (kod zakończenia 0)."


def make_backend(config_path: Path):
    """Return future CLI backend if explicitly enabled; otherwise real ZIP backend."""
    config = read_config(config_path)
    if config['enabled']:
        return CliArchiveBackend(config, config_path.parent)
    from archive_backend import ZipArchiveBackend
    return ZipArchiveBackend()
