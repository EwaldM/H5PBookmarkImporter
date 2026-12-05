#!/usr/bin/env python3
"""Create or update standalone H5P Interactive Video packages."""
import argparse
import html
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
import zipfile

VERSION = {"H5P.InteractiveVideo": (1, 27), "H5P.Video": (1, 6)}
MIME = {".mp4": "video/mp4", ".webm": "video/webm"}

def warn(message):
    print("WARNING: " + message, file=sys.stderr)

def timestamp(value):
    parts = value.split(":")
    if len(parts) > 3 or not all(re.fullmatch(r"[0-9]+", p) for p in parts):
        raise ValueError("Invalid integer timestamp: " + value)
    nums = list(map(int, parts))
    if any(n >= 60 for n in nums[1:]):
        raise ValueError("Minutes/seconds after a colon must be below 60: " + value)
    result = 0
    for n in nums:
        result = result * 60 + n
    return result

def parse_bookmarks(path):
    result = []
    for number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        if not line.strip():
            continue
        try:
            time, label = line.strip().split(maxsplit=1)
            result.append({"time": timestamp(time), "label": html.escape(label, quote=False)})
        except ValueError as exc:
            raise ValueError(f"{path}:{number}: expected timestamp and label ({exc})") from exc
    return result

def merge_bookmarks(existing, incoming):
    result = list(existing)
    seen = {(b["time"], b["label"]) for b in existing}
    times = {b["time"] for b in existing}
    for b in incoming:
        key = (b["time"], b["label"])
        if key in seen:
            continue
        if b["time"] in times:
            warn(f"Different bookmark labels at {b['time']} seconds")
        result.append(b)
        seen.add(key)
        times.add(b["time"])
    return sorted(result, key=lambda b: b["time"])

def load_package(archive):
    if len(archive.namelist()) != len(set(archive.namelist())):
        raise ValueError("Duplicate ZIP entries")
    if archive.testzip() is not None:
        raise ValueError("Corrupt input archive")
    manifest = json.loads(archive.read("h5p.json"))
    if manifest.get("mainLibrary") != "H5P.InteractiveVideo":
        raise ValueError("Only standalone H5P.InteractiveVideo packages are supported")
    content = json.loads(archive.read("content/content.json"))
    iv = content["interactiveVideo"]
    if not isinstance(iv["video"], dict) or not isinstance(iv["assets"], dict):
        raise ValueError("Invalid Interactive Video structure")
    deps = {d["machineName"]: (d["majorVersion"], d["minorVersion"])
            for d in manifest.get("preloadedDependencies", [])}
    for name, version in VERSION.items():
        if name not in deps:
            raise ValueError("Missing dependency: " + name)
        if deps[name] != version:
            warn(f"{name} version {deps[name]} differs from reference {version}")
    return manifest, content, iv

def replace_video(iv, video, *, creating):
    # Existing packages retain their timeline and other media.
    v = iv["video"]
    name = "videos/video" + video.suffix.lower()
    v["files"] = [{"path": name, "mime": MIME[video.suffix.lower()],
                   "copyright": {"license": "U"}}]
    if creating:
        v.pop("textTracks", None)
        v.get("startScreenOptions", {}).pop("poster", None)
        iv["assets"]["interactions"] = []
        iv["assets"]["endscreens"] = []
        iv.pop("summary", None)
    return "content/" + name

def set_title(manifest, title):
    manifest["title"] = title
    if "extraTitle" in manifest:
        manifest["extraTitle"] = title

def atomic_write(output, overwrite, writer):
    if output.exists() and not overwrite:
        raise ValueError(f"Output exists: {output}; use --overwrite")
    fd, temp = tempfile.mkstemp(prefix=".h5p-import-", dir=output.parent)
    os.close(fd)
    try:
        writer(Path(temp))
        if overwrite:
            os.replace(temp, output)
        else:
            # Atomic no-clobber publication, even if another process creates output.
            os.link(temp, output)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)

