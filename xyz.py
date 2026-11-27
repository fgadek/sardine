#!/usr/bin/env python3

import argparse
from datetime import datetime
import hashlib
import io
import json
import os
import sys

from compression import (
    SUPPORTED_ALGORITHMS,
    compress as compress_data,
    decompress as decompress_data,
)

VERSION = "0.1.0"
INE_MAGIC = b"INE1"
MAX_HEADER_LEN = 10 * 1024 * 1024
KNOWN_ARCHIVE_SUFFIXES = (".sard.ine", ".sard", ".ine", ".xyz")


def _has_archive_suffix(path):
  return path.lower().endswith(KNOWN_ARCHIVE_SUFFIXES)


def _default_output_name(base_name, suffix):
  default_name = f"{base_name}{suffix}"
  if not os.path.exists(default_name):
    return default_name
  counter = 1
  while os.path.exists(f"{base_name}({counter}){suffix}"):
    counter += 1
  return f"{base_name}({counter}){suffix}"


def _strip_ine_suffix(path):
  if path.lower().endswith(".ine"):
    return path[:-4]
  return f"{path}.out"


def is_sard_bytes(data):
  if len(data) < 4 or data[:4] == INE_MAGIC:
    return False
  header_len = int.from_bytes(data[:4], byteorder="big")
  if header_len <= 0 or header_len > MAX_HEADER_LEN:
    return False
  if len(data) < 4 + header_len:
    return False
  try:
    payload = json.loads(data[4 : 4 + header_len].decode("utf-8"))
    return isinstance(payload, list)
  except (UnicodeDecodeError, json.JSONDecodeError, ValueError):
    return False


def is_ine_bytes(data):
  if len(data) < 8 or data[:4] != INE_MAGIC:
    return False
  header_len = int.from_bytes(data[4:8], byteorder="big")
  if header_len <= 0 or header_len > MAX_HEADER_LEN:
    return False
  if len(data) < 8 + header_len:
    return False
  try:
    payload = json.loads(data[8 : 8 + header_len].decode("utf-8"))
    return isinstance(payload, dict)
  except (UnicodeDecodeError, json.JSONDecodeError, ValueError):
    return False


def is_sard_file(path):
  if not os.path.isfile(path):
    return False
  try:
    with open(path, "rb") as f:
      len_bytes = f.read(4)
      if len(len_bytes) < 4 or len_bytes == INE_MAGIC:
        return False
      header_len = int.from_bytes(len_bytes, byteorder="big")
      if header_len <= 0 or header_len > MAX_HEADER_LEN:
        return False
      header_bytes = f.read(header_len)
      if len(header_bytes) != header_len:
        return False
      data = json.loads(header_bytes.decode("utf-8"))
      return isinstance(data, list)
  except Exception:
    return False


def is_ine_file(path):
  if not os.path.isfile(path):
    return False
  try:
    with open(path, "rb") as f:
      magic = f.read(4)
      if magic != INE_MAGIC:
        return False
      len_bytes = f.read(4)
      if len(len_bytes) < 4:
        return False
      header_len = int.from_bytes(len_bytes, byteorder="big")
      if header_len <= 0 or header_len > MAX_HEADER_LEN:
        return False
      header_bytes = f.read(header_len)
      if len(header_bytes) != header_len:
        return False
      data = json.loads(header_bytes.decode("utf-8"))
      return isinstance(data, dict)
  except Exception:
    return False


def is_archive(path):
  return is_sard_file(path) or is_ine_file(path)


def _normalize_compression(compression):
  normalized = (
      compression.strip().lower() if isinstance(compression, str) else ""
  )
  if normalized not in SUPPORTED_ALGORITHMS:
    print(f"Error: Unsupported compression algorithm '{compression}'.")
    sys.exit(1)
  return normalized


def _validate_output_target(output_file, force=False, label="Archive"):
  if os.path.exists(output_file):
    if not force:
      print(f"Error: {label} '{output_file}' already exists.")
      sys.exit(1)
    if os.path.isdir(output_file):
      print(f"Error: Output path '{output_file}' is a directory.")
      sys.exit(1)


