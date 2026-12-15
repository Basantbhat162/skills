"""Local, atomic API budgets shared across libraries and CLI processes."""

import json
import sqlite3
import time
from contextlib import closing, contextmanager
from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

DB = Path.home() / ".capture-link" / "usage.sqlite3"
CAP = {"instagram": 100, "youtube": 8000}
try:
    PACIFIC = ZoneInfo("America/Los_Angeles")
except ZoneInfoNotFoundError:
    PACIFIC = None


class Paused(Exception):
    """A local budget or a provider limit prevents a request."""


def cost(url):
    if url.startswith("https://graph.facebook.com/"):
        return "instagram", 1
    if url.startswith("https://www.googleapis.com/youtube/v3/"):
        method = url.split("/v3/", 1)[1]
        return "youtube", 50 if method == "captions" else 200 if method.startswith(
            "captions/"
        ) else 1
    return None, 0


def window(platform, now):
    if platform == "instagram":
        return now - 3600, 3600
    if PACIFIC:
        midnight = datetime.fromtimestamp(now, PACIFIC).replace(
            hour=0, minute=0, second=0, microsecond=0
        )
        return midnight.timestamp(), (midnight + timedelta(days=1)).timestamp() - now
    # Windows may lack the IANA timezone database. Cover even a 25-hour Pacific day.
    return now - 90000, 90000


@contextmanager
def ledger():
    try:
        DB.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with closing(sqlite3.connect(DB, timeout=10)) as conn, conn:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute(
                "CREATE TABLE IF NOT EXISTS usage (platform TEXT, stamp REAL, units INTEGER)"
            )
            conn.execute(
                "CREATE TABLE IF NOT EXISTS pauses (platform TEXT PRIMARY KEY, until REAL)"
            )
            yield conn
    except (sqlite3.Error, OSError) as exc:
        raise Paused("Cannot check local usage. Check access to the local quota database.") from exc


def local_time(stamp):
    return datetime.fromtimestamp(stamp).astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")


def budget(platform, units=0):
    """Charge before sending, including unsuccessful calls. Never store request details."""
    with ledger() as conn:
        now = time.time()
        start, period = window(platform, now)
        conn.execute("DELETE FROM usage WHERE platform=? AND stamp<?", (platform, start))
        used, first = conn.execute(
            "SELECT coalesce(sum(units),0),min(stamp) FROM usage WHERE platform=?", (platform,)
        ).fetchone()
        row = conn.execute("SELECT until FROM pauses WHERE platform=?", (platform,)).fetchone()
        until = row[0] if row and row[0] > now else 0
        if used + units > CAP[platform] or used >= CAP[platform]:
            release = (
                now + period
                if platform == "youtube" and PACIFIC
                else (first if first is not None else now) + period
            )
            until = max(until, release + 1)
        if units:
            if until:
                raise Paused(f"{platform} paused. Check again after {local_time(until)}.")
            conn.execute("INSERT INTO usage VALUES(?,?,?)", (platform, now, units))
        return CAP[platform] - used, until


def pause(platform, seconds):
    until = time.time() + seconds
    with ledger() as conn:
        conn.execute(
            "INSERT INTO pauses VALUES(?,?) ON CONFLICT(platform) DO UPDATE SET until=max(until,excluded.until)",
            (platform, until),
        )
        until = conn.execute("SELECT until FROM pauses WHERE platform=?", (platform,)).fetchone()[0]
    return until


def cooling_down(service):
    with ledger() as conn:
        return bool(
            conn.execute(
                "SELECT 1 FROM pauses WHERE platform=? AND until>?", (service, time.time())
            ).fetchone()
        )


def notice(headers):
    """Meta sends usage percentages for some calls only. Take the highest signal."""

    def metrics(value):
        if isinstance(value, list):
            for v in value:
                yield from metrics(v)
        elif isinstance(value, dict):
            for k, v in value.items():
                if k in (
                    "call_count",
                    "total_time",
                    "total_cputime",
                    "estimated_time_to_regain_access",
                ) and isinstance(v, (int, float)):
                    yield k, v
                else:
                    yield from metrics(v)

    high = minutes = 0
    for name in ("X-App-Usage", "X-Business-Use-Case-Usage", "X-Page-Usage"):
        try:
            for key, value in metrics(json.loads(headers.get(name, "{}"))):
                if key == "estimated_time_to_regain_access":
                    minutes = max(minutes, value)
                else:
                    high = max(high, value)
        except (ValueError, TypeError):
            continue
    if high >= 85 or minutes:
        pause("instagram", max(3600, minutes * 60))
        print("Meta reported high usage. Further Instagram API requests are paused.")


def limit(platform, headers, daily=False):
    delay = 3600 if platform == "instagram" else 900
    if daily:
        delay = window("youtube", time.time())[1] + 1
    retry = headers.get("Retry-After", "")
    if retry:
        try:
            delay = max(
                delay,
                int(retry)
                if retry.isdigit()
                else parsedate_to_datetime(retry).timestamp() - time.time(),
            )
        except (ValueError, TypeError, OverflowError):
            pass
    until = pause(platform, delay)
    raise Paused(f"{platform} API limit reached. Check again after {local_time(until)}.")


def describe(platform, count=0, captions=False):
    left, until = budget(platform)
    units = "calls" if platform == "instagram" else "units"
    note = f"{platform} local budget remaining: {left}/{CAP[platform]} {units}."
    if until:
        note += f" Paused until at least {local_time(until)}."
    if count:
        if platform == "youtube":
            estimate = count * (252 if captions else 2)
            note += f" {count} links, up to {estimate} units."
        else:
            estimate = 2 + 16 * count
            note += f" {count} links, up to {estimate} calls with pagination."
        if estimate > left:
            note += " May require multiple windows. Progress will be saved."
    print(note, flush=True)
    return until
