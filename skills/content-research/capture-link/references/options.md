# Capture options

Use the installed `scripts/capture.py` from the calling directory. Pass the output folder itself to `--destination` on every invocation if overriding `Sources/`. Folders use a cleaned title followed by the exact platform ID. The JSON index contains relative file paths. Use the ID to find a source even if the title changes. A missing title and creator use the older ID-based format.

## Browser-free modes

- Keep the default `--instagram auto` to use existing settings. `--instagram skip` ignores Instagram links. `--instagram preview` uses only public preview tags and available cover images for Instagram, leaving YouTube settings alone. Use a separate destination to compare modes.
- Omit `--language` to detect the source language. The public caption reader checks the recorded language and original tracks before falling back to another available source track. It skips machine translations. Explicit language codes like `hi`, `pt-BR` and `ja` restrict caption selection and guide local speech recognition. A cached multilingual Whisper model can detect speech per clip. Newer engines can switch languages during a clip. Supplied text is preserved.
- On a smart rerun, verified ID-only folders with titles are renamed. Existing external links to renamed folders will change. Use the rebuilt library index. Missing YouTube captions can be recovered without regenerating visuals or replacing notes. A transient caption error gets one retry per candidate, up to four candidates. A rate limit pauses public caption downloads for the batch. Leave the library in place and retry later.

- Use `--smart` for normal agent capture. It uses public link previews where allowed, configured connections and temporary API media. For keyless operation add `--no-api` to skip credential access. This still makes public network requests. Use `--offline` for no platform requests.
- For metadata only, omit `--smart`. For official APIs without public post lookups, supply a known Instagram handle if needed and use `--instagram-media` for permitted media. Without smart mode YouTube may fall back to public oEmbed metadata.
- Smart capture tries a matching creator caption track before automatic captions. It uses yt-dlp for public YouTube metadata, VTT and storyboard references without login or full video downloads. Inaccessible tracks stay unresolved. Whisper requires actual authorized media and a cached model. Smart mode tries small, base and tiny in order. A supplied transcript takes priority.
- Instagram creator lookup checks the exact shortcode in public preview metadata. The Graph API must return a matching permalink. If unavailable, label public preview text as potentially truncated and cover art as a still image. If a known handle is missing, allow a single grouped follow-up after the batch.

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
- Resume across items by repeating the batch. An interrupted source restarts from its inputs. Smart mode can upgrade older bookmarks and metadata-only captures or retry public previews after setup. Other partial records may be reused. Supply `--refresh` after restoring an input or connection. Hash mismatches require inspection. Preserve manual edits separately before replacing generated files.
- Never run multiple writers against one library. Use a fresh destination for another user's work. A working folder can be synced or tracked. Do not publish captures, credentials or the index.
