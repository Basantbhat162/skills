"""Capture sources with a YouTube Data API key or Instagram Graph API connection."""

import argparse
import copy
import hashlib
import importlib.util
import json
import os
import re
import shutil
import sys
import tempfile
import unicodedata
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import catalog  # noqa: E402
import evidence  # noqa: E402
import previews  # noqa: E402
import providers as api  # noqa: E402
import quota  # noqa: E402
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
        False,  # Preserve signatures for previously authenticated inputs.
        a.focus,
        a.whisper,
        a.handle,
        a.captions,
        a.language,
        a.instagram_media,
    ]
    if a.smart:
        options.extend([True, False])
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
    if item.get("schema_version") == 2:
        required.add("timeline.md")
        if item.get("reading_copy"):
            required.add("reading.md")
        required.update(item.get("clip_transcripts", []))
    if item["transcript_source"]:
        required.add("transcript.md")
    required.update("visuals/" + f for f in item["visual_files"])
    if (
        item["url"] != url
        or (item["platform"], item["id"]) != api.parse_link(url)[:2]
        or saved["files"] != hashes(folder)
        or not required.issubset(saved["files"])
    ):
        raise ValueError("Changed or incomplete source. Inspect before using --refresh.")
    if item.get("schema_version") == 2:
        sampling = read(folder / "sampling.json")
        if any(
            Path(f).name != f or "visuals/" + f not in saved["files"] for f in sampling["sheets"]
        ):
            raise ValueError("Missing contact sheet.")
        if [f for part in sampling["media"] for f in part["files"]] != item["visual_files"]:
            raise ValueError("Inconsistent media and sample lists.")
        assessment, _ = evidence.assess(folder, item, sampling)
        if assessment != item["speech_check"]:
            raise ValueError("Transcript checks do not match the saved source.")
    return item


def review_lines(folder, item, records, *, legacy=False):
    """Use the same sample order as the contact sheet renderer."""
    files = item["visual_files"]
    if not files or not isinstance(records, list) or not records:
        raise ValueError("Supply a nonempty list of observations for saved samples.")
    sampling = read(folder / "sampling.json")
    media, sheets = sampling["media"], sampling["sheets"]
    groups = [files[i : i + visuals.SHEET_SIZE] for i in range(0, len(files), visuals.SHEET_SIZE)]
    if (
        len(groups) != len(sheets)
        or len(set(sheets)) != len(sheets)
        or [name for part in media for name in part["files"]] != files
        or len(set(files)) != len(files)
        or any(Path(f).name != f or not (folder / "visuals" / f).is_file() for f in sheets + files)
    ):
        raise ValueError("Sample list or contact sheets incomplete.")
    times = {}
    for part in media:
        for frame in part.get("frames", []):
            prefix = "~" if part["type"] == "storyboard" else ""
            times[frame["file"]] = prefix + visuals.clock(frame["time"])
    lines = ["# Visual observations", "", "Only cited samples were examined.", ""]
    if not legacy:
        if "storyboard" in item.get("visual_types", []):
            lines += ["Storyboard times are approximate. Samples can miss changes.", ""]
        if "cover" in item.get("visual_types", []):
            lines += ["A cover is a still image. It cannot establish motion or audio.", ""]
        lines += [" · ".join(f"[{sheet}](visuals/{sheet})" for sheet in sheets), ""]
    cited = set()
    for r in records:
        if not isinstance(r, dict) or not all(isinstance(v, str) for v in r.values()):
            raise ValueError("Each observation needs text fields.")
        name = r.get("file")
        text = r.get("observed", "").strip().casefold().strip(".! ")
        if (
            name not in files
            or not any(c.isalnum() for c in text)
            or text in ("sample only", "image", "screenshot", "frame", "visible", "visual checked")
            or text == name.casefold()
            or text
            in {"pending", "reviewed", "done", "n/a", "unknown", "todo", "inspection pending"}
        ):
            raise ValueError("Cite an existing sample and describe what is visible.")
        cited.add(name)
        label = name if legacy or name not in times else f"{times[name]} · {name}"
        lines += [f"## [{label}](visuals/{name})", "", r["observed"], ""]
        for key, label in (
            ("screen_text", "On-screen text"),
            ("tools", "Tools seen"),
            ("speech", "Narration"),
            ("extra", "What the image adds"),
            ("uncertain", "Unclear"),
        ):
            if r.get(key):
                lines += [label + " — " + r[key], ""]
    missing = [sheet for sheet, group in zip(sheets, groups) if cited.isdisjoint(group)]
    missing += [
        f"media {part.get('index', i)}"
        for i, part in enumerate(media, 1)
        if part["files"] and cited.isdisjoint(part["files"])
    ]
    if missing:
        raise ValueError("Missing observations for " + ", ".join(missing))
    return "\n".join(lines).replace("\r\n", "\n").replace("\r", "\n").rstrip()


def review_issue(folder, item):
    if not item["visual_files"]:
        return None
    if not (folder / "observations.json").is_file():
        return "No observations saved."
    try:
        records = read(folder / "observations.json")
        details = (folder / "visual-details.md").read_text("utf8").rstrip()
        if details != review_lines(folder, item, records) and details != review_lines(
            folder, item, records, legacy=True
        ):
            return "Visual report does not match saved observations."
    except (OSError, KeyError, TypeError, AttributeError, ValueError) as exc:
        return str(exc) if type(exc) is ValueError else "Invalid visual review files."
    return None


