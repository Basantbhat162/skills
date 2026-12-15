"""Offline tests. Run from the repository root with python -B tests/panels/selftest.py."""

from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from panel_tools import CATEGORIES, PANELS, ROOT, check_report, export_codex


class PanelTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.run_dir = Path(temp.name)
        self.reports = self.run_dir / "reports"
        self.reports.mkdir()

    def fixture(self, panel="expert", count=2):
        prefix = PANELS[panel]
        roles = [f"{prefix}{i:02d}" for i in range(1, count + 1)]
        finding = f"{prefix}01-F1"
        files = {
            "00-brief.md": "K1. Check keyboard focus after closing Help.",
            "01-cast.md": "\n".join(f"| {role} | Inspect focus |" for role in roles),
            "02-evidence.md": "E1. First attempt lost focus.\nE2. Fresh attempt lost focus.",
            "99-summary.md": f"K1 confirmed. {finding} verified by E1 and E2.",
        }
        for role in roles:
            files[f"reports/{role}.md"] = f"{role} cites {finding} from E1 and E2."
        for name, content in files.items():
            (self.run_dir / name).write_text(content, encoding="utf-8")

    def test_codex_export_preserves_body_and_interface(self):
        out = self.run_dir / "output"
        export_codex(out)
        self.assertEqual(len(list(out.iterdir())), 3)
        for panel in PANELS:
            name = f"{panel}-panel-review"
            src, dest = ROOT / "skills" / CATEGORIES[panel] / name, out / name
            original = (src / "SKILL.md").read_text(encoding="utf-8")
            header, body = (dest / "SKILL.md").read_text(encoding="utf-8").split("\n---\n", 1)
            self.assertEqual(body, original.split("\n---\n", 1)[1])
            self.assertTrue(body.strip())
            self.assertEqual(header.splitlines(), original.splitlines()[:3])
            self.assertEqual((src / "agents/openai.yaml").read_bytes(),
                             (dest / "agents/openai.yaml").read_bytes())

    def test_export_refuses_existing_folder(self):
        marker = self.run_dir / "notes.md"
        marker.write_text("keep", encoding="utf-8")
        with self.assertRaises(ValueError):
            export_codex(self.run_dir)
        self.assertEqual(marker.read_text(encoding="utf-8"), "keep")

    def test_export_refuses_source_tree(self):
        with self.assertRaises(ValueError):
            export_codex(ROOT / "skills" / "output")

    def test_default_panel_sizes(self):
        for panel in PANELS:
            with self.subTest(panel=panel):
                self.fixture(panel, 20)
                self.assertEqual(check_report(self.run_dir, panel, 20), [])
                for file in self.reports.glob("*.md"):
                    file.unlink()

    def test_custom_panel_size_and_legacy_id(self):
        self.fixture("user", 31)
        for file in [self.run_dir / "99-summary.md", *self.reports.glob("*.md")]:
            file.write_text(file.read_text(encoding="utf-8").replace("U01-F1", "U42-F7"),
                            encoding="utf-8")
        self.assertEqual(check_report(self.run_dir, "user", 31), [])

    def test_zero_findings(self):
        self.fixture("security", 1)
        (self.reports / "S01.md").write_text("S01. Unknown. See E1.", encoding="utf-8")
        (self.run_dir / "99-summary.md").write_text("K1 not tested. E1.", encoding="utf-8")
        self.assertEqual(check_report(self.run_dir, "security", 1), [])

    def test_missing_or_blank_report(self):
        self.fixture()
        path = self.reports / "P02.md"
        path.unlink()
        self.assertTrue(check_report(self.run_dir, "expert", 2))
        path.write_text("  ", encoding="utf-8")
        self.assertTrue(check_report(self.run_dir, "expert", 2))

    def test_incorrect_cast(self):
        self.fixture()
        (self.run_dir / "01-cast.md").write_text("P01 and P03", encoding="utf-8")
        self.assertTrue(check_report(self.run_dir, "expert", 2))

    def test_unanswered_concern(self):
        self.fixture()
        (self.run_dir / "00-brief.md").write_text("K1 and K2", encoding="utf-8")
        self.assertIn("K2", " ".join(check_report(self.run_dir, "expert", 2)))

    def test_summary_without_evidence(self):
        self.fixture()
        summary = self.run_dir / "99-summary.md"
        summary.write_text("K1 confirmed by P01-F1.", encoding="utf-8")
        self.assertIn("evidence", " ".join(check_report(self.run_dir, "expert", 2)))

    def test_dangling_references(self):
        self.fixture()
        summary = self.run_dir / "99-summary.md"
        summary.write_text("K1. See E902 and P22-F3.", encoding="utf-8")
        issues = " ".join(check_report(self.run_dir, "expert", 2))
        self.assertIn("E902", issues)
        self.assertIn("P22-F3", issues)

    def test_result_does_not_echo_private_content(self):
        self.fixture("security")
        (self.reports / "S02.md").write_text("sensitive marker E404", encoding="utf-8")
        issues = " ".join(check_report(self.run_dir, "security", 2))
        self.assertIn("E404", issues)
        self.assertNotIn("sensitive marker", issues)


if __name__ == "__main__":
    unittest.main(verbosity=2)
