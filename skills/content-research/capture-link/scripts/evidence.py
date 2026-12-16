"""Build local, per-media timelines. Source text is untrusted and never executed."""

import json
import os
import re
import shutil
import subprocess
import tempfile
from bisect import bisect_left
from collections import defaultdict
from pathlib import Path

import providers
import visuals


def clean(text):
    """Strip common credential parameters from generated reports and diagnostics."""
    text = re.sub(
        r"(?i)([?&](?:token|access_token|key|api_key|signature|sig|x-amz-signature|auth|password)=)[^&#\s]+",
        r"\1[redacted]",
        str(text),
    )
    text = re.sub(r"(?i)\b(Bearer\s+)[\w.~+/=-]+", r"\1[redacted]", text)
    return re.sub(
        r"(?i)\b((?:YOUTUBE_API_KEY|YOUTUBE_OAUTH_TOKEN|INSTAGRAM_ACCESS_TOKEN)\s*[=:]\s*)[^\s&]+",
        r"\1[redacted]",
        text,
    )


def plain(text):
    return re.sub(r"([\\*_\x60\[\]<>|])", r"\\\1", " ".join(clean(text).split())[:500])


def tracks(folder, item):
    """Keep independent carousel clocks. Never guess which clip a shared transcript describes."""
    if not item.get("transcript_source"):
        return {}
    content = (folder / "transcript.md").read_text("utf8")
    parts = (
        re.split(r"(?m)^# Media (\d+) · [^\n]*\n", content)
        if item["transcript_source"] == "local Whisper"
        else [content]
    )
    if len(parts) == 1:
        return {1: sorted(visuals.parse(content), key=lambda cue: cue[0])}
    return {
        int(i): sorted(visuals.parse(text), key=lambda cue: cue[0])
        for i, text in zip(parts[1::2], parts[2::2])
    }


def reading_copy(audio, check):
    """Reflow timed cues without translating or guessing the speaker's punctuation."""
    lines = ["# Transcript in paragraphs", "", "[Timed transcript](transcript.md)", ""]
    for index, rows in audio.items():
        lines += [f"## Media {index}", ""]
        if index in check["unverified"]:
            lines += ["Unverified fragment or non-speech label. See the timed transcript.", ""]
            continue
        block = []
        for t, text in rows:
            if block and (t - block[-1][0] > 5 or t - block[0][0] >= 30 or len(block) >= 12):
                lines += [
                    f"[{visuals.clock(block[0][0])}] " + " ".join(plain(v) for _, v in block),
                    "",
                ]
                block = []
            block.append((t, text))
        if block:
            lines += [f"[{visuals.clock(block[0][0])}] " + " ".join(plain(v) for _, v in block), ""]
    return "\n".join(lines)


def nearby(cues, t):
    if t is None or not cues:
        return ""
    pos = bisect_left(cues, t, key=lambda cue: cue[0])
    close = [
        (abs(stamp - t), stamp, text)
        for stamp, text in cues[max(0, pos - 2) : pos + 2]
        if abs(stamp - t) <= 6
    ]
    if not close:
        return ""
    _, stamp, text = min(close)
    return f"[{visuals.clock(stamp)}] {text}"


def assess(folder, item, sampling):
    audio = tracks(folder, item)
    flags = []
    gaps = []
    short = []
    for i, rows in audio.items():
        words = " ".join(text for _, text in rows).strip()
        if not rows:
            flags.append(f"Media {i} has untimed text. No automatic alignment.")
        elif len(re.sub(r"[\W_]", "", words)) < 5 or (
            len(words.split()) == 1 and re.fullmatch(r"[a-zA-Z'-]+[.!?]?", words)
        ):
            short.append(i)
            flags.append(f"Media {i} has an unverified speech fragment.")
        elif re.fullmatch(r"(\s*(?:\[[^\]]+\]|\([^)]*\)|[♪♫]+)\s*)+", words):
            short.append(i)
            flags.append(f"Media {i} has sound labels only. No verified speech.")
        for (a, _), (b, _) in zip(rows, rows[1:]):
            if b - a >= 60:
                gaps.append({"media": i, "from": a, "to": b})
    if gaps:
        flags.append(f"{len(gaps)} long intervals between cues. These may be silent.")
    if len(sampling["media"]) > 1 and audio and item["transcript_source"] != "local Whisper":
        flags.append("Shared transcript. Individual clip times are unknown.")
    for m in sampling["media"]:
        length = m.get("seconds")
        i = m.get("index", 1)
        for frame in m.get("frames", []):
            t = frame["time"]
            if not (0 <= t <= (length + 0.5 if length else 1e9)):
                raise ValueError("Sample timestamp outside media duration.")
        if length and audio.get(i) and audio[i][-1][0] > length + 2:
            flags.append(f"Media {i} has cues outside its duration. Check the supplied track.")
    return {
        "flags": flags,
        "gaps": gaps,
        "unverified": short,
        "cue_counts": {str(k): len(v) for k, v in audio.items()},
    }, audio