def review_status(folder, item):
    if not item["visual_files"]:
        return "unavailable"
    if review_issue(folder, item):
        return "inspection pending"
    return "cover only · notes recorded" if item["visual_types"] == ["cover"] else "notes recorded"


def report(folder, item):
    item["visual_status"] = review_status(folder, item)
    seen = item["visual_status"].endswith("notes recorded")
    status = "reviewed" if seen else "review pending"
    if item["notes"] or not item["visual_files"]:
        status = "partial"
    if not item["visual_files"] and not item["transcript_source"]:
        status = "metadata only"
    item["status"] = status
    sampling = read(folder / "sampling.json")
    item["schema_version"] = 2
    item["speech_check"], audio = evidence.assess(folder, item, sampling)
    item["coverage"] = evidence.coverage(item)
    item["reading_copy"] = any(
        cues for i, cues in audio.items() if i not in item["speech_check"]["unverified"]
    )
    if item["reading_copy"]:
        write(folder / "reading.md", evidence.reading_copy(audio, item["speech_check"]))
    if item["speech_check"]["flags"] and status == "reviewed":
        item["status"] = status = "partial"
    item["clip_transcripts"] = []
    if item.get("transcript_source") == "local Whisper":
        for i, cues in audio.items():
            file = f"transcript-{i:03}.md"
            title = f"# Media {i}"
            if i in item["speech_check"]["unverified"]:
                title += " · Unverified fragment"
            write(folder / file, title + "\n\n" + timed(cues))
            item["clip_transcripts"].append(file)
    records = read(folder / "observations.json") if seen else []
    item["topics"] = list(
        dict.fromkeys(
            t.strip()[:80] for r in records for t in r.get("tools", "").split(",") if t.strip()
        )
    )[:30]
    write(folder / "timeline.md", evidence.timeline(folder, item, sampling, records, audio))
    write(folder / "metadata.json", item)
    lines = [
        "# " + escape(item["title"] or item["id"]),
        "",
        item["url"],
        "",
        "**" + status + "** · " + item["captured_at"],
        "",
        "[Timeline](timeline.md) · " + item["coverage"],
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
        *["- " + escape(n) for n in item["notes"] + item["speech_check"]["flags"]],
    ]
    write(folder / "README.md", "\n".join(lines))
    write(folder / "verification.json", {"format": 2, "files": hashes(folder)})


def index(root):
    entries = []
    for file in sorted(root.glob("*/*/metadata.json")):
        if file.parent.name.startswith("."):
            continue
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
            row["language"] = data.get("language")
            row["timeline"] = (file.parent / "timeline.md").is_file()
            row["has_transcript"] = bool(data.get("transcript_source"))
            row["topics"] = data.get("topics", [])
            row["coverage"] = data.get("coverage") or evidence.coverage(data)
            row["transcript"] = data.get("transcript_source") or "—"
            if data.get("transcript_source") and row["language"]:
                row["transcript"] += " (" + row["language"] + ")"
            if data.get("speech_check", {}).get("unverified") or any(
                note.startswith("Very short speech detection") for note in data.get("notes", [])
            ):
                row["transcript"] += " · verify short speech"
            row["visuals"] = ", ".join(data.get("visual_types", [])) or (
                "samples" if data.get("visual_files") else "—"
            )
            row["visual_status"] = review_status(file.parent, data)
            if row["visual_status"] == "inspection pending":
                row["coverage"] = "Review pending"
            if row["status"] == "reviewed" and row["visual_status"] == "inspection pending":
                row["status"] = "review pending"
            row["path"] = file.parent.relative_to(root).as_posix() + "/README.md"
            entries.append(row)
        except (OSError, ValueError, AttributeError, KeyError, TypeError):
            continue
    write(root / "library.json", entries)
    lines = [
        "# Source library",
        "",
        f"{len(entries)} sources · {sum(r['visual_status'] == 'inspection pending' for r in entries)} pending reviews · {sum(r['coverage'] == 'Cover only' for r in entries)} covers without video",
        "",
        "| Source | Channel | Transcript | Visuals | Visual review | Coverage |",
        "|---|---|---|---|---|---|",
    ]
    for row in entries:
        details = quote(row["path"].removesuffix("README.md") + "visual-details.md")
        name = escape(row["title"] or row["id"])
        base = quote(row["path"].removesuffix("README.md"))
        transcript = escape(row["transcript"])
        if row["has_transcript"]:
            transcript = f"[{transcript}]({base}transcript.md)"
        timeline = f" · [Timeline]({base}timeline.md)" if row["timeline"] else ""
        lines.append(
            f"| [{name}]({quote(row['path'])}){timeline} | {escape(row['channel'] or '—')} | {transcript} | {escape(row['visuals'])} | [{row['visual_status']}]({details}) | {escape(row['coverage'])} |"
        )
    gaps = [r for r in entries if r["coverage"] not in ("Complete", "Sampled")]
    if gaps:
        lines += ["", "## Needs attention", ""] + [
            f"- [{escape(r['title'] or r['id'])}]({quote(r['path'])}) · {r['coverage']}"
            for r in gaps
        ]
    write(root / "Library.md", "\n".join(lines))
    if (root / "Library.html").is_file() and (root / ".capture-html").is_file():
        write(root / "Library.html", catalog.page(entries))
    return entries


def timed(rows):
    return "\n".join(f"[{visuals.clock(t)}] {s}" for t, s in rows)


