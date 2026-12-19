"""Validate a regenerated workspace and export its views through Structurizr."""

import argparse
import json
import subprocess
import tempfile
from pathlib import Path

from c4design import build_workspace
from c4model import PREFIX, Model


def export_plan(markdown):
    # The comment stores only typed model data. No Markdown or supplied DSL reaches Java.
    start = "```structurizr\n"
    if markdown.count(start) != 1:
        raise ValueError("Invalid C4 document")
    block, end, _ = markdown.split(start, 1)[1].partition("\n```")
    header = block.partition("\n")[0]
    if not end or not header.startswith(PREFIX):
        raise ValueError("Invalid C4 header")
    fields = json.loads(header[len(PREFIX) :])
    if isinstance(fields, dict) and set(fields) == {"features"}:
        workspace, keys = build_workspace(fields["features"])
    else:
        workspace, keys = Model(**fields).build_workspace()
    if block + "\n" != workspace:
        raise ValueError("Invalid C4 workspace")
    return workspace, keys


def canonical_workspace(markdown):
    return export_plan(markdown)[0]


def export(markdown, war, output):
    workspace, keys = export_plan(markdown)
    if not war.is_file():
        raise FileNotFoundError("Supply a trusted Structurizr WAR with --war")
    if output.exists() or output.is_symlink():
        raise FileExistsError("Choose a new output directory")
    java = ["java", "-jar", str(war.resolve())]
    with tempfile.TemporaryDirectory() as work:
        base = Path(work)
        model = base / "workspace.dsl"
        model.write_text(workspace, encoding="utf-8")
        for operation in ("validate", "export"):
            cmd = java + [operation, "-workspace", model.name]
            if operation == "export":
                cmd += ["-format", "mermaid"]
            subprocess.run(cmd, cwd=base, check=True, timeout=55)
        files = [model, *(base / f"structurizr-{key}.mmd" for key in keys)]
        data = {file.name: file.read_bytes() for file in files}
        if not all(data.values()):
            raise ValueError("Empty export")
        output.mkdir()
        for name, body in data.items():
            (output / name).write_bytes(body)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("document", type=Path)
    parser.add_argument("--war", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        export(args.document.read_text(encoding="utf-8"), args.war, args.output)
    except (TypeError, ValueError, RecursionError):
        parser.error("Invalid C4 model. Regenerate c4.md through Memory.")
    except (OSError, subprocess.SubprocessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
