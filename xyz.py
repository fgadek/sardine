#!/usr/bin/env python3

import argparse
from datetime import datetime
import json
import os
import sys

VERSION = "0.0.0"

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
    print("compress")


if __name__ == "__main__":
  main()
