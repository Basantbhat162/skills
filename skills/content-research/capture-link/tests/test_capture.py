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
import previews
import providers
import visuals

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
        for key in ("credential", "fetch"):
            mock = patch.object(providers, key, return_value="")
            setattr(self, key, mock.start())
            self.addCleanup(mock.stop)
        self.fetch.side_effect = AssertionError("No network expected")

    def run_capture(self, *args, exit=3):
        s = io.StringIO()
        with contextlib.redirect_stdout(s):
            status = capture.main(["--destination", str(self.library), *map(str, args)])
        self.assertEqual(status, exit, s.getvalue())
        return s.getvalue()

    def folder(self, n=0):
        return (self.library / capture.read(self.library / "library.json")[n]["path"]).parent

    def test_discover_author_and_upgrade_old_bookmark(self):
        self.run_capture(IG, "--offline")
        self.credential.return_value = "123"
        self.fetch.side_effect = [
            '<meta content="https://www.instagram.com/author.name/reel/Post_A/" property="og:url">',
            {"username": "other"},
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
        self.assertIn("reused", self.run_capture(IG, "--smart"))
        self.assertIn("separate", self.run_capture(IG, "--smart", "--no-api", exit=1))
        self.run_capture(IG, "--verify", exit=0)

    def test_wrong_post_ignored(self):
        self.fetch.side_effect = [
            '<meta property="og:url" content="https://www.instagram.com/wrong/p/Another/">'
        ]
        self.assertIn("link only", self.run_capture(IG, "--smart", "--no-api"))
        self.credential.assert_not_called()
        self.assertIsNone(capture.read(self.folder() / "metadata.json")["channel"])

    @unittest.skipUnless(PIL, "needs Pillow")
    def test_preview_only_then_upgrade(self):
        from PIL import Image

        page = (
            '<meta property="og:url" content="https://www.instagram.com/author/p/Post_A/">'
            '<meta property="og:image" content="https://img.cdninstagram.com/cover.jpg?private=123">'
        )

        def preview(url, **kwargs):
            if "dest" in kwargs:
                Image.new("RGB", (20, 20)).save(kwargs["dest"])
            else:
                return page

        self.fetch.side_effect = preview
        self.run_capture(IG, "--smart", "--no-api")
        self.credential.assert_not_called()
        record = capture.read(self.folder() / "metadata.json")
        self.assertEqual(record["visual_files"], ["cover.jpg"])
        self.assertNotIn("private=", json.dumps(record))
        self.credential.return_value = "123"
        self.fetch.side_effect = [
            page,
            {"username": "author"},
            {
                "media": {
                    "data": [
                        {
                            "permalink": IG,
                            "media_type": "IMAGE",
                            "media_url": "https://img.cdninstagram.com/photo",
                        }
                    ]
                }
            },
        ]
        with patch.object(
            providers, "media_file", return_value=self.folder() / "visuals" / "cover.jpg"
        ):
            self.run_capture(IG, "--smart", exit=0)
        self.assertEqual(capture.read(self.folder() / "metadata.json")["visual_types"], ["image"])

    def test_no_api_rolling_track(self):
        self.fetch.side_effect = [
            {"title": "Test"},
            b"WEBVTT\n\n00:00.100 --> 00:01.200 position:0%\n \nOne\n\n00:01.200 --> 00:01.210 position:0%\nOne\n\n00:01.210 --> 00:02.000 position:0%\nOne\nTwo\n",
        ]
        video = {
            "language": "en",
            "automatic_captions": {
                "en-orig": [{"url": "https://www.youtube.com/timedtext?private=abc", "ext": "vtt"}]
            },
        }
        with patch.object(previews, "inspect_video", return_value=video):
            self.run_capture(YT, "--smart", "--no-api")
        self.credential.assert_not_called()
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

        self.fetch.side_effect = [{"title": "फ़िल्म / 电影: قصة #100% (A)?", "author_name": "Demo"}]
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
        (folder / "observations.json").write_text("[]")
        capture.report(folder, data)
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
            ValueError("Temporary error"),
            "WEBVTT\n\n00:00.000 --> 00:02.000\nनमस्ते\n".encode(),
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
        self.assertEqual((folder / "observations.json").read_text(), "[]")
        self.assertIn("नमस्ते", (folder / "transcript.md").read_text("utf8"))
        self.run_capture(YT, "--verify", exit=0)

    def test_rate_limit_pauses_captions(self):
        self.fetch.side_effect = [{"title": "First"}, ValueError("HTTP 429"), {"title": "Second"}]
        video = {
            "language": "hi",
            "automatic_captions": {
                "hi-orig": [{"url": "https://www.youtube.com/orig", "ext": "vtt"}]
            },
        }
        with patch.object(previews, "inspect_video", return_value=video):
            out = self.run_capture(YT, "https://youtu.be/123456789ab", "--smart", "--no-api")
        self.assertEqual(self.fetch.call_count, 3)
        self.assertIn("rate limit", out)
        self.assertEqual(len(capture.read(self.library / "library.json")), 2)

    def test_skip_instagram(self):
        self.fetch.side_effect = [{"title": "Same"}, {"title": "Same"}]
        output = self.run_capture(IG, YT, "https://youtu.be/123456789ab", "--instagram", "skip")
        self.assertIn("1 skipped", output)
        self.assertFalse((self.library / "Instagram").exists())
        self.assertEqual(len(list((self.library / "YouTube").iterdir())), 2)
        self.assertTrue(all(call.args[0] == "youtube" for call in self.credential.call_args_list))

    def test_instagram_preview_with_youtube(self):
        self.fetch.side_effect = [
            '<meta property="og:url" content="https://www.instagram.com/creator/p/Post_A/">',
            {"title": "Demo"},
        ]
        self.run_capture(IG, YT, "--instagram", "preview")
        self.assertEqual(self.folder().name, "@creator — Post_A")
        self.assertTrue(all(call.args[0] == "youtube" for call in self.credential.call_args_list))

    def test_account_detection(self):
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
        self.run_capture(*urls[:10], "--offline")
        batch = self.root / "links.txt"
        batch.write_text("\n".join(urls), encoding="utf-8")
        out = self.run_capture("--offline", "--list", batch)
        self.assertEqual(out.count(" reused "), 10)
        self.assertEqual(out.count(" saved "), 23)
        self.assertEqual(len(capture.read(self.library / "library.json")), 33)
        self.run_capture(*urls, "--verify", exit=0)
        self.fetch.assert_not_called()

    def test_duplicate_and_invalid(self):
        out = self.run_capture(
            "bad", YT + "?t=42", "https://youtube.com/shorts/AbcDEF_12-3", IG, "--offline", exit=1
        )
        self.assertIn("duplicate", out)
        self.assertEqual(len(capture.read(self.library / "library.json")), 2)

    def test_corruption(self):
        self.run_capture(YT, "--offline")
        (self.folder() / "description.md").write_text("edited")
        self.run_capture(YT, "--verify", exit=1)
        self.assertIn("incomplete", self.run_capture(YT, "--offline", exit=1))

    def test_large_track_and_long_time(self):
        track = self.root / "source.vtt"
        track.write_text(
            "WEBVTT\n\nNOTE "
            + "a" * 4600000
            + "\n\n03:57:06.100 --> 03:57:08.000\nFinal example\n",
            encoding="utf-8",
        )
        self.run_capture(YT, "--offline", "--transcript", track)
        self.assertIn("[03:57:06] Final example", (self.folder() / "transcript.md").read_text())
        self.assertEqual(track.read_bytes(), (self.folder() / "original-captions.txt").read_bytes())

    def test_untimed(self):
        path = self.root / "notes.txt"
        path.write_text("Original words", encoding="utf-8")
        self.run_capture(IG, "--transcript", path, "--offline")
        self.assertIn("Original words", (self.folder() / "transcript.md").read_text())

    def test_restricted_metadata(self):
        self.fetch.side_effect = None
        self.fetch.return_value = {"title": "Demo", "author_name": "Samples"}
        self.assertIn("metadata only", self.run_capture(YT))
        self.assertEqual(capture.read(self.folder() / "metadata.json")["channel"], "Samples")
        self.assertIn("link only", self.run_capture(IG))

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
        self.run_capture(YT, "--offline")
        folder = self.folder()
        folder.rename(folder.with_name("." + folder.name + ".previous"))
        self.assertIn("reused", self.run_capture(YT, "--offline"))
        self.run_capture(YT, "--refresh", "--offline")
        self.assertTrue(list((self.library / ".history").glob("*/*/metadata.json")))

    def test_repeated_speech(self):
        vtt = "00:00.000 --> 00:02.000\nSame\n\n00:01.000 --> 00:03.000\nSame\n\n00:20.000 --> 00:21.000\nSame"
        self.assertEqual(visuals.parse(vtt), [(0, "Same"), (20, "Same")])

    def test_foreign_index_preserved(self):
        self.library.mkdir()
        file = self.library / "Library.md"
        file.write_text("Keep this")
        with self.assertRaises(ValueError):
            self.run_capture(YT, "--offline")
        self.assertEqual(file.read_text(), "Keep this")

    def test_more_limited_refresh_preserves_evidence(self):
        path = self.root / "spoken.txt"
        path.write_text("Example words")
        self.run_capture(YT, "--offline", "--transcript", path)
        self.run_capture(YT, "--offline", "--refresh", exit=1)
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

        args = [IG, "--offline"]
        for i, c in enumerate(("red", "green", "blue")):
            path = self.root / f"{i}.png"
            Image.new("RGB", (100, 200), c).save(path)
            args += ["--media", path]
        self.run_capture(*args)
        self.assertIn("reused", self.run_capture(*args))
        folder = self.folder()
        self.assertEqual(
            capture.read(folder / "metadata.json")["visual_files"],
            ["slide-001.jpg", "slide-002.jpg", "slide-003.jpg"],
        )
        obs = self.root / "reviews.json"
        capture.write(obs, [{"file": "absent.jpg", "observed": "Unseen"}])
        self.run_capture(IG, "--finish", obs, exit=1)
        capture.write(obs, [{"file": "slide-001.jpg", "observed": "A red slide."}])
        self.run_capture(IG, "--finish", obs)
        self.run_capture(IG, "--verify", exit=0)
        self.assertIn("red slide", (folder / "visual-details.md").read_text(encoding="utf8"))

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
        self.run_capture(YT, "--offline", "--media", path)
        samples = capture.read(self.folder() / "sampling.json")["media"][0]["frames"]
        self.assertTrue(any(4 <= s["time"] < 5 for s in samples))
        self.assertLess(len(samples), 10)


if __name__ == "__main__":
    unittest.main(verbosity=2)
