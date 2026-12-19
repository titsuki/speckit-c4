"""Portable design records shared by feature reports, Memory and local export."""

import hashlib
import json
import re

from c4model import PREFIX, views

BEGIN = "<!-- speckit-c4:begin "
END = "<!-- speckit-c4:end -->"
FENCE = "```structurizr\n"
KINDS = {"person": "person", "external": "softwareSystem", "container": "container"}


def label(text):
    # Only literal labels can reach DSL, Markdown tables and Mermaid.
    if not (
        isinstance(text, str)
        and 1 <= len(text) <= 80
        and text == text.strip()
        and text[0].isalnum()
        and all(c.isalnum() or c in " -_" for c in text)
        and not re.search(r"E[0-9]{5}|[0-9]{8}|[A-Za-z0-9_]{32}", text)
    ):
        raise ValueError(
            "Use short public labels with letters, numbers, spaces, underscores or hyphens"
        )
    return text


def validate_feature(data):
    if not isinstance(data, dict) or set(data) != {
        "key",
        "name",
        "system",
        "elements",
        "relationships",
    }:
        raise ValueError("Expected key, name, system, elements and relationships")
    if not isinstance(data["key"], str) or not re.fullmatch("[a-z][a-z_-]{0,23}", data["key"]):
        raise ValueError("Invalid feature key")
    label(data["name"])
    label(data["system"])
    elements = data["elements"]
    relationships = data["relationships"]
    if not isinstance(elements, list) or not isinstance(relationships, list):
        raise TypeError("Expected lists of elements and relationships")
    kinds = {}
    for item in elements:
        if not isinstance(item, list) or len(item) != 2 or item[0] not in KINDS:
            raise ValueError("Expected [kind, name] for each element")
        kind, name = item
        if label(name) in kinds or name == data["system"]:
            raise ValueError("Use distinct element names")
        kinds[name] = kind
    if "container" not in kinds.values():
        raise ValueError("A feature design needs at least one container")
    for edge in relationships:
        if not isinstance(edge, list) or len(edge) != 3:
            raise ValueError("Expected [source, destination, purpose] for each relationship")
        src, dst, purpose = edge
        label(purpose)
        if (
            src == dst
            or src not in kinds
            or dst not in kinds
            or "container" not in (kinds[src], kinds[dst])
        ):
            raise ValueError(
                "Each relationship must connect a container to another declared element"
            )
    return {**data, "elements": sorted(elements), "relationships": sorted(relationships)}


def identifier(name):
    # Independent of ordering, evidence numbering and the set of active features.
    return "n" + hashlib.sha256(name.encode()).hexdigest()[:14]


def workspace(records):
    if not isinstance(records, list) or not records:
        raise ValueError("Missing design records")
    records = sorted((validate_feature(r) for r in records), key=lambda r: r["key"])
    if len({r["key"] for r in records}) != len(records):
        raise ValueError("Duplicate feature key")
    system = records[0]["system"]
    nodes = {}
    edges = set()
    for feature in records:
        if feature["system"] != system:
            raise ValueError("Use the same system name across features")
        for kind, name in feature["elements"]:
            if nodes.setdefault(name, kind) != kind:
                raise ValueError("Conflicting kinds for a shared element")
        for src, dst, purpose in feature["relationships"]:
            edges.add((src, dst, purpose))
            # Project boundary crossings to system level, never container-internal traffic.
            left = system if nodes[src] == "container" else src
            right = system if nodes[dst] == "container" else dst
            if left != right:
                edges.add((left, right, purpose))
    ids = {name: identifier(name) for name in nodes}
    ids[system] = "system"
    lines = [
        PREFIX
        + json.dumps(
            {"features": records}, sort_keys=True, ensure_ascii=False, separators=(",", ":")
        ),
        "workspace {",
        "    !impliedRelationships false",
        "    model {",
    ]
    for name, kind in sorted(nodes.items()):
        if kind != "container":
            lines.append(f'        {ids[name]} = {KINDS[kind]} "{name}"')
    lines.append(f'        system = softwareSystem "{system}" {{')
    for name, kind in sorted(nodes.items()):
        if kind == "container":
            lines.append(f'            {ids[name]} = container "{name}"')
    lines.append("        }")
    for src, dst, purpose in sorted(edges):
        lines.append(f'        {ids[src]} -> {ids[dst]} "{purpose}"')
    return "\n".join(lines + views())


def read_design(text):
    """Accept only a complete canonical workspace. Never interpret user-supplied DSL."""
    if text.count(FENCE) != 1:
        raise ValueError("Expected one C4 model")
    body, closing, _ = text.split(FENCE)[1].partition("\n```")
    data = json.loads(body.partition("\n")[0].removeprefix(PREFIX))
    if (
        not closing
        or not isinstance(data, dict)
        or set(data) != {"features"}
        or body + "\n" != workspace(data["features"])
    ):
        raise ValueError("Invalid feature model")
    return data["features"]


def report(records, citations=None):
    """Render typed records only. Feature-local prose and manual notes stay local."""
    lines = [
        "# C4 design",
        "",
        "Design intent. Verify against the current implementation.",
        "",
        "## System Context and Container",
        "",
        FENCE.rstrip(),
        workspace(records) + "```",
    ]
    for record in sorted(records, key=lambda r: r["key"]):
        lines += ["", "## " + record["name"], ""]
        if citations is not None:
            lines.append(
                citations.get(
                    record["key"], "Previously synced design. No current feature evidence."
                )
            )
            lines.append("")
        lines.append(f"System · {record['system']} · Feature key · `{record['key']}`")
        lines += ["", *[f"- {kind.capitalize()} · {name}" for kind, name in record["elements"]]]
        if record["relationships"]:
            lines += ["", "| From | To | Purpose |", "| --- | --- | --- |"]
            lines.extend(f"| {a} | {b} | {purpose} |" for a, b, purpose in record["relationships"])
    return "\n".join(lines) + "\n"


def aggregate(sources, existing):
    """Merge by feature key and keep prior design knowledge separate from current evidence."""
    records = {}
    citations = {}
    start, end = "<!-- speckit-memory:start -->", "<!-- speckit-memory:end -->"
    if isinstance(existing, str) and start in existing and end in existing:
        managed = existing.partition(start)[2].partition(end)[0]
        if (
            managed.lstrip().startswith("# C4 design\n")
            or FENCE + PREFIX + '{"features":' in managed
        ):
            records = {r["key"]: r for r in read_design(managed)}
    for source in sources:
        if source["kind"] != "spec" or not re.fullmatch(r"specs/[^/]+/c4\.md", source["path"]):
            continue
        text = source["content"]
        if BEGIN not in text:
            continue
        if text.count(BEGIN) != 1 or text.count(END) != 1:
            raise ValueError("Malformed feature report")
        region, closing, _ = text.partition(BEGIN)[2].partition(END)
        if not closing:
            raise ValueError("Incomplete feature report")
        # Memory may mask the local edit-protection checksum. Only import the validated model.
        (record,) = read_design(region)
        key = record["key"]
        if key in citations:
            raise ValueError("Duplicate feature key")
        records[key] = record
        citations[key] = "Feature design · " + source["id"]
    if not records:
        return None
    content = report(list(records.values()), citations)
    if not citations:
        # Memory requires a current citation even when every design has been archived.
        content += (
            "\nNo feature reports in this collection. Sample input for this sync "
            f"(not design evidence) · {sources[0]['id']}\n"
        )
    return content
