"""Create a verified source library using standard Python and optional local media tools."""

import argparse
import hashlib
import importlib.util
import json
import os
import re
import shutil
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import previews  # noqa: E402
import providers as api  # noqa: E402
import visuals  # noqa: E402

FIELDS = "title description channel channel_url subscribers followers views likes comments published duration language thumbnail_url".split()
VIDEOS = {".mp4", ".mov", ".mkv", ".webm", ".m4v"}
IMAGES = {".jpg", ".jpeg", ".png", ".webp"}


def now():
    return datetime.now(timezone.utc)


def write(path, data):
    if not isinstance(data, str):
        data = json.dumps(data, indent=2, ensure_ascii=False)
    fd, tmp = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as out:
            out.write(data.rstrip() + "\n")
        os.replace(tmp, path)
    finally:
        Path(tmp).unlink(missing_ok=True)


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def escape(s):
    return re.sub(r"([\\`*_\[\]<>|])", r"\\\1", " ".join(str(s).split())[:200])


def hashes(folder):
    files = {}
    for f in folder.rglob("*"):
        if f.is_symlink() or f.resolve() != f:
            raise ValueError("Unexpected link inside capture.")
        if f.is_file() and f.name != "verification.json":
            files[f.relative_to(folder).as_posix()] = hashlib.sha256(f.read_bytes()).hexdigest()
    return files


def input_signature(a):
    """Compare invocation and attachments without keeping paths or private credentials."""
    options = [
        a.offline,
        a.focus,
        a.whisper,
        a.handle,
        a.captions,
        a.language,
        a.instagram_media,
    ]
    if a.smart or a.no_api:
        options.extend([a.smart, a.no_api])
    h = hashlib.sha256(json.dumps(options).encode())
    for filename in a.media + ([a.transcript] if a.transcript else []):
        file = Path(filename)
        if not file.is_file():
            raise ValueError("Missing local input file.")
        h.update(str(file.stat().st_size).encode() + b":")
        with file.open("rb") as stream:
            while data := stream.read(1024 * 1024):
                h.update(data)
    return h.hexdigest()


def check(folder, url):
    item = read(folder / "metadata.json")
    saved = read(folder / "verification.json")
    required = {
        "metadata.json",
        "README.md",
        "description.md",
        "visual-details.md",
        "sampling.json",
        "resources.md",
    }
    if item["transcript_source"]:
        required.add("transcript.md")
    required.update("visuals/" + f for f in item["visual_files"])
    if (
        item["url"] != url
        or saved["files"] != hashes(folder)
        or not required.issubset(saved["files"])
    ):
        raise ValueError("Changed or incomplete source. Inspect before using --refresh.")
    return item


def report(folder, item):
    seen = (folder / "observations.json").is_file()
    status = "reviewed" if seen else "review pending"
    if item["notes"] or not item["visual_files"]:
        status = "partial"
    if not item["visual_files"] and not item["transcript_source"]:
        status = "metadata only" if item.get("provider") else "link only"
    item["status"] = status
    item["visual_status"] = (
        ("notes recorded" if seen else "inspection pending")
        if item["visual_files"]
        else "unavailable"
    )
    write(folder / "metadata.json", item)
    lines = [
        "# " + escape(item["title"] or item["id"]),
        "",
        item["url"],
        "",
        "**" + status + "** · " + item["captured_at"],
        "",
        "## Source",
        "",
    ]
    for k in [
        "channel",
        "published",
        "duration",
        "language",
        "views",
        "likes",
        "comments",
        "subscribers" if item["platform"] == "youtube" else "followers",
    ]:
        lines.append(
            "- "
            + k.capitalize()
            + " — "
            + (escape(item[k]) if item[k] is not None else "unavailable")
        )
    lines += [
        "",
        "[Description](description.md) · [Resources](resources.md) · [Visuals](visual-details.md)",
        "",
        "[Transcript](transcript.md) · " + item["transcript_source"]
        if item["transcript_source"]
        else "Transcript unavailable.",
        "",
        "Visuals — " + item["visual_status"] + " · " + ", ".join(item.get("visual_types", [])),
        "",
        "## Limits",
        "",
        "Counts are snapshots. Public subscriber totals can be rounded. Sampled frames can miss events.",
        *["- " + escape(n) for n in item["notes"]],
    ]
    write(folder / "README.md", "\n".join(lines))
    write(folder / "verification.json", {"format": 1, "files": hashes(folder)})


