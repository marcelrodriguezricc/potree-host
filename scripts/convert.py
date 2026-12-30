#!/usr/bin/env python3
"""Convert LAS/LAZ files to COPC and refresh point-clouds/index.json.

    python scripts/convert.py                  convert anything new in point-clouds/
    python scripts/convert.py path/to/scan.las convert (or reconvert) specific files
    python scripts/convert.py --list scan.las  show the extra attributes in a file
    python scripts/convert.py --keep "range,Roughness (0.75)" scan.las

Standard attributes (position, colour, intensity, classification, ...) are always
kept. Extra attributes are dropped unless named with --keep.
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

CLOUDS = Path(__file__).resolve().parent.parent / "point-clouds"
INDEX = CLOUDS / "index.json"
SUFFIX = ".copc.laz"
MAX_BYTES = 100 * 1024 * 1024  # GitHub rejects larger files


TYPES = {"floating": "float", "signed": "int", "unsigned": "uint"}
READ_EXTRAS = "--readers.las.use_eb_vlr=true"  # PDAL skips extra attributes otherwise


def extra_attributes(src):
    """Return {name: PDAL type} for the non-standard attributes in a file."""
    def schema(*options):
        cmd = ["pdal", "info", "--schema", *options, str(src)]
        output = subprocess.run(cmd, check=True, stdout=subprocess.PIPE).stdout
        return json.loads(output)["schema"]["dimensions"]

    standard = {dim["name"] for dim in schema("--readers.las.use_eb_vlr=false")}
    return {
        dim["name"]: f"{TYPES[dim['type']]}{dim['size'] * 8}"
        for dim in schema(READ_EXTRAS) if dim["name"] not in standard
    }


def select(src, keep):
    """Match requested names to a file's extra attributes, ignoring case and punctuation."""
    def simplify(name):
        return re.sub(r"[\W_]+", " ", name).strip().lower()

    available = extra_attributes(src)
    if [simplify(name) for name in keep] == ["all"]:
        return available
    lookup = {simplify(name): name for name in available}
    missing = [name for name in keep if simplify(name) not in lookup]
    if missing:
        sys.exit(f"{src.name} has no extra attribute: {', '.join(missing)}\n"
                 f"Available: {', '.join(available) or 'none'}")
    names = [lookup[simplify(name)] for name in keep]
    return {name: available[name] for name in names}


def convert(src, extras):
    dst = CLOUDS / (src.stem + SUFFIX)
    tmp = CLOUDS / f"{src.stem}.tmp{SUFFIX}"
    cmd = ["pdal", "translate", str(src), str(tmp)]
    for axis in "xyz":
        cmd += [f"--writers.copc.scale_{axis}=0.001", f"--writers.copc.offset_{axis}=auto"]
    if extras:
        dims = ",".join(f"{name}={kind}" for name, kind in extras.items())
        cmd += [READ_EXTRAS, f"--writers.copc.extra_dims={dims}"]
    print(f"{src.name} -> {dst.name}" + (f" (keeping {', '.join(extras)})" if extras else ""))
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
    parser.add_argument("--keep", metavar="NAMES", default="", help='comma-separated extra attributes to keep, or "all"')
    parser.add_argument("--list", action="store_true", help="list extra attributes without converting")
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
    if args.list:
        for src in sources:
            print(f"{src.name}: {', '.join(extra_attributes(src)) or 'no extra attributes'}")
        return
    keep = [name.strip() for name in args.keep.split(",") if name.strip()]
    selected = [select(src, keep) if keep else {} for src in sources]  # check all before converting
    if not sources:
        print("Nothing new to convert (name a file to reconvert it)")
    for src, extras in zip(sources, selected):
        convert(src, extras)
    update_index()


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        sys.exit(f"PDAL failed (exit code {error.returncode})")