def _collect_items(inputs):
  items = []
  for path in inputs:
    if not os.path.exists(path):
      print(f"Error: File '{path}' does not exist.")
      sys.exit(1)

    if os.path.isdir(path):
      norm_dir = os.path.normpath(path)
      base_dir = "." if norm_dir == "." else os.path.dirname(norm_dir)
      found_any = False
      for root, dirs, files in os.walk(norm_dir):
        dirs.sort()
        files.sort()
        if not dirs and not files:
          found_any = True
          rel_path = os.path.relpath(root, start=base_dir if base_dir else None)
          rel_name = rel_path.replace("\\", "/").rstrip("/") + "/"
          items.append((root, rel_name, True))
        for file in files:
          found_any = True
          full_path = os.path.join(root, file)
          rel_path = os.path.relpath(full_path, start=base_dir if base_dir else None)
          rel_name = rel_path.replace("\\", "/")
          items.append((full_path, rel_name, False))
      if not found_any:
        rel_path = os.path.relpath(norm_dir, start=base_dir if base_dir else None)
        rel_name = rel_path.replace("\\", "/").rstrip("/") + "/"
        items.append((norm_dir, rel_name, True))
    else:
      items.append((path, os.path.basename(path), False))
  return items


def _build_sard_payload(inputs):
  items = _collect_items(inputs)
  metadata = []
  file_contents = []
  current_offset = 0

  for path, filename, is_dir in items:
    if is_dir:
      metadata.append(
          {"name": filename, "size": 0, "offset": current_offset, "is_dir": True}
      )
    else:
      with open(path, "rb") as f:
        content = f.read()

      size = len(content)
      checksum = hashlib.sha256(content).hexdigest()
      metadata.append(
          {
              "name": filename,
              "size": size,
              "offset": current_offset,
              "sha256": checksum,
          }
      )
      current_offset += size
      file_contents.append(content)

  header_json = json.dumps(metadata).encode("utf-8")
  header_len = len(header_json)

  buf = io.BytesIO()
  buf.write(header_len.to_bytes(4, byteorder="big"))
  buf.write(header_json)
  for content in file_contents:
    buf.write(content)
  return buf.getvalue(), metadata


def _build_ine_container(raw_bytes, original_name, requested_compression, is_sard=False):
  original_size = len(raw_bytes)
  checksum = hashlib.sha256(raw_bytes).hexdigest()

  if requested_compression != "none" and original_size > 0:
    packed = compress_data(raw_bytes, requested_compression)
    if len(packed) >= original_size:
      packed = raw_bytes
      used_compression = "none"
    else:
      used_compression = requested_compression
  else:
    packed = raw_bytes
    used_compression = "none"

  ine_meta = {
      "original_name": original_name,
      "original_size": original_size,
      "compressed_size": len(packed),
      "compression": used_compression,
      "requested_compression": requested_compression,
      "sha256": checksum,
      "is_sard": bool(is_sard),
  }
  header_json = json.dumps(ine_meta).encode("utf-8")
  header_len = len(header_json)

  buf = io.BytesIO()
  buf.write(INE_MAGIC)
  buf.write(header_len.to_bytes(4, byteorder="big"))
  buf.write(header_json)
  buf.write(packed)
  return buf.getvalue(), ine_meta


def _write_output_file(output_file, payload_bytes):
  parent_dir = os.path.dirname(output_file)
  if parent_dir:
    os.makedirs(parent_dir, exist_ok=True)
  with open(output_file, "wb") as out:
    out.write(payload_bytes)


