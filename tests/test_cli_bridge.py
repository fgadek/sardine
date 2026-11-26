"""Tests validating CliBridge argument mapping and full GUI->CLI integration."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

from cli_bridge import CliBridge, CliConfigurationError


class TestCliBridgeMapping:
    def _create_bridge_env(self, tmp_path: Path):
        fake_cli = tmp_path / "future cli.py"
        fake_cli.touch()
        cfg = {
            "program": str(fake_cli),
            "extension": ".sard",
            "extensions": [".sard.ine", ".sard", ".ine"],
            "commands": {
                "pack": [
                    "-p",
                    "-v",
                    "-f",
                    "-c",
                    "{compression}",
                    "-o",
                    "{archive}",
                    "{sources}",
                ],
                "compress": [
                    "-z",
                    "-v",
                    "-f",
                    "-c",
                    "{compression}",
                    "-o",
                    "{archive}",
                    "{source}",
                ],
                "unpack": ["-u", "-v", "{archive}", "-o", "{destination}"],
                "decompress": ["-d", "-v", "-f", "{archive}", "-o", "{destination}"],
                "list": ["-m", "{archive}"],
                "verify": ["-t", "-v", "{archive}"],
            },
        }
        cfg_path = tmp_path / "cli_config.json"
        cfg_path.write_text(json.dumps(cfg), encoding="utf-8")
        return cfg_path, cfg, fake_cli

    def test_builds_pack_args_with_spaces_and_compression(self, tmp_path):
        cfg_path, _, fake_cli = self._create_bridge_env(tmp_path)
        exe, args, cwd = CliBridge(cfg_path).command(
            "pack",
            sources=[tmp_path / "hello world.txt", tmp_path / "folder A"],
            archive=tmp_path / "result.sard.ine",
            compression="Huffman+LZW",
        )
        assert Path(exe) == Path(sys.executable).resolve()
        assert Path(args[0]) == fake_cli.resolve()
        assert args[1:7] == [
            "-p",
            "-v",
            "-f",
            "-c",
            "huffman+lzw",
            "-o",
        ]
        assert args[7] == str((tmp_path / "result.sard.ine").resolve())
        assert args[8] == str((tmp_path / "hello world.txt").resolve())
        assert args[9] == str((tmp_path / "folder A").resolve())
        assert Path(cwd) == tmp_path.resolve()

    def test_builds_compress_and_decompress_args(self, tmp_path):
        cfg_path, _, _ = self._create_bridge_env(tmp_path)
        bridge = CliBridge(cfg_path)
        src = tmp_path / "my archive.sard"
        compressed = tmp_path / "my archive.sard.ine"

        _, comp_args, _ = bridge.command(
            "compress", source=src, archive=compressed, compression="lzw"
        )
        assert comp_args[1:] == [
            "-z",
            "-v",
            "-f",
            "-c",
            "lzw",
            "-o",
            str(compressed.resolve()),
            str(src.resolve()),
        ]

        _, decomp_args, _ = bridge.command(
            "decompress", archive=compressed, destination=src
        )
        assert decomp_args[1:] == [
            "-d",
            "-v",
            "-f",
            str(compressed.resolve()),
            "-o",
            str(src.resolve()),
        ]

    def test_allows_pack_template_without_compression_token(self, tmp_path):
        cfg_path, cfg, _ = self._create_bridge_env(tmp_path)
        cfg["commands"]["pack"] = ["put", "{sources}", "--out", "{archive}"]
        cfg_path.write_text(json.dumps(cfg), encoding="utf-8")

        _, args, _ = CliBridge(cfg_path).command(
            "pack",
            sources=[tmp_path / "a.txt"],
            archive=tmp_path / "a.sard",
            compression="lzw",
        )
        assert args[1:] == [
            "put",
            str((tmp_path / "a.txt").resolve()),
            "--out",
            str((tmp_path / "a.sard").resolve()),
        ]

    def test_supported_extensions_helper(self, tmp_path):
        cfg_path, _, _ = self._create_bridge_env(tmp_path)
        bridge = CliBridge(cfg_path)
        assert bridge.is_supported_archive(Path("a.sard"))
        assert bridge.is_supported_archive(Path("a.ine"))
        assert bridge.is_supported_archive(Path("a.sard.ine"))
        assert bridge.is_supported_archive(Path("a.xyz"))
        assert not bridge.is_supported_archive(Path("a.txt"))

    def test_other_operations(self, tmp_path):
        cfg_path, _, _ = self._create_bridge_env(tmp_path)
        bridge = CliBridge(cfg_path)
        archive = tmp_path / "archive.sard"

        _, unpack_args, _ = bridge.command(
            "unpack", archive=archive, destination=tmp_path / "output"
        )
        assert unpack_args[1:] == [
            "-u",
            "-v",
            str(archive.resolve()),
            "-o",
            str((tmp_path / "output").resolve()),
        ]

        _, list_args, _ = bridge.command("list", archive=archive)
        assert list_args[1:] == ["-m", str(archive.resolve())]

        _, verify_args, _ = bridge.command("verify", archive=archive)
        assert verify_args[1:] == ["-t", "-v", str(archive.resolve())]

    def test_absent_cli_fails_without_fallback(self, tmp_path):
        cfg_path, cfg, _ = self._create_bridge_env(tmp_path)
        cfg["program"] = ""
        cfg_path.write_text(json.dumps(cfg), encoding="utf-8")

        with pytest.raises(CliConfigurationError, match="Nie skonfigurowano"):
            CliBridge(cfg_path).command(
                "pack",
                sources=[tmp_path / "a"],
                archive=tmp_path / "a.sard",
            )

    def test_rejects_shell_style_source_expansion(self, tmp_path):
        cfg_path, cfg, _ = self._create_bridge_env(tmp_path)
        cfg["commands"]["pack"] = ["put", "--source={sources}", "--out", "{archive}"]
        cfg_path.write_text(json.dumps(cfg), encoding="utf-8")

        with pytest.raises(CliConfigurationError, match="osobnym argumentem"):
            CliBridge(cfg_path).command(
                "pack",
                sources=[tmp_path / "a"],
                archive=tmp_path / "a.sard",
            )

    def test_rejects_undefined_variable(self, tmp_path):
        cfg_path, cfg, _ = self._create_bridge_env(tmp_path)
        cfg["commands"]["pack"] = ["put", "{sources}", "--out", "{archive}", "{password}"]
        cfg_path.write_text(json.dumps(cfg), encoding="utf-8")

        with pytest.raises(CliConfigurationError, match="Nieznana zmienna"):
            CliBridge(cfg_path).command(
                "pack",
                sources=[tmp_path / "a"],
                archive=tmp_path / "a.sard",
            )

    def test_rejects_compression_outside_pack(self, tmp_path):
        cfg_path, cfg, _ = self._create_bridge_env(tmp_path)
        cfg["commands"]["list"] = ["-m", "{compression}", "{archive}"]
        cfg_path.write_text(json.dumps(cfg), encoding="utf-8")

        with pytest.raises(CliConfigurationError, match="nie należy do operacji list"):
            CliBridge(cfg_path).command("list", archive=tmp_path / "a.sard")

    def test_reloads_config_each_call(self, tmp_path):
        cfg_path, cfg, _ = self._create_bridge_env(tmp_path)
        bridge = CliBridge(cfg_path)
        cfg["commands"]["verify"] = ["new-check", "{archive}"]
        cfg_path.write_text(json.dumps(cfg), encoding="utf-8")
        assert bridge.command("verify", archive=tmp_path / "a.sard")[1][1] == "new-check"


@pytest.mark.parametrize("algorithm", ["none", "lzw", "huffman", "huffman+lzw"])
def test_project_cli_config_roundtrip_via_subprocess(tmp_path, algorithm):
    repo_root = Path(__file__).resolve().parent.parent
    bridge = CliBridge(repo_root / "cli_config.json")

    src_dir = tmp_path / "source data"
    src_dir.mkdir()
    sample_file = src_dir / "zażółć plik.txt"
    payload = ("Sardine GUI+CLI test payload! Zażółć gęślą jaźń. " * 20).encode("utf-8")
    sample_file.write_bytes(payload)

    suffix = ".sard" if algorithm == "none" else ".sard.ine"
    archive_path = tmp_path / f"out_{algorithm}{suffix}"
    unpack_dir = tmp_path / "unpacked"

    exe, pack_args, cwd = bridge.command(
        "pack",
        sources=[src_dir],
        archive=archive_path,
        compression=algorithm,
    )
    res_pack = subprocess.run([exe, *pack_args], cwd=cwd, capture_output=True, text=True)
    assert res_pack.returncode == 0, res_pack.stderr
    assert archive_path.is_file()

    exe, list_args, cwd = bridge.command("list", archive=archive_path)
    res_list = subprocess.run([exe, *list_args], cwd=cwd, capture_output=True, text=True)
    assert res_list.returncode == 0, res_list.stderr
    assert "zażółć plik.txt" in res_list.stdout

    exe, verify_args, cwd = bridge.command("verify", archive=archive_path)
    res_verify = subprocess.run([exe, *verify_args], cwd=cwd, capture_output=True, text=True)
    assert res_verify.returncode == 0, res_verify.stderr
    assert "Archive verified OK" in res_verify.stdout

    exe, unpack_args, cwd = bridge.command(
        "unpack", archive=archive_path, destination=unpack_dir
    )
    res_unpack = subprocess.run([exe, *unpack_args], cwd=cwd, capture_output=True, text=True)
    assert res_unpack.returncode == 0, res_unpack.stderr
    assert (unpack_dir / "source data" / "zażółć plik.txt").read_bytes() == payload
