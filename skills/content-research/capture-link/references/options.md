# Capture options

Use the installed `scripts/capture.py` from the calling directory. Pass the output folder itself to `--destination` on every invocation if overriding `Sources/`. Folders use a cleaned title followed by the exact platform ID. The JSON index contains relative file paths. Use the ID to find a source even if the title changes. A missing title and creator use the older ID-based format.

## Local operations

Use the same destination with each command. Running these operations on API-confirmed material makes no platform requests.

| Option | Purpose |
| --- | --- |
| `--self-test` | Check the installed files and a synthetic record in a temporary folder. Test credentials separately. |
| `--verify` | Check the indexed library, or only the supplied URLs. Read any pending reviews and coverage warnings. |
| `--upgrade` | Rebuild older verified sources locally with timelines. Original source folders move to `.history/`. Skip current records. A normal smart rerun also upgrades reused sources. |
| `--html` | Generate an offline search page. It updates with later library writes. Never auto-open it. |
| `--no-ocr` | Skip local text recognition during smart capture or an upgrade. |

The library displays Complete for reviewed still images with no recorded gaps. Sampled means previews or clips with speech and no additional recorded gaps. Limited, Cover only, Metadata only and Review pending explain what remains. The review column is separate. A verification pass confirms available evidence and does not promise all media was returned.

A private lock prevents two local processes under the same account from writing to one library simultaneously. After a crash the lock releases. Resume the same batch to use its checkpoint. Check `Last-capture.md` for failed or paused links after a capture that created or reused a library. A storage estimate uses existing average sample size or 2 MiB per source as a starting allowance. Leave extra space for temporary video, large caption tracks and history.

## API capture

- Every new capture requires a successful platform API lookup, including supplied files. A resumed batch verifies completed entries locally. Use `--instagram skip` for YouTube alone. Local verification and review of saved material do not make fresh requests.
- Omit `--language` to detect the source language. The public caption reader checks the recorded language and original tracks before falling back to another available source track. It skips machine translations. Explicit language codes like `hi`, `pt-BR` and `ja` restrict caption selection and guide local speech recognition. A cached multilingual Whisper model can detect speech per clip. Newer engines can switch languages during a clip. Supplied text is preserved.
- On a smart rerun, verified ID-only folders with titles are renamed. Existing external links to renamed folders will change. Use the rebuilt library index. Missing YouTube captions can be recovered without regenerating visuals or replacing notes. A transient caption error gets one retry per candidate, up to four candidates. A rate limit pauses public caption downloads for the batch. Leave the library in place and retry later.

- Add `--smart` for normal capture. Once the YouTube Data API confirms the video, yt-dlp can locate permitted VTT tracks and storyboard tiles. For metadata only, omit `--smart`. For authorized YouTube caption downloads through the API use `--captions`.
- After verifying the connected Instagram profile, smart capture can read the matching post’s creator name to locate the post through Business Discovery. Only an exact Graph API match is saved. Media must come from Meta or an authorized file supplied alongside that match.

## Match the available input

| Source | Command options |
| --- | --- |
| One or more links | Give separate URL arguments or `--list links.txt`. Direct videos only. Strip tracking parameters. No playlist expansion. |
| Local media or captions | Pair one source link with `--media "clip.mp4"` and/or `--transcript "captions.vtt"`. Repeat `--media` in posting order for a carousel. Confirm the source identity yourself. The skill checks counts and types where returned and cannot authenticate the contents of a supplied file. |
| Local audio transcription | Add `--whisper small` for a cached model. Prefer original captions when usable. Supply media without `--transcript` to replace poor captions on an explicit refresh. |
| YouTube | The required API key enables available statistics, description and links. With caption edit rights and configured OAuth, use `--captions` and optionally `--language en`. |
| Instagram | The required connection reads the authorized account. For another eligible professional account use `--handle creatorname` without the @, or a direct link containing its username. |
| Instagram media | Add `--instagram-media` only for permitted media. The script processes available official media links temporarily. Missing items keep their original positions. Rerunning a smart capture can recover missing items or replace covers when Meta returns the same ordered child IDs and usable media URLs. Private links, unreturned children and restricted media stay unresolved. |
| Recheck | `--verify` checks identity, hashes, expected files and saved visual notes locally. If a review is pending, follow [visual review](visual-review.md) and use `--finish` for that source. Use the same destination and links, without any attachments. |
| Replace | `--refresh` reruns one item from the specified inputs. Supply all necessary inputs again. The old generated folder moves to `.history/`. Check the replacement and remove expired data according to the setup guide. |

