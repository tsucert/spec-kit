"""Internal Portal preset: BR projection and composed command gates."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

from tests.specify_cli.presets import _fixtures

temp_dir = _fixtures.temp_dir
project_dir = _fixtures.project_dir

REPO_ROOT = Path(__file__).parents[1]
PRESET_DIR = REPO_ROOT / "presets" / "internal-portal"
IMPORTER = PRESET_DIR / "scripts" / "import_br.py"


def _importer():
    spec = importlib.util.spec_from_file_location("import_br", IMPORTER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _handoff() -> dict:
    return {
        "schemaVersion": "1.0",
        "recordType": "business-requirements-handoff",
        "solutionName": "dev-manager-desk",
        "summary": "A personal desk.",
        "businessObjective": "Open on Today.",
        "items": [
            {
                "id": "overdue",
                "category": "feature",
                "status": "Confirmed",
                "statement": "One combined overdue list.",
            },
            {
                "id": "days-overdue",
                "category": "calculation",
                "status": "Assumed",
                "statement": "Days overdue are whole calendar days.",
            },
            {
                "id": "open-rule",
                "category": "businessRule",
                "status": "RequiresClarification",
                "statement": "Priority is not defined.",
            },
        ],
        "features": [
            {
                "id": "settings",
                "name": "Settings",
                "status": "Confirmed",
                "statement": "Reset the layout.",
            }
        ],
        "integrationDependencies": [
            {
                "id": "outlook",
                "system": "Outlook",
                "need": "Mail for the signed-in manager",
                "decidedHere": False,
            },
            {
                "id": "overdue",
                "system": "Outlook",
                "need": "Overdue mail for the signed-in manager",
                "decidedHere": False,
            },
        ],
        "simulatedBehaviors": ["Sample headlines only."],
        "dataRequirements": {
            "mode": "Synthetic",
            "candidateSources": ["Outlook"],
            "sourceConfirmed": False,
        },
    }


def test_manifest_matches_catalog():
    from specify_cli.presets import PresetManifest

    manifest = PresetManifest(PRESET_DIR / "preset.yml")
    catalog = json.loads((PRESET_DIR.parent / "catalog.json").read_text(encoding="utf-8"))
    entry = catalog["presets"]["internal-portal"]

    commands = [item for item in manifest.templates if item["type"] == "command"]
    templates = [item for item in manifest.templates if item["type"] == "template"]
    assert manifest.id == "internal-portal"
    assert entry["bundled"] is True
    assert entry["version"] == manifest.version
    assert entry["provides"]["commands"] == len(commands) == 6
    assert entry["provides"]["templates"] == len(templates) == 3
    assert "download_url" not in entry


def test_projection_keeps_status_buckets(tmp_path: Path):
    importer = _importer()
    source = tmp_path / "BR-v1.json"
    source.write_text(json.dumps(_handoff()), encoding="utf-8")
    project = tmp_path / "project"
    project.mkdir()

    assert importer.main(["--br", str(source), "--root", str(project)]) == 0

    spec = (project / "specs" / "001-dev-manager-desk" / "spec.md").read_text(encoding="utf-8")
    requirements = spec.split("### Functional Requirements", 1)[1].split("### Key Entities", 1)[0]
    assumptions = spec.split("## Assumptions", 1)[1].split("## Parked", 1)[0]
    parked = spec.split("## Parked", 1)[1].split("## Out of scope", 1)[0]
    outside = spec.split("## Out of scope", 1)[1].split("## Business requirements trace", 1)[0]

    assert "BR-overdue" in requirements
    assert "BR-settings" in requirements
    assert "BR-data-mode" in requirements
    assert "BR-days-overdue" not in requirements
    assert "BR-open-rule" not in requirements
    assert "BR-outlook" not in requirements
    assert "BR-integration-overdue" not in requirements
    assert "BR-days-overdue" in assumptions
    assert "BR-open-rule" in parked
    assert "BR-outlook" in parked
    assert "BR-integration-overdue" in parked
    assert "### User Story 2 - Settings (Priority: P1)" in spec
    assert "Sample headlines only." in outside
    assert "Present in features but not in items." in spec
    feature = json.loads((project / ".specify" / "feature.json").read_text(encoding="utf-8"))
    assert feature["feature_directory"] == "specs/001-dev-manager-desk"


def test_update_reuses_feature_directory(tmp_path: Path):
    importer = _importer()
    source = tmp_path / "BR-v1.json"
    source.write_text(json.dumps(_handoff()), encoding="utf-8")
    project = tmp_path / "project"
    project.mkdir()

    assert importer.main(["--br", str(source), "--root", str(project)]) == 0
    assert importer.main(["--br", str(source), "--root", str(project), "--update"]) == 0
    assert importer.main(["--br", str(source), "--root", str(project)]) == 0

    names = sorted(path.name for path in (project / "specs").iterdir())
    assert names == ["001-dev-manager-desk", "002-dev-manager-desk"]


def test_rejects_non_handoff(tmp_path: Path, capsys):
    importer = _importer()
    source = tmp_path / "notes.json"
    source.write_text("{}", encoding="utf-8")

    assert importer.main(["--br", str(source), "--root", str(tmp_path)]) == 1
    assert "business-requirements-handoff" in capsys.readouterr().err


def test_prefixed_ids_and_formula_rows_stay_single(tmp_path: Path):
    importer = _importer()
    source = tmp_path / "BR-v1.json"
    source.write_text(
        json.dumps(
            {
                "schemaVersion": "1.0",
                "recordType": "business-requirements-handoff",
                "solutionName": "energy-converter",
                "items": [
                    {
                        "id": "BR-033",
                        "category": "calculation",
                        "status": "Confirmed",
                        "statement": "Energy (Btu) = amount times Btu per unit of From.",
                    }
                ],
                "calculations": [
                    {
                        "name": "Energy (Btu)",
                        "formula": "amount × BtuPerUnit[From]",
                        "status": "Confirmed",
                    },
                    {
                        "name": "Unused factor",
                        "formula": "amount × 1",
                        "status": "Confirmed",
                    },
                ],
                "integrationDependencies": [
                    {
                        "statement": "Open the tile.",
                        "status": "Confirmed",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    project = tmp_path / "project"
    project.mkdir()

    assert importer.main(["--br", str(source), "--root", str(project)]) == 0

    spec = (project / "specs" / "001-energy-converter" / "spec.md").read_text(encoding="utf-8")
    requirements = spec.split("### Functional Requirements", 1)[1].split("### Key Entities", 1)[0]
    assert "BR-BR-033" not in spec
    assert "BR-033" in requirements
    assert "BR-calculation-1" not in spec
    assert "Unused factor" not in spec
    assert "Open the tile." in requirements
    assert "**(Confirmed):**" not in requirements


def test_formula_only_calculation_is_kept(tmp_path: Path):
    importer = _importer()
    source = tmp_path / "BR-v1.json"
    source.write_text(
        json.dumps(
            {
                "schemaVersion": "1.0",
                "recordType": "business-requirements-handoff",
                "solutionName": "factor-only",
                "calculations": [
                    {
                        "name": "Diesel cost",
                        "formula": "DGE × diesel price",
                        "status": "Confirmed",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    project = tmp_path / "project"
    project.mkdir()

    assert importer.main(["--br", str(source), "--root", str(project)]) == 0
    spec = (project / "specs" / "001-factor-only" / "spec.md").read_text(encoding="utf-8")
    assert "Diesel cost: DGE × diesel price" in spec
    assert "**(Confirmed):**" not in spec


def test_composed_gates(project_dir):
    import yaml
    from specify_cli.presets import PresetManager, PresetResolver

    manager = PresetManager(project_dir)
    manager.install_from_directory(PRESET_DIR, "1.4.9")
    resolver = PresetResolver(project_dir)

    plan = resolver.resolve_content("speckit.plan", "command")
    tasks = resolver.resolve_content("speckit.tasks", "command")
    implement = resolver.resolve_content("speckit.implement", "command")
    spec_template = resolver.resolve_content("spec-template", "template")
    plan_template = resolver.resolve_content("plan-template", "template")
    constitution = resolver.resolve_content("constitution-template", "template")

    assert "Primary project" in plan
    assert "Phase 0: Outline & Research" in plan
    assert "Accepted" in tasks
    assert "Task Generation Rules" in tasks
    assert "Do not write product code" in implement
    assert "check-prerequisites" not in implement
    assert "Business requirements trace" in spec_template
    assert "Requirement decisions" in plan_template
    assert "### Secrets" in constitution

    catalog_yaml = yaml.safe_load((PRESET_DIR / "preset.yml").read_text(encoding="utf-8"))
    assert catalog_yaml["preset"]["id"] == "internal-portal"
