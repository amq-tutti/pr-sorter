#!/usr/bin/env python3
"""Helpers for creating a new pr-sorter/* branch.

Run with /usr/bin/python3 (it has pandas + openpyxl, which create_json_from_sheet.py needs).

Subcommands:
  fetch     Download a Google Sheet as .xlsx (sheet must be viewable by link).
  columns   Print the header row of an .xlsx (first sheet) as JSON.
  songlist  Convert .xlsx -> customize/songList.ts via create_json_from_sheet.py,
            optionally wrapping bare song titles in quotes.
  deadline  Convert a local date/time to the ISO 8601 UTC string config.ts uses.
  favicon   Center-crop an image to 1:1 and write a multi-size .ico (+ preview .png).
"""
import argparse
import json
import os
import re
import subprocess
import sys
import urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo

CONVERTER = os.path.expanduser("~/bin/anisongdb_utils/create_json_from_sheet.py")
DEFAULT_TZ = "Europe/Riga"

SONGLIST_HEADER = """// noinspection SpellCheckingInspection

import type { Song } from '../src/songs';

export const songList = """
SONGLIST_FOOTER = " satisfies Song[];\n"


# ---------------------------------------------------------------- fetch
SHEET_ID_RE = re.compile(r"/spreadsheets/d/([A-Za-z0-9_-]+)")
# IMPORTRANGE("https://docs.google.com/spreadsheets/d/<id>/...", ...) or IMPORTRANGE("<id>", ...);
# in the xlsx XML the quotes are doubled and HTML-escaped.
IMPORTRANGE_RE = re.compile(
    r'IMPORTRANGE\((?:&quot;|")+(?:https://docs\.google\.com/spreadsheets/d/)?([A-Za-z0-9_-]{25,})'
)


def download_xlsx(sheet_id, out):
    export = f"https://docs.google.com/spreadsheets/d/{sheet_id}/export?format=xlsx"
    req = urllib.request.Request(export, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req) as resp:
        ctype = resp.headers.get("Content-Type", "")
        data = resp.read()
    if not data.startswith(b"PK"):
        sys.exit(
            f"Download of sheet {sheet_id} did not return an xlsx (Content-Type: {ctype}). "
            "It is probably not shared as 'Anyone with the link can view' - "
            "download it manually via File > Download > Microsoft Excel instead."
        )
    with open(out, "wb") as f:
        f.write(data)
    return len(data)


def importrange_sources(xlsx_path):
    """Spreadsheet IDs referenced by IMPORTRANGE in the first worksheet, most common first."""
    import zipfile
    from collections import Counter

    with zipfile.ZipFile(xlsx_path) as z:
        sheets = sorted(n for n in z.namelist() if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n))
        if not sheets:
            return []
        xml = z.read(sheets[0]).decode("utf-8", "replace")
    return [i for i, _ in Counter(IMPORTRANGE_RE.findall(xml)).most_common()]


def cmd_fetch(args):
    m = SHEET_ID_RE.search(args.url)
    if not m:
        sys.exit(f"Not a Google Sheets URL: {args.url}")
    out_dir = os.path.dirname(os.path.abspath(args.out))
    os.makedirs(out_dir, exist_ok=True)
    personal = os.path.join(out_dir, "personal.xlsx")
    size = download_xlsx(m.group(1), personal)
    result = {"personal": personal, "personal_bytes": size, "mastersheet_id": None}

    sources = [] if args.no_follow else importrange_sources(personal)
    if sources:
        # Song links don't survive IMPORTRANGE, so take the song data from the mastersheet.
        result["mastersheet_id"] = sources[0]
        result["mastersheet_url"] = f"https://docs.google.com/spreadsheets/d/{sources[0]}"
        if len(sources) > 1:
            result["other_importrange_ids"] = sources[1:]
        result["mastersheet_bytes"] = download_xlsx(sources[0], args.out)
    else:
        import shutil
        shutil.copyfile(personal, args.out)
    result["songs_xlsx"] = args.out
    print(json.dumps(result, indent=2))


# ---------------------------------------------------------------- columns
def cmd_columns(args):
    from openpyxl import load_workbook

    wb = load_workbook(args.xlsx, read_only=True, data_only=True)
    print(json.dumps({
        "sheets": wb.sheetnames,
        "active_sheet": wb.active.title,
        "columns": [c for c in next(wb.worksheets[0].iter_rows(max_row=1, values_only=True)) if c is not None],
    }, ensure_ascii=False, indent=2))


# ---------------------------------------------------------------- songlist
def quote_song_name(name):
    """'Song by Artist' -> '"Song" by Artist'. Returns (new_name, warning_or_None)."""
    if not isinstance(name, str):
        return name, "song info is not text"
    stripped = name.strip()
    if stripped.startswith(('"', "“", "「")):
        return name, None  # already quoted
    count = stripped.count(" by ")
    if count == 0:
        return name, "no ' by ' found, left unchanged"
    # Song titles contain " by " ("Stand by Me") far more often than artist names do,
    # so split on the LAST occurrence.
    title, artist = stripped.rsplit(" by ", 1)
    warning = f"multiple ' by ' - split as title={title!r}, artist={artist!r}" if count > 1 else None
    return f'"{title}" by {artist}', warning


