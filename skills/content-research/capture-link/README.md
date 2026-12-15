# Capture Link

Save a batch of YouTube and Instagram links in one local folder. Review the transcript alongside the moments where the screen adds information. The skill runs from the terminal without opening browser tabs. No separate AI API is required.

[Install](#install) · [Setup and limits](references/setup.md) · [Capture options](references/options.md) · [Visual review](references/visual-review.md)

## Install

Paste this request into an agent that can install skills, run Python and read local files.

> Install only capture-link from https://github.com/Basantbhat162/skills in this project. Check that its scripts work and tell me when I can paste my links.

Or run from your project with Node.js available.

```sh
npx skills add Basantbhat162/skills --skill capture-link --copy
```

The copy option keeps the files in your project even if the installer’s temporary directory disappears. You can also copy this entire `capture-link` folder to `.claude/skills/` or `.agents/skills/`. Keep it in a permanent location. Python 3.10+ is required. Use [setup](references/setup.md) for optional capabilities.

## Use

```text
/capture-link <YouTube link> <Instagram link>
```

Use `$capture-link` in Codex or simply ask the agent to save a batch of sources. Use `setup` or `status` after the skill name for help. A browser-only chat without file and command access cannot run this package.

| What you have | What you can collect |
| --- | --- |
| YouTube link alone | Available title, channel, public captions and storyboard samples with yt-dlp and Pillow |
| YouTube API key | Available description, links, channel, subscriber total, likes, views, duration and other metadata |
| Instagram link alone | Available creator, preview text and cover. A bookmark if the preview is unavailable. |
| Instagram connection | Available caption, account details and metrics. Automatic creator lookup and local processing of permitted media returned by Meta. |
| Authorized local files paired with a link | Timestamped transcripts, sampled visuals and ordered slides. No platform credentials needed. |

### Instagram is optional

| Say this to your agent | What happens |
| --- | --- |
| “YouTube only” | Skips Instagram entirely, even in a mixed list. |
| “Skip Instagram setup” | Uses public previews for Instagram. Your YouTube connection still works. |
| “Connect Instagram” | Checks your existing connection and guides you one step at a time. You can stop at any point. |

No setup is required to start. For more coverage, see the [optional Instagram guide](references/setup.md#instagram).

Ask for “without API keys” to skip saved connections. For a clean comparison, run each test in a separate folder. Smart capture uses public link previews only where permitted. YouTube storyboard samples have approximate timestamps. A Reel cover is a still image, never a video review.

Third-party video links do not guarantee access to captions or footage. Supply a VTT, SRT or text file, or use local Whisper with authorized video. For visual observations, the agent must be able to inspect images. Your agent's own processing may be remote.

## Your output

Folders keep the original script and exact ID. If no title is available, the creator or a stable ID identifies the source. Smart capture prefers original-language captions and uses local multilingual speech recognition on available authorized media. Accuracy varies by language, noise and model.

Open `Sources/Library.md` in the folder where you started. Search by title or channel. Each entry links to its source summary. `library.json` gives agents the same index.

```text
Sources/
  Library.md
  library.json
  YouTube/
    Video title — VIDEO_ID/
      README.md
      metadata.json
      description.md
      resources.md
      transcript.md        when available
      visuals/             sheets, samples or slides
      visual-details.md
      sampling.json
      verification.json
  Instagram/
    Caption or creator — POST_ID/
```

The agent inspects both transcript cues and silent visual changes. It cites actual files and reports missing evidence. Request comparison or independent fact-checking when needed. Store the library privately. Check the [retention guidance](references/setup.md#data-lifecycle) when using API data.

## Verification

From this folder run `python -B tests/test_capture.py`. Tests use synthetic data and mock platform responses. Install Pillow and PyAV to include image and video checks. No platform credentials are required.
