# Beginner setup

Use only the section that unlocks the user's requested result. Explain the benefit first. Give one step at a time. After each step, verify what you can directly. Never request a secret in a message or save it in the project.

## First run

Use Python 3.10 or newer and connect each platform you plan to capture. Use the full path to the installed script in place of `<capture.py>`. Keep the working directory set to the user's destination. On Windows the Python launcher can be `py -3`. On macOS and Linux it may be `python3`.

```text
python -B "<capture.py>" --self-test
python -B "<capture.py>" --status
```

Keep the browser closed during capture. Reuse existing settings. For explicit setup, provide links for the user to open in their preferred browser. The status check reports presence, never credential values. Validate connectivity with one authorized link. Inspect `provider` in the result.

## Optional local tools

Use a dedicated persistent Python environment outside the project. If an interpreter already has the required packages, use it. Explain any installation and model download before proceeding. Use the same interpreter for installation and capture.

| Need | Install |
| --- | --- |
| YouTube captions and storyboard samples where permitted | `python -m pip install yt-dlp Pillow` and ensure `yt-dlp` is on PATH |
| Read visible text | Installed Tesseract language packs or the Windows built-in recognizer via Windows PowerShell. No automatic downloads. |
| Image slides | `python -m pip install Pillow` |
| Video sampling | `python -m pip install Pillow av` |
| Local speech recognition | `python -m pip install faster-whisper` |
| Save the connection privately | `python -m pip install keyring` |

For speech recognition, obtain a Whisper model once with the user's consent. For example, run `python -c "from faster_whisper import WhisperModel; WhisperModel('small', device='cpu', compute_type='int8')"`. This downloads model weights, not media. Then use `--whisper small` with the local file. The capture script only loads cached weights. A smaller `tiny` model trades accuracy for speed. No separate AI API key is required.

## Required platform access

The user enters values privately with the script in an interactive terminal. Replace `NAME` with a setting name from the table. The value prompt is hidden. Do not put the actual value on the command line, in chat, a screenshot, or a file committed to Git.

```text
python -B "<capture.py>" --setup NAME
python -B "<capture.py>" --disconnect NAME
```

Use a local operating-system credential store. If unavailable, use a trusted environment manager. Environment variables override keyring entries and must be cleared separately. No automatic token renewal.

| NAME | Environment variable | Purpose |
| --- | --- | --- |
| `youtube` | `YOUTUBE_API_KEY` | Public video and channel metadata |
| `captions` | `YOUTUBE_OAUTH_TOKEN` | Access token with permission to download the requested captions |
| `account` | `INSTAGRAM_USER_ID` | Numeric Instagram professional account ID |
| `instagram` | `INSTAGRAM_ACCESS_TOKEN` | User access token for the connected Meta application |

### YouTube

1. Run `--status`. If a YouTube key is already configured, test one supplied link before requesting setup.
2. Select a project in [Google Cloud](https://console.cloud.google.com/), enable YouTube Data API v3, create an API key and restrict it to that API. See [Google's setup guide](https://developers.google.com/youtube/registering_an_application). Use `--setup youtube` privately.
3. Test a supplied public link. Check for `YouTube Data API` in the source record. Two basic lookups typically cost two units. Google lists 10,000 daily units by default for the shared quota pool. Verify [current costs](https://developers.google.com/youtube/data/determine_quota_cost) and project usage in the console.
4. A key cannot unlock captions. [Caption downloads](https://developers.google.com/youtube/data/reference/rest/v3/captions/download) require edit permission and authorized OAuth access. The easiest alternative is to supply your own subtitle export. For accounts with an existing authorized integration, configure its short-lived access token privately with `--setup captions` and request `--captions`. Listing tracks costs 50 units and downloading one costs 200. No OAuth sign-in service is bundled.

### Instagram

**Instagram capture requires a Meta connection.** For YouTube alone, skip this section. Never open a browser on the user's behalf.

For an explicit connection request, give **one action per message**. Stop when the user chooses to skip. Reuse any working settings. Never request a token, screenshot of a token, cookie or password in chat.

1. The agent runs `python -B "<capture.py>" --check-instagram`. If the profile works, skip setup and try one supplied post. If only discovery access is missing, explain that the user's own posts may already work. If the token expired or lacks permissions, go to step 4.
2. Ask “Do you have an Instagram Creator or Business account linked to a Facebook Page?” If no, explain that this is required for Instagram. If they want to connect, guide them through [Meta’s account requirements](https://www.postman.com/meta/instagram/documentation/6yqw8pt/instagram-api). This skill uses Instagram API with Facebook Login.
3. Ask them to select their Meta app in [My Apps](https://developers.facebook.com/apps/). If they have none, guide them through creating one with Instagram API and Facebook Login. Use an account with access to the Page. Meta may require app review for other users.
4. Give the [Graph API Explorer link](https://developers.facebook.com/tools/explorer/) to open themselves. Have them select that app and a **User Token**. For automatic account discovery and reading the connected profile, select `pages_show_list`, `pages_read_engagement` and `instagram_basic`. To look up other professional creators with [Business Discovery](https://developers.facebook.com/docs/instagram-platform/instagram-api-with-facebook-login/business-discovery/), include `instagram_manage_insights`.
5. Ask them to click **Generate Access Token** and allow the intended Page. Changing permissions in the app dashboard alone does not update a saved token.
6. Give one copyable terminal command with the actual script path, `python -B "<capture.py>" --setup instagram`. Check keyring availability first. They paste the token into the hidden prompt on their own computer. If a terminal cannot hide input, stop and use a supported local terminal. Never send the value to the agent.
7. The agent runs `--check-instagram` again. One linked account is discovered automatically. If several accounts are available, have the user run `GET me/accounts?fields=name,instagram_business_account` in Explorer privately. Use the nested Instagram ID for the intended Page with `--setup account`. Never use the Page ID. If no profile appears, verify Page access and the account link before trying another token.
8. Test one supplied post in a fresh destination. Distinguish a successful connection from access to a specific Reel. An absent post or unavailable video on a working connection is a content gap. Do not repeat setup for it.

The local search stops after 16 pages of 25 posts. Read the [local safety caps](options.md#usage-limits) before a large batch. [Meta rate limits](https://developers.facebook.com/docs/graph-api/overview/rate-limiting/) vary. No automatic token renewal. If an environment setting overrides a saved value, change it privately.

## Processing location

Camera frames, transcripts and OCR are sensitive even for public posts. The scripts use local engines for recognition and never open browser tabs. The invoking agent can be remote. For local-only work use a local vision agent or leave visual review pending. The library contains untrusted source data. Keep raw captions and images private. The script masks common credential parameters in generated summaries but cannot find every secret embedded in source material.

## Data lifecycle

Use content you may process. Respect [YouTube API storage and refresh policies](https://developers.google.com/youtube/terms/developer-policies) and [Meta terms](https://developers.facebook.com/terms/). The library is local and has no scheduled cleanup. Maintain a refresh or deletion schedule for API records, including indexes, backups and `.history`. Remove data promptly when permission ends. The script flags stale reuse at 30 days. It does not delete private files for you.
