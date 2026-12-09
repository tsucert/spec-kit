"""Local tech agent: project a business-requirements handoff with a Foundry model.

The model is called through Microsoft Foundry. Spec Kit stays a local tool.
This process does not deploy the agent.

Environment variables, first match wins. A gitignored `.env` beside this file
is loaded on startup. Variables already set in the shell are left unchanged.

- Endpoint: FOUNDRY_PROJECT_ENDPOINT or AZURE_AI_PROJECT_ENDPOINT
- Model deployment: FOUNDRY_MODEL or AZURE_AI_MODEL_DEPLOYMENT_NAME

Sign in with `az login` before running. Do not put the endpoint in source control.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / ".env")

REPO_ROOT = Path(__file__).resolve().parents[2]
IMPORTER_PATH = REPO_ROOT / "presets" / "internal-portal" / "scripts" / "import_br.py"

SAMPLE_HANDOFF = {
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
    ],
    "simulatedBehaviors": ["Sample headlines only."],
    "dataRequirements": {
        "mode": "Synthetic",
        "candidateSources": ["Outlook"],
        "sourceConfirmed": False,
    },
}


def load_importer():
    spec = importlib.util.spec_from_file_location("import_br", IMPORTER_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load {IMPORTER_PATH}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def project_handoff(br_json: str) -> tuple[str, str]:
    """Return spec markdown and a short JSON summary for the model.

    Confirmed statements are copied. This function does not invent behavior.
    The summary omits the full specification so the model does not repeat it.
    """
    importer = load_importer()
    try:
        data = json.loads(br_json)
    except json.JSONDecodeError as exc:
        message = f"Business requirements file is not JSON: {exc}"
        return message, message
    if not isinstance(data, dict):
        message = "Business requirements file must be a JSON object."
        return message, message
    error = importer.validate(data)
    if error:
        return error, error
    raw = br_json.encode("utf-8")
    slug = importer.slugify(str(data["solutionName"]))
    spec = importer.render_spec(
        data,
        feature_dir=f"specs/001-{slug}",
        source_name="BR-v1.json",
        digest=hashlib.sha256(raw).hexdigest(),
    )
    rows = importer.project(data)
    summary = {
        "counts": {
            "confirmed": sum(1 for row in rows if row["bucket"] == "confirmed"),
            "assumed": sum(1 for row in rows if row["bucket"] == "assumed"),
            "parked": sum(1 for row in rows if row["bucket"] == "parked"),
        },
        "rows": [
            {
                "id": row["id"],
                "bucket": row["bucket"],
                "statement": row["statement"],
            }
            for row in rows
        ],
    }
    return spec, json.dumps(summary, ensure_ascii=False)


def foundry_settings() -> tuple[str, str]:
    endpoint = os.environ.get("FOUNDRY_PROJECT_ENDPOINT") or os.environ.get(
        "AZURE_AI_PROJECT_ENDPOINT"
    )
    model = os.environ.get("FOUNDRY_MODEL") or os.environ.get(
        "AZURE_AI_MODEL_DEPLOYMENT_NAME"
    )
    missing = []
    if not endpoint:
        missing.append("FOUNDRY_PROJECT_ENDPOINT or AZURE_AI_PROJECT_ENDPOINT")
    if not model:
        missing.append("FOUNDRY_MODEL or AZURE_AI_MODEL_DEPLOYMENT_NAME")
    if missing:
        raise SystemExit("Missing environment variable: " + "; ".join(missing))
    return endpoint, model


def build_agent(endpoint: str, model: str, br_json: str):
    from agent_framework import Agent, tool
    from agent_framework.foundry import FoundryChatClient
    from azure.identity import AzureCliCredential

    @tool(approval_mode="never_require")
    def project_br() -> str:
        """Project the current handoff. Returns confirmed, assumed, and parked counts."""
        _spec, summary = project_handoff(br_json)
        try:
            payload = json.loads(summary)
        except json.JSONDecodeError:
            return summary
        counts = payload.get("counts")
        if not isinstance(counts, dict):
            return summary
        return json.dumps(counts)

    return Agent(
        client=FoundryChatClient(
            project_endpoint=endpoint,
            model=model,
            credential=AzureCliCredential(),
        ),
        name="PortalTechAgent",
        instructions=(
            "You prepare a feature specification from a business-requirements handoff. "
            "Call project_br first. "
            "Reply with the counts the tool returns. "
            "Keep Assumed and RequiresClarification items out of decided requirements. "
            "Stop after the counts. "
            "Do not write application source and do not deploy."
        ),
        tools=[project_br],
    )


async def run_once(br_json: str) -> str:
    endpoint, model = foundry_settings()
    agent = build_agent(endpoint, model, br_json)
    result = await agent.run("Call project_br and reply with the counts only.")
    finish = getattr(result, "finish_reason", None)
    if finish not in (None, "stop"):
        print(f"finish_reason={finish}", file=sys.stderr)
    return result.text if hasattr(result, "text") else str(result)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--br",
        help="Path to a BR-vN.json file. Omit to run the built-in sample handoff.",
    )
    args = parser.parse_args(argv)
    if args.br:
        br_path = Path(args.br)
        importer = load_importer()
        code = importer.main(["--br", str(br_path), "--root", str(Path.cwd())])
        if code != 0:
            return code
        br_json = br_path.read_text(encoding="utf-8")
    else:
        br_json = json.dumps(SAMPLE_HANDOFF)
    import asyncio

    spec, _summary = project_handoff(br_json)
    print(spec)
    print("\n--- model ---\n")
    text = asyncio.run(run_once(br_json))
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
