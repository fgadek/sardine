
#!/usr/bin/env python3

import argparse
from datetime import datetime
import hashlib
import json
import os
import ntpath
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from sardine_compression import SUPPORTED_ALGORITHMS, compress, decompress

VERSION = "0.1"
VERSION_STAGE = "beta"

ARCHIVE_EXT = ".sard"
DEFAULT_COMPRESSION = "huffman+lzw"

# Rozszerzenie archiwum zalezne od algorytmu kompresji zawartosci
COMPRESSED_ARCHIVE_EXTS = {
    "huffman+lzw": ".sard.ine",
    "lzw": ".sard.lzw",
    "huffman": ".sard.huff",
}


def archive_extension(compression):
  return COMPRESSED_ARCHIVE_EXTS.get(compression, ARCHIVE_EXT)


def compression_from_name(path):
  lower = path.lower()
  for algorithm, ext in COMPRESSED_ARCHIVE_EXTS.items():
    if lower.endswith(ext):
      return algorithm
  return None


def strip_archive_extension(path):
  lower = path.lower()
  for ext in (*COMPRESSED_ARCHIVE_EXTS.values(), ARCHIVE_EXT):
    if lower.endswith(ext):
      return path[:-len(ext)]
  return path


def is_archive_name(path):
  lower = path.lower()
  return lower.endswith(ARCHIVE_EXT) or compression_from_name(path) is not None


def create_archive(inputs, output_file, verbose=False, compression=None):
  if compression == "none":
    compression = None
  if compression is not None and compression not in SUPPORTED_ALGORITHMS:
    print(f"Error: Unsupported compression algorithm '{compression}'.")
    sys.exit(1)

  if not inputs:
    print("Error: No input files specified.")
    sys.exit(1)

  if output_file:
    if os.path.exists(output_file):
      print(f"Error: Archive '{output_file}' already exists.")
      sys.exit(1)
  else:
    ext = archive_extension(compression)
    base_name = datetime.now().strftime("%Y-%m-%d")
    default_name = f"{base_name}{ext}"
    if not os.path.exists(default_name):
      output_file = default_name
    else:
      counter = 1
      while os.path.exists(f"{base_name}({counter}){ext}"):
        counter += 1
      output_file = f"{base_name}({counter}){ext}"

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

  metadata = []
  file_contents = []
  current_offset = 0

  # Read files and record metadata, order, and offsets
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

      entry = {
          "name": filename,
          "size": size,
          "offset": current_offset,
          "sha256": checksum
      }

      if compression:
        content = compress(content, compression)
        entry["compression"] = compression
        entry["stored"] = len(content)

      metadata.append(entry)

      current_offset += len(content)
      file_contents.append(content)

  # Serialize metadata to JSON header
  header_json = json.dumps(metadata).encode("utf-8")
  header_len = len(header_json)

  # Write to .sard archive
  with open(output_file, "wb") as out:
    # Store header length (4 bytes big-endian) followed by the JSON header
    out.write(header_len.to_bytes(4, byteorder="big"))
    out.write(header_json)
    # Write payload data sequentially
    for content in file_contents:
      out.write(content)

  if verbose:
    print(f"Archive successfully created: {output_file}")
    if compression:
      print(f"Compression: {compression}")
    print(f"Archived {len(items)} file(s):")
    for m in metadata:
      print(f" - {describe_entry(m)}")


def describe_entry(m):
  text = f"{m['name']} (Size: {m['size']} bytes, Offset: {m['offset']}"
  if "compression" in m:
    text += f", Compression: {m['compression']}, Stored: {m['stored']} bytes"
  return text + ")"


def read_archive_raw_header(archive_path):
  if not os.path.isfile(archive_path):
    print(f"Error: Archive '{archive_path}' does not exist or is not a file.")
    sys.exit(1)

  with open(archive_path, "rb") as f:
    len_bytes = f.read(4)
    if not len_bytes or len(len_bytes) < 4:
      print("Error: Invalid archive format.")
      sys.exit(1)

    header_len = int.from_bytes(len_bytes, byteorder="big")
    header_bytes = f.read(header_len)
    if len(header_bytes) < header_len:
      print("Error: Invalid archive format.")
      sys.exit(1)

    try:
      header_json = header_bytes.decode("utf-8")
      json.loads(header_json)
    except Exception:
      print("Error: Invalid archive format.")
      sys.exit(1)

  return header_json


def read_archive_metadata(archive_path):
  header_json = read_archive_raw_header(archive_path)
  return json.loads(header_json)


def is_archive(path):
  if not os.path.isfile(path):
    return False
  try:
    with open(path, "rb") as f:
      len_bytes = f.read(4)
      if len(len_bytes) < 4:
        return False
      header_len = int.from_bytes(len_bytes, byteorder="big")
      if header_len <= 0 or header_len > 10 * 1024 * 1024:
        return False
      header_json = f.read(header_len).decode("utf-8")
      data = json.loads(header_json)
      return isinstance(data, list)
  except Exception:
    return False


