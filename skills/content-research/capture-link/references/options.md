# Capture options

Use the installed `scripts/capture.py` from the calling directory. Pass the output folder itself to `--destination` on every invocation if overriding `Sources/`. Generated paths use platform IDs plus a short hash to avoid title and case collisions.

## Match the available input

| Source | Command options |
| --- | --- |
| One or more links | Give separate URL arguments or `--list links.txt`. Direct videos only. Strip tracking parameters. No playlist expansion. |
| Local media or captions | Pair one source link with `--media "clip.mp4"` and/or `--transcript "captions.vtt"`. Use `--offline` for no platform requests. Repeat `--media` in posting order for a carousel. |
| Local audio transcription | Add `--whisper small` for a cached model. Prefer original captions when usable. Supply media without `--transcript` to replace poor captions on an explicit refresh. |
| YouTube | Without a key, try public embed title, channel and thumbnail URL. A configured key adds available statistics, description and links. With caption edit rights and configured OAuth, use `--captions` and optionally `--language en`. |
| Instagram | Without a connection, retain the link and work from supplied files. With a connection, the default reads the authorized account. For another eligible professional account use `--handle creatorname` without the @, or a direct link containing its username. |
| Instagram media | Add `--instagram-media` only for permitted media. The script processes available official media links temporarily. Missing items keep their original positions. Private links, unreturned children and restricted media stay unresolved. |
| Recheck | `--verify` checks identity, hashes and expected files locally. Use the same destination and links, without any attachments. |
| Replace | `--refresh` reruns one item from the specified inputs. Supply all necessary inputs again. The old generated folder moves to `.history/`. Check the replacement and remove expired data according to the setup guide. |

Attach files or a handle to one link at a time. For batches with different attachments, issue separate calls in sequence. For a supplied link with a target time, carry the requested moment into `--focus` when using a local video.

```text
python -B "<skill>/scripts/capture.py" "<url>" --offline --media "demo.mp4" --transcript "demo.srt" --focus 02:14
python -B "<skill>/scripts/capture.py" "<url>" --verify
```

## Limits and recovery

- A link alone cannot supply arbitrary video pixels or speech. Metadata-only results and links saved without metadata are limited captures. An Instagram caption is a post description. The first line serves as its display title.
- VTT, SRT and plain UTF-8 text are accepted up to 64 MiB per transcript. The raw track is preserved. Timed text separates adjacent cues, which may overlap. Speech recognition uses five-minute chunks through the recording. Check boundary words and technical names against the original.
- Accept MP4, MOV, MKV, WebM, M4V, JPEG, PNG and WebP. Original local media remains in place. Official Instagram media is limited to 256 MiB per item. No login scraping or fallback downloads.
- Exit 0 means the command ran or verification passed. Exit 3 means limited evidence was saved. Exit 1 means at least one source failed. Exit 2 indicates usage errors. Read the per-item messages.
- Resume across items by repeating the batch. An interrupted source restarts from its inputs. A prior partial record is reused too. Supply `--refresh` after restoring an input or connection. Hash mismatches require inspection. Preserve manual edits separately before replacing generated files.
- Never run multiple writers against one library. Use a fresh destination for another user's work. A working folder can be synced or tracked. Do not publish captures, credentials or the index.
