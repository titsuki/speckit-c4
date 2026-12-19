"""Select a Spec Kit feature and safely persist an agent-supplied C4 design."""

import argparse
import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from c4design import BEGIN, END, read_design, report, validate_feature

LIMIT = 256_000


def checked(root, path):
    relative = path.relative_to(root) if path.is_absolute() else path
    current = root
    for part in relative.parts:
        current /= part
        if part == ".." or current.is_symlink():
            raise ValueError("Traversal and symbolic links are not allowed")
    return current


def feature_dir(root, explicit):
    name = explicit or os.getenv("SPECIFY_FEATURE_DIRECTORY")
    if not name:
        state = checked(root, Path(".specify/feature.json"))
        if state.is_file():
            name = json.loads(state.read_text(encoding="utf-8"))["feature_directory"]
        elif os.getenv("SPECIFY_FEATURE"):
            name = "specs/" + os.environ["SPECIFY_FEATURE"]
        else:
            matches = list(checked(root, Path("specs")).glob("*/spec.md"))
            if len(matches) == 1:
                name = matches[0].parent
    if not name:
        raise ValueError("Select one feature using --feature specs/NNN-name")
    folder = checked(root, Path(name))
    if folder.parent != root / "specs" or folder.name.startswith("."):
        raise ValueError("Choose a feature directly under specs/")
    return folder


def checksum(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def unpack(text):
    if not text:
        return "", None, "\n## Manual notes\n"
    if text.count(BEGIN) != 1 or text.count(END) != 1:
        raise ValueError("Refusing to overwrite an unmanaged or damaged c4.md")
    before, _, rest = text.partition(BEGIN)
    marker, _, rest = rest.partition("\n")
    body, sep, after = rest.partition(END)
    if not sep or marker != checksum(body) + " -->":
        raise ValueError("Managed C4 content changed. Reconcile it before saving")
    (record,) = read_design(body)
    return before, record, after


def snapshot(root, folder):
    sources = []
    hashes = {}
    for name in ("spec.md", "plan.md", "tasks.md"):
        path = checked(root, folder / name)
        if name == "tasks.md" and not path.exists():
            continue
        if not path.is_file():
            raise ValueError(f"Missing feature input {name}")
        sources.append(path.relative_to(root).as_posix())
        hashes[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    target = checked(root, folder / "c4.md")
    raw = target.read_bytes() if target.exists() else b""
    before, previous, after = unpack(raw.decode("utf-8"))
    revision = checksum(json.dumps([sources, hashes, hashlib.sha256(raw).hexdigest()]))
    return (
        {
            "feature": folder.relative_to(root).as_posix(),
            "sources": sources,
            "revision": revision,
            "previous": previous,
        },
        before,
        after,
    )


def save(root, folder, revision, design):
    data = validate_feature(design)
    context, before, after = snapshot(root, folder)
    if context["revision"] != revision:
        raise ValueError("Feature changed. Reload context")
    if context["previous"] and context["previous"]["key"] != data["key"]:
        raise ValueError("Keep the existing feature key")
    links = [f"[{Path(p).name}]({Path(p).name})" for p in context["sources"]]
    body = report([data]) + "\nDesign inputs · " + ", ".join(links) + "\n"
    content = f"{before}{BEGIN}{checksum(body)} -->\n{body}{END}{after}"
    if len(content.encode()) > LIMIT:
        raise ValueError("Feature report exceeds 256,000 bytes")
    target = folder / "c4.md"
    temp = None
    try:
        with tempfile.NamedTemporaryFile(dir=folder, delete=False) as stream:
            temp = Path(stream.name)
            stream.write(content.encode())
        if snapshot(root, folder)[0]["revision"] != revision:
            raise ValueError("Feature changed. Reload context")
        os.replace(temp, target)
    finally:
        if temp:
            temp.unlink(missing_ok=True)
    return {"written": target.relative_to(root).as_posix()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--feature")
    parser.add_argument("action", choices=["context", "save"])
    parser.add_argument("--revision")
    args = parser.parse_args()
    root = Path.cwd()
    try:
        folder = feature_dir(root, args.feature)
        if args.action == "context":
            result = snapshot(root, folder)[0]
        else:
            if not args.revision or not args.feature:
                parser.error("Pin --feature and --revision from context")
            result = save(root, folder, args.revision, json.load(sys.stdin))
        print(json.dumps(result, ensure_ascii=False))
    except (OSError, KeyError, TypeError, RecursionError, UnicodeError, json.JSONDecodeError):
        parser.error("Invalid feature input or unavailable file")
    except ValueError as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