def list_archive(archive_path, verbose=False):
  metadata = read_archive_metadata(archive_path)
  if verbose:
    print(f"Archive: {archive_path}")
    print(f"Files ({len(metadata)}):")
    for m in metadata:
      print(f" - {describe_entry(m)}")
  else:
    for m in metadata:
      print(m["name"])


def print_metadata(archive_path):
  header_json = read_archive_raw_header(archive_path)
  print(header_json)


def _safe_extract_path(output_dir, filename):
    """Prevent archive entries from escaping the extraction folder."""
    if not isinstance(filename, str) or not filename or "\x00" in filename:
        raise ValueError("Unsafe archive path")

    normalized = filename.replace("\\", "/")

    if (
        normalized.startswith("/")
        or ntpath.isabs(filename)
        or ntpath.splitdrive(filename)[0]
        or ".." in normalized.split("/")
    ):
        raise ValueError("Unsafe archive path")

    base = os.path.realpath(output_dir)
    target = os.path.realpath(
        os.path.join(base, *normalized.split("/"))
    )

    if os.path.commonpath([base, target]) != base:
        raise ValueError("Unsafe archive path")

    return target


def extract_archive(archive_path, output_dir=None, verbose=False):
  if not os.path.isfile(archive_path):
    print(f"Error: Archive '{archive_path}' does not exist or is not a file.")
    sys.exit(1)

  destination = output_dir if output_dir else os.getcwd()

  with open(archive_path, "rb") as f:
    # Read header length
    len_bytes = f.read(4)
    if not len_bytes or len(len_bytes) < 4:
      print("Error: Invalid archive format.")
      sys.exit(1)

    header_len = int.from_bytes(len_bytes, byteorder="big")
    header_json = f.read(header_len).decode("utf-8")

    try:
      metadata = json.loads(header_json)
    except Exception:
      print("Error: Invalid archive format.")
      sys.exit(1)

    # Sprawdzamy wszystkie sciezki PRZED rozpoczeciem rozpakowywania.
    # Dzieki temu konflikt nie powoduje czesciowego wypakowania archiwum.
    planned_paths = set()

    for meta in metadata:
      filename = meta["name"]
      is_dir = meta.get("is_dir", False) or filename.endswith("/")

      target_path = _safe_extract_path(destination, filename)
      normalized_path = os.path.normcase(os.path.abspath(target_path))

      # Dwa wpisy archiwum nie moga wskazywac tego samego miejsca.
      if normalized_path in planned_paths:
        print(f"Error: Duplicate archive entry '{filename}'.")
        sys.exit(1)

      planned_paths.add(normalized_path)

      if is_dir:
        # Istniejacy katalog jest dozwolony, ale plik w jego miejscu nie.
        if os.path.lexists(target_path) and not os.path.isdir(target_path):
          print(f"Error: Path conflict for directory '{target_path}'.")
          sys.exit(1)
      else:
        # Nie nadpisujemy zadnych istniejacych plikow.
        if os.path.lexists(target_path):
          print(f"Error: File already exists: '{target_path}'.")
          sys.exit(1)

      # Weryfikujemy tez, czy katalog nadrzedny nie jest plikiem.
      parent_dir = os.path.dirname(target_path)
      while parent_dir:
        if os.path.lexists(parent_dir) and not os.path.isdir(parent_dir):
          print(f"Error: Parent path is not a directory: '{parent_dir}'.")
          sys.exit(1)

        next_parent = os.path.dirname(parent_dir)
        if next_parent == parent_dir:
          break
        parent_dir = next_parent

    # Sprawdzamy rowniez konflikty pomiedzy wpisami wewnatrz archiwum.
    for meta in metadata:
      filename = meta["name"]
      target_path = _safe_extract_path(destination, filename)

      parent_dir = os.path.dirname(target_path)
      while parent_dir:
        normalized_parent = os.path.normcase(os.path.abspath(parent_dir))

        if normalized_parent in planned_paths:
          parent_is_directory = any(
              os.path.normcase(os.path.abspath(
                  _safe_extract_path(destination, entry["name"])
              )) == normalized_parent
              and (
                  entry.get("is_dir", False)
                  or entry["name"].endswith("/")
              )
              for entry in metadata
          )

          if not parent_is_directory:
            print(f"Error: Archive path conflict for '{filename}'.")
            sys.exit(1)

        next_parent = os.path.dirname(parent_dir)
        if next_parent == parent_dir:
          break
        parent_dir = next_parent

    # Dopiero po przejsciu kontroli tworzymy katalog docelowy.
    os.makedirs(destination, exist_ok=True)

    if verbose:
      print(f"Extracting archive: {archive_path}")

    for meta in metadata:
      filename = meta["name"]
      size = meta["size"]
      algorithm = meta.get("compression")
      stored = meta.get("stored", size) if algorithm else size
      content = f.read(stored)
      is_dir = meta.get("is_dir", False) or filename.endswith("/")

      if not is_dir and len(content) != stored:
        print(f"Error: Incomplete data for file '{filename}'.")
        sys.exit(1)

      if not is_dir and algorithm:
        try:
          content = decompress(content, algorithm)
        except Exception:
          print(f"Error: Failed to decompress file '{filename}'.")
          sys.exit(1)

        if len(content) != size:
          print(f"Error: Incomplete data for file '{filename}'.")
          sys.exit(1)

      if not is_dir and "sha256" in meta:
        expected_checksum = meta["sha256"]
        actual_checksum = hashlib.sha256(content).hexdigest()

        if actual_checksum != expected_checksum:
          print(f"Error: Checksum mismatch for file '{filename}'.")
          sys.exit(1)

      target_path = _safe_extract_path(destination, filename)

      if is_dir:
        os.makedirs(target_path, exist_ok=True)

        if verbose:
          print(f"Extracted directory: {target_path}")
      else:
        parent_dir = os.path.dirname(target_path)

        if parent_dir:
          os.makedirs(parent_dir, exist_ok=True)

        # "xb" zabezpiecza przed nadpisaniem, nawet jesli plik
        # pojawil sie po wstepnym sprawdzeniu.
        with open(target_path, "xb") as out:
          out.write(content)

        if verbose:
          print(f"Extracted: {target_path}")

  if verbose:
    print("Extraction completed successfully.")