def index(root):
    entries = []
    for file in sorted(root.glob("*/*/metadata.json")):
        if file.parent.parent.name not in ("YouTube", "Instagram") or file.resolve() != file:
            continue
        try:
            data = read(file)
            if not (file.parent / "verification.json").exists():
                continue
            row = {
                k: data.get(k)
                for k in (
                    "platform",
                    "id",
                    "url",
                    "status",
                    "title",
                    "channel",
                    "captured_at",
                )
            }
            row["transcript"] = data.get("transcript_source") or "—"
            row["visuals"] = ", ".join(data.get("visual_types", [])) or (
                "samples" if data.get("visual_files") else "—"
            )
            row["path"] = file.parent.relative_to(root).as_posix() + "/README.md"
            entries.append(row)
        except (OSError, ValueError, AttributeError):
            continue
    write(root / "library.json", entries)
    lines = [
        "# Source library",
        "",
        "| Source | Channel | Transcript | Visuals | Status |",
        "|---|---|---|---|---|",
    ]
    for row in entries:
        name = escape(row["title"] or row["id"])
        lines.append(
            f"| [{name}]({row['path']}) | {escape(row['channel'] or '—')} | {escape(row['transcript'])} | {escape(row['visuals'])} | {escape(row['status'])} |"
        )
    write(root / "Library.md", "\n".join(lines))


def timed(rows):
    return "\n".join(f"[{visuals.clock(t)}] {s}" for t, s in rows)


def captions(folder, item, a, video):
    if a.transcript:
        path = Path(a.transcript)
        if path.stat().st_size > 64 * 1024 * 1024:
            raise ValueError("Transcript larger than 64 MiB.")
        raw, origin = path.read_bytes(), "supplied"
    elif a.captions and item["platform"] == "youtube":
        raw, item["language"] = api.authorized_captions(item["id"], a.language or item["language"])
        origin = "authorized YouTube captions"
    elif video:
        raw, origin, item["language"] = previews.track(video, a.language or item["language"])
    else:
        return []
    text = raw.decode("utf-8-sig").strip()
    rows = visuals.parse(text)
    if not rows and (not text or "-->" in text or text.startswith("WEBVTT")):
        raise ValueError("No usable caption cues.")
    if not rows:
        item["notes"].append("Untimed transcript.")
    item["transcript_source"] = origin
    (folder / "original-captions.txt").write_bytes(raw)
    write(folder / "transcript.md", "# Transcript\n\n" + (timed(rows) if rows else text))
    return rows


