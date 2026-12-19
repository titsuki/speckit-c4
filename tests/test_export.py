import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_generator import ROOT, fixture, generate

WAR = os.environ.get("STRUCTURIZR_WAR")


def diagram(path):
    text = path.read_text()
    labels = dict(re.findall(r'^\s*(\d+)\["<div [^>]*>([^<]+)</div>', text, re.MULTILINE))
    edges = {
        (labels[a], labels[b])
        for a, b in re.findall(r"^\s*(\d+)-\. .*?\.->(\d+)", text, re.MULTILINE)
    }
    return text, labels, edges


class ExportTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.doc = self.root / "c4.md"
        self.out = self.root / "views"
        self.text = generate(fixture())

    def invoke(self, war):
        return subprocess.run(
            [
                sys.executable,
                "-m",
                "speckit_c4.export",
                self.doc,
                "--war",
                war,
                "--output",
                self.out,
            ],
            cwd=ROOT,
            capture_output=True,
            check=False,
            text=True,
            timeout=120,
        )

    def test_unsafe_input_rejected_before_java(self):
        for value in (
            self.text.replace("include *", "!include evil"),
            self.text.replace("Order system", "!script groovy"),
            self.text.replace('["payment"]', '["!plugin"]'),
            self.text + self.text,
            "no model",
        ):
            self.doc.write_text(value)
            result = self.invoke("missing.war")
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Invalid C4", result.stderr)
            self.assertFalse(self.out.exists())

    @unittest.skipUnless(WAR and shutil.which("java"), "Set STRUCTURIZR_WAR and install Java")
    def test_official_validate_and_export(self):
        self.doc.write_text("Handwritten\n```sh\nexit 1\n```\n" + self.text)
        result = self.invoke(WAR)
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertIn((self.out / "workspace.dsl").read_text(), self.text)
        actor, system, api, db, service = (
            "Form submitter",
            "Order system",
            "Web API",
            "PostgreSQL",
            "External payment",
        )
        _, labels, edges = diagram(self.out / "structurizr-SystemContext.mmd")
        self.assertEqual(set(labels.values()), {actor, system, service})
        self.assertEqual(edges, {(actor, system), (system, service)})
        text, labels, edges = diagram(self.out / "structurizr-Containers.mmd")
        self.assertEqual(set(labels.values()), {actor, api, db, service})
        self.assertEqual(edges, {(actor, api), (api, db), (api, service)})
        inner = re.search(r'subgraph \d+ \["Order system"\](.*?)\n    end', text, re.DOTALL)[1]
        self.assertIn("Web API", inner)
        self.assertIn("PostgreSQL", inner)
        self.assertNotIn(actor, inner)
        self.assertNotIn(service, inner)
        self.assertNotEqual(self.invoke(WAR).returncode, 0)
