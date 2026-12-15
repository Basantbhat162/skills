# Capture options

Use the installed `scripts/capture.py` from the calling directory. Pass the output folder itself to `--destination` on every invocation if overriding `Sources/`. Folders use a cleaned title followed by the exact platform ID. The JSON index contains relative file paths. Use the ID to find a source even if the title changes. A missing title and creator use the older ID-based format.

## API capture

- Every link requires a successful platform API lookup, including reruns with cached results and supplied files. Use `--instagram skip` for YouTube alone. Local verification and review of saved material do not make fresh requests.
- Omit `--language` to detect the source language. The public caption reader checks the recorded language and original tracks before falling back to another available source track. It skips machine translations. Explicit language codes like `hi`, `pt-BR` and `ja` restrict caption selection and guide local speech recognition. A cached multilingual Whisper model can detect speech per clip. Newer engines can switch languages during a clip. Supplied text is preserved.
- On a smart rerun, verified ID-only folders with titles are renamed. Existing external links to renamed folders will change. Use the rebuilt library index. Missing YouTube captions can be recovered without regenerating visuals or replacing notes. A transient caption error gets one retry per candidate, up to four candidates. A rate limit pauses public caption downloads for the batch. Leave the library in place and retry later.

- Add `--smart` for normal capture. Once the YouTube Data API confirms the video, yt-dlp can locate permitted VTT tracks and storyboard tiles. For metadata only, omit `--smart`. For authorized YouTube caption downloads through the API use `--captions`.
- After verifying the connected Instagram profile, smart capture can read the matching post’s creator name to locate the post through Business Discovery. Only an exact Graph API match is saved. Media must come from Meta or an authorized file supplied alongside that match.

## Match the available input

| Source | Command options |
| --- | --- |
| One or more links | Give separate URL arguments or `--list links.txt`. Direct videos only. Strip tracking parameters. No playlist expansion. |
| Local media or captions | Pair one source link with `--media "clip.mp4"` and/or `--transcript "captions.vtt"`. Repeat `--media` in posting order for a carousel. |
| Local audio transcription | Add `--whisper small` for a cached model. Prefer original captions when usable. Supply media without `--transcript` to replace poor captions on an explicit refresh. |
| YouTube | The required API key enables available statistics, description and links. With caption edit rights and configured OAuth, use `--captions` and optionally `--language en`. |
| Instagram | The required connection reads the authorized account. For another eligible professional account use `--handle creatorname` without the @, or a direct link containing its username. |
| Instagram media | Add `--instagram-media` only for permitted media. The script processes available official media links temporarily. Missing items keep their original positions. Private links, unreturned children and restricted media stay unresolved. |
| Recheck | `--verify` checks identity, hashes and expected files locally. Use the same destination and links, without any attachments. |
| Replace | `--refresh` reruns one item from the specified inputs. Supply all necessary inputs again. The old generated folder moves to `.history/`. Check the replacement and remove expired data according to the setup guide. |

Attach files or a handle to one link at a time. For batches with different attachments, issue separate calls in sequence. For a supplied link with a target time, carry the requested moment into `--focus` when using a local video.

```text
python -B "<skill>/scripts/capture.py" "<url>" --media "demo.mp4" --transcript "demo.srt" --focus 02:14
python -B "<skill>/scripts/capture.py" "<url>" --verify
```

## Limits and recovery

- A link alone cannot supply arbitrary video pixels or speech. Metadata-only results are limited captures. An Instagram caption is a post description. The first line serves as its display title.
- VTT, SRT and plain UTF-8 text are accepted up to 64 MiB per transcript. The raw track is preserved. Timed text separates adjacent cues, which may overlap. Speech recognition uses five-minute chunks through the recording. Check boundary words and technical names against the original.
- Accept MP4, MOV, MKV, WebM, M4V, JPEG, PNG and WebP. Original local media remains in place. Official Instagram media is limited to 256 MiB per item. No login scraping or fallback downloads.
- Exit 0 means the command ran or verification passed. Exit 3 means limited evidence was saved. Exit 1 means at least one source failed. Exit 2 indicates usage errors. Read the per-item messages.
- Resume across items by repeating the batch. An interrupted source restarts from its inputs. Older records from other providers must be recaptured through the API. Other partial records may be reused. Supply `--refresh` after restoring an input or connection. Hash mismatches require inspection. Preserve manual edits separately before replacing generated files.
- Never run multiple writers against one library. Use a fresh destination for another user's work. A working folder can be synced or tracked. Do not publish captures, credentials or the index.