def process_media(folder, item, a, parts, rows, video, cover):
    notes = item["notes"]
    media = [(i, Path(p).resolve()) for i, p in enumerate(a.media, 1)]
    samples, texts, files = [], [], []
    with tempfile.TemporaryDirectory(prefix="capture-media-") as temp:
        if (a.instagram_media or a.smart) and not media:
            for i, part in enumerate(parts, 1):
                try:
                    media.append((i, api.media_file(part, Path(temp), i)))
                except Exception:
                    notes.append(f"Media {i} unavailable. Its place is reserved.")
        if not media and video:
            try:
                result = previews.storyboard(video, folder / "visuals", rows)
                files.extend(result["files"])
                samples.append(result)
                notes.append("YouTube storyboard previews only. Times are approximate.")
                if result["missed"]:
                    notes.append("Some preview sheets were unavailable.")
            except Exception:
                notes.append("No usable storyboard. Check preview availability and Pillow.")
        if not media and cover:
            try:
                preview = api.media_file({"media_url": cover, "media_type": "IMAGE"}, Path(temp), 0)
                target = folder / "visuals"
                result = visuals.sample(preview, target, [], [], 0)
                (target / result["files"][0]).rename(target / "cover.jpg")
                samples.append(dict(type="cover", files=["cover.jpg"]))
                files.append("cover.jpg")
                notes.append("Instagram cover only. No footage or slide sequence verified.")
            except Exception:
                notes.append("Public cover unavailable.")
        if not media and a.whisper:
            notes.append("Local transcription requires a video file.")
        for i, f in media:
            ext = f.suffix.lower()
            if not f.is_file() or ext not in VIDEOS | IMAGES:
                raise ValueError("Supply a supported local image or video.")
            cues = rows
            if ext in VIDEOS and not item["transcript_source"] and (a.whisper or a.smart):
                try:
                    cues, lang = visuals.whisper(f, a.whisper or "auto")
                    if cues and len("".join(text for _, text in cues).strip()) < 5:
                        notes.append(
                            f"Very short speech detection in media {i}. Verify against audio."
                        )
                    if cues:
                        texts.append(f"# Media {i} · {lang}\n\n" + timed(cues))
                        item["language"] = item["language"] or lang
                    else:
                        notes.append(f"No speech detected in media {i}.")
                except Exception:
                    notes.append(
                        f"Media {i} transcription failed. Check faster-whisper and the cached model."
                    )
            try:
                result = visuals.sample(
                    f, folder / "visuals", cues, a.focus, i, item["description"] or ""
                )
                samples.append(dict(index=i, **result))
                files.extend(result["files"])
                if result.get("missed"):
                    notes.append(f"Media {i} had {result['missed']} missed frame requests.")
                if len(media) == 1 and not item["duration"] and result.get("seconds"):
                    item["duration"] = visuals.clock(result["seconds"])
            except ImportError:
                notes.append("Install Pillow for images and PyAV for video.")
            except Exception:
                notes.append(f"Media {i} sampling failed. Check format, duration and focus times.")
    if texts:
        write(folder / "transcript.md", "\n\n".join(texts))
        item["transcript_source"] = "local Whisper"
    if (
        any(f.suffix.lower() in VIDEOS for _, f in media)
        or (not media and item.get("format") != "IMAGE")
    ) and not item["transcript_source"]:
        notes.append("No transcript. Supply captions or local video with speech recognition.")
    if not files:
        notes.append("Visual evidence unavailable. Supply authorized media.")
    item["visual_files"] = files
    sheets = (
        visuals.sheets(folder / "visuals", [folder / "visuals" / f for f in files]) if files else []
    )
    item["visual_types"] = sorted({m["type"] for m in samples})
    write(folder / "sampling.json", {"media": samples, "sheets": sheets})
    write(
        folder / "visual-details.md",
        "# Visual evidence\n\n"
        + (
            "Inspection pending. Review samples before drawing conclusions.\n\n"
            + "\n".join(f"- [{f}](visuals/{f})" for f in sheets)
            if files
            else "No visuals available."
        ),
    )


def build(folder, link, a, signature):
    platform, code, url = link
    notes, parts = [], []
    item = dict.fromkeys(FIELDS)
    item.update(
        platform=platform,
        id=code,
        url=url,
        captured_at=now().isoformat(),
        transcript_source=None,
        notes=notes,
        inputs=signature,
        no_api=a.no_api,
    )
    video, cover = None, None
    if a.offline:
        notes.append("Offline capture. No platform metadata requested.")
    else:
        try:
            if platform == "youtube":
                item.update(api.youtube(url, code, notes, a.no_api))
            else:
                data, parts, cover = api.instagram_source(
                    url, code, a.handle, notes, a.smart, a.no_api
                )
                item.update(data)
        except ValueError as exc:
            notes.append(str(exc))
        except Exception:
            notes.append("Metadata provider failed. Check configuration.")
        if platform == "youtube" and a.smart and not a.media:
            try:
                video = previews.inspect_video(url, code)
                for key, source in (
                    ("channel", "channel"),
                    ("description", "description"),
                    ("title", "title"),
                    ("likes", "like_count"),
                    ("views", "view_count"),
                    ("comments", "comment_count"),
                    ("subscribers", "channel_follower_count"),
                    ("language", "language"),
                ):
                    if item.get(key) is None:
                        item[key] = video.get(source)
                item.setdefault("provider", "YouTube public metadata")
                item["public_metadata"] = True
            except Exception:
                notes.append("Public video lookup failed. Check yt-dlp and availability.")
    desc = item["description"] or ""
    write(folder / "description.md", desc or "Description unavailable.")
    urls = dict.fromkeys(re.findall(r"https?://[^\s<>]+", desc))
    write(
        folder / "resources.md",
        "# Links from the description\n\n"
        + ("\n".join("- " + u for u in urls) or "No links available."),
    )
    try:
        rows = captions(folder, item, a, video)
    except Exception as exc:
        if a.transcript:
            raise
        notes.append(str(exc) if type(exc) is ValueError else "Caption request failed.")
        rows = []
    process_media(folder, item, a, parts, rows, video, cover)
    report(folder, item)


