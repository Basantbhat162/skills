"""Metadata providers. Never persist credentials or signed media URLs."""

import getpass
import json
import os
import re
import sys
from html.parser import HTMLParser
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

NAMES = {
    "youtube": "YOUTUBE_API_KEY",
    "captions": "YOUTUBE_OAUTH_TOKEN",
    "instagram": "INSTAGRAM_ACCESS_TOKEN",
    "account": "INSTAGRAM_USER_ID",
}


def credential(name):
    value = os.environ.get(NAMES[name])
    if value:
        return value
    try:
        import keyring

        return keyring.get_password("capture-link", name) or ""
    except Exception:
        return ""


def configure(name, remove=False):
    if not sys.stdin.isatty():
        raise ValueError("Run setup in your own interactive terminal.")
    try:
        import keyring

        if not any(
            x in type(keyring.get_keyring()).__module__
            for x in ("Windows", "macOS", "SecretService", "kwallet")
        ):
            raise ValueError("Use a supported system keyring or environment variables.")
        if remove:
            keyring.delete_password("capture-link", name)
        else:
            value = getpass.getpass(NAMES[name] + " (hidden): ").strip()
            if not value or (name == "account" and not value.isdigit()):
                raise ValueError("Invalid input.")
            keyring.set_password("capture-link", name, value)
    except (ImportError, RuntimeError):
        raise ValueError(
            "Install keyring with an OS credential store or use the environment."
        ) from None


def parse_link(raw):
    u = urlsplit(raw.strip())
    if u.scheme != "https" or u.username is not None or u.port not in (None, 443):
        raise ValueError("Use a full HTTPS video or post link.")
    parts = [p for p in u.path.split("/") if p]
    host = u.hostname
    if host in ("instagram.com", "www.instagram.com", "m.instagram.com"):
        if len(parts) in (2, 3) and parts[-2] in ("reel", "reels", "p", "tv"):
            code = parts[-1]
            if re.fullmatch(r"[a-zA-Z0-9_-]{1,60}", code):
                kind = "reel" if parts[-2].startswith("reel") else "p"
                return ("instagram", code, f"https://www.instagram.com/{kind}/{code}/")
        raise ValueError("Use the direct Instagram reel or post link.")
    vid = ""
    if host == "youtu.be" and len(parts) == 1:
        vid = parts[0]
    if host in (
        "youtube.com",
        "www.youtube.com",
        "m.youtube.com",
        "music.youtube.com",
        "www.youtube-nocookie.com",
    ):
        if parts == ["watch"]:
            vid = parse_qs(u.query).get("v", [""])[0]
        elif len(parts) == 2 and parts[0] in ("shorts", "live", "embed", "v"):
            vid = parts[1]
    if not re.fullmatch(r"[\w-]{11}", vid, re.ASCII):
        raise ValueError("Expected one YouTube video or Instagram post, not a playlist or profile.")
    return ("youtube", vid, "https://www.youtube.com/watch?v=" + vid)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def fetch(endpoint, params=None, headers=None, kind="json", dest=None):
    url = endpoint + ("?" + urlencode(params) if params else "")
    req = Request(url, headers=headers or {})
    try:
        with build_opener(NoRedirect).open(req, timeout=25) as response:
            if dest:
                mime = response.headers.get_content_type()
                if not mime.startswith(("image/", "video/")):
                    raise ValueError("Unexpected media type.")
                with dest.open("wb") as stream:
                    size = 0
                    while block := response.read(1024 * 256):
                        size += len(block)
                        if size > 256 * 1024 * 1024:
                            raise ValueError("Media exceeds 256 MiB.")
                        stream.write(block)
                if not size or size != int(response.headers.get("Content-Length", size)):
                    raise ValueError("Incomplete media response.")
                return
            if kind == "head":
                return response.read(512 * 1024).decode("utf-8", "replace")
            limit = (64 if kind == "vtt" else 8) * 1024 * 1024
            data = response.read(limit + 1)
            if len(data) > limit:
                raise ValueError("Response exceeded size limit.")
            if kind == "image":
                if not response.headers.get_content_type().startswith("image/"):
                    raise ValueError("Preview unavailable.")
                return data
            if kind == "vtt":
                if not data.decode("utf-8-sig").lstrip().startswith("WEBVTT"):
                    raise ValueError("Invalid caption track.")
                return data
            return json.loads(data)
    except HTTPError as exc:
        if endpoint.startswith("https://graph.facebook.com/"):
            try:
                error = json.loads(exc.read(16384))["error"]["code"]
            except Exception:
                error = None
            reasons = {
                190: "Instagram connection expired or invalid. Renew the token privately.",
                10: "Meta denied access. Check Business Discovery permissions.",
                200: "Meta denied access. Check Business Discovery permissions.",
                4: "Meta rate limit reached. Retry later.",
                17: "Meta rate limit reached. Retry later.",
            }
            if error in reasons:
                raise ValueError(reasons[error]) from None
        raise ValueError(
            f"Provider returned HTTP {exc.code}. Check availability, access and quota."
        ) from None
    except (URLError, OSError, UnicodeError, json.JSONDecodeError):
        raise ValueError("Provider unavailable or returned invalid data.") from None


