
import pytest

from cli_bridge import CliBridge, CliConfigurationError


def test_cli_bridge_rejects_missing_config(tmp_path):
    """Brak pliku konfiguracyjnego powinien zgłosić czytelny błąd."""
    missing_config = tmp_path / "nieistniejacy_config.json"

    with pytest.raises(CliConfigurationError, match="Brak konfiguracji"):
        CliBridge(missing_config)


def test_cli_bridge_rejects_invalid_json(tmp_path):
    """Uszkodzony JSON nie powinien zostać zaakceptowany."""
    config_path = tmp_path / "cli_config.json"
    config_path.write_text("{niepoprawny json", encoding="utf-8")

    with pytest.raises(CliConfigurationError, match="Błąd odczytu konfiguracji"):
        CliBridge(config_path)


import json


def test_cli_bridge_rejects_invalid_extension(tmp_path):
    """Niepoprawne rozszerzenie archiwum powinno zostać odrzucone."""
    config = {
        "program": "python",
        "extension": ".sard/ine",
        "commands": {},
    }

    config_path = tmp_path / "cli_config.json"
    config_path.write_text(json.dumps(config), encoding="utf-8")

    with pytest.raises(CliConfigurationError, match="Niepoprawne rozszerzenie"):
        CliBridge(config_path)


def test_cli_bridge_rejects_missing_required_command(tmp_path):
    """Konfiguracja musi zawierać wszystkie wymagane komendy."""
    config = {
        "program": "python",
        "extension": ".sard",
        "commands": {
            "pack": ["-p", "{sources}", "-o", "{archive}"],
            "unpack": ["-u", "{archive}", "-o", "{destination}"],
            "list": ["-m", "{archive}"],
            # Brakuje komendy verify.
        },
    }

    config_path = tmp_path / "cli_config.json"
    config_path.write_text(json.dumps(config), encoding="utf-8")

    with pytest.raises(CliConfigurationError, match=r"commands\.verify"):
        CliBridge(config_path)

def test_cli_bridge_rejects_pack_without_sources(tmp_path):
    """Pakowanie bez plików powinno zostać odrzucone."""
    config_path = tmp_path / "cli_config.json"
    config = {
        "program": "python",
        "commands": {
            "pack": ["-p", "{sources}", "-o", "{archive}"],
            "unpack": ["-u", "{archive}", "-o", "{destination}"],
            "list": ["-m", "{archive}"],
            "verify": ["-t", "{archive}"],
        },
    }
    config_path.write_text(json.dumps(config), encoding="utf-8")

    bridge = CliBridge(config_path)

    with pytest.raises(CliConfigurationError, match="Wybierz pliki"):
        bridge.command("pack", sources=[], archive=tmp_path / "test.sard")


def test_cli_bridge_rejects_unpack_without_destination(tmp_path):
    """Rozpakowywanie bez katalogu docelowego powinno zostać odrzucone."""
    config_path = tmp_path / "cli_config.json"
    config = {
        "program": "python",
        "commands": {
            "pack": ["-p", "{sources}", "-o", "{archive}"],
            "unpack": ["-u", "{archive}", "-o", "{destination}"],
            "list": ["-m", "{archive}"],
            "verify": ["-t", "{archive}"],
        },
    }
    config_path.write_text(json.dumps(config), encoding="utf-8")

    bridge = CliBridge(config_path)

    with pytest.raises(CliConfigurationError, match="ścieżki docelowej"):
        bridge.command("unpack", archive=tmp_path / "test.sard")

@pytest.mark.parametrize(
    "algorithm",
    [
        "huffman lzw",
        "lzw;echo",
        "",
        "huffman/lzw",
    ],
)
def test_cli_bridge_rejects_invalid_compression(tmp_path, algorithm):
    """CLI Bridge powinien odrzucać niepoprawne identyfikatory kompresji."""
    config_path = tmp_path / "cli_config.json"
    config = {
        "program": "python",
        "commands": {
            "pack": ["-p", "-c", "{compression}", "-o", "{archive}", "{sources}"],
            "unpack": ["-u", "{archive}", "-o", "{destination}"],
            "list": ["-m", "{archive}"],
            "verify": ["-t", "{archive}"],
        },
    }
    config_path.write_text(json.dumps(config), encoding="utf-8")

    bridge = CliBridge(config_path)

    with pytest.raises(CliConfigurationError, match="Niepoprawny identyfikator kompresji"):
        bridge.command(
            "pack",
            sources=[tmp_path / "test.txt"],
            archive=tmp_path / "test.sard.ine",
            compression=algorithm,
        )

def test_cli_bridge_rejects_missing_executable(tmp_path):
    """Nieistniejący program CLI powinien spowodować czytelny błąd."""
    config_path = tmp_path / "cli_config.json"

    missing_cli = tmp_path / "nieistniejacy_program.py"

    config = {
        "program": str(missing_cli),
        "commands": {
            "pack": ["-p", "{sources}", "-o", "{archive}"],
            "unpack": ["-u", "{archive}", "-o", "{destination}"],
            "list": ["-m", "{archive}"],
            "verify": ["-t", "{archive}"],
        },
    }

    config_path.write_text(json.dumps(config), encoding="utf-8")

    bridge = CliBridge(config_path)

    with pytest.raises(CliConfigurationError, match="Nie znaleziono programu CLI"):
        bridge.command(
            "pack",
            sources=[tmp_path / "test.txt"],
            archive=tmp_path / "test.sard",
        )