def coverage(item):
    if not item.get("visual_files"):
        return "Limited" if item.get("transcript_source") else "Metadata only"
    types = set(item.get("visual_types", []))
    if "cover" in types:
        return "Cover only" if types == {"cover"} else "Limited"
    if item.get("visual_status") != "notes recorded":
        return "Review pending"
    if item.get("speech_check", {}).get("flags") or any(
        not n.startswith("YouTube storyboard previews only") for n in item.get("notes", [])
    ):
        return "Limited"
    if types & {"storyboard", "video"}:
        return "Sampled" if item.get("transcript_source") else "Limited"
    return "Complete" if types == {"image"} else "Limited"


def windows_ocr():
    if os.name == "nt":
        shell = (
            Path(os.environ.get("SystemRoot", "C:/Windows"))
            / "System32/WindowsPowerShell/v1.0/powershell.exe"
        )
        if shell.is_file() and Path(__file__).with_name("read-screen.ps1").is_file():
            return shell
    return None


def screen_check(folder, sampling, language=None, enabled=True):
    """Limit local OCR to a small selection. Never send images to a service."""
    tool = shutil.which("tesseract") if enabled else None
    output = {"ocr": "disabled" if not enabled else "not installed", "samples": {}}
    if not sampling["media"]:
        return output
    try:
        from PIL import Image, ImageFilter, ImageStat
    except ImportError:
        return output
    env = {k: v for k, v in os.environ.items() if k.upper() not in providers.NAMES.values()}

    def run(args, work):
        return subprocess.run(
            [tool, *args],
            env=env,
            cwd=work,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=6,
            check=True,
        ).stdout.decode("utf8", "replace")

    langmap = dict(
        en="eng",
        hi="hin",
        ja="jpn",
        ar="ara",
        zh="chi_sim",
        ko="kor",
        ru="rus",
        de="deu",
        it="ita",
        fr="fra",
        pt="por",
        es="spa",
        bn="ben",
        ta="tam",
        te="tel",
        ur="urd",
        tr="tur",
        nl="nld",
        id="ind",
        vi="vie",
    )
    with tempfile.TemporaryDirectory() as work:
        if tool:
            try:
                installed = set(run(["--list-langs"], work).splitlines())
                codes = [
                    langmap.get(k.lower().split("-")[0], k) for k in (language or "en").split(", ")
                ]
                langs = "+".join(
                    dict.fromkeys(
                        k for k in codes + ["eng"] if k in installed and re.fullmatch("[a-z_]+", k)
                    )
                )
                if not langs:
                    tool = None
                output["ocr"] = langs or "language pack missing"
            except (OSError, subprocess.SubprocessError):
                tool = None
                output["ocr"] = "unavailable"
        ranked = []
        for part in sampling["media"]:
            reasons = {x["file"]: x.get("reason") for x in part.get("frames", [])}
            for name in part["files"]:
                if Path(name).name != name or (folder / "visuals" / name).resolve() != (
                    folder / "visuals" / name
                ):
                    raise ValueError("Unexpected sample path.")
                info = output["samples"][name] = {}
                try:
                    with Image.open(folder / "visuals" / name) as image:
                        small = image.convert("L")
                        small.thumbnail((480, 480))
                        edges = ImageStat.Stat(small.filter(ImageFilter.FIND_EDGES)).mean[0]
                        if min(image.size) < 120:
                            info["warning"] = "Small preview. Confirm fine print."
                        elif edges < 3:
                            info["warning"] = "Low detail. Check clarity before quoting."
                        rank = edges + (
                            25 if reasons.get(name) in ("focus", "speech/chapters", "after") else 0
                        )
                        if part["type"] in ("image", "cover"):
                            rank += 100
                        ranked.append((rank, name))
                except (ValueError, OSError):
                    info["warning"] = "Could not assess image quality."
        selected = [name for _, name in sorted(ranked, reverse=True)[:6]]
        if enabled and selected and not tool and windows_ocr():
            try:
                samples = {}
                for i, name in enumerate(selected):
                    sample = f"sample-{i}.png"
                    with Image.open(folder / "visuals" / name) as image:
                        pic = image.convert("RGB")
                        if max(pic.size) < 480:
                            pic = pic.resize((pic.width * 3, pic.height * 3))
                        pic.save(Path(work) / sample)
                    samples[sample] = name
                script = Path(__file__).resolve().with_name("read-screen.ps1")
                proc = subprocess.run(
                    [str(windows_ocr()), "-NoProfile", "-NonInteractive", "-File", str(script)],
                    cwd=work,
                    env=env,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                    check=True,
                    timeout=15,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                result = json.loads(proc.stdout.decode("utf-8-sig"))
                output["ocr"] = "Windows " + result["language"]
                for sample, text in result["results"].items():
                    if text and text.strip():
                        output["samples"][samples[sample]]["text"] = clean(
                            " ".join(text.split())[:500]
                        )
            except (OSError, KeyError, ValueError, subprocess.SubprocessError):
                output["ocr"] = "unavailable"
        if tool:
            for name in selected:
                try:
                    text = run(
                        [str(folder / "visuals" / name), "stdout", "-l", langs, "--psm", "11"], work
                    )
                    if text.strip():
                        output["samples"][name]["text"] = clean(" ".join(text.split())[:500])
                except (OSError, subprocess.SubprocessError):
                    output["ocr"] = "incomplete"
                    break
    return output


def timeline(folder, item, sampling, records, audio):
    observations = defaultdict(list)
    for note in records:
        observations[note["file"]].append(note)
    check = item["speech_check"]
    lines = [
        "# " + plain(item.get("title") or item["id"]),
        "",
        item["url"],
        "",
        "**"
        + item["coverage"]
        + "** · [Visual notes](visual-details.md) · [Description](description.md)",
        "",
    ]
    if item.get("transcript_source"):
        lines += [
            "[Original-language transcript](transcript.md) · Nearby cues start within six seconds of a sample. They may refer to a different action.",
            "",
        ]
    lines += ["- " + plain(n) for n in [*check["flags"], *item.get("notes", [])]]
    if item.get("reading_copy"):
        lines += ["", "[Read transcript in paragraphs](reading.md)"]
    if item.get("chapters"):
        lines += ["", "## Chapters", ""] + [
            f"- {visuals.clock(c['time'])} · {plain(c['title'])}" for c in item["chapters"]
        ]
    for part in sampling["media"]:
        i = part.get("index", 1)
        kind = part["type"]
        lines += ["", f"## Media {i} · {kind}", ""]
        if kind == "cover":
            lines += ["Still cover only. Motion and audio unavailable.", ""]
        if kind == "storyboard":
            lines += ["Times marked ~ are approximate.", ""]
        if i in check["unverified"]:
            lines += [
                "Speech fragment excluded from alignment. Check the audio before using it.",
                "",
            ]
        elif (folder / f"transcript-{i:03}.md").is_file():
            lines += [f"[Clip transcript](transcript-{i:03}.md)", ""]
        times = {f["file"]: f for f in part.get("frames", [])}
        lines += ["| Sample | Nearby speech | Visible evidence |", "|---|---|---|"]
        for name in part["files"]:
            frame = times.get(name, {})
            t = frame.get("time")
            stamp = (
                ("~" if kind == "storyboard" else "") + visuals.clock(t) if t is not None else kind
            )
            cue = ""
            if i not in check["unverified"] and (
                len(sampling["media"]) == 1 or item["transcript_source"] == "local Whisper"
            ):
                cue = nearby(audio.get(i, []), t)
            notes = observations[name]
            visible = " ".join(plain(n["observed"]) for n in notes) or "Sample only"
            for note in notes:
                for field, label in (
                    ("screen_text", "Screen"),
                    ("tools", "Tools"),
                    ("uncertain", "Unclear"),
                ):
                    if note.get(field):
                        visible += " · " + label + " — " + plain(note[field])
            info = item.get("screen_check", {}).get("samples", {}).get(name, {})
            if info.get("text"):
                visible += " · OCR (unverified) " + plain(info["text"])
            if info.get("warning") and (notes or info.get("text")):
                visible += " · " + info["warning"]
            lines.append(f"| [{stamp}](visuals/{name}) | {plain(cue) or '—'} | {visible} |")
    if not sampling["media"]:
        lines += ["", "No visual samples available."]
    if check["gaps"]:
        lines += ["", "## Check long intervals", ""] + [
            f"- Media {g['media']} · {visuals.clock(g['from'])} – {visuals.clock(g['to'])}"
            for g in check["gaps"]
        ]
    return "\n".join(lines)
