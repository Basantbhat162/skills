"""Selective local visual sampling. Contact sheets are for review, never proof of a full viewing."""

import html
import inspect
import math
import re
from functools import lru_cache

SHEET_SIZE = 12


ACTION = re.compile(
    r"\b(show|look|click|watch|demo|example|result|screen|before|after|step|compare|settings?|price|pricing|open|select|"
    r"mira|haz clic|ejemplo|antes|después|clique|exemple|avant|après|beispiel|klicken|veja|exemplo|pilih)\b"
    r"|देख|यहाँ|क्लिक|उदाहरण|पहले|बाद|点击|选择|画面|例如|結果|クリック|例えば|클릭|예시|اضغط|مثال|нажмите|пример",
    re.I,
)


def moments(rows):
    """Keep a language-independent path for speech onsets and long pauses."""
    actions = [t for t, line in rows if ACTION.search(line)]
    onsets = [t for i, (t, _) in enumerate(rows) if not i or t - rows[i - 1][0] > 4]
    return sorted(set(actions + onsets[:: max(1, math.ceil(len(onsets) / 8))]))


def clock(t):
    n = int(t)
    return f"{n // 3600:02}:{n // 60 % 60:02}:{n % 60:02}"


def seconds(value):
    total = 0
    for field in value.replace(",", ".").split(":"):
        total = total * 60 + float(field)
    if total < 0 or not math.isfinite(total):
        raise ValueError("Invalid time.")
    return total


def parse(text):
    """Keep original timing and remove overlapping lines from rolling captions."""
    rows = []
    past = {}
    rolling = "position:" in text[:500]
    current = None
    end = 0
    for line in text.replace("\r\n", "\n").splitlines() + [""]:
        cue = re.match(r"^\s*(\d+:\d+(?::\d+)?(?:[.,]\d+)?)\s*-->\s*([\d:.,]+)", line)
        if cue:
            current = seconds(cue[1])
            end = seconds(cue[2])
            if end <= current:
                raise ValueError("Invalid caption interval.")
            continue
        if not line:
            current = None
            continue
        if current is not None:
            clean = html.unescape(re.sub("<[^>]+>", "", line)).strip()
            if clean and current >= past.get(clean, -1) + (0.02 if rolling else 0):
                if (
                    rolling
                    and rows
                    and 0 < current - rows[-1][0] < 3
                    and clean.startswith(rows[-1][1] + " ")
                ):
                    rows[-1] = (rows[-1][0], clean)
                else:
                    rows.append((current, clean))
            past[clean] = end
        else:
            timed = re.match(r"^\[?(\d+:\d+(?::\d+)?(?:[.,]\d+)?)\]?\s+(.+)", line)
            if timed:
                rows.append((seconds(timed[1]), timed[2]))
    return rows


@lru_cache(maxsize=1)
def engine_for(model):
    from faster_whisper import WhisperModel

    for name in ("small", "base", "tiny") if model == "auto" else (model,):
        try:
            return WhisperModel(name, device="cpu", compute_type="int8", local_files_only=True)
        except (ValueError, OSError, RuntimeError):
            continue
    raise ValueError("No cached speech model.")


def whisper(source, model, language=None):
    import av
    import numpy as np

    # Decode directly, including on recent PyAV releases. Bound memory on long recordings.
    requested = language
    records, language = [], None

    options = {"vad_filter": True, "task": "transcribe"}
    if requested:
        options["language"] = requested.lower().split("-")[0]

    def transcribe(chunk, offset):
        nonlocal language
        segments, info = engine.transcribe(np.concatenate(chunk), **options)
        for segment in segments:
            if segment.text.strip():
                language = ", ".join(
                    dict.fromkeys(
                        ([x for x in (language or "").split(", ") if x] + [info.language])
                    )
                )
                records.append((offset + segment.start, segment.text.strip()))

    with av.open(str(source), options={"protocol_whitelist": "file,pipe"}) as container:
        if not container.streams.audio:
            return [], None
        engine = engine_for(model)
        if not requested and "multilingual" in inspect.signature(engine.transcribe).parameters:
            options["multilingual"] = True
        resampler = av.AudioResampler(format="flt", layout="mono", rate=16000)
        chunk, samples, offset = [], 0, 0.0
        for frame in container.decode(audio=0):
            for part in resampler.resample(frame):
                chunk.append(part.to_ndarray().flatten())
                samples += part.samples
            if samples >= 16000 * 300:
                transcribe(chunk, offset)
                offset += samples / 16000
                chunk, samples = [], 0
        chunk.extend(part.to_ndarray().flatten() for part in resampler.resample(None))
        if chunk:
            transcribe(chunk, offset)
    return records, language