def process(source, output, bookmarks, *, video=None, replace=False,
            overwrite=False, title=None, show_menu=None, keep_local_config=False,
            creating=False):
    if video is not None and bookmarks is None:
        raise ValueError("Video embedding or replacement requires bookmarks")
    if creating and video is None:
        raise ValueError("Package creation requires a video")
    def write(temp):
        with zipfile.ZipFile(source) as src:
            manifest, content, iv = load_package(src)
            assets = iv["assets"]
            new_media = None
            old_media = set()
            if video is not None:
                if not creating:
                    for label, present in (
                        ("interactions", assets.get("interactions")),
                        ("submit screens", assets.get("endscreens")),
                        ("summary task", iv.get("summary")),
                        ("subtitle tracks", iv["video"].get("textTracks")),
                        ("poster image", iv["video"].get("startScreenOptions", {}).get("poster")),
                    ):
                        if present:
                            warn(f"Preserving existing {label}; verify compatibility with the new video")
                old_media = {"content/" + f["path"] for f in iv["video"].get("files", [])
                             if isinstance(f.get("path"), str)}
                new_media = replace_video(iv, video, creating=creating)
                if title is not None:
                    iv["video"].setdefault("startScreenOptions", {})["title"] = title
            if bookmarks is not None:
                assets["bookmarks"] = merge_bookmarks(
                    [] if replace or video is not None else assets.get("bookmarks", []), bookmarks)
            if title is not None:
                set_title(manifest, title)
            if show_menu is not None:
                content.setdefault("override", {})["showBookmarksmenuOnLoad"] = show_menu
            with zipfile.ZipFile(temp, "w", compression=zipfile.ZIP_DEFLATED,
                                 allowZip64=True) as dst:
                for info in src.infolist():
                    name = info.filename
                    if name in ("h5p.json", "content/content.json"):
                        continue
                    if name == "content/config.json":
                        if creating and not keep_local_config:
                            continue
                    elif (creating and name.startswith("content/")) or name in old_media or name == new_media:
                        continue
                    if info.is_dir():
                        dst.writestr(info, b"")
                    else:
                        with src.open(info) as inp, dst.open(info, "w", force_zip64=True) as out:
                            shutil.copyfileobj(inp, out)
                dst.writestr("h5p.json", json.dumps(manifest, ensure_ascii=False))
                dst.writestr("content/content.json", json.dumps(content, ensure_ascii=False))
                if video is not None:
                    dst.write(video, new_media, compress_type=zipfile.ZIP_STORED)
        with zipfile.ZipFile(temp) as check:
            if check.testzip() is not None:
                raise ValueError("Generated archive failed integrity check")
            load_package(check)
    atomic_write(output, overwrite, write)

def export_bookmarks(source, output, overwrite):
    with zipfile.ZipFile(source) as src:
        _, _, iv = load_package(src)
        lines = []
        for b in sorted(iv["assets"].get("bookmarks", []), key=lambda b: b["time"]):
            seconds = int(b["time"] + 0.5)
            if seconds != b["time"]:
                warn(f"Rounding fractional bookmark {b['time']} to {seconds} seconds")
            label = html.unescape(b["label"])
            if "\n" in label or "\r" in label:
                raise ValueError("Cannot export multiline bookmark labels")
            lines.append(f"{seconds} {label}\n")
    atomic_write(output, overwrite, lambda p: p.write_text("".join(lines), encoding="utf-8"))

def boolean(value):
    if value.lower() not in ("true", "false"):
        raise argparse.ArgumentTypeError("Expected true or false")
    return value.lower() == "true"