def create_archive(
    inputs, output_file, verbose=False, compression="none", force=False
):
  compression = _normalize_compression(compression)

  if not inputs:
    print("Error: No input files specified.")
    sys.exit(1)

  if output_file:
    _validate_output_target(output_file, force=force, label="Archive")
  else:
    base_name = datetime.now().strftime("%Y-%m-%d")
    suffix = ".sard" if compression == "none" else ".sard.ine"
    output_file = _default_output_name(base_name, suffix)

  sard_bytes, metadata = _build_sard_payload(inputs)

  if compression == "none":
    _write_output_file(output_file, sard_bytes)
    if verbose:
      print(f"Archive successfully created: {output_file}")
      print("Format: .sard (uncompressed archive)")
      print(f"Archived {len(metadata)} file(s):")
      for m in metadata:
        print(_format_entry_details(m))
  else:
    if output_file.lower().endswith(".sard.ine"):
      sard_name = os.path.basename(output_file)[:-4]
    else:
      sard_name = f"{os.path.basename(output_file)}.sard"
    ine_bytes, ine_meta = _build_ine_container(
        sard_bytes, sard_name, compression, is_sard=True
    )
    _write_output_file(output_file, ine_bytes)
    if verbose:
      print(f"Archive successfully created: {output_file}")
      print("Format: .sard.ine")
      print(
          f"Compression: {ine_meta['compression']} "
          f"(Sard: {ine_meta['original_size']} bytes -> Stored: {ine_meta['compressed_size']} bytes)"
      )
      print(f"Archived {len(metadata)} file(s):")
      for m in metadata:
        print(_format_entry_details(m))


def compress_single_file(
    input_path,
    output_file=None,
    compression="huffman+lzw",
    verbose=False,
    force=False,
):
  compression = _normalize_compression(compression)

  if not os.path.exists(input_path):
    print(f"Error: File '{input_path}' does not exist.")
    sys.exit(1)

  if os.path.isdir(input_path):
    print(
        f"Error: Cannot compress directory '{input_path}' directly to '.ine'. "
        "Use '-p -c <alg>' to create a '.sard.ine' archive."
    )
    sys.exit(1)

  if output_file is None:
    output_file = f"{input_path}.ine"

  if os.path.abspath(input_path) == os.path.abspath(output_file):
    print("Error: Output file cannot be the same as input file.")
    sys.exit(1)

  _validate_output_target(output_file, force=force, label="Output file")

  with open(input_path, "rb") as f:
    raw = f.read()

  sard_flag = is_sard_bytes(raw)
  ine_bytes, ine_meta = _build_ine_container(
      raw, os.path.basename(input_path), compression, is_sard=sard_flag
  )
  _write_output_file(output_file, ine_bytes)

  if verbose:
    print(f"Compressed file created: {output_file}")
    print(
        f" - {ine_meta['original_name']} "
        f"(Size: {ine_meta['original_size']} bytes, "
        f"Stored: {ine_meta['compressed_size']} bytes, "
        f"Compression: {ine_meta['compression']})"
    )


def _read_sard_header(file_obj):
  len_bytes = file_obj.read(4)
  if not len_bytes or len(len_bytes) < 4:
    print("Error: Invalid archive format.")
    sys.exit(1)

  header_len = int.from_bytes(len_bytes, byteorder="big")
  if header_len <= 0 or header_len > MAX_HEADER_LEN:
    print("Error: Invalid archive format.")
    sys.exit(1)

  header_bytes = file_obj.read(header_len)
  if len(header_bytes) != header_len:
    print("Error: Invalid archive format.")
    sys.exit(1)

  try:
    header_json = header_bytes.decode("utf-8")
    metadata = json.loads(header_json)
  except (UnicodeDecodeError, json.JSONDecodeError, ValueError):
    print("Error: Invalid archive format.")
    sys.exit(1)

  if not isinstance(metadata, list):
    print("Error: Invalid archive format.")
    sys.exit(1)

  return metadata


def _read_ine_header(file_obj):
  magic = file_obj.read(4)
  if magic != INE_MAGIC:
    print("Error: Invalid archive format.")
    sys.exit(1)

  len_bytes = file_obj.read(4)
  if not len_bytes or len(len_bytes) < 4:
    print("Error: Invalid archive format.")
    sys.exit(1)

  header_len = int.from_bytes(len_bytes, byteorder="big")
  if header_len <= 0 or header_len > MAX_HEADER_LEN:
    print("Error: Invalid archive format.")
    sys.exit(1)

  header_bytes = file_obj.read(header_len)
  if len(header_bytes) != header_len:
    print("Error: Invalid archive format.")
    sys.exit(1)

  try:
    ine_meta = json.loads(header_bytes.decode("utf-8"))
  except (UnicodeDecodeError, json.JSONDecodeError, ValueError):
    print("Error: Invalid archive format.")
    sys.exit(1)

  if (
      not isinstance(ine_meta, dict)
      or "original_size" not in ine_meta
      or "compressed_size" not in ine_meta
  ):
    print("Error: Invalid archive format.")
    sys.exit(1)

  return ine_meta