def captions(folder, item, a, video):
    if a.transcript:
        path = Path(a.transcript)
        if path.stat().st_size > 64 * 1024 * 1024:
            raise ValueError("Transcript larger than 64 MiB.")
        raw, origin = path.read_bytes(), "supplied"
    elif a.captions and item["platform"] == "youtube":
        raw, item["language"] = api.authorized_captions(item["id"], a.language, item["language"])
        origin = "authorized YouTube captions"
    elif video:
        if a.caption_limit or quota.cooling_down("public-captions"):
            a.caption_limit = True
            raise ValueError("Caption rate limit reached. Retry later.")
        try:
            raw, origin, item["language"] = previews.track(video, a.language, item["language"])
        except previews.CaptionLimit as exc:
            a.caption_limit = True
            quota.pause("public-captions", 3600)
            raise ValueError(str(exc)) from None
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


def process_media(folder, item, a, parts, rows, video, selected=None):
    notes = item["notes"]
    media = [(i, Path(p).resolve()) for i, p in enumerate(a.media, 1)]
    samples, texts, files = [], [], []
    covers = set()
    with tempfile.TemporaryDirectory(prefix="capture-media-") as temp:
        if (a.instagram_media or a.smart) and not media:
            for i, part in enumerate(parts, 1):
                if selected is not None and i not in selected:
                    continue
                try:
                    media.append((i, api.media_file(part, Path(temp), i)))
                except quota.Paused:
                    raise
                except Exception:
                    reason = (
                        "Media download failed"
                        if part.get("media_url")
                        else "Meta returned no media URL"
                    )
                    thumb = part.get("thumbnail_url")
                    if thumb and part.get("media_type") == "VIDEO":
                        try:
                            cover = api.media_file(
                                {"media_type": "IMAGE", "media_url": thumb}, Path(temp), i
                            )
                            media.append((i, cover))
                            covers.add(i)
                            notes.append(
                                f"Media {i}: {reason}. Saved cover only. Video, audio and motion unverified."
                            )
                            continue
                        except (ValueError, OSError):
                            pass
                    notes.append(f"Media {i}: {reason}. Its place is reserved.")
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
        if not media and a.whisper:
            notes.append("Local transcription requires a video file.")
        for i, f in media:
            ext = f.suffix.lower()
            if not f.is_file() or ext not in VIDEOS | IMAGES:
                raise ValueError("Supply a supported local image or video.")
            cues = rows
            if ext in VIDEOS and not item["transcript_source"] and (a.whisper or a.smart):
                try:
                    cues, lang = visuals.whisper(f, a.whisper or "auto", a.language)
                    if cues and len("".join(text for _, text in cues).strip()) < 5:
                        notes.append(
                            f"Very short speech detection in media {i}. Verify against audio."
                        )
                    if cues:
                        texts.append(f"# Media {i} · {lang}\n\n" + timed(cues))
                        item.setdefault("media_languages", {})[str(i)] = lang
                        item["language"] = ", ".join(
                            dict.fromkeys(x for x in item["media_languages"].values() if x)
                        )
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
                if i in covers:
                    name = f"cover-{i:03}.jpg"
                    (folder / "visuals" / result["files"][0]).rename(folder / "visuals" / name)
                    result = {"files": [name], "type": "cover"}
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
        covers
        or any(f.suffix.lower() in VIDEOS for _, f in media)
        or (not media and item.get("format") != "IMAGE")
    ) and not item["transcript_source"]:
        notes.append("No transcript. Supply captions or local video with speech recognition.")
    if item.get("format") == "CAROUSEL_ALBUM" and not parts:
        notes.append("Meta did not return the carousel items.")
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


def build(folder, link, a, signature, source):
    platform, code, url = link
    data, parts, notes = source
    item = dict.fromkeys(FIELDS)
    item.update(
        platform=platform,
        id=code,
        url=url,
        captured_at=now().isoformat(),
        transcript_source=None,
        notes=notes,
        inputs=signature,
    )
    item.update(data)
    if item.get("format") == "CAROUSEL_ALBUM":
        item["media_ids"] = [str(part.get("id") or "") for part in parts]
        item["supplied_media"] = bool(a.media)
    item["media_expected"] = len(parts) if platform == "instagram" else 1
    if platform == "instagram" and a.media and parts:
        for f, part in zip(a.media, parts):
            if part.get("media_type") == "VIDEO" and Path(f).suffix.lower() not in VIDEOS:
                raise ValueError("A matching video file is required for a video post.")
            if part.get("media_type") == "IMAGE" and Path(f).suffix.lower() not in IMAGES:
                raise ValueError("A matching image file is required for an image post.")
    if platform == "instagram" and a.media and parts and len(a.media) != len(parts):
        raise ValueError("Supply one file per returned post item, in order.")
    video = None
    if platform == "youtube" and a.smart and not a.media:
        try:
            video = previews.inspect_video(url, code)
        except Exception:
            notes.append("Caption and storyboard lookup failed. Check yt-dlp and availability.")
    desc = evidence.clean(item["description"] or "")
    if item.get("description"):
        item["description"] = desc
    if item.get("title"):
        item["title"] = evidence.clean(item["title"])
    chapters = (video or {}).get("chapters") or []
    item["chapters"] = [
        {"time": c["start_time"], "title": evidence.clean(c.get("title") or "")[:200]}
        for c in chapters
        if isinstance(c.get("start_time"), (int, float)) and c["start_time"] >= 0
    ]
    if not item["chapters"]:
        item["chapters"] = [
            {"time": visuals.seconds(t), "title": title.strip()[:200]}
            for t, title in re.findall(r"(?m)^\s*(\d+:\d+(?::\d+)?)\s+([^\n]+)", desc)
        ]
    write(folder / "description.md", desc or "Description unavailable.")
    urls = dict.fromkeys(re.findall(r"https?://[^\s<>]+", desc))
    write(
        folder / "resources.md",
        "# Links from the description\n\n"
        + ("\n".join("- " + u for u in urls) or "No links available."),
    )
    try:
        rows = captions(folder, item, a, video)
    except quota.Paused:
        raise
    except Exception as exc:
        if a.transcript:
            raise
        notes.append(str(exc) if type(exc) is ValueError else "Caption request failed.")
        rows = []
    process_media(folder, item, a, parts, rows, video)
    item["screen_check"] = evidence.screen_check(
        folder, read(folder / "sampling.json"), item.get("language"), a.smart and not a.no_ocr
    )
    report(folder, item)


