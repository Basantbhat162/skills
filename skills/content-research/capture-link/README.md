# Capture Link

Save a batch of YouTube and Instagram links in one local folder. Review the transcript alongside the moments where the screen adds information. The skill runs from the terminal without opening browser tabs. Each platform requires its own API connection.

[Install](#install) · [Setup and limits](references/setup.md) · [Capture options](references/options.md) · [Visual review](references/visual-review.md) · [Troubleshooting](references/troubleshooting.md) · [Changes](CHANGELOG.md)

## Install

Paste this request into an agent that can install skills, run Python and read local files.

> Install only capture-link from https://github.com/Basantbhat162/skills in this project. Check that its scripts work and tell me when I can paste my links.

Or run from your project with Node.js available.

```sh
npx skills add Basantbhat162/skills --skill capture-link --copy
```

The copy option keeps the files in your project even if the installer’s temporary directory disappears. You can also copy this entire `capture-link` folder to `.claude/skills/` or `.agents/skills/`. Keep it in a permanent location. Python 3.10+ is required. Use [setup](references/setup.md) to connect the platforms you use.

## Use

```text
/capture-link <YouTube link> <Instagram link>
```

Use `$capture-link` in Codex or simply ask the agent to save a batch of sources. Use `setup` or `status` after the skill name for help. A browser-only chat without file and command access cannot run this package.

## What you get

Open **Sources/Library.md**. Follow a timeline to see what was visible beside the closest spoken line. Each image opens directly. A gap means the skill found no nearby cue. Preview timestamps are approximate.

| Ask your agent | Result |
| --- | --- |
| Save these links | Capture each matched source and review its samples |
| Check my library | Verify local records and list missing reviews |
| Upgrade my existing library | Add timelines to older verified API captures without refetching |
| Make my library searchable | Build an offline HTML file you can open yourself |
| Continue the paused batch | Resume the same list after the quota window |

Search by creator, title, ID or tools identified during review. Filter by platform, creator, language, coverage or review status. A cover cannot establish what happened in a Reel. A sample cannot establish what happened between frames.

## Connect once

| Links | Required connection | What you can collect |
| --- | --- | --- |
| YouTube videos and Shorts | [YouTube Data API key](references/setup.md#youtube) | Title, channel, description, statistics, and available caption and storyboard samples |
| Instagram posts, carousels and Reels | [Instagram Graph API](references/setup.md#instagram) | Available caption, account details, metrics and permitted media returned by Meta |

For YouTube alone, say “YouTube only.” For both platforms, connect both. Ask “Set up capture-link” for one step at a time. Enter credentials privately in your terminal.

Every new capture checks the matching API. Resuming a paused batch reuses its verified results. If one connection fails, the other platform can still finish. Unavailable links are reported and existing files are preserved. Smart capture uses additional tools for YouTube captions and storyboard samples after the video is confirmed. Storyboard times are approximate.

Third-party video links do not guarantee access to captions or footage. Supply a VTT, SRT or text file, or use local Whisper with authorized video. For visual observations, the agent must be able to inspect images. Your agent's own processing may be remote.

## Large batches

Paste all the links together. The agent checks the expected cost and pauses the affected platform when needed. To resume later, say **“Continue the same batch.”** Use the same folder. No background job runs while the chat is closed.

| Platform | Local safety cap | What counts |
| --- | --- | --- |
| Instagram | 100 Graph API calls per rolling hour | Profile checks and each page of posts. A link can need several calls. |
| YouTube | 8,000 Data API units per Pacific day with time zone data installed | Up to 2 units per standard video lookup. Authorized API caption requests can add 250. |

Other apps can use the same allowance. Providers may pause requests sooner. [See counting rules and recovery](references/options.md#usage-limits). Missing Instagram video may leave a cover and metadata only.

## Your output

Folders keep the original script and exact ID. If no title is available, the creator or a stable ID identifies the source. Smart capture prefers original-language captions and uses local multilingual speech recognition on available authorized media. Accuracy varies by language, noise and model.

Open `Sources/Library.md` in the folder where you started. Search by title or channel. Each entry links to its source summary. `library.json` gives agents the same index.

```text
Sources/
  Library.md
  library.json
  Last-capture.md      failures and paused links
  Library.html         on request
  YouTube/
    Video title — VIDEO_ID/
      README.md
      metadata.json
      description.md
      resources.md
      timeline.md          images alongside nearby spoken lines
      transcript.md        when available
      reading.md           spoken cues grouped into paragraphs
      transcript-001.md    per clip for local speech recognition
      visuals/             sheets, samples or slides
      observations.json    cited notes after review
      visual-details.md
      sampling.json
      verification.json
  Instagram/
    Caption or creator — POST_ID/
```

Open **Library.md** and follow the Visual review column to the cited notes. Verification flags missing reviews even when a source is partial. Each sheet and sampled media item needs a citation. A Reel cover shows one image. A later smart capture checks whether Meta now supplies the video, keeping the original cover and notes if the video is still unavailable. Request comparison or independent fact-checking when needed. Store the library privately. Check the [retention guidance](references/setup.md#data-lifecycle) when using API data.

## Verification

Check an installation offline with `python -B scripts/capture.py --self-test`. From this folder run `python -B tests/test_capture.py`. Tests use synthetic data and mock platform responses. Install Pillow and PyAV to include image and video checks. No platform credentials are required.
