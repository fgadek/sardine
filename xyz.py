#!/usr/bin/env python3

import argparse
from datetime import datetime
import json
import os
import sys

VERSION = "0.0.0"

def create_archive(inputs, output_file):
  file_list = []
  for path in inputs:
    if os.path.isdir(path):
      print(
          f"Error: '{path}' is a directory. Recursive directory archiving is not"
          " allowed."
      )
      sys.exit(1)
    if not os.path.exists(path):
      print(f"Error: File '{path}' does not exist.")
      sys.exit(1)
    file_list.append(path)

  if not file_list:
    print("Error: No input files specified.")
    sys.exit(1)

  # Default output filename: YYYY-MM-DD.xyz
  if not output_file:
    output_file = datetime.now().strftime("%Y-%m-%d") + ".xyz"

  metadata = []
  file_contents = []
  current_offset = 0

  # Read files and record metadata, order, and offsets
  for path in file_list:
    with open(path, "rb") as f:
      content = f.read()

    filename = os.path.basename(path)
    size = len(content)

    metadata.append(
        {"name": filename, "size": size, "offset": current_offset}
    )

    current_offset += size
    file_contents.append(content)

  # Serialize metadata to JSON header
  header_json = json.dumps(metadata).encode("utf-8")
  header_len = len(header_json)

  # Write to .xyz archive
  with open(output_file, "wb") as out:
    # Store header length (4 bytes big-endian) followed by the JSON header
    out.write(header_len.to_bytes(4, byteorder="big"))
    out.write(header_json)
    # Write payload data sequentially
    for content in file_contents:
      out.write(content)

  print(f"Archive successfully created: {output_file}")
  print(f"Archived {len(file_list)} file(s):")
  for m in metadata:
    print(f" - {m['name']} (Size: {m['size']} bytes, Offset: {m['offset']})")

def main():
  parser = argparse.ArgumentParser(
      description=(
          "Simple CLI Archiver (.xyz)"
      ),
      add_help=True,
  )
  parser.add_argument(
      "-v", "--version", action="version", version=f"%(prog)s {VERSION}"
  )
  parser.add_argument(
      "-c",
      "--compress",
      action="store_true",
      help=(
          "Compress/create archive (placeholder for future compression"
          " algorithms)"
      ),
  )
  parser.add_argument(
      "-d", "--decompress", action="store_true", help="Decompress/extract archive"
  )
  parser.add_argument(
      "inputs",
      nargs="*",
      help="Input files (for archiving) or archive file (for extraction)",
  )
  parser.add_argument(
      "output",
      nargs="?",
      help=(
          "Optional output filename (archive name or extraction directory)"
      ),
  )

  args = parser.parse_args()

  if args.decompress:
    if not args.inputs:
      print(
          "Error: No archive file specified for extraction. Usage: xyz -d"
          " archive.xyz [output_dir]"
      )
      sys.exit(1)
    archive_file = args.inputs[0]
    output_dir = args.output
    print("decompress")
  else:
    # Default or compress mode
    if not args.inputs:
      parser.print_help()
      sys.exit(1)
    create_archive(args.inputs, args.output)

if __name__ == "__main__":
  main()