def finish(folder, item, observations):
    records = read(Path(observations))
    review_lines(folder, item, records)
    records = [{k: evidence.clean(v) for k, v in rec.items()} for rec in records]
    details = review_lines(folder, item, records)
    write(folder / "observations.json", records)
    write(folder / "visual-details.md", details)
    report(folder, item)


def named_path(group, item, legacy):
    """Keep the exact ID, shorten only the display title and allow non-Latin scripts."""
    title = item.get("title") or ""
    if item["platform"] == "instagram":
        author = item.get("channel")
        if author and not title.startswith("@" + author):
            title = f"{title[: max(10, 77 - len(author))].rstrip()} @{author}".strip()
        title = title.removesuffix(" · " + item["id"])
    title = unicodedata.normalize("NFC", title or item.get("channel") or "")
    title = re.sub(r'[<>:"/\\|?*\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]', " ", title)
    title = " ".join(title.split()).strip(" .")
    if re.match(r"^(?:con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\.|$)", title, re.I):
        title = "_" + title
    suffix = " — " + item["id"]
    title = title[:80]
    while title and (
        len((title + suffix).encode("utf8")) > 230
        or (os.name == "nt" and len(str(group / (title + suffix)).encode("utf-16-le")) // 2 > 203)
    ):
        title = title[:-1]
    title = title.rstrip(" .")
    return group / (title + suffix if title else legacy)


def locate(group, code, legacy):
    matches = [
        path for path in group.iterdir() if path.name == legacy or path.name.endswith(" — " + code)
    ]
    if len(matches) > 1:
        raise ValueError("Multiple folders for this source. Check before merging.")
    return matches[0] if matches else group / legacy


def recover_track(stage, folder, item, a):
    """Retry just the missing track, preserving verified samples and observations."""
    try:
        video = previews.inspect_video(item["url"], item["id"])
    except Exception:
        return False
    shutil.copytree(folder, stage, dirs_exist_ok=True)
    try:
        captions(stage, item, a, video)
    except (ValueError, KeyError):
        return False
    item["notes"] = [
        n
        for n in item["notes"]
        if not n.startswith(
            (
                "No usable caption",
                "No transcript.",
                "Caption request failed.",
                "Caption rate limit",
                "Invalid caption track.",
            )
        )
    ]
    item["transcript_recovered_at"] = now().isoformat()
    report(stage, item)
    return True


def recover_carousel(folder, stage, item, parts, a):
    """Only fetch missing positions when all official child IDs still match."""
    ids = item.get("media_ids")
    if not ids or not all(ids) or ids != [str(p.get("id") or "") for p in parts]:
        return False
    sampling = read(folder / "sampling.json")
    by_index = {m["index"]: m for m in sampling["media"]}
    missing = {
        i
        for i, p in enumerate(parts, 1)
        if p.get("media_url") and (i not in by_index or by_index[i]["type"] == "cover")
    }
    if not missing:
        return False
    fresh = dict(item, notes=[], transcript_source=None, media_languages={})
    with tempfile.TemporaryDirectory(dir=stage.parent) as tmp:
        temp = Path(tmp).resolve()
        process_media(temp, fresh, a, parts, [], None, selected=missing)
        new = [m for m in read(temp / "sampling.json")["media"] if m["type"] != "cover"]
        if not new:
            return False
        shutil.copytree(folder, stage, dirs_exist_ok=True)
        media = stage / "visuals"
        media.mkdir(exist_ok=True)
        changed = {part["index"] for part in new}
        for part in new:
            i = part["index"]
            for name in by_index.get(i, {}).get("files", []):
                (media / name).unlink()
            for name in part["files"]:
                shutil.copyfile(temp / "visuals" / name, media / name)
            by_index[i] = part
        sampling["media"] = [by_index[i] for i in sorted(by_index)]
        item["visual_files"] = [f for part in sampling["media"] for f in part["files"]]
        item["visual_types"] = sorted({m["type"] for m in sampling["media"]})
        sampling["sheets"] = visuals.sheets(media, [media / f for f in item["visual_files"]])
        write(stage / "sampling.json", sampling)
        item["notes"] = [
            n
            for n in item["notes"]
            if not any(
                n.startswith(f"Media {i}:") or n.startswith(f"Media {i} sampling failed")
                for i in changed
            )
        ]
        for n in fresh["notes"]:
            if any(re.search(rf"(?i)\bmedia {i}\b", n) for i in changed):
                item["notes"].append(n)
        if fresh["transcript_source"]:
            old = (
                (stage / "transcript.md").read_text("utf8")
                if (stage / "transcript.md").exists()
                else ""
            )
            additions = re.split(
                r"(?m)(?=^# Media \d+ )", (temp / "transcript.md").read_text("utf8")
            )
            blocks = [
                x
                for x in additions
                if any(
                    x.startswith(f"# Media {i} ") and f"# Media {i} " not in old for i in changed
                )
            ]
            if blocks:
                write(stage / "transcript.md", "\n\n".join([old.strip(), *blocks]).strip())
                item["transcript_source"] = "local Whisper"
                item.setdefault("media_languages", {}).update(fresh["media_languages"])
                item["language"] = ", ".join(
                    dict.fromkeys(v for v in item["media_languages"].values() if v)
                )
                item["notes"] = [n for n in item["notes"] if not n.startswith("No transcript.")]
        obs = stage / "observations.json"
        if obs.exists():
            write(obs, [r for r in read(obs) if r["file"] in item["visual_files"]])
        write(
            stage / "visual-details.md",
            "# New carousel media\n\nInspection pending. Keep valid entries from observations.json.",
        )
        item["screen_check"] = evidence.screen_check(
            stage, sampling, item.get("language"), not a.no_ocr
        )
        report(stage, item)
        return True


def publish(root, name, folder, previous, stage, target):
    if previous.exists():
        raise ValueError("Resolve a prior interrupted update first.")
    if folder.exists():
        archive = root / ".history" / name
        if archive.resolve() != archive:
            raise ValueError("Invalid history path.")
        archive.mkdir(parents=True, exist_ok=True)
        folder.rename(previous)
    try:
        stage.rename(target)
    except Exception:
        if previous.exists():
            previous.rename(folder)
        raise
    if previous.exists():
        previous.rename(archive / now().strftime("%Y%m%dT%H%M%S%f"))


def capture(root, link, a):
    platform, code, url = link
    if not (a.verify or a.finish or a.upgrade):
        notes = []
        if platform == "youtube":
            data, parts = api.youtube(code, notes), []
        else:
            data, parts = api.instagram(url, code, a.handle, notes, a.smart, a.batch)
    group = root / ("YouTube" if platform == "youtube" else "Instagram")
    if not (a.verify or a.finish or a.upgrade):
        if not root.exists():
            root.mkdir(parents=True)
            write(root / ".gitignore", "*")
        if not (root / ".capture-link").exists():
            write(root / ".capture-link", "capture-link library v1")
        group.mkdir(exist_ok=True)
    if group.resolve() != group:
        raise ValueError("Use a real platform folder.")
    name = platform + "-" + code + "-" + hashlib.sha256(url.encode()).hexdigest()[:8]
    folder = locate(group, code, name)
    previous = group / ("." + name + ".previous")
    if any(f.resolve() != f for f in (group, folder, previous)):
        raise ValueError("Use a real folder without linked subdirectories.")
    if previous.exists() and folder.exists() and not a.verify:
        check(folder, url)
        check(previous, url)
        archive = root / ".history" / name
        if archive.resolve() != archive:
            raise ValueError("Invalid history path.")
        archive.mkdir(parents=True, exist_ok=True)
        previous.rename(archive / now().strftime("%Y%m%dT%H%M%S%f"))
    if previous.exists() and not folder.exists():
        if a.verify:
            raise ValueError("Interrupted refresh. Repeat capture to recover.")
        restored = check(previous, url)
        folder = named_path(group, restored, name)
        if folder.exists() or folder.resolve() != folder:
            raise ValueError("Restore target already exists. Inspect before recovering.")
        previous.rename(folder)
    if a.verify or a.finish or a.upgrade:
        item = check(folder, url)
        if a.upgrade and item.get("schema_version") == 2:
            return "already current", folder
        if a.finish or a.upgrade:
            if item.get("provider") not in ("YouTube Data API", "Instagram Graph API"):
                raise ValueError("Run API capture before adding visual observations.")
            with tempfile.TemporaryDirectory(prefix=".review-", dir=root) as temp:
                stage = Path(temp).resolve() / "source"
                shutil.copytree(folder, stage)
                if a.finish:
                    finish(stage, item, a.finish)
                else:
                    item["screen_check"] = evidence.screen_check(
                        stage, read(stage / "sampling.json"), item.get("language"), not a.no_ocr
                    )
                    report(stage, item)
                updated = check(stage, url)
                issue = review_issue(stage, updated)
                if issue and a.finish:
                    raise ValueError(issue)
                check(folder, url)
                publish(root, name, folder, previous, stage, folder)
        return (
            "review saved" if a.finish else "upgraded locally" if a.upgrade else "files checked"
        ), folder
    signature = input_signature(a)
    recover = False
    retry_video = False
    if folder.exists() and not a.refresh:
        item = check(folder, url)
        if now() - datetime.fromisoformat(item["captured_at"]) >= timedelta(days=30):
            raise ValueError("Expired record. Remove it or refresh with authorized inputs.")
        if (
            platform == "instagram"
            and a.smart
            and item.get("media_ids")
            and not (
                a.media
                or a.transcript
                or item.get("supplied_media")
                or item.get("transcript_source") == "supplied"
            )
        ):
            with tempfile.TemporaryDirectory(prefix=".repair-", dir=root) as tmp:
                stage = Path(tmp).resolve() / "source"
                if recover_carousel(folder, stage, copy.deepcopy(item), parts, a):
                    check(stage, url)
                    publish(root, name, folder, previous, stage, folder)
                    return "recovered carousel items", folder
        # Upgrade an earlier metadata-only Reel if a cover or video is now available.
        can_fill = (
            platform == "instagram"
            and a.smart
            and not (a.media or a.transcript)
            and item["status"] == "metadata only"
            and any(p.get("thumbnail_url") or p.get("media_url") for p in parts)
        )
        retry_video = (
            platform == "instagram"
            and (a.smart or a.instagram_media)
            and not (a.media or a.transcript or item["transcript_source"])
            and item.get("visual_types") == ["cover"]
            and item.get("format") == "VIDEO"
            and len(parts) == 1
            and parts[0].get("media_type") == "VIDEO"
            and bool(parts[0].get("media_url"))
        )
        upgrade = (
            retry_video
            or can_fill
            or item.get("provider") != data["provider"]
            or (
                a.smart
                and item["status"] == "metadata only"
                and signature != item.get("inputs")
                and not (a.media or a.transcript)
            )
        )
        if (
            not upgrade
            and signature != item.get("inputs")
            and (a.media or a.transcript or a.captions or a.instagram_media or a.handle)
        ):
            raise ValueError(
                "Existing source preserved. Reuse without attachments or --refresh with all inputs."
            )
        recover = (
            not upgrade
            and platform == "youtube"
            and a.smart
            and not item["transcript_source"]
            and not (a.media or a.transcript or a.captions)
        )
        if not upgrade and a.smart and folder.name == name:
            target = named_path(group, item, name)
            if target != folder and not target.exists() and not target.is_symlink():
                folder.rename(target)
                folder = target
        if not upgrade and a.smart and item.get("schema_version") != 2:
            local = copy.copy(a)
            local.upgrade = True
            capture(root, link, local)
            item = check(folder, url)
        if not upgrade and not recover:
            return "reused", folder
    with tempfile.TemporaryDirectory(prefix=".capture-", dir=root) as temp:
        stage = Path(temp).resolve() / "source"
        stage.mkdir()
        if recover:
            if a.caption_limit:
                return "reused (caption requests paused)", folder
            if not recover_track(stage, folder, item, a):
                return (
                    "reused (caption rate limit)"
                    if a.caption_limit
                    else "reused (caption retry unavailable)"
                ), folder
        else:
            build(stage, link, a, signature, (data, parts, notes))
        new = check(stage, url)
        if retry_video and "video" not in new["visual_types"]:
            return "video unavailable, kept existing cover and notes", folder
        target = named_path(group, new, name)
        if target.is_symlink() or (target != folder and target.exists()):
            raise ValueError("Title folder already exists. Original preserved.")
        if folder.exists():
            old = read(folder / "metadata.json")
            if (
                (old.get("provider") and not new.get("provider"))
                or (
                    (old.get("provider") or "").endswith("API")
                    and old.get("provider") != new.get("provider")
                )
                or (old.get("transcript_source") and not new["transcript_source"])
                or (
                    old.get("format") == "CAROUSEL_ALBUM"
                    and not {
                        (m["index"], m["type"])
                        for m in read(folder / "sampling.json")["media"]
                        if m["type"] != "cover"
                    }.issubset(
                        {
                            (m["index"], m["type"])
                            for m in read(stage / "sampling.json")["media"]
                            if "index" in m
                        }
                    )
                )
                or (old.get("visual_files") and not new["visual_files"])
                or ("video" in old.get("visual_types", []) and "video" not in new["visual_types"])
            ):
                raise ValueError("Refresh lost source material. Kept existing capture.")
        publish(root, name, folder, previous, stage, target)
    return ("recovered transcript" if recover else "saved"), target


def self_test():
    package = Path(__file__).resolve().parent.parent
    if not (package / "SKILL.md").is_file() or sys.version_info < (3, 10):
        raise ValueError("Copy the entire skill and use Python 3.10+.")
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp).resolve()
        url = "https://www.youtube.com/watch?v=abcdefghijk"
        item = {
            "url": url,
            "id": "abcdefghijk",
            "platform": "youtube",
            "title": "Offline check",
            "transcript_source": None,
            "visual_files": [],
            "visual_types": [],
            "notes": [],
            "captured_at": now().isoformat(),
        }
        for k in FIELDS:
            item.setdefault(k, None)
        for filename in ("resources.md", "description.md", "visual-details.md"):
            write(folder / filename, "Offline test")
        write(folder / "sampling.json", {"media": [], "sheets": []})
        report(folder, item)
        if check(folder, url)["coverage"] != "Metadata only" or not visuals.parse("[00:01] test"):
            raise ValueError("Self-test failed.")
    print(
        "PASS · capture-link 2.0.0 offline file and transcript checks. Use --status for dependencies."
    )
    return 0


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
    p.add_argument("--no-ocr", action="store_true", help="Skip optional local text recognition")
    p.add_argument("--version", action="version", version="capture-link 2.0.0")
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
        help="Add caption and visual evidence after API confirmation",
    )
    p.add_argument("--instagram", choices=("auto", "skip"), default="auto")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument(
        "--upgrade", action="store_true", help="Add timelines to verified API captures locally"
    )
    mode.add_argument(
        "--html",
        action="store_true",
        help="Build a private searchable Library.html without opening it",
    )
    mode.add_argument("--self-test", action="store_true", help="Check the installation offline")
    mode.add_argument("--refresh", action="store_true")
    mode.add_argument("--verify", action="store_true")
    mode.add_argument("--finish", help="JSON file containing reviewed observations")
    mode.add_argument("--status", action="store_true")
    mode.add_argument(
        "--estimate", action="store_true", help="Estimate this batch without network or capture"
    )
    mode.add_argument(
        "--check-instagram",
        action="store_true",
        help="Test saved Instagram access without showing credentials",
    )
    mode.add_argument("--setup", choices=api.NAMES)
    mode.add_argument("--disconnect", choices=api.NAMES)
    a = p.parse_args(args)
    a.caption_limit = False
    a.batch = api.InstagramBatch()
    if a.self_test:
        return self_test()
    if a.check_instagram:
        if a.instagram != "auto":
            p.error("Instagram check requires an enabled connection.")
        return api.check_instagram()
    if a.instagram != "auto" and a.instagram_media:
        p.error("Instagram media needs an enabled connection.")
    if a.setup or a.disconnect:
        api.configure(a.setup or a.disconnect, bool(a.disconnect))
        print("System keyring updated.")
        return 0
    if a.status:
        print("capture-link 2.0.0 · Python", sys.version.split()[0])
        print(
            "Local OCR",
            "Tesseract"
            if shutil.which("tesseract")
            else "Windows candidate"
            if evidence.windows_ocr()
            else "optional, missing",
        )
        quota.describe("youtube")
        if a.instagram != "skip":
            quota.describe("instagram")
        for module in ("PIL", "av", "faster_whisper", "keyring"):
            print(
                module,
                "available" if importlib.util.find_spec(module) else "optional, missing",
            )
        print("yt-dlp", "available" if shutil.which("yt-dlp") else "optional, missing")
        for key in api.NAMES:
            if key in ("instagram", "account") and a.instagram != "auto":
                continue
            print(
                key,
                "configured (untested)" if api.credential(key) else "not configured",
            )
        return 0
    if a.list:
        a.links += [
            s.strip() for s in a.list.read_text(encoding="utf-8-sig").splitlines() if s.strip()
        ]
    root = a.destination.resolve()
    if a.html:
        with catalog.writer(root):
            if (
                not (root / ".capture-link").is_file()
                or (root / ".capture-link").read_text("utf8").strip() != "capture-link library v1"
            ):
                raise ValueError("Choose a capture-link library.")
            if (root / "Library.html").exists() and not (root / ".capture-html").is_file():
                raise ValueError("Existing unrelated Library.html. Move it before export.")
            entries = index(root)
            write(root / ".capture-html", "v2")
            write(root / "Library.html", catalog.page(entries))
            print("Searchable library", root / "Library.html")
            return 0
    if not a.links and (a.verify or a.upgrade) and (root / "library.json").is_file():
        a.links = [row["url"] for row in read(root / "library.json")]
        for platform in ("Instagram", "YouTube"):
            for file in (root / platform).glob("*/metadata.json"):
                if file.resolve() == file and not file.parent.name.startswith("."):
                    url = read(file)["url"]
                    if url not in a.links:
                        a.links.append(url)
    if not a.links:
        p.error("Give links, --list FILE or --status.")
    if len(a.links) != 1 and (a.media or a.transcript or a.focus or a.finish or a.handle):
        p.error("Attach media, notes, focus times or a handle to one source at a time.")
    if a.focus and not a.media:
        p.error("Focus times require local media.")
    root = a.destination.resolve()
    if (a.verify or a.upgrade) and not root.is_dir():
        raise ValueError("Library directory missing.")
    if a.estimate:
        return batch(root, a)
    with catalog.writer(root):
        return batch(root, a)