def cmd_songlist(args):
    if not os.path.exists(CONVERTER):
        sys.exit(f"Converter not found: {CONVERTER}")
    cmd = ["/usr/bin/python3", CONVERTER, args.xlsx]
    flags = {
        "--anime": args.anime, "--col-id": args.col_id, "--col-anime": args.col_anime,
        "--col-type": args.col_type, "--col-info": args.col_info, "--col-mp3": args.col_mp3,
        "--col-video": args.col_video, "--col-full": args.col_full,
    }
    flags = {k: v for k, v in flags.items() if v}
    if not flags:
        # The converter goes interactive without flags; force non-interactive with the default ID column.
        flags["--col-id"] = "ID"
    for k, v in flags.items():
        cmd += [k, v]
    subprocess.run(cmd, check=True, stdin=subprocess.DEVNULL)

    json_path = os.path.splitext(args.xlsx)[0] + ".json"
    with open(json_path, encoding="utf-8") as f:
        songs = json.load(f)

    report = {"count": len(songs), "quoted": 0, "warnings": [], "missing_media": []}
    for s in songs:
        if args.quote_names:
            new, warn = quote_song_name(s["name"])
            if new != s["name"]:
                report["quoted"] += 1
                s["name"] = new
            if warn:
                report["warnings"].append({"id": s["id"], "name": s["name"], "warning": warn})
        if not (s.get("video") or s.get("mp3") or s.get("full")):
            report["missing_media"].append({"id": s["id"], "name": s["name"]})

    ids = [s["id"] for s in songs]
    dupes = sorted({i for i in ids if ids.count(i) > 1})
    if dupes:
        report["duplicate_ids"] = dupes

    body = json.dumps(songs, ensure_ascii=False, indent=4)
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(SONGLIST_HEADER + body + SONGLIST_FOOTER)
    report["written"] = args.out
    report["first"] = songs[:2]
    print(json.dumps(report, ensure_ascii=False, indent=2))


# ---------------------------------------------------------------- deadline
def cmd_deadline(args):
    # Discord timestamp (<t:1798344000:F>) or bare Unix epoch -> exact instant, no timezone guessing.
    epoch = re.fullmatch(r"\s*(?:<t:)?(\d{9,11})(?::[a-zA-Z])?>?\s*", args.when)
    if epoch:
        local = datetime.fromtimestamp(int(epoch.group(1)), ZoneInfo(args.tz))
    else:
        local = datetime.fromisoformat(args.when.strip().replace(" ", "T"))
        if local.tzinfo is None:
            local = local.replace(tzinfo=ZoneInfo(args.tz))
    utc = local.astimezone(ZoneInfo("UTC"))
    iso = utc.strftime("%Y-%m-%dT%H:%M:%S.") + f"{utc.microsecond // 1000:03d}Z"
    print(json.dumps({
        "input": local.isoformat(),
        "timezone": str(local.tzinfo),
        "utc_iso": iso,
        "config_line": f'deadline: new Date("{iso}"),',
    }, indent=2))


# ---------------------------------------------------------------- favicon
def cmd_favicon(args):
    size = 256
    common = [
        "magick", args.image + "[0]",  # [0]: first frame of gif/multi-page input
        "-background", "none",
        "-resize", f"{size}x{size}^",
        "-gravity", args.gravity,
        "-extent", f"{size}x{size}",
    ]
    subprocess.run(common + [args.preview], check=True)
    subprocess.run(common + ["-define", "icon:auto-resize=64,48,32,16", args.out], check=True)
    print(f"Wrote {args.out} (16/32/48/64) and preview {args.preview}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    f = sub.add_parser("fetch")
    f.add_argument("url")
    f.add_argument("--out", required=True, help="Where to write the xlsx with song data (personal.xlsx goes next to it)")
    f.add_argument("--no-follow", action="store_true", help="Don't follow IMPORTRANGE to the mastersheet")
    f.set_defaults(func=cmd_fetch)

    c = sub.add_parser("columns")
    c.add_argument("xlsx")
    c.set_defaults(func=cmd_columns)

    s = sub.add_parser("songlist")
    s.add_argument("xlsx")
    s.add_argument("--out", default="customize/songList.ts")
    s.add_argument("--quote-names", action="store_true", help='Wrap "Song" in quotes in "Song by Artist"')
    for name in ("anime", "col-id", "col-anime", "col-type", "col-info", "col-mp3", "col-video", "col-full"):
        s.add_argument(f"--{name}")
    s.set_defaults(func=cmd_songlist)

    d = sub.add_parser("deadline")
    d.add_argument("when", help='Discord timestamp "<t:1798344000:F>", Unix epoch, or local time "2026-12-26 23:59"')
    d.add_argument("--tz", default=DEFAULT_TZ)
    d.set_defaults(func=cmd_deadline)

    v = sub.add_parser("favicon")
    v.add_argument("image")
    v.add_argument("--out", default="customize/favicon.ico")
    v.add_argument("--preview", required=True, help="Where to write a 256px PNG preview of the crop")
    v.add_argument("--gravity", default="center", help="Crop anchor: center, north, south, east, west, ...")
    v.set_defaults(func=cmd_favicon)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
