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
