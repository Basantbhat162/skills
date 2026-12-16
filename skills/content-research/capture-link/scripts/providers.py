"""Metadata providers. Never persist credentials or signed media URLs."""

import getpass
import json
import os
import re
import sys
from collections import OrderedDict
from html.parser import HTMLParser
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

import quota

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
    platform, units = quota.cost(endpoint)
    if platform:
        quota.budget(platform, units)
    try:
        with build_opener(NoRedirect).open(req, timeout=25) as response:
            if platform == "instagram":
                quota.notice(response.headers)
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
        if kind == "vtt" and not platform and exc.code == 429:
            try:
                quota.limit("public-captions", exc.headers or {})
            except quota.Paused:
                raise ValueError("HTTP 429") from None
        if kind == "head" and exc.code == 429:
            quota.limit("creator-lookup", exc.headers or {})
        if platform == "youtube":
            try:
                details = json.loads(exc.read(16384))["error"]
                reasons = {row["reason"] for row in details.get("errors", [])}
            except Exception:
                reasons = set()
            if reasons & {"quotaExceeded", "dailyLimitExceeded"}:
                quota.limit(platform, exc.headers or {}, daily=True)
            if exc.code == 429 or reasons & {"rateLimitExceeded", "userRateLimitExceeded"}:
                quota.limit(platform, exc.headers or {})
        if platform == "instagram":
            quota.notice(exc.headers or {})
            try:
                error = json.loads(exc.read(16384))["error"]["code"]
            except Exception:
                error = None
            if exc.code == 429 or error in (4, 17, 32, 613, 80002):
                quota.limit(platform, exc.headers or {})
            reasons = {
                190: "Instagram connection expired or invalid. Renew the token privately.",
                10: "Meta denied access. Check Business Discovery permissions.",
                200: "Meta denied access. Check Business Discovery permissions.",
            }
            if error in reasons:
                raise ValueError(reasons[error]) from None
        raise ValueError(
            f"Provider returned HTTP {exc.code}. Check availability, access and quota."
        ) from None
    except (URLError, OSError, UnicodeError, json.JSONDecodeError):
        raise ValueError("Provider unavailable or returned invalid data.") from None


def youtube(vid, notes):
    root = "https://www.googleapis.com/youtube/v3/"
    key = credential("youtube")
    if not key:
        raise ValueError("YouTube Data API key required. Run --setup youtube privately.")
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
            channels = fetch(root + "channels", {"id": cid, "part": "statistics"}, headers)["items"]
            values = channels[0]["statistics"]
            if not values.get("hiddenSubscriberCount"):
                meta["subscribers"] = values.get("subscriberCount")
        except (ValueError, KeyError, IndexError):
            notes.append("Channel statistics unavailable.")
        return meta
    except KeyError:
        raise ValueError("Incomplete YouTube Data API response.") from None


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


def post_author(url, code):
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
    return handle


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
        print("Instagram API token required. Run --setup instagram privately.")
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


class InstagramBatch:
    """Ephemeral cache for one invocation. Never serialize signed URLs."""

    def __init__(self):
        self.account = None
        self.owner = None
        self.pages = OrderedDict()

    def page(self, root, query, headers):
        if query not in self.pages:
            self.pages[query] = fetch(root, {"fields": query}, headers)
            if len(self.pages) > 16:
                self.pages.popitem(last=False)
        return self.pages[query]


def instagram(url, code, handle, notes, smart=False, batch=None):
    token = credential("instagram")
    if not token:
        raise ValueError("Instagram API token required. Run --setup instagram privately.")
    batch = batch or InstagramBatch()
    batch.account = batch.account or connected_account(token)
    account = batch.account
    if handle and not re.fullmatch(r"[A-Za-z0-9_.]{1,30}", handle):
        raise ValueError("Provide a valid Instagram account name.")
    root = GRAPH + account
    headers = {"Authorization": "Bearer " + token}
    fields = "id,permalink,username,caption,timestamp,like_count,comments_count,media_type,media_url,thumbnail_url,children{id,media_type,media_url,thumbnail_url}"
    if smart:
        batch.owner = batch.owner or fetch(root, {"fields": "username"}, headers).get("username")
        owner = batch.owner
        if not owner:
            raise ValueError("Instagram profile unavailable. Run --check-instagram.")
        if not handle:
            if quota.cooling_down("creator-lookup"):
                raise quota.Paused(
                    "Instagram author lookup paused. Try again later or supply the creator handle."
                )
            try:
                handle = post_author(url, code)
            except (ValueError, OSError):
                pass  # Still allow an exact match on the connected account.
        if handle and owner.lower() == handle.lower():
            handle = None
    cursor = ""
    visited = set()
    for _ in range(16):
        page = "media.limit(25)"
        if cursor:
            if not re.fullmatch(r"[\w=+/-]+", cursor):
                raise ValueError("Unsupported page cursor.")
            page += ".after(" + cursor + ")"
        query = "username,followers_count," + page + "{" + fields + "}"
        if handle:
            query = "business_discovery.username(" + handle + "){" + query + "}"
        profile = batch.page(root, query, headers)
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
        if not cursor:
            break
        if cursor in visited:
            raise ValueError("Instagram repeated a page cursor. Search stopped before completion.")
        visited.add(cursor)
    else:
        raise ValueError("Reached the 16-page search limit. Older posts may remain.")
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
