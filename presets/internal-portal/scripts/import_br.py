#!/usr/bin/env python3
"""Project a business-requirements handoff into a Spec Kit feature spec.

The script copies statements and statuses. It does not invent product behavior.
Confirmed items become functional requirements. Assumed items stay assumptions.
RequiresClarification items, undecided integrations, and simulated mock behavior
stay out of the requirements that planning may treat as decided.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import date
from pathlib import Path


ALLOWED_STATUS = {"Confirmed", "Assumed", "RequiresClarification"}
NAMED_LISTS = (
    ("features", "feature"),
    ("businessRules", "businessRule"),
    ("calculations", "calculation"),
    ("workflows", "workflow"),
    ("assumptions", "assumption"),
    ("targetUsers", "user"),
    ("securityNotes", "security"),
    ("integrationDependencies", "integration"),
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--br", required=True, help="Path to BR-vN.json")
    parser.add_argument(
        "--root",
        default=".",
        help="Spec Kit project root. Defaults to the current directory.",
    )
    parser.add_argument(
        "--update",
        action="store_true",
        help="Rewrite the latest specs/NNN-<solution> directory instead of allocating a new number.",
    )
    args = parser.parse_args(argv)

    br_path = Path(args.br).expanduser().resolve()
    root = Path(args.root).expanduser().resolve()
    if not br_path.is_file():
        print(f"Business requirements file not found: {br_path}", file=sys.stderr)
        return 1

    raw = br_path.read_bytes()
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        print(f"Business requirements file is not UTF-8 JSON: {exc}", file=sys.stderr)
        return 1
    if not isinstance(data, dict):
        print("Business requirements file must be a JSON object.", file=sys.stderr)
        return 1

    error = validate(data)
    if error:
        print(error, file=sys.stderr)
        return 1

    slug = slugify(str(data["solutionName"]))
    if not slug:
        print("solutionName did not contain a usable slug.", file=sys.stderr)
        return 1
    feature_dir = feature_directory(root / "specs", slug, args.update)
    feature_dir.mkdir(parents=True, exist_ok=True)
    (feature_dir / "business-requirements.json").write_bytes(raw)

    digest = hashlib.sha256(raw).hexdigest()
    spec = render_spec(
        data,
        feature_dir=feature_dir.relative_to(root).as_posix(),
        source_name=br_path.name,
        digest=digest,
    )
    (feature_dir / "spec.md").write_text(spec, encoding="utf-8", newline="\n")

    specify_dir = root / ".specify"
    specify_dir.mkdir(parents=True, exist_ok=True)
    feature_json = {
        "feature_directory": feature_dir.relative_to(root).as_posix(),
    }
    (specify_dir / "feature.json").write_text(
        json.dumps(feature_json, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )

    projected = project(data)
    summary = {
        "feature_directory": feature_json["feature_directory"],
        "spec": f"{feature_json['feature_directory']}/spec.md",
        "sha256": digest,
        "confirmed": sum(1 for row in projected if row["bucket"] == "confirmed"),
        "assumed": sum(1 for row in projected if row["bucket"] == "assumed"),
        "parked": sum(1 for row in projected if row["bucket"] == "parked"),
    }
    print(json.dumps(summary, indent=2))
    return 0


def validate(data: dict) -> str | None:
    if data.get("recordType") != "business-requirements-handoff":
        return "recordType must be business-requirements-handoff."
    if data.get("schemaVersion") != "1.0":
        return "schemaVersion must be 1.0."
    if not isinstance(data.get("solutionName"), str) or not data["solutionName"].strip():
        return "solutionName is required."
    items = data.get("items", [])
    if items is None:
        items = []
    if not isinstance(items, list):
        return "items must be a list."
    return None


def slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-")


def feature_directory(specs: Path, slug: str, update: bool) -> Path:
    specs.mkdir(parents=True, exist_ok=True)
    pattern = re.compile(rf"^(\d{{3}})-{re.escape(slug)}$")
    numbers = []
    for child in specs.iterdir():
        if not child.is_dir():
            continue
        match = pattern.match(child.name)
        if match:
            numbers.append(int(match.group(1)))
    if update and numbers:
        number = max(numbers)
    else:
        number = max(numbers, default=0) + 1
    if number > 999:
        raise SystemExit("No feature number remains for this solution.")
    return specs / f"{number:03d}-{slug}"


def project(data: dict) -> list[dict]:
    """Return trace rows in first-seen order.

    bucket is confirmed, assumed, parked, or simulated.
    """
    rows: list[dict] = []
    seen_ids: set[str] = set()
    statements: set[str] = set()

    def add(row: dict) -> None:
        statement = normalize(row.get("statement") or "")
        if not statement:
            return
        row["statement"] = statement
        row_id = row.get("id") or ""
        if row_id:
            existing = next((current for current in rows if current["id"] == row_id), None)
            if existing:
                same_text = normalize(existing.get("statement") or "") == statement
                if same_text or existing["category"] == row["category"]:
                    if not same_text:
                        existing["note"] = join_notes(
                            existing.get("note") or "",
                            "A named field with this id uses a different statement. The items statement is kept.",
                        )
                    return
                qualified = f"{row['category']}-{row_id}"
                if any(current["id"] == qualified for current in rows):
                    return
                row = dict(row)
                row["id"] = qualified
                row["note"] = join_notes(
                    row.get("note") or "",
                    f"Source id {row_id} is also used by {existing['category']}.",
                )
                row_id = qualified
        if statement and statement in statements:
            return
        if row_id:
            seen_ids.add(row_id)
        if statement:
            statements.add(statement)
        rows.append(row)

    items = data.get("items") or []
    if not isinstance(items, list):
        items = []
    for index, item in enumerate(items, start=1):
        if not isinstance(item, dict):
            continue
        status = normalize_status(item.get("status"))
        add(
            {
                "id": item.get("id") or f"item-{index}",
                "status": status,
                "category": item.get("category") or "item",
                "statement": item.get("statement") or "",
                "bucket": bucket_for(status, "item"),
                "note": status_note(item.get("status")),
            }
        )

    for field, category in NAMED_LISTS:
        entries = data.get(field) or []
        if not isinstance(entries, list):
            continue
        for index, entry in enumerate(entries, start=1):
            if not isinstance(entry, dict):
                continue
            if category == "user" and any(current["category"] == "user" for current in rows):
                continue
            statement = statement_for(entry, category)
            if not normalize(statement):
                continue
            if (
                category == "calculation"
                and not entry.get("id")
                and any(row["category"] == "calculation" and row.get("statement") for row in rows)
            ):
                continue
            if name_already_recorded(rows, entry):
                continue
            status = status_for_named(entry, category)
            row_id = entry.get("id") or f"{category}-{index}"
            note = ""
            if entry.get("id") and entry["id"] not in seen_ids and field != "items":
                note = f"Present in {field} but not in items."
            if category == "integration" and entry.get("decidedHere") is False:
                note = join_notes(note, "Integration is not decided in the business handoff.")
            add(
                {
                    "id": row_id,
                    "status": status,
                    "category": category,
                    "statement": statement,
                    "bucket": bucket_for(status, category),
                    "note": note,
                }
            )

    data_scope = data.get("dataScope")
    if isinstance(data_scope, dict) and data_scope.get("statement"):
        status = normalize_status(data_scope.get("status"))
        add(
            {
                "id": "data-scope",
                "status": status,
                "category": "dataScope",
                "statement": data_scope["statement"],
                "bucket": bucket_for(status, "dataScope"),
                "note": "" if "data-scope" in seen_ids else "Present in dataScope but not in items.",
            }
        )

    layout = data.get("layout")
    if isinstance(layout, dict) and layout.get("statement"):
        status = normalize_status(layout.get("status"))
        add(
            {
                "id": "layout",
                "status": status,
                "category": "layout",
                "statement": layout["statement"],
                "bucket": bucket_for(status, "layout"),
                "note": "",
            }
        )

    data_requirements = data.get("dataRequirements")
    if isinstance(data_requirements, dict):
        mode = data_requirements.get("mode") or "Synthetic"
        sources = data_requirements.get("candidateSources") or []
        source_text = ", ".join(str(source) for source in sources) if sources else "none listed"
        confirmed = data_requirements.get("sourceConfirmed") is True
        add(
            {
                "id": "data-mode",
                "status": "Confirmed",
                "category": "dataRequirements",
                "statement": (
                    f"Mock data mode is {mode}. Live source selection is "
                    f"{'recorded' if confirmed else 'not confirmed'}. "
                    f"Candidate sources: {source_text}."
                ),
                "bucket": "confirmed",
                "note": "Candidate sources are not selected systems.",
            }
        )

    for index, question in enumerate(data.get("openQuestions") or [], start=1):
        if isinstance(question, str):
            statement = question
            row_id = f"open-{index}"
        elif isinstance(question, dict):
            statement = question.get("statement") or question.get("question") or ""
            row_id = question.get("id") or f"open-{index}"
        else:
            continue
        add(
            {
                "id": row_id,
                "status": "RequiresClarification",
                "category": "openQuestion",
                "statement": statement,
                "bucket": "parked",
                "note": "Open question from the business handoff.",
            }
        )

    for index, behavior in enumerate(data.get("simulatedBehaviors") or [], start=1):
        if not isinstance(behavior, str):
            continue
        add(
            {
                "id": f"simulated-{index}",
                "status": "Confirmed",
                "category": "simulated",
                "statement": behavior,
                "bucket": "simulated",
                "note": "Shown in the mock. Not an implementation task.",
            }
        )

    return rows


def render_spec(data: dict, feature_dir: str, source_name: str, digest: str) -> str:
    rows = project(data)
    solution = data["solutionName"]
    summary = normalize(data.get("summary") or "")
    objective = normalize(data.get("businessObjective") or summary)
    lines = [
        f"# Feature Specification: {solution}",
        "",
        f"**Feature Branch**: `[{feature_dir}]`",
        "",
        f"**Created**: {date.today().isoformat()}",
        "",
        "**Status**: Draft",
        "",
        f"**Input**: business-requirements handoff `{source_name}` sha256 `{digest}`",
        "",
        "This specification was projected from the handoff. Confirmed text is copied. Assumed and RequiresClarification text is not a decided requirement.",
        "",
        "## User Scenarios & Testing *(mandatory)*",
        "",
    ]
    feature_names = {
        str(feature["id"]): str(feature["name"])
        for feature in data.get("features") or []
        if isinstance(feature, dict) and feature.get("id") and feature.get("name")
    }
    stories = [row for row in rows if row["category"] == "feature" and row["bucket"] == "confirmed"]
    if not stories and objective:
        stories = [
            {
                "id": "objective",
                "statement": objective,
                "category": "feature",
            }
        ]
    if not stories:
        lines.append("No confirmed feature was present in the handoff.")
        lines.append("")
    for index, story in enumerate(stories, start=1):
        title = feature_names.get(story["id"]) or story["statement"]
        lines.extend(
            [
                f"### User Story {index} - {title} (Priority: P1)",
                "",
                story["statement"],
                "",
                "**Why this priority**: The business handoff did not rank this separately, so confirmed features stay co-equal.",
                "",
                f"**Independent Test**: Check {requirement_label(story['id'])} with synthetic data. Do not connect to a live system.",
                "",
                "**Acceptance Scenarios**:",
                "",
                f"1. **Given** the target user, **When** this behavior is reviewed, **Then** {requirement_label(story['id'])} holds: {story['statement']}",
                "",
                "---",
                "",
            ]
        )
    lines.extend(
        [
            "### Edge Cases",
            "",
            "- None were stated in the business requirements handoff.",
            "",
            "## Requirements *(mandatory)*",
            "",
            "### Functional Requirements",
            "",
        ]
    )
    confirmed = [row for row in rows if row["bucket"] == "confirmed"]
    if not confirmed:
        lines.append("- No confirmed requirement was present in the handoff.")
    for row in confirmed:
        lines.append(f"- **{requirement_label(row['id'])}** (Confirmed): {normalize(row['statement'])}")
    lines.extend(
        [
            "",
            "### Key Entities *(include if feature involves data)*",
            "",
            "- No entities were named in the business requirements handoff.",
            "",
            "## Success Criteria *(mandatory)*",
            "",
            "### Measurable Outcomes",
            "",
            f"- **SC-001**: {objective or 'The confirmed statements in this specification hold for the target user.'} No numeric target was stated in the handoff.",
            "",
            "## Assumptions",
            "",
        ]
    )
    assumed = [row for row in rows if row["bucket"] == "assumed"]
    if not assumed:
        lines.append("- None.")
    for row in assumed:
        lines.append(f"- **{requirement_label(row['id'])}** (Assumed): {normalize(row['statement'])}")
    lines.extend(["", "## Parked", ""])
    parked = [row for row in rows if row["bucket"] == "parked"]
    if not parked:
        lines.append("- None.")
    for row in parked:
        lines.append(
            f"- **{requirement_label(row['id'])}** ({row['status']}): {normalize(row['statement'])}"
        )
    lines.extend(["", "## Out of scope", ""])
    simulated = [row for row in rows if row["bucket"] == "simulated"]
    if not simulated:
        lines.append("- None.")
    for row in simulated:
        lines.append(f"- {normalize(row['statement'])}")
    lines.extend(
        [
            "",
            "## Business requirements trace",
            "",
            "| id | status | category | bucket | statement | note |",
            "| --- | --- | --- | --- | --- | --- |",
        ]
    )
    for row in rows:
        lines.append(
            "| {id} | {status} | {category} | {bucket} | {statement} | {note} |".format(
                id=cell(row["id"]),
                status=cell(row["status"]),
                category=cell(row["category"]),
                bucket=cell(row["bucket"]),
                statement=cell(row["statement"]),
                note=cell(row.get("note") or ""),
            )
        )
    notes = [row for row in rows if row.get("note")]
    lines.extend(["", "## Sync notes", ""])
    if not notes:
        lines.append("- Named fields and items agree.")
    else:
        for row in notes:
            lines.append(f"- **{requirement_label(row['id'])}**: {row['note']}")
    lines.append("")
    return "\n".join(lines)


def bucket_for(status: str, category: str) -> str:
    if category == "simulated":
        return "simulated"
    if category == "integration" and status != "Confirmed":
        return "parked"
    if status == "Confirmed":
        return "confirmed"
    if status == "Assumed":
        return "assumed"
    return "parked"


def status_for_named(entry: dict, category: str) -> str:
    if category == "integration" and entry.get("decidedHere") is False:
        return "RequiresClarification"
    return normalize_status(entry.get("status"))


def normalize_status(status: object) -> str:
    if isinstance(status, str) and status in ALLOWED_STATUS:
        return status
    return "RequiresClarification"


def status_note(status: object) -> str:
    if status in ALLOWED_STATUS or status is None:
        return ""
    return f"Status {status!r} is not Confirmed, Assumed, or RequiresClarification."


def requirement_label(row_id: object) -> str:
    text = str(row_id)
    if text.lower().startswith("br-"):
        return text
    return f"BR-{text}"


def name_already_recorded(rows: list[dict], entry: dict) -> bool:
    """Skip a named field when its name already appears in an items statement."""
    name = normalize(str(entry.get("name") or ""))
    if len(name) < 6:
        return False
    return any(name in normalize(row.get("statement") or "") for row in rows)


def statement_for(entry: dict, category: str) -> str:
    if category == "user":
        return str(entry.get("role") or "")
    if category == "integration":
        system = str(entry.get("system") or "")
        need = str(entry.get("need") or "")
        combined = f"{system}: {need}".strip(": ")
        if combined:
            return combined
        return str(entry.get("statement") or "")
    if category == "calculation":
        text = str(entry.get("statement") or entry.get("expression") or entry.get("formula") or "")
        name = str(entry.get("name") or "")
        if name and text and not text.startswith(name):
            return f"{name}: {text}"
        return text or name
    return str(entry.get("statement") or entry.get("name") or entry.get("action") or "")


def normalize(text: str) -> str:
    return " ".join(text.split())


def cell(text: str) -> str:
    return normalize(text).replace("|", "\\|")


def join_notes(*notes: str) -> str:
    return " ".join(note for note in notes if note)


if __name__ == "__main__":
    raise SystemExit(main())