def _read_and_decompress_ine(file_obj):
  ine_meta = _read_ine_header(file_obj)
  stored_size = ine_meta["compressed_size"]
  expected_size = ine_meta["original_size"]
  algorithm = ine_meta.get("compression", "none")
  display_name = ine_meta.get("original_name", "<stream>")

  raw = file_obj.read(stored_size)
  if len(raw) != stored_size:
    print(f"Error: Incomplete data for file '{display_name}'.")
    sys.exit(1)

  try:
    content = decompress_data(raw, algorithm)
  except (ValueError, TypeError, IndexError):
    print(f"Error: Corrupted compressed data for file '{display_name}'.")
    sys.exit(1)

  if len(content) != expected_size:
    print(f"Error: Incomplete data for file '{display_name}'.")
    sys.exit(1)

  if "sha256" in ine_meta:
    actual_checksum = hashlib.sha256(content).hexdigest()
    if actual_checksum != ine_meta["sha256"]:
      print(f"Error: Checksum mismatch for file '{display_name}'.")
      sys.exit(1)

  return ine_meta, content


def _read_and_verify_entry(file_obj, meta):
  filename = meta["name"]
  size = meta["size"]
  stored_size = meta.get("compressed_size", size)
  algorithm = meta.get("compression", "none")
  is_dir = meta.get("is_dir", False) or filename.endswith("/")

  if is_dir:
    if stored_size > 0:
      file_obj.read(stored_size)
    return filename, True, None

  raw = file_obj.read(stored_size)
  if len(raw) != stored_size:
    print(f"Error: Incomplete data for file '{filename}'.")
    sys.exit(1)

  try:
    content = decompress_data(raw, algorithm)
  except (ValueError, TypeError, IndexError):
    print(f"Error: Corrupted compressed data for file '{filename}'.")
    sys.exit(1)

  if len(content) != size:
    print(f"Error: Incomplete data for file '{filename}'.")
    sys.exit(1)

  if "sha256" in meta:
    expected_checksum = meta["sha256"]
    actual_checksum = hashlib.sha256(content).hexdigest()
    if actual_checksum != expected_checksum:
      print(f"Error: Checksum mismatch for file '{filename}'.")
      sys.exit(1)

  return filename, False, content


def _ine_single_entry_metadata(ine_meta, archive_path):
  orig_name = os.path.basename(ine_meta.get("original_name") or "")
  if not orig_name:
    orig_name = _strip_ine_suffix(os.path.basename(archive_path))
  entry = {
      "name": orig_name,
      "size": ine_meta["original_size"],
      "offset": 0,
      "compression": ine_meta.get("compression", "none"),
      "compressed_size": ine_meta["compressed_size"],
  }
  if "sha256" in ine_meta:
    entry["sha256"] = ine_meta["sha256"]
  return entry


def _inspect_archive(archive_path):
  if not os.path.isfile(archive_path):
    print(f"Error: Archive '{archive_path}' does not exist or is not a file.")
    sys.exit(1)

  with open(archive_path, "rb") as f:
    magic = f.read(4)
    f.seek(0)
    if magic == INE_MAGIC:
      ine_meta, raw_inner = _read_and_decompress_ine(f)
      if ine_meta.get("is_sard") or is_sard_bytes(raw_inner):
        sard_meta = _read_sard_header(io.BytesIO(raw_inner))
        return "sard.ine", ine_meta, sard_meta
      return "ine", ine_meta, [_ine_single_entry_metadata(ine_meta, archive_path)]
    sard_meta = _read_sard_header(f)
    return "sard", None, sard_meta


def read_archive_metadata(archive_path):
  _, _, metadata = _inspect_archive(archive_path)
  return metadata


def _format_container_line(archive_path, ine_meta):
  sha_part = f", SHA256: {ine_meta['sha256']}" if "sha256" in ine_meta else ""
  return (
      f"Container: {os.path.basename(archive_path)} "
      f"(Format: .sard.ine, Compression: {ine_meta.get('compression', 'none')}, "
      f"SardSize: {ine_meta['original_size']} bytes, "
      f"Stored: {ine_meta['compressed_size']} bytes{sha_part})"
  )