def sheets(folder, paths):
    from PIL import Image, ImageDraw

    names = []
    for start in range(0, len(paths), SHEET_SIZE):
        sheet = Image.new("RGB", (960, 4 * 210), "#18212c")
        draw = ImageDraw.Draw(sheet)
        for slot, path in enumerate(paths[start : start + SHEET_SIZE]):
            x, y = slot % 3 * 320, slot // 3 * 210
            with Image.open(path) as im:
                im.thumbnail((316, 182))
                sheet.paste(im, (x + (320 - im.width) // 2, y + (182 - im.height) // 2))
            draw.text((x + 8, y + 185), path.stem, fill="white")
        sheet = sheet.crop((0, 0, 960, (slot // 3 + 1) * 210))
        name = f"sheet-{len(names) + 1:02}.jpg"
        sheet.save(folder / name, quality=86)
        names.append(name)
    return names


def sample(source, folder, rows, focus, index, chapters=""):
    from PIL import Image, ImageChops, ImageOps, ImageStat

    folder.mkdir(exist_ok=True)
    if source.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"):
        with Image.open(source) as raw:
            picture = ImageOps.exif_transpose(raw).convert("RGB")
            picture.thumbnail((2000, 2000))
            file = folder / f"slide-{index:03}.jpg"
            picture.save(file, quality=94)
        return {"files": [file.name], "type": "image"}

    import av

    with av.open(str(source), options={"protocol_whitelist": "file,pipe"}) as video:
        if not video.streams.video:
            raise ValueError("No visual stream.")
        stream = video.streams.video[0]
        duration = (
            float(stream.duration * stream.time_base)
            if stream.duration
            else (video.duration or 0) / av.time_base
        )
        if not duration or duration <= 0:
            raise ValueError("No reliable duration for sampling.")
        start = stream.start_time or 0
        # A broad independent pass catches changes without spoken cues. Cap the number of seeks.
        count = min(180, max(4, math.ceil(duration / (1 if duration <= 90 else 8))))
        grid = [i * duration / count for i in range(count)] + [max(0, duration - 0.5)]
        hints = moments(rows)
        hints += [seconds(t) for t in re.findall(r"(?m)^\s*(\d+:\d+(?::\d+)?)\b", chapters)]
        hints = sorted(set(t for t in hints if t < duration))
        hints = hints[:: max(1, math.ceil(len(hints) / 32))]
        anchors = set(grid[:: max(1, count // 10)] + [grid[-1]])
        if any(t >= duration for t in focus):
            raise ValueError("Focus timestamp is outside the video.")
        precise = {max(0, min(duration - 0.1, t + d)) for t in focus for d in (-1, 0, 1)}
        before = {t - 1.5 for t in hints if t > 1.5}
        after = {t + 1.5 for t in hints if t + 1.5 < duration}
        times = sorted(set(grid + hints) | precise | before | after)
        candidates, seen, previous, skipped = [], set(), None, 0
        base = float(stream.time_base)

        def read_at(t):
            video.seek(start + int(t / base), stream=stream, backward=True)
            for frame in video.decode(stream):
                if frame.pts is None:
                    continue
                actual = (frame.pts - start) * base
                if actual + 0.0005 >= t:
                    return actual, frame
            return None

        for t in times:
            try:
                found = read_at(t)
            except (OSError, ValueError):
                found = None
            if not found:
                skipped += 1
                continue
            actual, frame = found
            # Keep only a tiny signature while scoring. Fetch selected frames at higher resolution later.
            small = frame.reformat(width=64, height=36, format="rgb24").to_image()
            change = (
                255
                if previous is None
                else sum(ImageStat.Stat(ImageChops.difference(small, previous)).mean) / 3
            )
            previous = small
            tag = (
                "focus"
                if t in precise
                else "speech/chapters"
                if t in hints
                else "after"
                if t in after
                else "before"
                if t in before
                else "overview"
                if t in anchors
                else "change"
            )
            priority = {
                "focus": 1000,
                "speech/chapters": 60,
                "before": 34,
                "after": 45,
                "overview": 35,
                "change": 0,
            }[tag]
            if change < 3 and not priority:
                continue
            candidates.append((priority + change, actual, tag, small))
        budget = min(72, max(10, math.ceil(math.sqrt(duration) * 1.6))) + len(precise)
        # Leave more room for changing screens and densely demonstrated steps.
        changes = sum(score > 65 and tag != "focus" for score, _, tag, _ in candidates)
        budget = min(84 + len(precise), budget + min(12, changes // 3))
        chosen = []
        for _, t, tag, im in sorted(candidates, key=lambda x: -x[0]):
            if t in seen:
                continue
            if tag != "focus" and any(
                sum(ImageStat.Stat(ImageChops.difference(im, old)).mean) / 3 < 2
                for _, _, old in chosen
            ):
                continue
            chosen.append((t, tag, im))
            seen.add(t)
            if len(chosen) >= budget:
                break
        frames = []
        for t, tag, _ in sorted(chosen):
            result = read_at(t)
            if not result:
                skipped += 1
                continue
            actual, frame = result
            stamp = clock(actual).replace(":", "-") + f".{int(actual * 1000) % 1000:03}"
            name = f"{index:03}_{stamp}.jpg"
            im = frame.to_image()
            rotation = getattr(frame, "rotation", 0)
            if rotation:
                im = im.rotate(rotation, expand=True)
            im.thumbnail((1920, 1920))
            im.save(folder / name, quality=92)
            frames.append(dict(time=round(actual, 3), file=name, reason=tag))
        if not frames:
            raise ValueError("No video frames could be read.")
        return dict(
            type="video",
            seconds=round(duration, 3),
            probes=len(times),
            missed=skipped,
            frames=frames,
            files=[r["file"] for r in frames],
        )