def finish(folder, item, observations):
    records = read(Path(observations))
    if not isinstance(records, list) or not records:
        raise ValueError("Supply a nonempty list of visual notes.")
    lines = ["# Visual observations", "", "Only cited samples were examined.", ""]
    for r in records:
        name = r["file"]
        if name not in item["visual_files"] or not r["observed"].strip():
            raise ValueError("Each note needs an existing sample and a visible observation.")
        lines += [f"## [{name}](visuals/{name})", "", r["observed"], ""]
        for key, label in (
            ("speech", "Narration"),
            ("extra", "What the image adds"),
            ("uncertain", "Unclear"),
        ):
            if r.get(key):
                lines += [label + " — " + r[key], ""]
    write(folder / "observations.json", records)
    write(folder / "visual-details.md", "\n".join(lines))
    report(folder, item)


def capture(root, link, a):
    platform, code, url = link
    group = root / ("YouTube" if platform == "youtube" else "Instagram")
    group.mkdir(exist_ok=True)
    name = platform + "-" + code + "-" + hashlib.sha256(url.encode()).hexdigest()[:8]
    folder = group / name
    previous = group / ("." + name + ".previous")
    if any(f.resolve() != f for f in (group, folder, previous)):
        raise ValueError("Use a real folder without linked subdirectories.")
    if previous.exists() and not folder.exists():
        if a.verify:
            raise ValueError("Interrupted refresh. Repeat capture to recover.")
        previous.rename(folder)
    if a.verify or a.finish:
        item = check(folder, url)
        if a.finish:
            finish(folder, item, a.finish)
        return ("review saved" if a.finish else "verified"), folder
    signature = input_signature(a)
    if folder.exists() and not a.refresh:
        item = check(folder, url)
        if a.no_api and (item.get("provider") or "").endswith("API"):
            raise ValueError(
                "Existing authenticated capture. Use a separate --destination for no-API tests."
            )
        if now() - datetime.fromisoformat(item["captured_at"]) >= timedelta(days=30):
            raise ValueError("Expired record. Remove it or refresh with authorized inputs.")
        limited = item["status"] in ("metadata only", "link only")
        # Upgrade old bookmarks, or a previous unauthenticated run after setup.
        upgrade = False
        if a.smart and not (a.offline or a.media or a.transcript):
            upgrade = limited and signature != item.get("inputs")
            if (
                not a.no_api
                and not (item.get("provider") or "").endswith("API")
                and (
                    limited
                    or item.get("no_api")
                    or item.get("provider") == "Instagram public preview"
                )
                and not (folder / "observations.json").exists()
                and api.credential(platform)
                and (platform == "youtube" or api.credential("account"))
            ):
                upgrade = True
        if (
            not upgrade
            and signature != item.get("inputs")
            and (a.media or a.transcript or a.captions or a.instagram_media or a.handle)
        ):
            raise ValueError(
                "Existing source preserved. Reuse without attachments or --refresh with all inputs."
            )
        if not upgrade:
            return "reused", folder
    with tempfile.TemporaryDirectory(prefix=".capture-", dir=root) as temp:
        stage = Path(temp).resolve() / "source"
        stage.mkdir()
        build(stage, link, a, signature)
        new = check(stage, url)
        if folder.exists():
            if previous.exists():
                raise ValueError("Resolve a prior interrupted refresh first.")
            old = read(folder / "metadata.json")
            if (
                (old.get("provider") and not new.get("provider"))
                or (
                    (old.get("provider") or "").endswith("API")
                    and old.get("provider") != new.get("provider")
                )
                or (
                    new.get("visual_types") == ["cover"]
                    and old.get("visual_files")
                    and old.get("visual_types") != ["cover"]
                )
                or (old.get("transcript_source") and not new["transcript_source"])
                or (old.get("visual_files") and not new["visual_files"])
            ):
                raise ValueError("Refresh lost source material. Kept existing capture.")
            archive = root / ".history" / name
            if archive.resolve() != archive:
                raise ValueError("Invalid history path.")
            archive.mkdir(parents=True, exist_ok=True)
            folder.rename(previous)
        try:
            stage.rename(folder)
        except Exception:
            if previous.exists():
                previous.rename(folder)
            raise
        if previous.exists():
            previous.rename(archive / now().strftime("%Y%m%dT%H%M%S%f"))
    return "saved", folder


