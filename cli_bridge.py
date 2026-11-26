"""Thin SARD.INE GUI -> external CLI adapter. No archive implementation."""

from __future__ import annotations

import json
import os
import re
import shutil
import sys
from pathlib import Path


class CliConfigurationError(ValueError):
    """The command cannot be mapped to an external executable."""


REQUIRED = {
    "pack": {"sources", "archive"},
    "unpack": {"archive", "destination"},
    "list": {"archive"},
    "verify": {"archive"},
}
EXTRA_OPERATIONS = {
    "compress": {"source", "archive"},
    "decompress": {"archive", "destination"},
}
OPTIONAL = {
    "pack": {"compression"},
    "compress": {"compression"},
    "unpack": set(),
    "decompress": set(),
    "list": set(),
    "verify": set(),
}
TOKENS = re.compile(r"\{([a-z_]+)\}")
COMPRESSION_PATTERN = re.compile(r"[A-Za-z0-9_+.-]{1,32}")
DEFAULT_EXTENSIONS = (".sard.ine", ".sard", ".ine", ".xyz")


class CliBridge:
    """Turns GUI inputs into a QProcess-ready (program, argv, cwd) tuple."""

    def __init__(self, config_file: Path):
        self.config_file = Path(config_file).resolve()
        self.settings = self._load()

    def _load(self):
        if not self.config_file.exists():
            raise CliConfigurationError(f"Brak konfiguracji: {self.config_file}")
        try:
            data = json.loads(self.config_file.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise CliConfigurationError(
                f"Błąd odczytu konfiguracji CLI: {exc}"
            ) from exc
        if not isinstance(data, dict):
            raise CliConfigurationError("Konfiguracja CLI musi być obiektem JSON.")
        if not isinstance(data.get("program"), str):
            raise CliConfigurationError("Pole 'program' musi być tekstem.")

        ext = data.get("extension", ".sard")
        if not isinstance(ext, str) or not re.fullmatch(
            r"(\.[A-Za-z0-9]{1,12}){1,2}", ext
        ):
            raise CliConfigurationError(
                "Niepoprawne rozszerzenie w konfiguracji (np. .sard)."
            )

        raw_exts = data.get("extensions")
        if raw_exts is None:
            extensions = tuple(dict.fromkeys([".sard.ine", ext, ".ine", ".xyz"]))
        else:
            if not isinstance(raw_exts, list) or not all(
                isinstance(item, str)
                and re.fullmatch(r"(\.[A-Za-z0-9]{1,12}){1,2}", item)
                for item in raw_exts
            ):
                raise CliConfigurationError(
                    "Pole 'extensions' musi być listą poprawnych rozszerzeń."
                )
            extensions = tuple(dict.fromkeys([*raw_exts, ".xyz"]))

        commands = data.get("commands")
        if not isinstance(commands, dict):
            raise CliConfigurationError("Pole 'commands' musi być obiektem JSON.")
        for op in REQUIRED:
            if not isinstance(commands.get(op), list) or not all(
                isinstance(x, str) and x for x in commands[op]
            ):
                raise CliConfigurationError(
                    f"Pole commands.{op} musi być listą argumentów."
                )
        for op in EXTRA_OPERATIONS:
            if op in commands and (
                not isinstance(commands[op], list)
                or not all(isinstance(x, str) and x for x in commands[op])
            ):
                raise CliConfigurationError(
                    f"Pole commands.{op} musi być listą argumentów."
                )
        return {
            "program": data["program"],
            "extension": ext,
            "extensions": extensions,
            "commands": commands,
        }

    @property
    def extension(self) -> str:
        return self.settings["extension"]

    @property
    def extensions(self) -> tuple[str, ...]:
        return self.settings["extensions"]

    @property
    def file_filter(self) -> str:
        return f"Archiwa {self.extension} (*{self.extension})"

    @property
    def open_file_filter(self) -> str:
        patterns = " ".join(f"*{ext}" for ext in self.extensions)
        return f"Kontenery SARD.INE ({patterns})"

    def is_supported_archive(self, path: Path) -> bool:
        name_lower = Path(path).name.lower()
        return any(name_lower.endswith(ext.lower()) for ext in self.extensions)

    def _resolve_executable(self) -> Path:
        raw = os.path.expandvars(self.settings["program"].strip())
        if not raw:
            raise CliConfigurationError(
                "Nie skonfigurowano programu CLI w cli_config.json."
            )
        p = Path(raw).expanduser()
        if p.is_absolute() or "/" in raw or "\\" in raw:
            p = (p if p.is_absolute() else self.config_file.parent / p).resolve()
            if not p.is_file():
                raise CliConfigurationError(f"Nie znaleziono programu CLI: {p}")
            return p
        local_candidate = (self.config_file.parent / raw).resolve()
        if local_candidate.is_file():
            return local_candidate
        located = shutil.which(raw)
        if located:
            return Path(located).resolve()
        raise CliConfigurationError(f"Nie znaleziono programu CLI: {raw}")

    def command(
        self,
        operation: str,
        *,
        sources=(),
        source=None,
        archive=None,
        destination=None,
        compression: str = "none",
    ):
        """Return executable path, argument list, and working directory."""
        all_ops = {**REQUIRED, **EXTRA_OPERATIONS}
        if operation not in all_ops:
            raise CliConfigurationError(f"Nieznana operacja: {operation}")
        self.settings = self._load()

        if archive is None:
            raise CliConfigurationError(
                "Nie wskazano archiwum docelowego / źródłowego."
            )
        if operation == "pack" and not sources:
            raise CliConfigurationError("Wybierz pliki lub foldery do spakowania.")
        if operation == "compress":
            if source is None and sources:
                source = sources[0]
            if source is None:
                raise CliConfigurationError("Wybierz plik do skompresowania.")
        if operation in {"unpack", "decompress"} and destination is None:
            raise CliConfigurationError("Nie wskazano ścieżki docelowej.")
        if not isinstance(compression, str) or not COMPRESSION_PATTERN.fullmatch(
            compression.strip()
        ):
            raise CliConfigurationError(
                f"Niepoprawny identyfikator kompresji: {compression!r}."
            )

        tokens = self.settings["commands"].get(operation)
        if not tokens:
            raise CliConfigurationError(
                f"Brak przypisania komendy '{operation}' w cli_config.json."
            )

        required_fields = all_ops[operation]
        allowed = required_fields | OPTIONAL[operation]
        used = set()
        values = {
            "archive": str(Path(archive).resolve()),
            "source": str(Path(source).resolve()) if source is not None else "",
            "destination": (
                str(Path(destination).resolve()) if destination is not None else ""
            ),
            "compression": compression.strip().lower(),
        }

        argv = []
        for token in tokens:
            names = TOKENS.findall(token)
            if token.count("{") != len(names) or token.count("}") != len(names):
                raise CliConfigurationError(
                    f"Niepoprawny parametr {token!r} dla {operation}."
                )
            for name in names:
                if name not in {
                    "archive",
                    "sources",
                    "source",
                    "destination",
                    "compression",
                }:
                    raise CliConfigurationError(f"Nieznana zmienna {{{name}}}.")
                if name not in allowed:
                    raise CliConfigurationError(
                        f"Zmienna {{{name}}} nie należy do operacji {operation}."
                    )
                if name == "sources" and token != "{sources}":
                    raise CliConfigurationError(
                        "{sources} musi być osobnym argumentem."
                    )
                used.add(name)
            if token == "{sources}":
                argv.extend(str(Path(item).resolve()) for item in sources)
            else:
                argv.append(TOKENS.sub(lambda match: values[match.group(1)], token))

        if missing := required_fields - used:
            raise CliConfigurationError(
                f"Komenda {operation} nie zawiera pól: {', '.join(sorted(missing))}."
            )

        cli = self._resolve_executable()
        if cli.suffix.lower() == ".py":
            return (
                str(Path(sys.executable).resolve()),
                [str(cli), *argv],
                str(cli.parent),
            )
        if os.name == "nt" and cli.suffix.lower() not in {".exe", ".com"}:
            raise CliConfigurationError(
                "W Windows wskazuj plik CLI .exe albo skrypt .py."
            )
        return str(cli), argv, str(cli.parent)
