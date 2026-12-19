import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "examples/orders"


def fixture():
    return {p.name: p.read_text() for p in sorted(SAMPLE.iterdir()) if p.is_file()}


def payload(files):
    sources = [
        {
            "id": f"E{i:05}",
            "path": path,
            "content": value,
            "kind": "spec" if path.startswith("specs/") else "code",
        }
        for i, (path, value) in enumerate(files.items(), 1)
    ]
    return {
        "schema_version": "2.0",
        "plugin": "c4",
        "policy": "",
        "sources": sources,
        "document": {
            "target": "c4.md",
            "existing": "STALE",
            "guidance": "",
            "evidence": [s["id"] for s in sources],
        },
    }


def invoke(raw):
    with tempfile.TemporaryDirectory() as work:
        return subprocess.run(
            [sys.executable, "-B", "-E", "-s", "-X", "utf8", ROOT / "generate.py"],
            cwd=work,
            env={"PATH": os.defpath},
            input=raw,
            capture_output=True,
            check=False,
            timeout=60,
        )


def generate(files):
    result = invoke(json.dumps(payload(files)).encode())
    if result.returncode:
        raise AssertionError(result.stderr)
    response = json.loads(result.stdout)
    content = response["content"]
    if response != {"content": content, "schema_version": "2.0", "target": "c4.md"}:
        raise AssertionError("Invalid response shape")
    return content


class GeneratorTests(unittest.TestCase):
    def test_cited_deterministic_views(self):
        doc = generate(fixture())
        self.assertEqual(doc, generate(fixture()))
        self.assertLess(len(doc.encode()), 256_000)
        self.assertNotIn("STALE", doc)
        self.assertNotIn("speckit-memory:", doc)
        self.assertNotIn("https", doc)
        self.assertIn('systemContext system "SystemContext"', doc)
        self.assertIn('container system "Containers"', doc)
        rows = [r for r in doc.splitlines() if r.startswith("| `")]
        self.assertEqual(len(rows), 10)
        for key in (
            "actor",
            "system",
            "api",
            "db",
            "ext_payment",
            "actor -> system",
            "actor -> api",
            "system -> ext_payment",
            "api -> db",
            "api -> ext_payment",
        ):
            (row,) = [r for r in rows if r.startswith(f"| `{key}`")]
            self.assertIn("E00001", row)
            if "actor" in key:
                self.assertIn("E00002", row)
            if "payment" in key:
                self.assertIn("E00003", row)

    def test_renamed_project_and_aliases(self):
        files = {
            f"src/{name.replace('services', 'partners')}": value.replace("services", "partners")
            .replace("payment", "delivery")
            .replace("orders", "shipments")
            .replace("Order system", "Shipping")
            .replace("import requests", "import requests as client")
            .replace("requests.post", "client.post")
            for name, value in fixture().items()
        }
        files["src/shop.py"] = files.pop("src/app.py")
        doc = generate(files)
        for phrase in ('"Shipping"', "api -> ext_delivery", "api -> db", "actor -> api"):
            self.assertIn(phrase, doc)

    def test_sparse_and_intent_only(self):
        for path in ("readme.txt", "specs/private.md", "tests/mock.py", "test_service.py"):
            doc = generate({path: fixture()["app.py"]})
            self.assertNotIn("workspace {", doc)
            self.assertNotIn(path, doc)
            self.assertIn("未確認", doc)
            self.assertIn("E00001", doc)
            if path.startswith("specs/"):
                self.assertIn("意図", doc)

    def test_omissions(self):
        files = fixture()
        files["app.py"] = files["app.py"].replace("INSERT INTO", "SELECT * FROM")
        files["checkout.html"] = '<form method="post" action="/wrong">'
        files["services.ini"] = "[external]\nother = [REDACTED]"
        doc = generate(files)
        self.assertIn("workspace {", doc)
        for term in ("PostgreSQL", "ext_payment", "person ", " -> "):
            self.assertNotIn(term, doc)

    def test_no_execution_and_safe_labels(self):
        files = fixture()
        files["app.py"] = "assert False\n" + files["app.py"].replace(
            "Order system", r"foo\"\n!include evil ``` E99887 <script>"
        )
        files["secret.txt"] = "DO_NOT_REPEAT"
        doc = generate(files)
        self.assertIn("workspace {", doc)
        for term in ("!include", "evil", "E99887", "DO_NOT_REPEAT", "<script>"):
            self.assertNotIn(term, doc)
        self.assertEqual(doc.count("```"), 2)

    def test_malformed_and_no_evidence(self):
        req = payload(fixture())
        req["document"]["evidence"] = ["E99999"]
        for raw in (
            b"{",
            b"[]",
            b"\xff",
            json.dumps(req).encode(),
            json.dumps(payload({})).encode(),
        ):
            result = invoke(raw)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, b"")
            self.assertNotIn(b"Traceback", result.stderr)

    def test_large_and_broken_sources(self):
        docs = {f"specs/{i}.md": "intent" for i in range(10000)}
        docs["bad.py"] = "if ???"
        doc = generate(docs)
        self.assertLess(len(doc.encode()), 256000)
        self.assertIn("未確認", doc)

    def test_multiple_apps_and_shadowed_clients(self):
        files = fixture()
        files["app.py"] = files["app.py"].replace(
            "    with psycopg", "    requests = Mock()\n    psycopg = Mock()\n    with psycopg"
        )
        doc = generate(files)
        self.assertIn("actor -> api", doc)
        self.assertNotIn("api -> db", doc)
        self.assertNotIn("ext_payment", doc)
        files["other.py"] = files["app.py"]
        self.assertNotIn("workspace {", generate(files))

    def test_no_routes_or_links_from_declarations(self):
        files = fixture()
        files["app.py"] = files["app.py"].split("@app.get")[0]
        self.assertNotIn("workspace {", generate(files))

    def test_oversized_workspace_is_rejected_without_output(self):
        # Many distinct configured calls in a valid, sub-256 kB source file.
        files = fixture()
        keys = [
            "provider_" + chr(97 + i // 676) + chr(97 + i // 26 % 26) + chr(97 + i % 26)
            for i in range(1500)
        ]
        files["services.ini"] = "[external]\n" + "".join(f"{k} = [REDACTED]\n" for k in keys)
        files["app.py"] = files["app.py"].split("    requests.post")[0] + "".join(
            f'    requests.post(settings["external"]["{k}"])\n' for k in keys
        )
        self.assertLess(len(files["app.py"].encode()), 256000)
        result = invoke(json.dumps(payload(files)).encode())
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, b"")

    def test_sample_matches_documentation(self):
        self.assertIn(generate(fixture()), (ROOT / "examples/c4.md").read_text())

    def test_service_ids_survive_other_services_being_removed(self):
        files = fixture()
        files["services.ini"] += "delivery = [REDACTED]\n"
        files["app.py"] = files["app.py"].replace(
            "    return {", '    requests.post(settings["external"]["delivery"])\n    return {'
        )
        before = generate(files)
        self.assertIn("api -> ext_payment", before)
        files["app.py"] = "\n".join(
            line for line in files["app.py"].splitlines() if "payment" not in line
        )
        after = generate(files)
        self.assertNotIn("ext_payment", after)
        for doc in (before, after):
            self.assertIn("api -> ext_delivery", doc)
            self.assertIn("system -> ext_delivery", doc)