def main(args=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("links", nargs="*")
    p.add_argument("--destination", type=Path, default=Path.cwd() / "Sources")
    p.add_argument("--list", type=Path, help="UTF-8 file, one direct link per line")
    p.add_argument("--media", default=[], action="append", help="Repeat in posted order")
    p.add_argument("--transcript", help="UTF-8 VTT, SRT or plain text")
    p.add_argument("--focus", type=visuals.seconds, action="append", default=[])
    p.add_argument("--whisper", metavar="CACHED_MODEL")
    p.add_argument("--language")
    p.add_argument("--handle", help="Instagram professional account for Business Discovery")
    p.add_argument("--captions", action="store_true", help="Request authorized YouTube captions")
    p.add_argument(
        "--instagram-media",
        action="store_true",
        help="Process permitted Graph API media",
    )
    p.add_argument(
        "--smart",
        action="store_true",
        help="Look up public previews and process authorized media",
    )
    p.add_argument(
        "--no-api",
        action="store_true",
        help="Skip platform credentials and authenticated requests",
    )
    p.add_argument("--offline", action="store_true")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--refresh", action="store_true")
    mode.add_argument("--verify", action="store_true")
    mode.add_argument("--finish", help="JSON file containing reviewed observations")
    mode.add_argument("--status", action="store_true")
    mode.add_argument("--setup", choices=api.NAMES)
    mode.add_argument("--disconnect", choices=api.NAMES)
    a = p.parse_args(args)
    if a.no_api and (a.setup or a.disconnect):
        p.error("No-API mode excludes account configuration.")
    if a.setup or a.disconnect:
        api.configure(a.setup or a.disconnect, bool(a.disconnect))
        print("System keyring updated.")
        return 0
    if a.status:
        print("Python", sys.version.split()[0])
        for module in ("PIL", "av", "faster_whisper", "keyring"):
            print(
                module,
                "available" if importlib.util.find_spec(module) else "optional, missing",
            )
        print("yt-dlp", "available" if shutil.which("yt-dlp") else "optional, missing")
        if a.no_api:
            print("Platform credentials skipped.")
            return 0
        for key in api.NAMES:
            print(
                key,
                "configured (untested)" if api.credential(key) else "not configured",
            )
        return 0
    if a.list:
        a.links += [
            s.strip() for s in a.list.read_text(encoding="utf-8-sig").splitlines() if s.strip()
        ]
    if not a.links:
        p.error("Give links, --list FILE or --status.")
    if len(a.links) != 1 and (a.media or a.transcript or a.focus or a.finish or a.handle):
        p.error("Attach media, notes, focus times or a handle to one source at a time.")
    if a.no_api and (a.captions or a.instagram_media):
        p.error("No-API mode excludes authenticated requests.")
    if a.offline and (a.captions or a.instagram_media):
        p.error("Offline mode excludes API requests.")
    if a.focus and not a.media:
        p.error("Focus times require local media.")
    root = a.destination.resolve()
    if a.verify and not root.is_dir():
        raise ValueError("Library directory missing.")
    new_root = not root.exists()
    root.mkdir(parents=True, exist_ok=True)
    if new_root:
        write(root / ".gitignore", "*")
    marker = root / ".capture-link"
    if (
        not a.verify
        and any((root / f).exists() for f in ("library.json", "Library.md", ".capture-link"))
        and not (
            marker.is_file()
            and marker.read_text(encoding="utf-8").strip() == "capture-link library v1"
        )
    ):
        raise ValueError("Existing unrelated index. Choose a different --destination.")
    if not a.verify:
        write(root / ".capture-link", "capture-link library v1")
    failures = partial = 0
    initial_handle = a.handle
    seen = set()
    for n, raw in enumerate(a.links, 1):
        try:
            link = api.parse_link(raw)
            if link[2] in seen:
                print(n, "duplicate in batch")
                continue
            seen.add(link[2])
            if link[0] == "instagram" and not a.handle:
                parts = [p for p in api.urlsplit(raw).path.split("/") if p]
                if len(parts) == 3:
                    a.handle = parts[0]
            try:
                result, folder = capture(root, link, a)
            finally:
                a.handle = initial_handle
            item = read(folder / "metadata.json")
            print(n, result, item["status"], folder, flush=True)
            if item["status"] not in ("reviewed", "review pending"):
                partial += 1
            for note in item["notes"]:
                print("  -", note)
        except Exception as exc:
            print(n, "failed", str(exc) if type(exc) is ValueError else type(exc).__name__)
            failures += 1
    if not a.verify:
        index(root)
    print(
        f"{len(a.links)} inputs, {len(seen)} unique supported links, {partial} limited, {failures} failed."
    )
    return 1 if failures else 3 if partial and not a.verify else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(str(exc) if type(exc) is ValueError else type(exc).__name__, file=sys.stderr)
        sys.exit(1)
