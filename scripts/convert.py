#!/usr/bin/env python3
"""Convert LAS/LAZ files to COPC and refresh point-clouds/index.json.

    python scripts/convert.py                  convert anything new in point-clouds/
    python scripts/convert.py path/to/scan.las convert (or reconvert) specific files

All attributes in the source file are kept.
"""
import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

CLOUDS = Path(__file__).resolve().parent.parent / "point-clouds"
INDEX = CLOUDS / "index.json"
SUFFIX = ".copc.laz"
MAX_BYTES = 100 * 1024 * 1024  # GitHub rejects larger files


def convert(src):
    dst = CLOUDS / (src.stem + SUFFIX)
    tmp = CLOUDS / f"{src.stem}.tmp{SUFFIX}"
    cmd = ["pdal", "translate", str(src), str(tmp)]
    for axis in "xyz":
        cmd += [f"--writers.copc.scale_{axis}=0.001", f"--writers.copc.offset_{axis}=auto"]
    # PDAL ignores extra attributes unless told to read and write them
    cmd += ["--readers.las.use_eb_vlr=true", "--writers.copc.extra_dims=all"]
    print(f"{src.name} -> {dst.name}")
    try:
        subprocess.run(cmd, check=True)
        tmp.replace(dst)
    finally:
        tmp.unlink(missing_ok=True)


def update_index():
    """List every converted cloud, keeping any titles edited by hand."""
    old = json.loads(INDEX.read_text(encoding="utf-8")) if INDEX.exists() else []
    known = {entry["file"]: entry for entry in old}
    entries = []
    for path in sorted(CLOUDS.glob("*" + SUFFIX)):
        title = path.name[: -len(SUFFIX)].replace("_", " ").replace("-", " ")
        entries.append(known.get(path.name, {"file": path.name, "title": title}))
        size = path.stat().st_size
        print(f"  {path.name}: {size / 1024**2:.1f} MB")
        if size > MAX_BYTES:
            print("    WARNING: over GitHub's 100 MB file limit; thin or split it", file=sys.stderr)
    INDEX.write_text(json.dumps(entries, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("files", nargs="*", type=Path, help="LAS/LAZ files (default: new ones in point-clouds/)")
    args = parser.parse_args()

    sources = args.files or [
        p for p in sorted(CLOUDS.iterdir())
        if p.suffix.lower() in (".las", ".laz")
        and not p.name.endswith(SUFFIX)
        and not (CLOUDS / (p.stem + SUFFIX)).exists()
    ]
    for src in sources:
        if not src.is_file() or src.name.endswith(SUFFIX):
            sys.exit(f"Not a raw LAS/LAZ file: {src}")
    if sources and not shutil.which("pdal"):
        sys.exit("PDAL not found. Install it with: brew install pdal")
    if not sources:
        print("Nothing new to convert (name a file to reconvert it)")
    for src in sources:
        convert(src)
    update_index()


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        sys.exit(f"PDAL failed (exit code {error.returncode})")
