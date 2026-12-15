#!/usr/bin/env python3
"""One-time, reviewable namespace migration for the Hush fork.

Run from a clean checkout: python tools/migrate_hush_namespace.py --apply
Without --apply, print the planned changes without touching files.
No HVAC logic is intentionally changed and no releases are published.
"""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OLD = "custom_components/advanced_climate"
NEW = "custom_components/hush_climate"
VERSION = "0.0.1a1"
UPSTREAM_VERSION = "2.7.2"
UPSTREAM = "https://github.com/sandreialexandru/Smart-Heating-Control"
REPO = "https://github.com/LiquidFXX/Hush-Climate-Control"
REPLACEMENTS = (
    ("SMART-HEATING-CONTROL-CARD", "HUSH-CLIMATE-CARD"),
    ("smart-heating-control-card", "hush-climate-card"),
    ("advanced-climate-card", "hush-climate-legacy-card"),
    ("advanced_climate", "hush_climate"),
    ("advanced-climate", "hush-climate"),
    ("SmartHeatingControl", "HushClimateControl"),
    ("smart_heating_control", "hush_climate_control"),
    ("Smart Heating Control", "Hush Climate Control"),
    ("shc", "hcc"),
    ("Shc", "Hcc"),
    ("SHC", "HCC"),
)
TEXT_SUFFIXES = {
    ".py", ".js", ".json", ".yaml", ".yml", ".toml", ".html",
    ".css", ".md", ".txt", ".gitignore",
}


def rename(value: str) -> str:
    """Keep runtime names, frontend routes, fixtures and imports consistent."""
    for old, new in REPLACEMENTS:
        value = value.replace(old, new)
    return value


def tracked() -> list[str]:
    raw = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
    return [p.decode("utf-8") for p in raw.split(b"\0") if p]


def selected(path: str) -> bool:
    return (
        path.startswith((OLD + "/", "tests/", "docs/", ".github/"))
        or path in {"hacs.json", "pyproject.toml", ".gitignore"}
    ) and path not in {
        ".github/FUNDING.yml",
        ".github/workflows/hush-namespace.yml",
    }


def transform(path: str, content: str) -> str:
    result = rename(content)
    if path.startswith((OLD + "/", "tests/")):
        result = result.replace(UPSTREAM_VERSION, VERSION)
    if path.startswith(OLD + "/") or path.startswith(".github/"):
        result = result.replace(UPSTREAM, REPO)
        result = result.replace(
            "https://sandreialexandru.github.io/Smart-Heating-Control/",
            REPO + "/",
        )
    if path == OLD + "/manifest.json":
        manifest = json.loads(result)
        manifest.update(
            domain="hush_climate",
            name="Hush Climate Control",
            version=VERSION,
            codeowners=["@LiquidFXX"],
            documentation=REPO,
            issue_tracker=REPO + "/issues",
        )
        result = json.dumps(manifest, indent=2) + "\n"
    elif path == ".github/workflows/release.yml":
        # Publishing requires an explicit repository variable opt-in.
        old = (
            "if: github.event_name == 'workflow_dispatch' || "
            "(github.event.workflow_run.conclusion == 'success' && "
            "github.event.workflow_run.event == 'push')"
        )
        new = (
            "if: vars.HUSH_RELEASE_ENABLED == 'true' && "
            "(github.event_name == 'workflow_dispatch' || "
            "(github.event.workflow_run.conclusion == 'success' && "
            "github.event.workflow_run.event == 'push'))"
        )
        if old not in result:
            raise RuntimeError("Unexpected release workflow; inspect before migrating.")
        result = result.replace(old, new, 1)
    return result


