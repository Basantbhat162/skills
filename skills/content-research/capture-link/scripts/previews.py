"""Optional public YouTube caption and storyboard reader. Never store temporary URLs."""

import io
import json
import math
import os
import shutil
import subprocess
import tempfile
import time
from urllib.parse import parse_qs, urlsplit

import providers
import visuals


def inspect_video(url, vid):
    tool = shutil.which("yt-dlp")
    if not tool:
        raise ValueError("Install yt-dlp for public caption and storyboard lookup.")
    args = [
        tool,
        "--ignore-config",
        "--no-plugin-dirs",
        "--no-playlist",
        "--skip-download",
        "--no-cache-dir",
        "--retries",
        "0",
        "--extractor-retries",
        "0",
        "-J",
        url,
    ]
    env = {k: v for k, v in os.environ.items() if k.upper() not in providers.NAMES.values()}
    env["PYTHONIOENCODING"] = "utf-8"
    with tempfile.TemporaryDirectory() as work:
        result = subprocess.run(
            args,
            cwd=work,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            stdin=subprocess.DEVNULL,
            timeout=75,
            check=True,
        )
    data = json.loads(result.stdout)
    if data["id"] != vid or data.get("is_live"):
        raise ValueError("Missing or live video.")
    return data


def allowed(url, host):
    u = urlsplit(url)
    return (
        u.scheme == "https"
        and u.username is None
        and u.port in (443, None)
        and (u.hostname == host or (u.hostname or "").endswith("." + host))
    )


class CaptionLimit(ValueError):
    """Stop caption requests for this batch."""


def track(data, language=None, hint=None):
    """Only an explicit language is a constraint. A metadata hint can be wrong."""
    preferred = language or data.get("language") or hint or ""

    def normalize(tag):
        return tag.removesuffix("-orig").replace("_", "-").lower()

    preferred = normalize(preferred)
    choices = []
    for automatic, key in enumerate(("subtitles", "automatic_captions")):
        for name, entries in (data.get(key) or {}).items():
            tag = normalize(name)
            if name == "live_chat" or not tag:
                continue
            matches = tag.split("-")[0] == preferred.split("-")[0]
            if language and not matches:
                continue
            for entry in entries:
                url = entry.get("url", "")
                if entry.get("ext") != "vtt" or not allowed(url, "youtube.com"):
                    continue
                if "tlang" in parse_qs(urlsplit(url).query):
                    continue
                # Prefer source tracks over translated/dubbed variants if the label conflicts.
                original = name.endswith("-orig")
                tier = 0 if matches else 1 if original else 2 if not automatic else 3
                choices.append(((tier, automatic, tag != preferred, not original), name, url))
                break
    seen = set()
    for rank, name, url in sorted(choices, key=lambda row: row[0]):
        if url in seen or len(seen) >= 4:
            continue
        seen.add(url)
        for attempt in range(2):
            try:
                raw = providers.fetch(url, kind="vtt")
                if visuals.parse(raw.decode("utf-8-sig")):
                    label = "auto captions" if rank[1] else "creator captions"
                    return raw, "YouTube " + label, name.removesuffix("-orig")
            except ValueError as exc:
                if "HTTP 429" in str(exc):
                    raise CaptionLimit("Caption rate limit reached. Retry later.") from None
                if "HTTP 4" in str(exc):
                    break
            if not attempt:
                time.sleep(0.6)
    raise ValueError("No usable caption track.")


def storyboard(data, folder, rows):
    """Read a bounded set of tiles, with approximate timestamps from the preview grid."""
    from PIL import Image, ImageChops, ImageStat

    duration = float(data["duration"])
    boards = [
        f
        for f in data.get("formats", [])
        if f.get("protocol") == "mhtml"
        and f.get("fragments")
        and f.get("rows")
        and f.get("columns")
    ]
    board = max(boards, key=lambda f: f["width"])
    width, height = board["width"], board["height"]
    columns = board["columns"]
    per = board["rows"] * columns
    count = min(round(duration * board["fps"]), len(board["fragments"]) * per)
    if count <= 0 or duration <= 0 or width * height * per > 16000000:
        raise ValueError("Invalid preview grid.")
    cues = visuals.moments(rows)
    cues.extend(c["start_time"] for c in data.get("chapters") or [])
    targets = sorted({int(t / duration * count) for t in cues if 0 <= t < duration})
    targets = targets[:: max(1, math.ceil(len(targets) / 8))]
    # Limit network use even for multi-hour videos. Check silent changes within each sheet.
    overview = {round(i * (count - 1) / 9) for i in range(10)}
    pages = sorted({i // per for i in overview.union(targets)})
    previous_tiles = {i - 1 for i in targets if i}
    next_tiles = {i + 1 for i in targets if i + 1 < count}
    selected = []
    folder.mkdir(exist_ok=True)
    frames, previous, missed = [], None, 0
    for page in pages:
        url = board["fragments"][page]["url"]
        if not allowed(url, "ytimg.com"):
            missed += 1
            continue
        try:
            sheet = Image.open(io.BytesIO(providers.fetch(url, kind="image")))
            if sheet.width * sheet.height > 16000000:
                raise ValueError("Oversized sheet.")
            sheet = sheet.convert("RGB")
        except (ValueError, OSError):
            missed += 1
            continue
        candidates = []
        for slot in range(min(per, count - page * per)):
            i = page * per + slot
            x, y = slot % columns * width, slot // columns * height
            if x + width > sheet.width or y + height > sheet.height:
                continue
            tile = sheet.crop((x, y, x + width, y + height))
            small = tile.resize((32, 18))
            change = (
                255
                if previous is None
                else sum(ImageStat.Stat(ImageChops.difference(small, previous)).mean) / 3
            )
            previous = small
            reason = (
                "speech/chapters"
                if i in targets
                else "after"
                if i in next_tiles
                else "before"
                if i in previous_tiles
                else "overview"
                if i in overview
                else "change"
            )
            if change < 4 and reason == "change":
                continue
            candidates.append(
                (
                    change
                    + {
                        "speech/chapters": 300,
                        "after": 110,
                        "before": 90,
                        "overview": 60,
                        "change": 0,
                    }[reason],
                    i,
                    tile,
                    reason,
                )
            )
        keep = max(3, min(10, 30 // len(pages)))
        keep += min(3, sum(x[0] > 90 for x in candidates) // 4)
        kept = 0
        for _, i, tile, reason in sorted(candidates, reverse=True):
            if kept >= keep:
                break
            signature = tile.resize((32, 18))
            if len(selected) >= 2 and any(
                sum(ImageStat.Stat(ImageChops.difference(signature, old)).mean) / 3 < 2
                for old in selected
            ):
                continue
            selected.append(signature)
            kept += 1
            t = round(duration * i / count, 3)
            name = f"preview-{i:06}-{visuals.clock(t).replace(':', '-')}.jpg"
            tile.save(folder / name, quality=93)
            frames.append(dict(file=name, time=t, reason=reason))
    if not frames:
        raise ValueError("No preview tiles.")
    frames.sort(key=lambda f: f["time"])
    return dict(
        type="storyboard",
        approximate_times=True,
        seconds=duration,
        frames=frames,
        files=[f["file"] for f in frames],
        missed=missed,
    )
