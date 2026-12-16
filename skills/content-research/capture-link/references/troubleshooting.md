# When a capture stops

Give the single next step relevant to the problem. Preserve working connections and completed sources.

| What happened | What to do |
| --- | --- |
| The agent sees the skill but cannot run it | Check that the permanent copy contains SKILL.md and all scripts. Run `--self-test` with the same interpreter as capture. A link to a removed temporary folder needs a fresh copy. |
| No Instagram connection | If the user wants Instagram, check `--check-instagram` once. Follow [setup](setup.md#instagram) for the specific error. For YouTube only, skip Instagram. |
| Token expired | Renew the affected connection privately. Do not ask for credentials in chat. |
| Post missing on an otherwise working connection | Retry once with the known creator via `--handle`. Older, personal, restricted or removed posts may remain unavailable. |
| Reel has a cover only | Check the media note. Missing URL means Meta provided no video link. A transfer failure means a link was available but the download failed. A later smart run checks again. An authorized matching file can be paired with the original link on a requested refresh. |
| Missing carousel slide | Keep the original order. A smart rerun can fill missing items when all official child IDs still match. For changed or unknown IDs, inspect before requesting a refresh. |
| Missing YouTube captions | Check yt-dlp and any cooldown. A later smart run can recover the track. For permitted local media use a cached model. An API key alone cannot retrieve every transcript. |
| Empty or one-word transcript | Check the audio if authorized. Treat music labels and speech fragments as uncertain. No detected speech does not prove silence. |
| OCR missing or inaccurate | Check the original image. Use a local language pack if needed. A tiny storyboard may be unreadable even with OCR. |
| Review pending | Reuse existing files. Check every listed sheet and item, then run `--finish` followed by `--verify`. |
| Library busy | Wait for the other writer. The system releases its lock when that process exits. |
| Quota paused | Keep the same destination and original link list. Resume once after the reported wait. |
| Changed or incomplete source | Check the reported folder and backups in `.history/`. Preserve manual edits elsewhere. Never reset hashes to force a pass. |
| No credit for a newly available input | Ask for an explicit refresh with every original attachment and the replacement. Verify the new folder. A refresh can require new visual notes. |

[Capture options and exit codes](options.md)
