"""Run with python -B tests/test_capture.py. No user credentials or network."""

import contextlib
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import capture
import catalog
import evidence
import previews
import providers
import quota
import visuals
from providers import fetch as real_fetch

YT = "https://youtu.be/AbcDEF_12-3"
IG = "https://www.instagram.com/p/Post_A/"
PIL = importlib.util.find_spec("PIL")
AV = importlib.util.find_spec("av")


class Library(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.library = self.root / "Source collection"
        db = patch.object(quota, "DB", self.root / "usage.sqlite3")
        db.start()
        self.addCleanup(db.stop)
        for key in ("credential", "fetch"):
            mock = patch.object(providers, key, return_value="")
            setattr(self, key, mock.start())
            self.addCleanup(mock.stop)
        self.credential.return_value = "123"
        self.title = None
        self.fetch.side_effect = self.response

    def response(self, url, params=None, headers=None, **kwargs):
        if url.endswith("/videos"):
            return {
                "items": [
                    {
                        "id": params["id"],
                        "snippet": {"title": self.title, "channelId": "test"},
                        "contentDetails": {},
                    }
                ]
            }
        if url.endswith("/channels"):
            return {"items": [{"statistics": {}}]}
        if url.startswith(providers.GRAPH):
            return {"media": {"data": [{"permalink": IG, "media_type": "IMAGE"}]}}
        raise AssertionError("Unexpected request")

    def youtube_pages(self, vid="AbcDEF_12-3"):
        return [self.response("/videos", {"id": vid}), self.response("/channels")]

    def run_capture(self, *args, exit=3):
        s = io.StringIO()
        with contextlib.redirect_stdout(s):
            status = capture.main(["--destination", str(self.library), *map(str, args)])
        self.assertEqual(status, exit, s.getvalue())
        return s.getvalue()

    def folder(self, n=0):
        return (self.library / capture.read(self.library / "library.json")[n]["path"]).parent

    def test_discover_author_after_profile_check(self):
        self.fetch.side_effect = [
            {"username": "other"},
            '<meta content="https://www.instagram.com/author.name/reel/Post_A/" property="og:url">',
            {
                "business_discovery": {
                    "username": "author.name",
                    "media": {
                        "data": [{"permalink": IG, "media_type": "VIDEO", "caption": "Caption"}]
                    },
                }
            },
        ]
        self.run_capture(IG, "--smart")
        self.assertIn(
            "business_discovery.username(author.name)", self.fetch.call_args.args[1]["fields"]
        )
        self.assertEqual(capture.read(self.folder() / "metadata.json")["channel"], "author.name")
        self.run_capture(IG, "--verify", exit=0)

    def test_no_credentials_no_capture(self):
        self.credential.return_value = ""
        with patch.object(previews, "inspect_video") as lookup:
            out = self.run_capture(IG, YT, "--smart", exit=1)
            lookup.assert_not_called()
        self.assertIn("--setup instagram", out)
        self.assertIn("--setup youtube", out)
        self.fetch.assert_not_called()
        self.assertFalse(self.library.exists())

    def test_no_fallback_on_api_failure(self):
        self.fetch.side_effect = ValueError("Denied")
        with (
            patch.object(previews, "inspect_video") as lookup,
            patch.object(providers, "post_author") as author,
        ):
            self.run_capture(YT, IG, "--smart", exit=1)
            lookup.assert_not_called()
            author.assert_not_called()
        self.assertFalse(self.library.exists())

    def test_no_fallback_for_absent_instagram_post(self):
        self.fetch.side_effect = [
            {"username": "other"},
            '<meta content="https://www.instagram.com/author/p/Post_A/" property="og:url">',
            {"business_discovery": {"media": {"data": []}}},
        ]
        self.run_capture(IG, "--smart", exit=1)
        self.assertFalse(self.library.exists())

    def test_cached_source_requires_api(self):
        self.run_capture(YT)
        self.credential.return_value = ""
        self.assertIn("--setup youtube", self.run_capture(YT, exit=1))
        self.run_capture(YT, "--verify", exit=0)

    def test_removed_flags_rejected(self):
        for option in (["--offline"], ["--no-api"], ["--instagram", "preview"]):
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                self.run_capture(YT, *option)
        self.fetch.assert_not_called()

    def test_authenticated_rolling_track(self):
        self.fetch.side_effect = [
            *self.youtube_pages(),
            b"WEBVTT\n\n00:00.100 --> 00:01.200 position:0%\n \nOne\n\n00:01.200 --> 00:01.210 position:0%\nOne\n\n00:01.210 --> 00:02.000 position:0%\nOne\nTwo\n",
        ]
        video = {
            "language": "en",
            "automatic_captions": {
                "en-orig": [{"url": "https://www.youtube.com/timedtext?private=abc", "ext": "vtt"}]
            },
        }
        with patch.object(previews, "inspect_video", return_value=video):
            self.run_capture(YT, "--smart")
        self.assertEqual(
            (self.folder() / "transcript.md").read_text().splitlines()[-2:],
            ["[00:00:00] One", "[00:00:01] Two"],
        )
        self.assertNotIn("private=", json.dumps(capture.read(self.folder() / "metadata.json")))

    @unittest.skipUnless(PIL, "needs Pillow")
    def test_storyboard_uses_only_preview_hosts(self):
        from PIL import Image

        data = io.BytesIO()
        Image.new("RGB", (40, 20), "blue").save(data, "JPEG")
        self.fetch.side_effect = [data.getvalue()]
        board = {
            "width": 20,
            "height": 20,
            "rows": 1,
            "columns": 2,
            "protocol": "mhtml",
            "fps": 1,
            "fragments": [
                {"url": "https://i.ytimg.com/tile"},
                {"url": "https://i.ytimg.com.invalid/other"},
            ],
        }
        sample = previews.storyboard(
            {"formats": [board], "duration": 4}, self.root, [(1, "click here")]
        )
        self.assertEqual(len(sample["files"]), 2)
        self.assertEqual(sample["missed"], 1)
        self.fetch.assert_called_once()
        self.assertTrue(sample["approximate_times"])

    def test_language_fallback_and_explicit_choice(self):
        for language in ("hi", "ar", "ko", "zh-Hant", "pt-BR", "es", "ta", "ja", "uk"):
            video = {
                "language": language,
                "automatic_captions": {
                    "en": [{"url": "https://www.youtube.com/c?tlang=en", "ext": "vtt"}],
                    language + "-orig": [{"url": "https://www.youtube.com/orig", "ext": "vtt"}],
                },
            }
            self.fetch.side_effect = [b"WEBVTT\n\n00:00.000 --> 00:02.000\nWords\n"]
            self.assertEqual(previews.track(video, None, "en")[2], language)
            with self.assertRaises(ValueError):
                previews.track(video, "en")

    def test_smart_recovery_keeps_notes(self):
        import re
        from urllib.parse import unquote

        self.title = "फ़िल्म / 电影: قصة #100% (A)?"
        self.run_capture(YT)
        folder = self.folder()
        self.assertTrue(folder.name.startswith("फ़िल्म 电影 قصة"))
        self.assertTrue(folder.name.endswith("AbcDEF_12-3"))
        self.assertNotRegex(folder.name, r'[\\/:?*<>|"]')
        link = re.search(r"\]\((.+?)\)", (self.library / "Library.md").read_text("utf8"))[1]
        self.assertTrue((self.library / unquote(link)).is_file())
        data = capture.read(folder / "metadata.json")
        data["visual_files"] = ["test.jpg"]
        (folder / "visuals").mkdir()
        (folder / "visuals/test.jpg").write_bytes(b"unchanged")
        data["visual_types"] = ["storyboard"]
        (folder / "visuals/sheet-01.jpg").write_bytes(b"sheet")
        capture.write(
            folder / "sampling.json",
            {"sheets": ["sheet-01.jpg"], "media": [{"type": "storyboard", "files": ["test.jpg"]}]},
        )
        obs = self.root / "notes.json"
        records = [{"file": "test.jpg", "observed": "A white title on a dark background."}]
        capture.write(obs, records)
        capture.finish(folder, data, obs)
        import hashlib

        legacy = (
            "youtube-" + data["id"] + "-" + hashlib.sha256(data["url"].encode()).hexdigest()[:8]
        )
        folder.rename(folder.with_name(legacy))
        video = {
            "language": "hi",
            "automatic_captions": {
                "hi-orig": [{"url": "https://www.youtube.com/orig", "ext": "vtt"}]
            },
        }
        self.fetch.side_effect = [
            *self.youtube_pages(),
            ValueError("Temporary error"),
            "WEBVTT\n\n00:00.000 --> 00:02.000\nनमस्ते\n".encode(),
            *self.youtube_pages(),
        ]
        with (
            patch.object(previews, "inspect_video", return_value=video) as lookup,
            patch.object(previews.time, "sleep"),
        ):
            self.assertIn("recovered transcript", self.run_capture(YT, "--smart"))
            self.assertIn("reused", self.run_capture(YT, "--smart"))
            lookup.assert_called_once()
        self.assertEqual(self.folder(), folder)
        self.assertEqual((folder / "visuals/test.jpg").read_bytes(), b"unchanged")
        self.assertEqual(capture.read(folder / "observations.json"), records)
        self.assertIn("नमस्ते", (folder / "transcript.md").read_text("utf8"))
        self.run_capture(YT, "--verify", exit=0)

    def test_rate_limit_pauses_captions(self):
        self.fetch.side_effect = [
            *self.youtube_pages(),
            ValueError("HTTP 429"),
            *self.youtube_pages("123456789ab"),
        ]
        video = {
            "language": "hi",
            "automatic_captions": {
                "hi-orig": [{"url": "https://www.youtube.com/orig", "ext": "vtt"}]
            },
        }
        with patch.object(previews, "inspect_video", return_value=video):
            out = self.run_capture(YT, "https://youtu.be/123456789ab", "--smart")
        self.assertEqual(self.fetch.call_count, 5)
        self.assertIn("rate limit", out)
        self.assertEqual(len(capture.read(self.library / "library.json")), 2)

    def test_skip_instagram(self):
        self.title = "Same"
        output = self.run_capture(IG, YT, "https://youtu.be/123456789ab", "--instagram", "skip")
        self.assertIn("1 skipped", output)
        self.assertFalse((self.library / "Instagram").exists())
        self.assertEqual(len(list((self.library / "YouTube").iterdir())), 2)
        self.assertTrue(all(call.args[0] == "youtube" for call in self.credential.call_args_list))

    def test_mixed_batch_one_connection(self):
        self.credential.side_effect = lambda key: "123" if key == "youtube" else ""
        self.run_capture(IG, YT, exit=1)
        self.assertFalse((self.library / "Instagram").exists())
        self.assertEqual(
            capture.read(self.folder() / "metadata.json")["provider"], "YouTube Data API"
        )

    def test_account_detection(self):
        self.credential.return_value = ""
        self.fetch.side_effect = [
            {"data": [{"instagram_business_account": {"id": "123"}}]},
            {
                "data": [
                    {"instagram_business_account": {"id": "123"}},
                    {"instagram_business_account": {"id": "124"}},
                ]
            },
        ]
        self.assertEqual(providers.connected_account("sample"), "123")
        with self.assertRaisesRegex(ValueError, "Multiple Pages"):
            providers.connected_account("sample")

    def test_connection_guidance(self):
        self.credential.side_effect = lambda key: {
            "instagram": "private-sample",
            "account": "123",
        }.get(key, "")
        self.fetch.side_effect = [
            {
                "data": [
                    {"permission": p, "status": "granted"}
                    for p in ("instagram_basic", "pages_read_engagement")
                ]
            },
            {"username": "sample"},
        ]
        out = self.run_capture("--check-instagram")
        self.assertIn("instagram_manage_insights", out)
        self.assertNotIn("private-sample", out)
        self.assertFalse(self.library.exists())

    def test_33_links_resume_10(self):
        urls = [f"https://youtu.be/{n:011}" for n in range(33)]
        self.run_capture(*urls[:10])
        batch = self.root / "links.txt"
        batch.write_text("\n".join(urls), encoding="utf-8")
        out = self.run_capture("--list", batch)
        self.assertEqual(out.count(" reused "), 10)
        self.assertEqual(out.count(" saved "), 23)
        self.assertEqual(len(capture.read(self.library / "library.json")), 33)
        self.fetch.reset_mock()
        self.run_capture(*urls, "--verify", exit=0)
        self.fetch.assert_not_called()

    def test_duplicate_and_invalid(self):
        out = self.run_capture(
            "bad", YT + "?t=42", "https://youtube.com/shorts/AbcDEF_12-3", IG, exit=1
        )
        self.assertIn("duplicate", out)
        self.assertEqual(len(capture.read(self.library / "library.json")), 2)

    def test_corruption(self):
        self.run_capture(YT)
        (self.folder() / "description.md").write_text("edited")
        self.run_capture(YT, "--verify", exit=1)
        self.assertIn("incomplete", self.run_capture(YT, exit=1))

    def test_large_track_and_long_time(self):
        track = self.root / "source.vtt"
        track.write_text(
            "WEBVTT\n\nNOTE "
            + "a" * 4600000
            + "\n\n03:57:06.100 --> 03:57:08.000\nFinal example\n",
            encoding="utf-8",
        )
        self.run_capture(YT, "--transcript", track)
        self.assertIn("[03:57:06] Final example", (self.folder() / "transcript.md").read_text())
        self.assertEqual(track.read_bytes(), (self.folder() / "original-captions.txt").read_bytes())

    def test_untimed(self):
        path = self.root / "notes.txt"
        path.write_text("Original words", encoding="utf-8")
        self.run_capture(IG, "--transcript", path)
        self.assertIn("Original words", (self.folder() / "transcript.md").read_text())

    def test_missing_video(self):
        self.fetch.side_effect = [{"items": []}]
        self.run_capture(YT, exit=1)
        self.assertFalse(self.library.exists())

    def test_official_responses(self):
        self.credential.return_value = "test-only"
        self.fetch.side_effect = [
            {
                "items": [
                    {
                        "id": "AbcDEF_12-3",
                        "snippet": {
                            "title": "Sample",
                            "description": "https://example.org/guide",
                            "channelTitle": "Demo",
                            "channelId": "abc",
                        },
                        "statistics": {"likeCount": "0"},
                        "contentDetails": {"duration": "PT4M"},
                    }
                ]
            },
            {"items": [{"statistics": {"subscriberCount": "12300"}}]},
            {
                "items": [
                    {"id": "auto", "snippet": {"language": "en", "trackKind": "ASR"}},
                    {"id": "manual", "snippet": {"language": "en"}},
                ]
            },
            b"WEBVTT\n\n00:01.000 --> 00:02.000\nDemo\n",
        ]
        self.run_capture(YT, "--captions")
        self.assertTrue(self.fetch.call_args.args[0].endswith("/manual"))
        meta = capture.read(self.folder() / "metadata.json")
        self.assertEqual((meta["likes"], meta["subscribers"]), ("0", "12300"))
        self.assertIn("example.org", (self.folder() / "resources.md").read_text())
        self.assertNotIn("test-only", json.dumps(meta))

    def test_graph_after_cursor_only_and_repeated(self):
        page = {"media": {"data": [], "paging": {"cursors": {"after": "next_page"}}}}
        self.fetch.side_effect = [page, page]
        out = self.run_capture(IG, exit=1)
        self.assertIn("repeated", out)
        self.assertEqual(self.fetch.call_count, 2)

    def test_page_four_and_reuse(self):
        second = "https://www.instagram.com/reel/B/"
        self.fetch.side_effect = [
            {"media": {"data": [], "paging": {"cursors": {"after": str(i)}}}} for i in range(3)
        ] + [{"media": {"data": [{"permalink": IG}, {"permalink": second}]}}]
        self.run_capture(IG, second)
        self.assertEqual(self.fetch.call_count, 4)
        self.assertEqual(len(capture.read(self.library / "library.json")), 2)

    @unittest.skipUnless(PIL, "requires Pillow")
    def test_video_with_only_thumbnail(self):
        from PIL import Image

        def stub(url, *args, **kwargs):
            if "dest" in kwargs:
                Image.new("RGB", (40, 40), "blue").save(kwargs["dest"])
                return
            return {
                "media": {
                    "data": [
                        {
                            "permalink": IG,
                            "media_type": "VIDEO",
                            "thumbnail_url": "https://img.cdninstagram.com/a?secret=123",
                        }
                    ]
                }
            }

        self.fetch.side_effect = stub
        self.run_capture(IG, "--instagram-media", exit=5)
        data = capture.read(self.folder() / "metadata.json")
        self.assertEqual(data["visual_types"], ["cover"])
        self.assertFalse(data["transcript_source"])
        self.assertNotIn("secret", json.dumps(data))
        self.assertIn("no media URL", data["notes"][0])
        self.run_capture(IG, "--verify", exit=5)
        obs = self.root / "observations.json"
        capture.write(obs, [{"file": "cover-001.jpg", "observed": "A blue cover."}])
        self.run_capture(IG, "--finish", obs)
        self.assertIn("cover only", (self.library / "Library.md").read_text("utf8"))
        self.assertIn("Cover only, no video or audio: 1", self.run_capture(IG, "--verify", exit=0))
        part = {"media_type": "VIDEO", "media_url": "https://img.cdninstagram.com/v"}
        source = ({"provider": "Instagram Graph API", "format": "VIDEO"}, [part])
        with patch.object(providers, "instagram", return_value=source):
            with patch.object(providers, "media_file", side_effect=ValueError("expired")):
                self.assertIn("kept existing cover", self.run_capture(IG, "--smart"))
            self.run_capture(IG, "--verify", exit=0)

            def sample(source, folder, *args):
                folder.mkdir()
                Image.new("RGB", (40, 40), "green").save(folder / "frame.jpg")
                return {"files": ["frame.jpg"], "type": "video"}

            with (
                patch.object(
                    providers, "media_file", return_value=self.folder() / "visuals/cover-001.jpg"
                ),
                patch.object(visuals, "sample", side_effect=sample),
            ):
                self.run_capture(IG, "--smart", exit=5)
            self.assertEqual(
                capture.read(self.folder() / "metadata.json")["visual_types"], ["video"]
            )
            self.run_capture(IG, "--verify", exit=5)

    def test_200_instagram_calls_resume_and_isolate(self):
        import re

        links = [f"https://www.instagram.com/author{i}/p/item{i}/" for i in range(200)]
        requests = []

        def simulate(url, params, headers):
            if url.startswith(providers.GRAPH):
                quota.budget("instagram", 1)
                i = int(re.search(r"author(\d+)", params["fields"])[1])
                requests.append(i)
                return {"business_discovery": {"media": {"data": [{"permalink": links[i]}]}}}
            return self.response(url, params, headers)

        self.fetch.side_effect = simulate
        with patch.object(quota.time, "time", return_value=1800000000):
            output = self.run_capture(*links, YT, links[0], exit=4)
            self.assertIn("100 pending", output)
            self.assertEqual(len(requests), 100)
            self.assertEqual(len(capture.read(self.library / "library.json")), 101)
            self.run_capture(*links, YT, exit=4)
            self.assertEqual(len(requests), 100)
        with patch.object(quota.time, "time", return_value=1800003602):
            output = self.run_capture(*links, YT)
            self.assertEqual(output.count("already completed"), 101)
            self.assertEqual(requests, list(range(200)))
            self.assertFalse(list(self.library.glob(".capture-progress*")))
            self.assertEqual(len(capture.read(self.library / "library.json")), 201)

    def test_estimate_is_local_and_deduplicated(self):
        urls = [f"https://youtu.be/{i:011}" for i in range(200)]
        report = self.run_capture(*urls, urls[0], "--estimate", exit=0)
        self.assertIn("200 links, up to 400 units", report)
        self.fetch.assert_not_called()
        self.credential.assert_not_called()
        self.assertFalse(self.library.exists())

    def test_real_request_guard_precedes_transport(self):
        from urllib.error import HTTPError

        endpoint = providers.GRAPH + "123"
        with patch.object(providers, "build_opener") as opener:
            opener.return_value.open.side_effect = HTTPError(
                endpoint, 400, "limit", {}, io.BytesIO(b'{"error":{"code":80002}}')
            )
            with self.assertRaises(quota.Paused):
                real_fetch(endpoint)
            with self.assertRaises(quota.Paused):
                real_fetch(endpoint)
            opener.return_value.open.assert_called_once()
            self.assertEqual(quota.budget("instagram")[0], 99)
            self.assertEqual(quota.budget("youtube")[0], 8000)

    def test_real_youtube_quota_error(self):
        from urllib.error import HTTPError

        endpoint = "https://www.googleapis.com/youtube/v3/captions/demo"
        with patch.object(providers, "build_opener") as opener:
            opener.return_value.open.side_effect = HTTPError(
                endpoint,
                403,
                "limit",
                {},
                io.BytesIO(b'{"error":{"errors":[{"reason":"quotaExceeded"}]}}'),
            )
            with self.assertRaises(quota.Paused):
                real_fetch(endpoint)
            with self.assertRaises(quota.Paused):
                real_fetch(endpoint)
            opener.return_value.open.assert_called_once()
            self.assertEqual(quota.budget("youtube")[0], 7800)

    def test_youtube_costs_and_limits(self):
        base = "https://www.googleapis.com/youtube/v3/"
        self.assertEqual(
            [quota.cost(base + x)[1] for x in ("videos", "channels", "captions", "captions/id")],
            [1, 1, 50, 200],
        )
        quota.budget("youtube", 7900)
        with self.assertRaises(quota.Paused):
            quota.budget("youtube", 200)
        self.assertEqual(quota.budget("youtube")[0], 100)
        self.assertEqual(quota.budget("instagram")[0], 100)

    def test_usage_threshold_and_retry(self):
        quota.notice({"X-Business-Use-Case-Usage": '{"1":[{"total_cputime":86}]}'})
        with self.assertRaises(quota.Paused):
            quota.budget("instagram", 1)
        with self.assertRaises(quota.Paused):
            quota.limit("youtube", {"Retry-After": "7200"})
        self.assertGreater(quota.budget("youtube")[1], quota.time.time() + 7100)

    def test_graph_pagination(self):
        self.credential.return_value = "123"
        self.fetch.side_effect = [
            {
                "business_discovery": {
                    "media": {
                        "data": [],
                        "paging": {"next": "ignored", "cursors": {"after": "cursor"}},
                    }
                }
            },
            {
                "business_discovery": {
                    "username": "creator",
                    "followers_count": 1234,
                    "media": {
                        "data": [
                            {
                                "permalink": IG,
                                "media_type": "CAROUSEL_ALBUM",
                                "caption": "Tiles",
                                "children": {
                                    "data": [
                                        {"media_type": "IMAGE", "media_url": "private-query"},
                                        {"media_type": "VIDEO"},
                                    ]
                                },
                            }
                        ]
                    },
                }
            },
        ]
        self.run_capture(IG, "--handle", "creator", "--instagram-media")
        meta = capture.read(self.folder() / "metadata.json")
        self.assertEqual(meta["followers"], 1234)
        self.assertNotIn("private-query", json.dumps(meta))
        self.assertEqual(sum("reserved" in x for x in meta["notes"]), 2)

    def test_refresh_and_recovery(self):
        self.run_capture(YT)
        folder = self.folder()
        folder.rename(folder.with_name("." + folder.name + ".previous"))
        self.assertIn("reused", self.run_capture(YT))
        self.run_capture(YT, "--refresh")
        self.assertTrue(list((self.library / ".history").glob("*/*/metadata.json")))

    def test_repeated_speech(self):
        vtt = "00:00.000 --> 00:02.000\nSame\n\n00:01.000 --> 00:03.000\nSame\n\n00:20.000 --> 00:21.000\nSame"
        self.assertEqual(visuals.parse(vtt), [(0, "Same"), (20, "Same")])

    def test_foreign_index_preserved(self):
        self.library.mkdir()
        file = self.library / "Library.md"
        file.write_text("Keep this")
        with self.assertRaises(ValueError):
            self.run_capture(YT)
        self.assertEqual(file.read_text(), "Keep this")

    def test_more_limited_refresh_preserves_evidence(self):
        path = self.root / "spoken.txt"
        path.write_text("Example words")
        self.run_capture(YT, "--transcript", path)
        self.run_capture(YT, "--refresh", exit=1)
        self.run_capture(YT, "--verify", exit=0)
        self.assertTrue((self.folder() / "transcript.md").exists())

    def test_timestamp_parsing(self):
        rows = visuals.parse(
            "1\n00:00:01,100 --> 00:00:04,000\nHello\n\n2\n00:00:04,300 --> 00:00:05,000\nWorld"
        )
        self.assertEqual(rows, [(1.1, "Hello"), (4.3, "World")])

    @unittest.skipUnless(PIL, "needs Pillow")
    def test_slides_and_review(self):
        from PIL import Image

        self.fetch.side_effect = lambda *args, **kwargs: {
            "media": {
                "data": [
                    {
                        "permalink": IG,
                        "media_type": "CAROUSEL_ALBUM",
                        "children": {"data": [{"media_type": "IMAGE"}] * 3},
                    }
                ]
            }
        }
        args = [IG]
        for i, c in enumerate(("red", "green", "blue")):
            path = self.root / f"{i}.png"
            Image.new("RGB", (100, 200), c).save(path)
            args += ["--media", path]
        self.run_capture(*args, exit=5)
        self.assertIn("reused", self.run_capture(*args, exit=5))
        folder = self.folder()
        self.assertEqual(
            capture.read(folder / "metadata.json")["visual_files"],
            ["slide-001.jpg", "slide-002.jpg", "slide-003.jpg"],
        )
        obs = self.root / "reviews.json"
        capture.write(obs, [{"file": "absent.jpg", "observed": "Unseen"}])
        self.run_capture(IG, "--finish", obs, exit=1)
        capture.write(obs, [{"file": "slide-001.jpg", "observed": "A red slide."}])
        self.assertIn("media 2, media 3", self.run_capture(IG, "--finish", obs, exit=1))
        self.run_capture(IG, "--verify", exit=5)
        records = [
            {"file": f"slide-{i:03}.jpg", "observed": f"A {color} slide."}
            for i, color in enumerate(("red", "green", "blue"), 1)
        ]
        capture.write(obs, records)
        self.run_capture(IG, "--finish", obs, exit=0)
        self.run_capture(IG, "--verify", exit=0)
        capture.write(obs, records[:1])
        self.run_capture(IG, "--finish", obs, exit=1)
        self.assertEqual(capture.read(folder / "observations.json"), records)
        self.run_capture(IG, "--verify", exit=0)
        self.assertIn("red slide", (folder / "visual-details.md").read_text(encoding="utf8"))

    @unittest.skipUnless(PIL, "needs Pillow")
    def test_partial_storyboard_needs_saved_notes_per_sheet(self):
        from PIL import Image

        def storyboard(video, folder, rows):
            folder.mkdir()
            files = [f"frame-{n}.jpg" for n in range(13)]
            for n, name in enumerate(files):
                Image.new("RGB", (40, 40), (0, n * 20, 0)).save(folder / name)
            return {
                "files": files,
                "type": "storyboard",
                "missed": 0,
                "frames": [{"file": name, "time": i} for i, name in enumerate(files)],
            }

        with (
            patch.object(previews, "inspect_video", return_value={"id": "example"}),
            patch.object(previews, "track", side_effect=ValueError("No usable caption")),
            patch.object(previews, "storyboard", side_effect=storyboard),
        ):
            self.run_capture(YT, "--smart", exit=5)
        folder = self.folder()
        self.run_capture(IG)
        self.fetch.reset_mock()
        out = self.run_capture(YT, IG, "--verify", exit=5)
        self.assertIn("0 recorded, 1 pending, 1 unavailable", out)
        self.assertIn("inspection pending", (self.library / "Library.md").read_text("utf8"))
        obs = self.root / "notes.json"
        records = [
            {"file": "frame-0.jpg", "observed": "The screen is black."},
            {"file": "frame-12.jpg", "observed": "绿色的背景"},
        ]
        for invalid in [
            [],
            records[:1],
            [records[0], {"file": "frame-12.jpg", "observed": "pending"}],
        ]:
            capture.write(obs, invalid)
            self.run_capture(YT, "--finish", obs, exit=1)
        capture.write(obs, records)
        with patch.object(capture, "finish", side_effect=OSError("interrupted")):
            self.run_capture(YT, "--finish", obs, exit=1)
        self.run_capture(YT, "--verify", exit=5)
        self.run_capture(YT, "--finish", obs)
        self.assertIn("1 recorded, 0 pending", self.run_capture(YT, "--verify", exit=0))
        self.fetch.assert_not_called()
        report = folder / "visual-details.md"
        self.assertIn("~00:00:12", report.read_text("utf8"))
        report.write_text("Inspection pending.")
        self.run_capture(YT, "--verify", exit=1)
        capture.report(folder, capture.read(folder / "metadata.json"))
        self.assertIn("does not match", self.run_capture(YT, "--verify", exit=5))

    @unittest.skipUnless(PIL and AV, "needs Pillow and PyAV")
    def test_silent_scene(self):
        import av
        from PIL import Image

        path = self.root / "silent.mp4"
        with av.open(str(path), "w") as container:
            stream = container.add_stream("mpeg4", rate=5)
            stream.width, stream.height = 160, 120
            for i in range(50):
                image = Image.new("RGB", (160, 120), "red" if 20 <= i < 25 else "blue")
                container.mux(stream.encode(av.VideoFrame.from_image(image)))
            container.mux(stream.encode())
        self.run_capture(YT, "--media", path, exit=5)
        samples = capture.read(self.folder() / "sampling.json")["media"][0]["frames"]
        self.assertTrue(any(4 <= s["time"] < 5 for s in samples))
        self.assertLess(len(samples), 10)

    def test_offline_install_and_locked_library(self):
        self.run_capture("--self-test", exit=0)
        with catalog.writer(self.library):
            with self.assertRaisesRegex(ValueError, "busy"):
                self.run_capture(IG)
        self.fetch.assert_not_called()
        self.credential.assert_not_called()
        self.run_capture(IG)
        self.assertIn("Metadata only", (self.library / "Library.md").read_text("utf8"))

    def test_library_html_escapes_and_never_opens(self):
        self.title = "</td><script>alert(1)</script> \u2014 \u0939\u093f\u0928\u094d\u0926\u0940"
        self.run_capture(YT)
        self.assertFalse((self.library / "Library.html").exists())
        self.fetch.reset_mock()
        self.run_capture("--html", exit=0)
        page = (self.library / "Library.html").read_text("utf8")
        self.assertNotIn("<script>alert", page)
        self.assertIn("\u0939\u093f\u0928\u094d\u0926\u0940", page)
        self.assertIn("timeline.md", page)
        self.assertIn("default-src 'none'", page)
        self.run_capture("--verify", exit=0)
        self.fetch.assert_not_called()
        (self.folder() / "timeline.md").write_text("edited")
        self.run_capture("--verify", exit=1)

    def test_legacy_upgrade_without_network(self):
        self.run_capture(YT)
        f = self.folder()
        data = capture.read(f / "metadata.json")
        del data["schema_version"]
        (f / "timeline.md").unlink()
        capture.write(f / "metadata.json", data)
        capture.write(f / "verification.json", {"format": 1, "files": capture.hashes(f)})
        self.fetch.reset_mock()
        self.run_capture("--upgrade")
        self.assertTrue((f / "timeline.md").is_file())
        self.assertIn("already current", self.run_capture("--upgrade"))
        self.run_capture("--verify", exit=0)
        self.fetch.assert_not_called()

    def test_multilingual_cues_and_timelines(self):
        self.assertEqual(
            visuals.moments(
                [
                    (0, "Intro"),
                    (2, "\u70b9\u51fb"),
                    (3, "\u0926\u0947\u0916"),
                    (4, "\u0645\u062b\u0627\u0644"),
                ]
            ),
            [0, 2, 3, 4],
        )
        vtt = "00:00.000 --> 00:01.000 position:0%\nHello\n\n00:01.000 --> 00:02.000\nHello \u0926\u0941\u0928\u093f\u092f\u093e"
        self.assertEqual(visuals.parse(vtt), [(0, "Hello \u0926\u0941\u0928\u093f\u092f\u093e")])
        item = {
            "title": "Test",
            "id": "123",
            "url": IG,
            "notes": [],
            "transcript_source": "local Whisper",
            "coverage": "Limited",
        }
        capture.write(
            self.root / "transcript.md",
            "# Media 1 \u00b7 en\n\n[00:00:00] You\n\n# Media 2 \u00b7 ja\n\n[00:00:00] \u3053\u3093\u306b\u3061\u306f\u4e16\u754c\n[00:01:23] Last line",
        )
        media = {
            "media": [
                {
                    "type": "video",
                    "index": i,
                    "seconds": 100,
                    "files": [f"{i}.jpg"],
                    "frames": [{"time": 1, "file": f"{i}.jpg"}],
                }
                for i in [1, 2]
            ]
        }
        item["speech_check"], audio = evidence.assess(self.root, item, media)
        self.assertEqual([1], item["speech_check"]["unverified"])
        self.assertEqual(1, len(item["speech_check"]["gaps"]))
        timeline = evidence.timeline(self.root, item, media, [], audio)
        first, second = timeline.split("## Media 2")
        self.assertNotIn(" You", first)
        self.assertNotIn("\u3053\u3093\u306b\u3061\u306f", first)
        self.assertIn("\u3053\u3093\u306b\u3061\u306f", second)
        self.assertNotIn("Last line", second)
        media["media"][1]["frames"][0]["time"] = 105
        with self.assertRaisesRegex(ValueError, "outside"):
            evidence.assess(self.root, item, media)

    def test_safe_failure_list_and_storage(self):
        output = self.run_capture("--estimate", YT, YT, exit=0)
        self.assertIn("storage for 1", output)
        self.run_capture(YT, "https://example.invalid/?token=SECRET", exit=1)
        batch = (self.library / "Last-capture.md").read_text("utf8")
        self.assertIn("invalid link", batch)
        self.assertNotIn("SECRET", batch)
        self.assertNotIn(
            "SECRET", evidence.clean("https://example.invalid/?access_token=SECRET&x=2")
        )

    @unittest.skipUnless(PIL, "needs Pillow")
    def test_carousel_repairs_only_missing_ids(self):
        from PIL import Image

        def source(*args):
            return {"format": "CAROUSEL_ALBUM", "provider": "Instagram Graph API"}, parts

        parts = [
            {"id": "10", "media_type": "IMAGE", "media_url": "one"},
            {"id": "20", "media_type": "IMAGE"},
        ]

        def image(part, folder, index):
            if not part.get("media_url"):
                raise ValueError("Missing")
            path = folder / f"{index}.jpg"
            Image.new("RGB", (120, 180), "blue").save(path)
            return path

        notes = self.root / "notes.json"
        capture.write(notes, [{"file": "slide-001.jpg", "observed": "Blue square."}])
        with (
            patch.object(providers, "instagram", side_effect=source),
            patch.object(providers, "media_file", side_effect=image) as fetch,
        ):
            self.run_capture(IG, "--smart", "--no-ocr", exit=5)
            self.run_capture(IG, "--finish", notes)
            old = (self.folder() / "visuals/slide-001.jpg").read_bytes()
            fetch.reset_mock()
            parts[1]["media_url"] = "two"
            parts[1]["id"] = "21"
            self.run_capture(IG, "--smart", "--no-ocr")
            fetch.assert_not_called()
            parts[1]["id"] = "20"
            self.assertIn("recovered carousel", self.run_capture(IG, "--smart", "--no-ocr", exit=5))
            self.assertEqual(fetch.call_count, 1)
            self.assertEqual(fetch.call_args.args[2], 2)
            self.assertEqual(old, (self.folder() / "visuals/slide-001.jpg").read_bytes())
            self.assertEqual(capture.read(notes), capture.read(self.folder() / "observations.json"))
            self.run_capture(IG, "--verify", exit=5)

    @unittest.skipUnless(PIL, "needs Pillow")
    def test_local_ocr_is_bounded_and_optional(self):
        from subprocess import CompletedProcess

        from PIL import Image

        folder = self.root / "visuals"
        folder.mkdir()
        files = [f"{n}.jpg" for n in range(9)]
        for f in files:
            Image.new("RGB", (80, 80), "red").save(folder / f)
        sampling = {"media": [{"type": "image", "files": files}]}
        with (
            patch.object(evidence.shutil, "which", return_value="tesseract"),
            patch.object(evidence.subprocess, "run") as run,
        ):
            run.side_effect = [CompletedProcess([], 0, b"eng\nhin\n")] + [
                CompletedProcess([], 0, b"Demo text")
            ] * 6
            self.assertEqual(
                evidence.screen_check(self.root, sampling, "hi", False)["ocr"], "disabled"
            )
            run.assert_not_called()
            results = evidence.screen_check(self.root, sampling, "hi")
            self.assertEqual(results["ocr"], "hin+eng")
            self.assertEqual(7, run.call_count)
            self.assertEqual(6, sum(bool(r.get("text")) for r in results["samples"].values()))
            self.assertTrue(all("warning" in r for r in results["samples"].values()))

    def test_paragraphs_preserve_language_and_timing(self):
        f = self.root / "cues.vtt"
        f.write_text(
            "[00:01] Hello\n[00:02] \u0935\u093f\u0936\u094d\u0935\n[01:30] Another cue",
            encoding="utf8",
        )
        self.run_capture(YT, "--transcript", f)
        text = (self.folder() / "reading.md").read_text("utf8")
        self.assertIn("Hello \u0935\u093f\u0936\u094d\u0935\n\n[00:01:30]", text)
        self.assertEqual(f.read_bytes(), (self.folder() / "original-captions.txt").read_bytes())
        self.assertIn("long intervals", (self.folder() / "timeline.md").read_text("utf8"))
        self.run_capture("--verify", exit=0)

    def test_redact_auth_values(self):
        for example in [
            "Bearer SECRET",
            "YOUTUBE_API_KEY=SECRET",
            "instagram_access_token: SECRET",
            "?sig=SECRET",
        ]:
            self.assertNotIn("SECRET", evidence.clean(example))

    def test_upgrade_while_reusing_old_record(self):
        path = self.root / "input.txt"
        path.write_text("A creator caption")
        self.run_capture(YT, "--transcript", path)
        folder = self.folder()
        item = capture.read(folder / "metadata.json")
        del item["schema_version"]
        (folder / "timeline.md").unlink()
        capture.write(folder / "metadata.json", item)
        capture.write(folder / "verification.json", {"format": 1, "files": capture.hashes(folder)})
        self.assertIn("reused", self.run_capture(YT, "--smart"))
        self.assertTrue((folder / "timeline.md").is_file())
        self.run_capture("--verify", exit=0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
