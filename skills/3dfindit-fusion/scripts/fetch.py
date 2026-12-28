"""Open a 3Dfindit search in the user's browser and pick up what the user downloads.

Never talks to 3Dfindit itself: its terms of use forbid automated queries and downloads.
"""
import argparse
import json
import sys
import tempfile
import time
import urllib.parse
import webbrowser
import zipfile
from pathlib import Path

SEARCH_URL = "https://www.3dfindit.com/search?lang=en_GB&q="
# Formats Fusion's ImportManager can insert into an open design, best first.
CAD_EXTENSIONS = [".stp", ".step", ".sat", ".smt", ".igs", ".iges", ".f3d"]


def new_zips(downloads, since):
    found = []
    for path in downloads.glob("3dfindit*.zip"):
        stat = path.stat()
        changed = max(stat.st_mtime, stat.st_ctime)
        # is_zipfile rejects the empty placeholder Firefox creates while downloading.
        if changed >= since and zipfile.is_zipfile(path):
            found.append((changed, path))
    return [path for _, path in sorted(found)]


def extract(path):
    dest = Path(tempfile.mkdtemp(prefix="3dfindit-")).resolve()
    with zipfile.ZipFile(path) as archive:
        archive.extractall(dest)
    files = [f for f in dest.rglob("*") if f.is_file()]
    cad = [f for f in files if f.suffix.lower() in CAD_EXTENSIONS]
    cad.sort(key=lambda f: CAD_EXTENSIONS.index(f.suffix.lower()))
    return {
        "zip": str(path),
        "cad": [str(f) for f in cad],
        "other": [str(f) for f in files if f not in cad],
    }


def report(paths):
    parts = [extract(path) for path in paths]
    print(json.dumps(parts, indent=2))
    empty = [part["zip"] for part in parts if not part["cad"]]
    if empty:
        sys.exit("No importable CAD file in: " + ", ".join(ascii(z) for z in empty))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    p = commands.add_parser("open", help="open a search in the default browser; prints the --since value")
    p.add_argument("query")

    p = commands.add_parser("wait", help="wait for ZIPs downloaded after --since, then extract them")
    p.add_argument("--since", type=float, required=True)
    p.add_argument("--count", type=int, default=1, help="number of ZIPs to wait for")
    p.add_argument("--timeout", type=float, default=540, help="seconds")
    p.add_argument("--downloads", type=Path, default=Path.home() / "Downloads")

    p = commands.add_parser("extract", help="extract a ZIP that is already downloaded")
    p.add_argument("zip", type=Path)

    args = parser.parse_args()

    if args.command == "open":
        since = time.time()
        url = SEARCH_URL + urllib.parse.quote_plus(args.query)
        if not webbrowser.open(url):
            sys.exit(f"Could not open a browser. URL: {url}")
        print(json.dumps({"url": url, "since": since}))
    elif args.command == "extract":
        report([args.zip])
    else:
        if not args.downloads.is_dir():
            sys.exit(f"Downloads folder not found: {args.downloads}")
        deadline = time.time() + args.timeout
        while len(zips := new_zips(args.downloads, args.since)) < args.count:
            if time.time() >= deadline:
                sys.exit(f"Timed out: {len(zips)} of {args.count} ZIPs in {args.downloads}")
            time.sleep(1)
        report(zips)


if __name__ == "__main__":
    main()