def _format_entry_details(meta, include_checksum=False):
  parts = [
      f"Size: {meta['size']} bytes",
      f"Offset: {meta['offset']}",
  ]
  if not meta.get("is_dir"):
    if "compression" in meta:
      parts.append(f"Compression: {meta['compression']}")
    if "compressed_size" in meta:
      parts.append(f"Stored: {meta['compressed_size']} bytes")
  if include_checksum and "sha256" in meta:
    parts.append(f"SHA256: {meta['sha256']}")
  return f" - {meta['name']} ({', '.join(parts)})"


def list_archive(archive_path, verbose=False):
  kind, ine_meta, metadata = _inspect_archive(archive_path)
  if verbose:
    print(f"Archive: {archive_path}")
    if kind == "sard.ine" and ine_meta is not None:
      print(_format_container_line(archive_path, ine_meta))
    print(f"Files ({len(metadata)}):")
    for m in metadata:
      print(_format_entry_details(m))
  else:
    for m in metadata:
      print(m["name"])


def print_metadata(archive_path):
  kind, ine_meta, metadata = _inspect_archive(archive_path)
  if kind == "sard.ine" and ine_meta is not None:
    print(_format_container_line(archive_path, ine_meta))
  for m in metadata:
    print(_format_entry_details(m, include_checksum=True))


def verify_archive(archive_path, verbose=False):
  if not os.path.isfile(archive_path):
    print(f"Error: Archive '{archive_path}' does not exist or is not a file.")
    sys.exit(1)

  with open(archive_path, "rb") as f:
    magic = f.read(4)
    f.seek(0)
    if verbose:
      print(f"Verifying archive: {archive_path}")

    if magic == INE_MAGIC:
      ine_meta, raw_inner = _read_and_decompress_ine(f)
      if ine_meta.get("is_sard") or is_sard_bytes(raw_inner):
        if verbose:
          print(_format_container_line(archive_path, ine_meta))
        sard_stream = io.BytesIO(raw_inner)
        metadata = _read_sard_header(sard_stream)
        for meta in metadata:
          _read_and_verify_entry(sard_stream, meta)
          if verbose:
            print(_format_entry_details(meta, include_checksum=True))
        item_count = len(metadata)
      else:
        if verbose:
          entry = _ine_single_entry_metadata(ine_meta, archive_path)
          print(_format_entry_details(entry, include_checksum=True))
        item_count = 1
    else:
      metadata = _read_sard_header(f)
      for meta in metadata:
        _read_and_verify_entry(f, meta)
        if verbose:
          print(_format_entry_details(meta, include_checksum=True))
      item_count = len(metadata)

  print(f"Archive verified OK: {archive_path} ({item_count} item(s)).")


def decompress_single_file(
    ine_path, output_path=None, verbose=False, force=False
):
  if not os.path.isfile(ine_path):
    print(f"Error: Archive '{ine_path}' does not exist or is not a file.")
    sys.exit(1)

  with open(ine_path, "rb") as f:
    ine_meta, content = _read_and_decompress_ine(f)

  orig_basename = os.path.basename(ine_meta.get("original_name") or "")
  if not orig_basename:
    orig_basename = _strip_ine_suffix(os.path.basename(ine_path))

  if output_path:
    if os.path.isdir(output_path):
      dest = os.path.join(output_path, orig_basename)
    else:
      dest = output_path
  else:
    if ine_path.lower().endswith(".ine"):
      dest = ine_path[:-4]
    else:
      dest = os.path.join(os.path.dirname(ine_path), orig_basename)

  _validate_output_target(dest, force=force, label="Output file")
  _write_output_file(dest, content)

  if verbose:
    print(f"Decompressed: {ine_path} -> {dest}")


def _safe_extract_path(output_dir, filename):
    """Zwraca bezpieczną ścieżkę wewnątrz katalogu docelowego."""
    base_dir = os.path.realpath(output_dir or os.getcwd())

    if not filename or os.path.isabs(filename):
        raise ValueError("Unsafe archive path.")

    # Odrzucamy także ścieżki w stylu Windows.
    import ntpath

    normalized = filename.replace("\\", "/")

    if (
        ntpath.isabs(filename)
        or ntpath.splitdrive(filename)[0]
        or any(part == ".." for part in normalized.split("/"))
    ):
        raise ValueError("Unsafe archive path.")

    target_path = os.path.realpath(os.path.join(base_dir, filename))

    if os.path.commonpath([base_dir, target_path]) != base_dir:
        raise ValueError("Unsafe archive path.")

    return target_path


