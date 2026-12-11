"""Prosty benchmark Huffman, LZW i Huffman+LZW bez zaleznosci zewnetrznych.

Uruchom z katalogu projektu:
    python benchmarks/compression_benchmark.py
    python benchmarks/compression_benchmark.py --output wyniki.csv

To pomiar porownawczy, a nie test pytest. Wyniki z roznych komputerow
moga sie roznic (CPU, system, obciazenie maszyny, wersja Pythona).
"""

import argparse
import csv
import random
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from sardine_compression import compress, decompress  # noqa: E402

ALGORITHMS = ("none", "huffman", "lzw", "huffman+lzw")


def datasets():
    """Powtarzalne, mieszane probki - losowe dane maja stale ziarno."""
    return {
        "tekst_utf8": ("Zażółć gęślą jaźń. SARDINE kompresja.\n" * 400).encode("utf-8"),
        "zapis_binarny": bytes(range(256)) * 64,
        "powtarzalne": (b"AAAAABBBBBCCCCCDDDDDEEEEE" * 650),
        "losowe": random.Random(2026).randbytes(16384),
    }


def measure_once(payload, algorithm):
    start = time.perf_counter()
    packed = compress(payload, algorithm)
    compress_ms = (time.perf_counter() - start) * 1000

    start = time.perf_counter()
    restored = decompress(packed, algorithm)
    decompress_ms = (time.perf_counter() - start) * 1000

    if restored != payload:
        raise RuntimeError(f"BLAD INTEGRALNOSCI: algorytm={algorithm}")

    return len(packed), compress_ms, decompress_ms


def run(rounds=3):
    rows = []
    for name, payload in datasets().items():
        for algorithm in ALGORITHMS:
            samples = [measure_once(payload, algorithm) for _ in range(rounds)]
            stored = samples[0][0]
            assert all(sample[0] == stored for sample in samples)
            saved_pct = (1 - stored / len(payload)) * 100 if payload else 0
            rows.append({
                "dane": name,
                "algorytm": algorithm,
                "oryginal_b": len(payload),
                "po_kompresji_b": stored,
                "oszczednosc_pct": round(saved_pct, 2),
                "kompresja_ms": round(statistics.median(s[1] for s in samples), 2),
                "dekompresja_ms": round(statistics.median(s[2] for s in samples), 2),
            })
    return rows


def main():
    parser = argparse.ArgumentParser(description="Benchmark kompresji SARD.INE")
    parser.add_argument("--rounds", type=int, default=3, help="Liczba powtorzen (domyslnie 3)")
    parser.add_argument("--output", type=Path, help="Opcjonalny plik wynikowy CSV")
    args = parser.parse_args()
    if args.rounds < 1:
        parser.error("--rounds musi byc dodatnie")

    rows = run(args.rounds)
    columns = list(rows[0])
    print(" | ".join(columns))
    for row in rows:
        print(" | ".join(str(row[col]) for col in columns))

    if args.output is not None:
        with args.output.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=columns)
            writer.writeheader()
            writer.writerows(rows)
        print(f"\nZapisano wyniki: {args.output}")


if __name__ == "__main__":
    main()
