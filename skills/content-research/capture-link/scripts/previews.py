"""Optional public YouTube caption and storyboard reader. Never store temporary URLs."""

import io
import json
import math
import os
import re
import shutil
import subprocess
import tempfile
from urllib.parse import urlsplit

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


def track(data, language):
    lang = (language or data.get("language") or "").lower().split("-")[0]
    for key, label in (
        ("subtitles", "creator captions"),
        ("automatic_captions", "auto captions"),
    ):
        tracks = data.get(key) or {}
        choices = sorted(tracks, key=lambda k: (not k.endswith("-orig"), k))
        for name in choices:
            if name == "live_chat" or (lang and name.lower().split("-")[0] != lang):
                continue
            if not lang and key == "automatic_captions" and not name.endswith("-orig"):
                continue
            for entry in tracks[name]:
                url = entry.get("url", "")
                if entry.get("ext") == "vtt" and allowed(url, "youtube.com"):
                    try:
                        raw = providers.fetch(url, kind="vtt")
                        if visuals.parse(raw.decode("utf-8-sig")):
                            return raw, "YouTube " + label, name.removesuffix("-orig")
                    except ValueError:
                        break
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
    cues = [
        t
        for t, line in rows
        if re.search(
            r"\b(show|look|click|watch|demo|example|result|screen|before|after|step|compare)\b",
            line,
            re.I,
        )
    ]
    cues.extend(c["start_time"] for c in data.get("chapters") or [])
    targets = sorted({int(t / duration * count) for t in cues if 0 <= t < duration})
    targets = targets[:: max(1, math.ceil(len(targets) / 8))]
    # Limit network use even for multi-hour videos. Check silent changes within each sheet.
    overview = {round(i * (count - 1) / 9) for i in range(10)}
    pages = sorted({i // per for i in overview.union(targets)})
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
                "speech/chapters" if i in targets else "overview" if i in overview else "change"
            )
            if change < 4 and reason == "change":
                continue
            candidates.append(
                (
                    change + {"speech/chapters": 300, "overview": 60, "change": 0}[reason],
                    i,
                    tile,
                    reason,
                )
            )
        for _, i, tile, reason in sorted(candidates, reverse=True)[
            : max(3, min(10, 30 // len(pages)))
        ]:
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