README = """# Hush Climate Control

**Development alpha — not ready for installation or Marketplace submission.**

Hush Climate Control is a fork of
[Smart Heating Control](https://github.com/sandreialexandru/Smart-Heating-Control)
by sandreialexandru. The original MIT license and Git history are preserved.

Our goal is local, intelligent heating and cooling for Home Assistant, including
central HVAC, heat pumps and independently controlled zones, while preserving
the upstream scheduling, presence, diagnostics and learning features.

The namespace migration does not implement cooling. Existing heating behavior
is the regression baseline. Do not let both integrations control the same
thermostat. The inherited documentation and images describe the upstream
heating system and are not Hush installation instructions.

See [HUSH-DEVELOPMENT.md](HUSH-DEVELOPMENT.md) for the roadmap.
Public distribution will be pursued only after testing, new branding and a
stable release. No Marketplace listing or device compatibility is claimed yet.

## License

MIT; see [LICENSE](LICENSE) for the original copyright and permission notice.
"""


def build_plan() -> list[tuple[Path, Path, bytes]]:
    if not (ROOT / OLD / "manifest.json").is_file():
        raise RuntimeError("Expected upstream integration is absent; migration not run.")
    if (ROOT / NEW).exists():
        raise RuntimeError("Destination already exists; refusing to overwrite.")
    manifest = json.loads((ROOT / OLD / "manifest.json").read_text(encoding="utf-8"))
    if manifest.get("version") != UPSTREAM_VERSION:
        raise RuntimeError("Unexpected upstream version; review replacements first.")

    plan = []
    for path in tracked():
        if not selected(path):
            continue
        source = ROOT / path
        target = ROOT / rename(path)
        data = source.read_bytes()
        changed = data
        if source.suffix in TEXT_SUFFIXES or source.name == ".gitignore":
            changed = transform(path, data.decode("utf-8")).encode("utf-8")
        if target != source or changed != data:
            if target != source and target.exists():
                raise RuntimeError(f"Destination collision: {target}")
            plan.append((source, target, changed))
    if len({target for _, target, _ in plan}) != len(plan):
        raise RuntimeError("Duplicate target paths.")
    return plan


def check_namespace() -> None:
    component = ROOT / NEW
    manifest = json.loads((component / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["domain"] == "hush_climate"
    assert manifest["version"] == VERSION
    hacs = json.loads((ROOT / "hacs.json").read_text(encoding="utf-8"))
    assert hacs["filename"] == "hush_climate.zip"
    assert not (ROOT / OLD).exists()
    assert (component / "www/hush-climate-card.js").is_file()
    assert (component / "www/hcc/panel.js").is_file()
    assert (component / "LICENSE").read_bytes() == (ROOT / "LICENSE").read_bytes()
    for path in component.rglob("*"):
        if path.is_file() and path.suffix in TEXT_SUFFIXES:
            content = path.read_text(encoding="utf-8")
            for old in ("advanced_climate", "smart-heating-control-card", "shc-panel"):
                if old in content:
                    raise RuntimeError(f"Upstream namespace {old!r} remains in {path}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    if args.apply and subprocess.check_output(
        ["git", "status", "--porcelain"], cwd=ROOT
    ).strip():
        raise RuntimeError("Working tree is not clean; refusing to migrate.")
    plan = build_plan()
    for source, target, _ in plan:
        print(f"{source.relative_to(ROOT)} -> {target.relative_to(ROOT)}")
    print(f"{len(plan)} files to change.")
    if not args.apply:
        return
    for source, target, content in plan:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        if source != target:
            source.unlink()
    # Remove now-empty upstream directories only. Unexpected files stop migration.
    for directory in sorted((ROOT / OLD).rglob("*"), reverse=True):
        if directory.is_dir():
            directory.rmdir()
    (ROOT / OLD).rmdir()
    (ROOT / NEW / "LICENSE").write_bytes((ROOT / "LICENSE").read_bytes())
    (ROOT / "README.md").write_text(README, encoding="utf-8")
    for path in ROOT.glob("README.*.md"):
        path.write_text(
            "> Upstream documentation: describes Smart Heating Control, not a "
            "released Hush integration.\n\n" + path.read_text(encoding="utf-8"),
            encoding="utf-8",
        )
    funding = ROOT / ".github/FUNDING.yml"
    if funding.exists():
        funding.unlink()
    check_namespace()
    print("Namespace migration completed. Run the full regression suite before merging.")


if __name__ == "__main__":
    main()