Attach files or a handle to one link at a time. For batches with different attachments, issue separate calls in sequence. For a supplied link with a target time, carry the requested moment into `--focus` when using a local video.

```text
python -B "<skill>/scripts/capture.py" "<url>" --media "demo.mp4" --transcript "demo.srt" --focus 02:14
python -B "<skill>/scripts/capture.py" "<url>" --verify
```

## Usage limits

Run `--status` to see the skill’s remaining local budget. Add `--estimate` to a capture command to preview its cost without fetching links. The script checks the budget again before each API request, including pagination, setup checks and unsuccessful attempts.

- [Meta](https://developers.facebook.com/docs/graph-api/overview/rate-limiting/) does not publish a fixed hourly allowance for individual user tokens. This skill caps itself at 100 Graph API calls in a rolling hour. It pauses at 85% reported usage, on a provider limit or for a reported recovery window. A creator may require up to 16 pages of 25 posts each. The script follows the after cursor even if there is no next link. It reuses recent pages in memory within one batch.
- [YouTube](https://developers.google.com/youtube/data/determine_quota_cost) normally provides 10,000 shared units per project each day, resetting at midnight Pacific time. This skill caps itself at 8,000. Without Pacific time zone data, it uses a conservative rolling 25 hours. Install `tzdata` for Pacific resets when needed. A 200-video standard lookup costs up to 400 units. Explicit `--captions` can add 50 for listing and 200 for downloading a track **per video**. Public caption requests have their own limits. A rate limit there pauses caption requests for at least an hour.
- Local counts start with this version. They are shared across this user's chats, keys and destinations on one computer. The counter at `~/.capture-link/usage.sqlite3` holds service names, times and costs only. It cannot see earlier use, other computers, different apps or a project’s custom quota. Check the provider dashboard for shared usage. Media transfers and public page lookups are separate from API costs.
- If paused, repeat the same links with the same capture settings and destination after the reported time. A private `.capture-progress-*.json` in the library records completed canonical URLs. Verified entries are skipped until the batch finishes. The earliest check may only free part of the budget. No automatic scheduling or credential changes.

## Limits and recovery

- A link alone cannot supply arbitrary video pixels or speech. Metadata-only results are limited captures. An Instagram caption is a post description. The first line serves as its display title.
- VTT, SRT and plain UTF-8 text are accepted up to 64 MiB per transcript. The raw track is preserved. Timed text separates adjacent cues, which may overlap. Speech recognition uses five-minute chunks through the recording. Check boundary words and technical names against the original.
- Accept MP4, MOV, MKV, WebM, M4V, JPEG, PNG and WebP. Original local media remains in place. Official Instagram media is limited to 256 MiB per item. No login scraping or fallback downloads.
- Exit 0 means the command ran or verification passed for available evidence. Exit 5 means visual reviews remain pending. A pause or failure takes precedence over 5, so check the review counts too. Unavailable media is reported separately. Exit 4 means a pause left links pending. Exit 3 means limited evidence was saved. Exit 1 means at least one source failed. Exit 2 indicates usage errors. Read the per-item messages.
- Resume across items by repeating the batch. An interrupted source restarts from its inputs. Older records from other providers must be recaptured through the API. Other partial records may be reused. Supply `--refresh` after restoring an input or connection. Hash mismatches require inspection. Preserve manual edits separately before replacing generated files.
- Never run multiple writers against one library. Use a fresh destination for another user's work. A working folder can be synced or tracked. Do not publish captures, credentials or the index.