def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    mode = args.pop(0) if args and args[0] in ("create", "update", "export") else None
    parser = argparse.ArgumentParser(description=__doc__, epilog="Optional first argument: create, update or export. Mode is inferred otherwise.")
    parser.add_argument("input", type=Path)
    parser.add_argument("--bookmarks", type=Path)
    parser.add_argument("--template", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--title")
    bookmark_mode = parser.add_mutually_exclusive_group()
    bookmark_mode.add_argument("--replace", action="store_true", help="Replace bookmarks (default)")
    bookmark_mode.add_argument("--append", action="store_true", help="Append bookmarks without changing the video")
    parser.add_argument("--export", action="store_true")
    parser.add_argument("--overwrite", action="store_true", help="Permit overwriting an alternative output or export destination")
    parser.add_argument("--show-bookmark-menu", type=boolean)
    parser.add_argument("--keep-local-config", action="store_true")
    a = parser.parse_args(args)
    try:
        source = a.input
        if a.export:
            if mode not in (None, "export"):
                raise ValueError("Conflicting modes")
            mode = "export"
        suffix = source.suffix.lower()
        bookmark_input = source.name.lower().endswith(".bookmarks.txt")
        if not source.is_file():
            raise ValueError(f"Input file does not exist: {source}")
        base = (source.with_name(source.name[:-len(".bookmarks.txt")])
                if bookmark_input else source.with_suffix(""))
        sibling = lambda extension: base.with_name(base.name + extension)
        target = sibling(".h5p")
        bookmark_file = a.bookmarks or sibling(".bookmarks.txt")
        if mode == "export":
            if suffix != ".h5p":
                raise ValueError("Export requires an H5P package")
            if a.append or a.replace:
                raise ValueError("Bookmark import options are not valid in export mode")
            output = a.output or bookmark_file
            if output.resolve() == source.resolve():
                raise ValueError("Export cannot overwrite the H5P source")
            export_bookmarks(source, output, a.overwrite)
        else:
            automatic = mode is None
            video = None
            bookmarks = None
            creating = False
            replace = not a.append
            implicit_overwrite = False
            if automatic and bookmark_input:
                if a.bookmarks is not None:
                    raise ValueError("Do not specify --bookmarks with a bookmark file input")
                bookmark_file = source
                bookmarks = parse_bookmarks(source)
                if target.is_file():
                    package = target
                    implicit_overwrite = True
                else:
                    candidates = [p for p in base.parent.iterdir()
                                  if p.is_file() and os.path.normcase(p.stem) == os.path.normcase(base.name)
                                  and p.suffix.lower() in MIME]
                    if not candidates:
                        raise ValueError(f"No corresponding H5P or MP4/WebM video for {source}")
                    if len(candidates) > 1:
                        raise ValueError("Multiple corresponding videos; specify the video file explicitly")
                    video = candidates[0]
                    creating = True
            elif suffix in MIME and mode != "update":
                video = source
                if not bookmark_file.is_file():
                    raise ValueError(f"Required bookmark file not found: {bookmark_file}")
                bookmarks = parse_bookmarks(bookmark_file)
                if automatic and target.is_file():
                    package = target
                    implicit_overwrite = True
                else:
                    creating = True
            elif suffix == ".h5p" and mode != "create":
                package = source
                implicit_overwrite = True
                bookmarks = parse_bookmarks(bookmark_file)
            else:
                raise ValueError("Expected an H5P, MP4, WebM or .bookmarks.txt input")
            if a.append and video is not None:
                raise ValueError("--append is only valid for bookmark-only updates")
            if creating:
                package = a.template or Path(__file__).resolve().with_name("template.h5p")
            elif a.template is not None:
                raise ValueError("--template is only valid when creating a package")
            output = a.output or target
            if output.suffix.lower() != ".h5p":
                raise ValueError("Output must have an .h5p extension")
            if output.resolve() == bookmark_file.resolve():
                raise ValueError("Output cannot overwrite the bookmark file")
            if creating and output.resolve() == package.resolve():
                raise ValueError("Output cannot overwrite the template")
            title = a.title if a.title is not None else (base.name.replace("_", " ").replace(".", " ") if creating else None)
            process(package, output, bookmarks, video=video, replace=replace,
                    overwrite=a.overwrite or (implicit_overwrite and output.resolve() == package.resolve()),
                    title=title, show_menu=a.show_bookmark_menu,
                    keep_local_config=a.keep_local_config,
                    creating=creating)
        print(f"Written: {output}")
        return 0
    except (OSError, ValueError, KeyError, TypeError, AttributeError, zipfile.BadZipFile, RuntimeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

if __name__ == "__main__":
    sys.exit(main())