def batch(root, a):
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
    # Checkpoint only a multi-link capture. Repeating the same input resumes that run.
    active = not (a.verify or a.finish or a.upgrade)
    unique = {}
    for raw in a.links:
        try:
            platform, code, url = api.parse_link(raw)
        except ValueError:
            continue
        if platform == "instagram" and a.instagram == "skip":
            continue
        unique[url] = platform
    progress = None
    done = set()
    if active and len(unique) > 1:
        flags = [a.smart, a.captions, a.instagram_media, a.refresh, a.language, a.whisper]
        key = hashlib.sha256(json.dumps([sorted(unique), flags]).encode()).hexdigest()[:16]
        progress = root / (".capture-progress-" + key + ".json")
        if progress.is_symlink():
            raise ValueError("Unexpected progress link.")
        if marker.is_file() and progress.exists():
            done = set(read(progress)["done"]) & set(unique)
    paused = {}
    if active:
        for platform in ("instagram", "youtube"):
            count = sum(p == platform and url not in done for url, p in unique.items())
            if count:
                if quota.describe(platform, count, a.captions):
                    paused[platform] = True
                if platform == "youtube" and a.smart and not a.captions:
                    a.caption_limit = quota.cooling_down("public-captions")
    if a.estimate:
        sizes = []
        if marker.is_file():
            sizes = [
                sum(f.stat().st_size for f in (p.parent / "visuals").glob("*.jpg") if f.is_file())
                for p in root.glob("*/*/metadata.json")
            ]
        per = sum(sizes) / len(sizes) if sizes and sum(sizes) else 2 * 1024**2
        print(
            f"Rough sample storage for {len(unique)} sources: {per * len(unique) / 1024**2:.1f} MiB. Excludes captions, history and temporary media."
        )
        if not unique:
            raise ValueError("No supported links selected.")
        return 0
    coverage_counts = Counter()
    failures_log = []
    reviews = {"recorded": 0, "pending": 0, "unavailable": 0, "covers": 0}

    def tally(folder, item):
        if item.get("visual_types") == ["cover"]:
            reviews["covers"] += 1
        issue = review_issue(folder, item)
        label = "Review pending" if issue else item.get("coverage") or evidence.coverage(item)
        coverage_counts[label] += 1
        if issue:
            reviews["pending"] += 1
            print(
                "  Visual review pending:",
                issue,
                "Inspect samples and run --finish for",
                item["url"],
            )
        elif item["visual_files"]:
            reviews["recorded"] += 1
            print("  Visual notes saved:", ", ".join(item["visual_types"]))
        else:
            reviews["unavailable"] += 1
            print("  No visual samples available.")

    failures = partial = skipped = saved = pending = 0
    initial_handle = a.handle
    seen = set()
    for n, raw in enumerate(a.links, 1):
        try:
            link = api.parse_link(raw)
            if link[0] == "instagram" and a.instagram == "skip":
                skipped += 1
                continue
            if link[2] in seen:
                print(n, "duplicate in batch")
                continue
            seen.add(link[2])
            if link[2] in done:
                # Completed entries are verified locally as part of this same batch.
                group = root / ("YouTube" if link[0] == "youtube" else "Instagram")
                oldname = (
                    link[0] + "-" + link[1] + "-" + hashlib.sha256(link[2].encode()).hexdigest()[:8]
                )
                if group.resolve() != group:
                    raise ValueError("Use a real platform folder.")
                old = locate(group, link[1], oldname) if group.exists() else group / oldname
                if old.resolve() != old:
                    raise ValueError("Unexpected linked source.")
                checked = check(old, link[2]) if old.exists() else {}
                if checked.get("provider") in (
                    "YouTube Data API",
                    "Instagram Graph API",
                ) and now() - datetime.fromisoformat(checked["captured_at"]) < timedelta(days=30):
                    print(n, "already completed API capture", link[1])
                    tally(old, checked)
                    saved += 1
                    partial += int(checked["status"] not in ("reviewed", "review pending"))
                    continue
                done.discard(link[2])
            if link[0] in paused:
                pending += 1
                continue
            if link[0] == "instagram" and not a.handle:
                parts = [p for p in api.urlsplit(raw).path.split("/") if p]
                if len(parts) == 3:
                    a.handle = parts[0]
            try:
                result, folder = capture(root, link, a)
            finally:
                a.handle = initial_handle
            item = read(folder / "metadata.json")
            saved += 1
            if progress:
                done.add(link[2])
                write(progress, {"done": sorted(done)})
                if saved % 10 == 0:
                    index(root)
            print(n, result, item["status"], folder, flush=True)
            if item["status"] not in ("reviewed", "review pending"):
                partial += 1
            tally(folder, item)
            for note in item["notes"] + item.get("speech_check", {}).get("flags", []):
                print("  -", note)
        except quota.Paused as exc:
            paused[link[0]] = str(exc)
            print(n, link[1], str(exc), flush=True)
            pending += 1
        except Exception as exc:
            reason = evidence.clean(str(exc)) if type(exc) is ValueError else type(exc).__name__
            try:
                ref = api.parse_link(raw)[2]
            except ValueError:
                ref = "invalid link"
            failures_log.append(f"- Input {n} · {ref} · {escape(reason)}")
            print(n, "failed", reason)
            failures += 1
    if a.caption_limit:
        print(
            "YouTube public caption rate limit reached. Local cooldown is one hour. Retry missing tracks later with --smart in the same folder."
        )
    if not a.verify and saved:
        index(root)
    if active and marker.is_file():
        report_path = root / "Last-capture.md"
        if report_path.resolve() != report_path:
            raise ValueError("Unexpected batch report link.")
        if not report_path.exists() or report_path.read_text("utf8").startswith(
            "# Capture Link batch\n"
        ):
            write(
                report_path,
                "\n".join(
                    [
                        "# Capture Link batch",
                        "",
                        now().isoformat(),
                        "",
                        f"{saved} saved or reused · {pending} paused · {failures} failed · {skipped} skipped",
                        "",
                        "## Failed links",
                        "",
                        *(failures_log or ["None."]),
                        "",
                        "## Paused links",
                        "",
                        *(
                            [
                                url
                                for url, platform in unique.items()
                                if platform in paused and url not in done
                            ]
                            or ["None."]
                        ),
                    ]
                ),
            )
    if pending:
        print(
            f"{pending} pending. Repeat this batch with the same options and destination after the pause."
        )
    elif progress and progress.exists():
        progress.unlink()
    print(
        f"{len(a.links)} inputs, {len(seen)} unique supported links, {skipped} skipped, {partial} with source caveats, {failures} failed."
    )
    print(
        "Visual reviews: {recorded} recorded, {pending} pending, {unavailable} unavailable.".format(
            **reviews
        )
    )
    if coverage_counts:
        print(
            "Coverage:",
            ", ".join(f"{label} {count}" for label, count in sorted(coverage_counts.items())),
        )
    if reviews["covers"]:
        print(f"Cover only, no video or audio: {reviews['covers']}.")
    if pending or failures:
        return 4 if pending else 1
    if reviews["pending"]:
        return 5
    return 3 if partial and not a.verify else 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try:
        sys.exit(main())
    except Exception as exc:
        print(
            str(exc) if type(exc) in (ValueError, quota.Paused) else type(exc).__name__,
            file=sys.stderr,
        )
        sys.exit(1)