def main():
  parser = argparse.ArgumentParser(
      description=(
          "SARDINE archiver (.sard, .sard.ine, .sard.lzw, .sard.huff)"
      ),
      add_help=False,
  )
  parser.add_argument(
      "--help",
      action="help",
      help="Show this help message",
  )
  parser.add_argument(
      "--version", action="version", version=f"sardine {VERSION} {VERSION_STAGE}",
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
      help=(
          "Pack/create archive"
      ),
  )
  parser.add_argument(
      "-c",
      "--compress",
      action="store_true",
      help=(
          "Compress archive content (default huffman+lzw: .sard.ine)"
      ),
  )
  parser.add_argument(
      "-a",
      "--algorithm",
      choices=SUPPORTED_ALGORITHMS,
      help=(
          f"Compression algorithm (default: {DEFAULT_COMPRESSION}); "
          "huffman+lzw -> .sard.ine, lzw -> .sard.lzw, huffman -> .sard.huff"
      ),
  )
  parser.add_argument(
      "-u", "--unpack", action="store_true", help="Unpack/extract archive"
  )
  parser.add_argument(
      "-m", "--metadata", action="store_true", help="Display archive metadata"
  )
  parser.add_argument(
      "inputs",
      nargs="*",
      help="Input files or directories (for archiving) or archive file (for extraction)",
  )
  parser.add_argument(
      "output",
      nargs="?",
      help=(
          "Optional output filename (archive name or extraction directory)"
      ),
  )

  args = parser.parse_args()

  if args.unpack:
    if not args.inputs:
      print(
          "Error: No archive file specified for extraction. Usage: sardine -u"
          " archive.sard[.ine|.lzw|.huff] [output_dir]"
      )
      sys.exit(1)
    archive_file = args.inputs[0]
    output_dir = args.output if args.output else (args.inputs[1] if len(args.inputs) > 1 else None)
    extract_archive(archive_file, output_dir, verbose=args.verbose)
  elif args.metadata:
    if not args.inputs:
      print(
          "Error: No archive file specified. Usage: sardine -m archive.sard"
      )
      sys.exit(1)
    archive_file = args.inputs[0]
    print_metadata(archive_file)
  elif (
      not args.pack
      and len(args.inputs) == 1
      and not args.output
      and (is_archive_name(args.inputs[0]) or is_archive(args.inputs[0]))
  ):
    archive_file = args.inputs[0]
    list_archive(archive_file, verbose=args.verbose)
  else:
    # Default or pack mode
    if not args.inputs:
      parser.print_help()
      sys.exit(1)
    inputs = args.inputs
    output = args.output
    if not output and len(inputs) > 1 and (is_archive_name(inputs[-1]) or not os.path.exists(inputs[-1])):
      output = inputs[-1]
      inputs = inputs[:-1]
    if args.algorithm:
      compression = None if args.algorithm == "none" else args.algorithm
    elif output and compression_from_name(output):
      compression = compression_from_name(output)
    elif args.compress:
      compression = DEFAULT_COMPRESSION
    else:
      compression = None
    # Dopasowanie rozszerzenia do algorytmu (.sard / .sard.ine / .sard.lzw / .sard.huff)
    if output and (compression or is_archive_name(output)):
      output = strip_archive_extension(output) + archive_extension(compression)
    create_archive(inputs, output, verbose=args.verbose, compression=compression)


if __name__ == "__main__":
  main()