def youtube(url, vid, notes, no_api=False):
    root = "https://www.googleapis.com/youtube/v3/"
    key = "" if no_api else credential("youtube")
    if key:
        headers = {"X-Goog-Api-Key": key}
        try:
            items = fetch(
                root + "videos",
                {"id": vid, "part": "snippet,statistics,contentDetails"},
                headers,
            )["items"]
            if not items or items[0]["id"] != vid:
                raise ValueError("Video not returned by YouTube.")
            item = items[0]
            snippet, stats = item["snippet"], item.get("statistics", {})
            cid = snippet["channelId"]
            meta = dict(
                provider="YouTube Data API",
                title=snippet["title"],
                description=snippet.get("description"),
                channel=snippet.get("channelTitle"),
                channel_url="https://www.youtube.com/channel/" + cid,
                published=snippet.get("publishedAt"),
                duration=item["contentDetails"].get("duration"),
                likes=stats.get("likeCount"),
                views=stats.get("viewCount"),
                comments=stats.get("commentCount"),
                language=snippet.get("defaultAudioLanguage"),
                thumbnail_url=snippet.get("thumbnails", {}).get("high", {}).get("url"),
            )
            try:
                channels = fetch(root + "channels", {"id": cid, "part": "statistics"}, headers)[
                    "items"
                ]
                values = channels[0]["statistics"]
                if not values.get("hiddenSubscriberCount"):
                    meta["subscribers"] = values.get("subscriberCount")
            except (ValueError, KeyError, IndexError):
                notes.append("Channel statistics unavailable.")
            return meta
        except (ValueError, KeyError):
            notes.append("YouTube metadata lookup failed. Check API access, visibility and quota.")
    else:
        notes.append("Using public YouTube metadata without an API key.")
    item = fetch("https://www.youtube.com/oembed", {"url": url, "format": "json"})
    return dict(
        provider="YouTube oEmbed",
        title=item.get("title"),
        channel=item.get("author_name"),
        channel_url=item.get("author_url"),
        thumbnail_url=item.get("thumbnail_url"),
    )