def _extract_sard_stream(file_obj, output_dir=None, verbose=False):
  metadata = _read_sard_header(file_obj)

  if output_dir and not os.path.exists(output_dir):
    os.makedirs(output_dir, exist_ok=True)

  for meta in metadata:
    filename, is_dir, content = _read_and_verify_entry(file_obj, meta)
    target_path = _safe_extract_path(output_dir, filename)

    if is_dir:
      os.makedirs(target_path, exist_ok=True)
      if verbose:
        print(f"Extracted directory: {target_path}")
    else:
      parent_dir = os.path.dirname(target_path)
      if parent_dir:
        os.makedirs(parent_dir, exist_ok=True)
      with open(target_path, "wb") as out:
        out.write(content)
      if verbose:
        print(f"Extracted: {target_path}")


def extract_archive(archive_path, output_dir=None, verbose=False):
  if not os.path.isfile(archive_path):
    print(f"Error: Archive '{archive_path}' does not exist or is not a file.")
    sys.exit(1)

  with open(archive_path, "rb") as f:
    magic = f.read(4)
    f.seek(0)
    if verbose:
      print(f"Extracting archive: {archive_path}")

    if magic == INE_MAGIC:
      ine_meta, raw_inner = _read_and_decompress_ine(f)
      if ine_meta.get("is_sard") or is_sard_bytes(raw_inner):
        _extract_sard_stream(io.BytesIO(raw_inner), output_dir=output_dir, verbose=verbose)
      else:
        orig_name = os.path.basename(ine_meta.get("original_name") or "")
        if not orig_name:
          orig_name = _strip_ine_suffix(os.path.basename(archive_path))
        if output_dir and not os.path.exists(output_dir):
          os.makedirs(output_dir, exist_ok=True)
        target_path = os.path.join(output_dir, orig_name) if output_dir else orig_name
        _write_output_file(target_path, raw_inner)
        if verbose:
          print(f"Extracted: {target_path}")
    else:
      _extract_sard_stream(f, output_dir=output_dir, verbose=verbose)

  if verbose:
    print("Extraction completed successfully.")


