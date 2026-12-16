# Visual review

The local sampler prepares evidence. The invoking agent interprets it. Review images only with a model and processing location the user permits. A cloud-based agent can receive any samples you open. For strictly local review use a local vision model or leave the sheets for the user.

1. Read the source question, `timeline.md`, transcript and `sampling.json`. Open every contact sheet. Inspect selected original samples to check small labels. Inspect all supplied slides in posted order. Check gaps and failed media. A slide number belongs to its original position.
2. Match demonstrations to speech. Check silent changes, overlays, names, prices, plots, before/after states, prompts like “click here” and what differs from the narration. Skip repeated talking heads. A sampled state cannot prove the exact click or timing between frames.
3. For a material detail still unclear, use the local file with `--focus 01:23.5`. Repeat for other important moments. The sampler probes one second either side. Use a separate temporary destination for exploratory passes. For a new final sample set, use `--refresh` with all original inputs and selected times. Collect final notes against that set.
4. Write a temporary JSON array **outside** the verified source folder. Use actual sample basenames from `metadata.json`. Cite at least one sample from each sheet (groups of 12 in file order) and each sampled media item in `sampling.json`. A single citation can satisfy both. Cover every slide and clip, including silent ones. Never invent observations to pass a check. Describe what is visible separately from narration and interpretation. This example is fictional.

```json
[
  {
    "file": "001_00-01-23.500.jpg",
    "observed": "The export menu shows 1080p selected.",
    "screen_text": "1080p",
    "speech": "At 01:22 the presenter says to change the setting.",
    "extra": "The resolution is visible only on screen.",
    "uncertain": "The smaller bitrate label is unreadable."
  }
]
```

```text
python -B "<skill>/scripts/capture.py" "<url>" --finish "<notes.json>"
python -B "<skill>/scripts/capture.py" "<url>" --verify
```

Use the same destination throughout. A [sample notes file](../examples/review.json) shows the format. Where present, add `tools` as a comma-separated string of confirmed tool names for search. Use `screen_text` only for text you can actually read. Name before and after states separately and cite both frames. Never infer a click or causal link solely from adjacent pictures.

A timeline pairs each frame with a caption starting within six seconds, keeping each clip separate. Unsynchronized text, shared carousel transcripts and uncertain fragments stay unaligned. A minute between cues deserves a check. The source may simply be silent. Confirm the spoken line against the original track if it matters.

Smart mode checks a bounded set of up to six candidate images per source with local OCR when available. The installed language packs determine recognition coverage. Screen text is unverified. A low-detail warning can also mean a simple background. Open the original sample to confirm. Use `--no-ocr` to skip recognition.

Finish replaces the note list. Keep valid entries from `observations.json`. Incomplete notes are rejected before the previous capture is replaced. Exit 3 after saving indicates the source still has limitations. Verify checks saved citations, sheet and media coverage, and agreement between the JSON and readable notes. It cannot establish whether an interpretation is true.

YouTube storyboard previews use up to 18 sheets selected from an overview, chapters and speech cues. Their times are approximate. A sample marked `cover` or named `cover-*.jpg` is only a thumbnail. Describe that image separately and leave motion, audio and the rest of the video unverified. Check uncertain names and short Whisper fragments against other evidence before relying on them.

The local video pass samples up to 181 evenly distributed moments plus cue and chapter probes. The sampler ranks changes, retains a selection of distinct views and adds requested focus moments. Brief events and tiny changes can escape detection. Sampling is never a frame-by-frame guarantee. Do not claim whole-video coverage or analyze a thumbnail as footage.
