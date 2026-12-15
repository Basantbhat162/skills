"""Offline packaging and structural checks for the three panel skills. Python 3.10+."""

import argparse
from pathlib import Path
import re
import shutil

ROOT = Path(__file__).resolve().parents[1]
PANELS = {"expert": "P", "security": "S", "user": "U"}
CATEGORIES = {"expert": "product-review", "security": "security", "user": "user-research"}


def export_codex(destination: Path) -> None:
    """Keep one source per skill, removing only the two Claude-specific header lines."""
    destination = destination.resolve()
    if destination.is_relative_to(ROOT) or destination.exists():
        raise ValueError("Choose a new directory outside the repository.")
    packages = {}
    for panel in PANELS:
        name = f"{panel}-panel-review"
        source = ROOT / "skills" / CATEGORIES[panel] / name
        original = (source / "SKILL.md").read_text(encoding="utf-8")
        header, separator, body = original.partition("\n---\n")
        lines = header.splitlines()
        if (not separator or lines[:2] != ["---", f"name: {name}"]
                or "disable-model-invocation: true" not in lines):
            raise ValueError(f"Check the header and invocation policy for {name}.")
        keep = [line for line in lines
                if not line.startswith(("argument-hint:", "disable-model-invocation:"))]
        if len(keep) != 3 or not keep[2].startswith("description: "):
            raise ValueError(f"Review the changed metadata format for {name}.")
        ui = source / "agents" / "openai.yaml"
        if "  allow_implicit_invocation: false" not in ui.read_text(encoding="utf-8").splitlines():
            raise ValueError(f"Missing manual-only policy for {name}.")
        packages[name] = ("\n".join(keep) + separator + body, ui)

    destination.mkdir(parents=True, exist_ok=False)
    for name, (text, ui) in packages.items():
        folder = destination / name
        (folder / "agents").mkdir(parents=True)
        (folder / "SKILL.md").write_text(text, encoding="utf-8", newline="\n")
        shutil.copyfile(ui, folder / "agents" / ui.name)


def check_report(folder: Path, panel: str, count: int) -> list[str]:
    """Check the file contract without printing report content or contacting a service."""
    if count < 1:
        raise ValueError("The panel size must be positive.")
    errors = []
    folder = folder.resolve(strict=True)

    def read(path):
        if not path.is_file() or not path.resolve().is_relative_to(folder):
            errors.append(f"Missing or outside the run folder: {path.name}")
            return ""
        text = path.read_text(encoding="utf-8")
        if not text.strip():
            errors.append(f"Empty file: {path.name}")
        return text

    brief, cast, evidence, summary = (
        read(folder / name) for name in
        ("00-brief.md", "01-cast.md", "02-evidence.md", "99-summary.md")
    )
    prefix = PANELS[panel]
    expected = {f"{prefix}{i:02d}" for i in range(1, count + 1)}
    members = set(re.findall(rf"\b{prefix}\d{{2,}}\b(?!-F)", cast))
    if members != expected:
        errors.append("The cast IDs do not match the requested roles.")
    reports = folder / "reports"
    if not reports.resolve().is_relative_to(folder):
        return errors + ["Reports directory points outside the run folder."]
    if {path.stem for path in reports.glob("*.md")} != expected:
        errors.append("Expected exactly one numbered Markdown report per role.")
    bodies = [read(reports / f"{role}.md") for role in sorted(expected)]

    def ids(pattern, text):
        return set(re.findall(rf"\b{pattern}\b", text))

    if ids(r"[PSU][0-9]+-F[0-9]+", summary) and not ids(r"E[0-9]+", summary):
        errors.append("The summary mentions findings without any evidence IDs.")
    for kind, pattern, source, references in (
        ("evidence", r"E[0-9]+", evidence, [summary, *bodies]),
        ("owner concern", r"K[0-9]+", summary, [brief]),
        ("finding", r"[PSU][0-9]+-F[0-9]+", "\n".join(bodies), [summary]),
    ):
        missing = ids(pattern, "\n".join(references)) - ids(pattern, source)
        if missing:
            errors.append(f"Unresolved {kind} IDs: {', '.join(sorted(missing))}")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    export = actions.add_parser("export-codex", help="Write clean Codex copies to a new directory")
    export.add_argument("destination", type=Path)
    check = actions.add_parser("check-report", help="Check a completed file run, offline")
    check.add_argument("panel", choices=PANELS)
    check.add_argument("folder", type=Path)
    check.add_argument("--count", type=int, default=20)
    args = parser.parse_args()
    try:
        if args.action == "export-codex":
            export_codex(args.destination)
            print("Exported all three Codex panels.")
        else:
            errors = check_report(args.folder, args.panel, args.count)
            if errors:
                raise SystemExit("\n".join(errors))
            print("PASS: file structure and ID references. Review the evidence separately.")
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