def main():
  parser = argparse.ArgumentParser(
      description="SARD.INE CLI Archiver & Compressor (.sard / .ine / .sard.ine)",
      add_help=False,
  )
  parser.add_argument(
      "--help",
      action="help",
      help="Show this help message",
  )
  parser.add_argument(
      "--version",
      action="version",
      version=f"%(prog)s {VERSION}",
      help="Show program's version number",
  )
  parser.add_argument(
      "-v",
      "--verbose",
      action="store_true",
      help="Enable verbose output",
  )
  parser.add_argument(
      "-p",
      "--pack",
      action="store_true",
      help="Pack/create archive (.sard, or .sard.ine when -c is specified)",
  )
  parser.add_argument(
      "-u",
      "--unpack",
      action="store_true",
      help="Unpack/extract archive (.sard, .ine, .sard.ine, .xyz)",
  )
  parser.add_argument(
      "-z",
      "--compress",
      action="store_true",
      help="Compress a single file into .ine (or .sard into .sard.ine)",
  )
  parser.add_argument(
      "-d",
      "--decompress",
      action="store_true",
      help="Decompress outer .ine layer only (e.g. .sard.ine -> .sard, file.txt.ine -> file.txt)",
  )
  parser.add_argument(
      "-m",
      "--metadata",
      action="store_true",
      help="Display archive or .ine container metadata",
  )
  parser.add_argument(
      "-c",
      "--compression",
      default=None,
      type=str.lower,
      choices=SUPPORTED_ALGORITHMS,
      help="Compression algorithm: none, huffman, lzw, huffman+lzw",
  )
  parser.add_argument(
      "-o",
      "--output",
      dest="output_opt",
      default=None,
      help="Output archive/file path or extraction directory",
  )
  parser.add_argument(
      "-f",
      "--force",
      action="store_true",
      help="Overwrite output file/archive if it already exists",
  )
  parser.add_argument(
      "-t",
      "--verify",
      action="store_true",
      help="Verify archive integrity and SHA256 checksums",
  )
  parser.add_argument(
      "-g",
      "--gui",
      action="store_true",
      help="Launch SARD.INE graphical user interface",
  )
  parser.add_argument(
      "inputs",
      nargs="*",
      help="Input files/directories (for packing/compressing) or container file",
  )
  parser.add_argument(
      "output",
      nargs="?",
      help="Optional positional output filename or extraction directory",
  )

  args = parser.parse_args()

  if args.gui:
    try:
      from main import launch_gui
    except ImportError as exc:
      print(
          f"Error: Unable to launch GUI ({exc}). "
          "Install dependencies with: py -m pip install -r requirements.txt"
      )
      sys.exit(1)
    sys.exit(launch_gui())
  elif args.compress:
    if not args.inputs:
      print("Error: No input file specified. Usage: xyz -z file [output.ine]")
      sys.exit(1)
    if len(args.inputs) > 2 or (len(args.inputs) == 2 and (args.output_opt or args.output)):
      print(
          "Error: '-z/--compress' compresses a single file into '.ine'. "
          "Use '-p -c <alg>' for multiple files or directories."
      )
      sys.exit(1)
    input_file = args.inputs[0]
    output_file = (
        args.output_opt
        if args.output_opt
        else (
            args.output
            if args.output
            else (args.inputs[1] if len(args.inputs) == 2 else None)
        )
    )
    algorithm = args.compression if args.compression is not None else "huffman+lzw"
    compress_single_file(
        input_file,
        output_file,
        compression=algorithm,
        verbose=args.verbose,
        force=args.force,
    )
  elif args.decompress:
    if not args.inputs:
      print(
          "Error: No .ine file specified. Usage: xyz -d file.ine [output]"
      )
      sys.exit(1)
    ine_file = args.inputs[0]
    output_path = (
        args.output_opt
        if args.output_opt
        else (
            args.output
            if args.output
            else (args.inputs[1] if len(args.inputs) > 1 else None)
        )
    )
    decompress_single_file(
        ine_file,
        output_path,
        verbose=args.verbose,
        force=args.force,
    )
  elif args.verify:
    if not args.inputs:
      print("Error: No archive file specified. Usage: xyz -t archive.sard")
      sys.exit(1)
    verify_archive(args.inputs[0], verbose=args.verbose)
  elif args.unpack:
    if not args.inputs:
      print(
          "Error: No archive file specified for extraction. Usage: xyz -u"
          " archive.sard [output_dir]"
      )
      sys.exit(1)
    archive_file = args.inputs[0]
    output_dir = (
        args.output_opt
        if args.output_opt
        else (
            args.output
            if args.output
            else (args.inputs[1] if len(args.inputs) > 1 else None)
        )
    )
    extract_archive(archive_file, output_dir, verbose=args.verbose)
  elif args.metadata:
    if not args.inputs:
      print("Error: No archive file specified. Usage: xyz -m archive.sard")
      sys.exit(1)
    archive_file = args.inputs[0]
    print_metadata(archive_file)
  elif (
      not args.pack
      and args.compression is None
      and len(args.inputs) == 1
      and not args.output
      and not args.output_opt
      and (_has_archive_suffix(args.inputs[0]) or is_archive(args.inputs[0]))
  ):
    archive_file = args.inputs[0]
    list_archive(archive_file, verbose=args.verbose)
  else:
    # Default or pack mode
    if not args.inputs:
      parser.print_help()
      sys.exit(1)
    inputs = args.inputs
    if args.output_opt:
      output = args.output_opt
    else:
      output = args.output
      if (
          not output
          and len(inputs) > 1
          and (_has_archive_suffix(inputs[-1]) or not os.path.exists(inputs[-1]))
      ):
        output = inputs[-1]
        inputs = inputs[:-1]
    compression = args.compression if args.compression is not None else "none"
    create_archive(
        inputs,
        output,
        verbose=args.verbose,
        compression=compression,
        force=args.force,
    )


if __name__ == "__main__":
  main()
