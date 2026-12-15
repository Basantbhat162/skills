# Beginner setup

Use only the section that unlocks the user's requested result. Explain the benefit first. Give one step at a time. After each step, verify what you can directly. Never request a secret in a message or save it in the project.

## First run

Python 3.10 or newer is enough to process links and supplied text. Use the full path to the installed script in place of `<capture.py>`. Keep the working directory set to the user's destination. On Windows the Python launcher can be `py -3`. On macOS and Linux it may be `python3`.

```text
python -B "<capture.py>" --status
```

Keep the browser closed during capture. Reuse existing settings. For explicit setup, provide links for the user to open in their preferred browser. The status check reports presence, never credential values. Validate connectivity with one authorized link. An embed fallback does not prove a key works. Inspect `provider` in the result.

## Optional local tools

Use a dedicated persistent Python environment outside the project. If an interpreter already has the required packages, use it. Explain any installation and model download before proceeding. Use the same interpreter for installation and capture.

| Need | Install |
| --- | --- |
| YouTube captions and storyboard samples where permitted | `python -m pip install yt-dlp Pillow` and ensure `yt-dlp` is on PATH |
| Image slides | `python -m pip install Pillow` |
| Video sampling | `python -m pip install Pillow av` |
| Local speech recognition | `python -m pip install faster-whisper` |
| Save optional connection details | `python -m pip install keyring` |

For speech recognition, obtain a Whisper model once with the user's consent. For example, run `python -c "from faster_whisper import WhisperModel; WhisperModel('small', device='cpu', compute_type='int8')"`. This downloads model weights, not media. Then use `--whisper small` with the local file. The capture script only loads cached weights. A smaller `tiny` model trades accuracy for speed. No separate AI API key is required.

## Optional platform access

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

1. For public titles and channels, try a link first. No setup is needed for eligible embed metadata.
2. For descriptions and statistics, select a project in [Google Cloud](https://console.cloud.google.com/), enable YouTube Data API v3, create an API key and restrict it to that API. See [Google's setup guide](https://developers.google.com/youtube/registering_an_application). Use `--setup youtube` privately.
3. Test a supplied public link. Check for `YouTube Data API` in the source record. Two basic lookups typically cost two units. Google lists 10,000 daily units by default for the shared quota pool. Verify [current costs](https://developers.google.com/youtube/data/determine_quota_cost) and project usage in the console.
4. A key cannot unlock captions. [Caption downloads](https://developers.google.com/youtube/data/reference/rest/v3/captions/download) require edit permission and authorized OAuth access. The easiest alternative is to supply your own subtitle export. For accounts with an existing authorized integration, configure its short-lived access token privately with `--setup captions` and request `--captions`. Listing tracks costs 50 units and downloading one costs 200. No OAuth sign-in service is bundled.

### Instagram

1. Without setup, pair a post link with authorized local images or a video. Public links alone may yield just a bookmark.
2. For the supported Facebook Login flow, use a professional Instagram account linked to a Facebook Page. Follow [Meta's onboarding](https://www.postman.com/meta/instagram/documentation/6yqw8pt/instagram-api) to configure your app, permissions and access. App review may be required for other accounts.
3. Configure the Instagram professional account ID with `--setup account` and the authorized user access token with `--setup instagram`. Test a post belonging to the connected account. For [Business Discovery](https://developers.facebook.com/docs/instagram-platform/instagram-api-with-facebook-login/business-discovery/) check that the token has the required permissions, including `instagram_manage_insights`. Smart mode looks up the target professional username from a public preview. Use `--handle` only when needed.
4. The script checks up to 16 pages of 25 media records. This is a local search bound. [Meta rate limits](https://developers.facebook.com/docs/graph-api/overview/rate-limiting/) vary by application and access type. Check the app dashboard if limited. Restricted media, ordinary personal accounts and unavailable fields can remain inaccessible.

## Data lifecycle

Use content you may process. Respect [YouTube API storage and refresh policies](https://developers.google.com/youtube/terms/developer-policies) and [Meta terms](https://developers.facebook.com/terms/). The library is local and has no scheduled cleanup. Maintain a refresh or deletion schedule for API records, including indexes, backups and `.history`. Remove data promptly when permission ends. The script flags stale reuse at 30 days. It does not delete private files for you.