def authorized_captions(vid, language, hint=None):
    token = credential("captions")
    if not token:
        raise ValueError("Authorized caption access is not configured.")
    headers = {"Authorization": "Bearer " + token}
    root = "https://www.googleapis.com/youtube/v3/captions"
    tracks = fetch(root, {"videoId": vid, "part": "snippet"}, headers)["items"]
    tracks = [
        t
        for t in tracks
        if not t["snippet"].get("isDraft")
        and (not language or t["snippet"]["language"].split("-")[0] == language.split("-")[0])
    ]
    if not tracks:
        raise ValueError("No matching authorized caption track.")
    preferred = (language or hint or "").lower().split("-")[0]
    t = min(
        tracks,
        key=lambda x: (
            x["snippet"]["language"].lower().split("-")[0] != preferred,
            x["snippet"].get("trackKind") == "ASR",
        ),
    )
    if not re.fullmatch(r"[\w-]+", t["id"]):
        raise ValueError("Invalid caption identifier.")
    return fetch(root + "/" + t["id"], {"tfmt": "vtt"}, headers, "vtt"), t["snippet"]["language"]


class PostHead(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = {}

    def handle_starttag(self, tag, attrs):
        if tag == "meta":
            data = dict(attrs)
            self.tags.setdefault(data.get("property"), data.get("content") or "")


def post_preview(url, code):
    """Use only public link-preview tags. Require an exact post ID before attributing it."""
    head = PostHead()
    head.feed(fetch(url, kind="head").split("</head>", 1)[0])
    canonical = head.tags.get("og:url", "")
    if parse_link(canonical)[:2] != ("instagram", code):
        raise ValueError("Post preview did not match.")
    parts = urlsplit(canonical).path.strip("/").split("/")
    handle = parts[0] if len(parts) == 3 else ""
    summary = head.tags.get("og:description", "")
    if not handle:
        match = re.match(r'^[^"\n]{1,100} - ([A-Za-z0-9._]{1,30}) on [A-Za-z]+ [0-9]', summary)
        handle = match[1] if match else ""
    if not re.fullmatch(r"[A-Za-z0-9_.]{1,30}", handle):
        raise ValueError("No public author.")
    return handle, summary, head.tags.get("og:image")


def instagram_source(url, code, handle, notes, smart, no_api):
    author = summary = cover = None
    if smart:
        try:
            author, summary, cover = post_preview(url, code)
        except (ValueError, OSError):
            pass
    if not no_api:
        try:
            data, parts = instagram(code, handle or author, notes, smart)
        except ValueError as exc:
            notes.append(str(exc))
        else:
            return data, parts, cover
    if author:
        notes.append("Public post preview only. Text may be truncated. No verified API metrics.")
        return (
            dict(
                provider="Instagram public preview",
                channel=author,
                channel_url=f"https://www.instagram.com/{author}/",
                title=f"@{author} · {code}",
                description=summary,
            ),
            [],
            cover,
        )
    if smart and not handle:
        notes.append("Creator unavailable. Retry with a known @username or authorized files.")
    return {}, [], None


GRAPH = "https://graph.facebook.com/v25.0/"


def connected_account(token):
    """Discover a single linked professional account, never guess between pages."""
    account = credential("account")
    if account:
        if not (account.isascii() and account.isdigit()):
            raise ValueError("Use a numeric Instagram professional ID with --setup account.")
        return account
    response = fetch(
        GRAPH + "me/accounts",
        {"fields": "instagram_business_account", "limit": 100},
        {"Authorization": "Bearer " + token},
    )
    ids = {
        str((page.get("instagram_business_account") or {}).get("id", ""))
        for page in response.get("data", [])
    }
    ids = {n for n in ids if n.isascii() and n.isdigit()}
    if len(ids) > 1 or response.get("paging", {}).get("next"):
        raise ValueError(
            "Multiple Pages. Choose the Instagram account privately with --setup account."
        )
    if not ids:
        raise ValueError(
            "No linked Instagram account found. Check the Facebook Page link and pages_show_list."
        )
    return ids.pop()


def check_instagram():
    token = credential("instagram")
    if not token:
        print("Instagram is optional. Public previews available without a connection.")
        return 3
    headers = {"Authorization": "Bearer " + token}
    permissions = fetch(GRAPH + "me/permissions", headers=headers)
    granted = {p["permission"] for p in permissions.get("data", []) if p.get("status") == "granted"}
    missing = {"instagram_basic", "pages_read_engagement"} - granted
    if not credential("account") and "pages_show_list" not in granted:
        missing.add("pages_show_list")
    if missing:
        print(
            "Missing from the saved token: "
            + ", ".join(sorted(missing))
            + ". Generate a new user token with these permissions."
        )
        return 3
    account = connected_account(token)
    profile = fetch(GRAPH + account, {"fields": "username"}, headers)
    if not profile.get("username"):
        raise ValueError("Could not confirm the linked account.")
    print("Connected Instagram profile verified.")
    if "instagram_manage_insights" not in granted:
        print("Other creators need instagram_manage_insights on the saved token.")
        return 3
    print("Discovery permissions present. Test a supplied post for actual coverage.")
    return 0


def instagram(code, handle, notes, smart=False):
    token = credential("instagram")
    if not token:
        raise ValueError("Instagram is optional. No connection configured.")
    account = connected_account(token)
    if handle and not re.fullmatch(r"[A-Za-z0-9_.]{1,30}", handle):
        raise ValueError("Provide a valid Instagram account name.")
    root = GRAPH + account
    headers = {"Authorization": "Bearer " + token}
    fields = "id,permalink,username,caption,timestamp,like_count,comments_count,media_type,media_url,children{media_type,media_url}"
    if smart and handle:
        # A self-lookup via Business Discovery can miss posts on the connected account.
        try:
            if (
                fetch(root, {"fields": "username"}, headers).get("username", "").lower()
                == handle.lower()
            ):
                handle = None
        except ValueError:
            pass
    cursor = ""
    for _ in range(16):
        page = "media.limit(25)"
        if cursor:
            if not re.fullmatch(r"[\w=+/-]+", cursor):
                raise ValueError("Unsupported page cursor.")
            page += ".after(" + cursor + ")"
        query = "username,followers_count," + page + "{" + fields + "}"
        if handle:
            query = "business_discovery.username(" + handle + "){" + query + "}"
        profile = fetch(root, {"fields": query}, headers)
        if handle:
            profile = profile.get("business_discovery") or {}
        media = profile.get("media") or {}
        for item in media.get("data", []):
            if urlsplit(item.get("permalink", "")).path.rstrip("/").split("/")[-1] != code:
                continue
            caption = item.get("caption") or ""
            username = item.get("username") or profile.get("username")
            fmt = item.get("media_type")
            meta = dict(
                provider="Instagram Graph API",
                format=fmt,
                description=caption,
                title=caption.splitlines()[0][:120] if caption else None,
                channel=username,
                channel_url="https://www.instagram.com/" + username + "/" if username else None,
                followers=profile.get("followers_count"),
                published=item.get("timestamp"),
                likes=item.get("like_count"),
                comments=item.get("comments_count"),
            )
            children = item.get("children") or {}
            if children.get("paging", {}).get("next"):
                notes.append("More carousel slides exist than the API returned on this page.")
            parts = children.get("data", []) if fmt == "CAROUSEL_ALBUM" else [item]
            return meta, parts
        paging = media.get("paging", {})
        cursor = paging.get("cursors", {}).get("after")
        if not cursor or not paging.get("next"):
            break
    raise ValueError(
        "Post absent from the accessible pages. Check the handle and account eligibility."
    )


def media_file(item, directory, index):
    url = item.get("media_url") or ""
    u = urlsplit(url)
    if (
        u.username is not None
        or u.port not in (None, 443)
        or u.scheme != "https"
        or not (u.hostname or "").endswith((".cdninstagram.com", ".fbcdn.net"))
    ):
        raise ValueError("No supported official media URL.")
    suffix = ".mp4" if item.get("media_type") == "VIDEO" else ".jpg"
    target = directory / (f"{index:03}" + suffix)
    fetch(url, dest=target)
    return target
