import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_generator import ROOT, invoke, payload

CART = {
    "key": "cart",
    "name": "Shopping cart",
    "system": "Shop",
    "elements": [["person", "Customer"], ["container", "Web API"], ["container", "Cart DB"]],
    "relationships": [["Customer", "Web API", "Adds item"], ["Web API", "Cart DB", "Stores item"]],
}
BILLING = {
    "key": "billing",
    "name": "Billing",
    "system": "Shop",
    "elements": [["container", "Web API"], ["external", "Payments"]],
    "relationships": [["Web API", "Payments", "Requests payment"]],
}


class FeatureHelpers:
    def init_feature(self, name):
        folder = self.root / "specs" / name
        folder.mkdir(parents=True)
        (folder / "spec.md").write_text("# Spec\nCustomer submits an order")
        (folder / "plan.md").write_text("# Shop\nWeb API, Cart DB and Payments")
        return folder

    def feature(self, *args, data=None, error=False):
        env = {k: v for k, v in os.environ.items() if not k.startswith("SPECIFY_FEATURE")}
        result = subprocess.run(
            [sys.executable, self.helper, *args],
            cwd=self.root,
            input=json.dumps(data),
            capture_output=True,
            text=True,
            check=False,
            env=env,
        )
        self.assertEqual(bool(result.returncode), error, result.stderr)
        if error:
            self.assertNotIn("Traceback", result.stderr)
            return result.stderr
        return json.loads(result.stdout)

    def save(self, folder, data):
        path = str(folder.relative_to(self.root))
        context = self.feature("--feature", path, "context")
        result = self.feature(
            "--feature", path, "save", "--revision", context["revision"], data=data
        )
        self.assertEqual(result["written"], path + "/c4.md")
        return (folder / "c4.md").read_text()


class FeatureTests(FeatureHelpers, unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.helper = ROOT / "scripts/feature.py"
        self.cart = self.init_feature("001-cart")

    def test_standalone_selection_and_edit_protection(self):
        self.assertEqual(self.feature("context")["feature"], "specs/001-cart")
        second = self.init_feature("002-payments")
        self.assertIn("Select one", self.feature("context", error=True))
        state = self.root / ".specify/feature.json"
        state.parent.mkdir()
        state.write_text(json.dumps({"feature_directory": "specs/002-payments"}))
        self.assertEqual(self.feature("context")["feature"], "specs/002-payments")
        text = self.save(self.cart, CART)
        self.assertFalse((second / "c4.md").exists())
        self.assertFalse((self.root / ".specify/memory").exists())
        self.assertIn('systemContext system "SystemContext"', text)
        self.assertIn('container system "Containers"', text)
        target = self.cart / "c4.md"
        target.write_text("Notes\n" + text + "Keep this\n")
        self.assertEqual(self.save(self.cart, CART), "Notes\n" + text + "Keep this\n")
        target.write_text(text.replace("Cart DB", "Edited DB"))
        self.feature("--feature", "specs/001-cart", "context", error=True)
        target.write_text("Handwritten only")
        self.feature("--feature", "specs/001-cart", "context", error=True)
        self.assertEqual(target.read_text(), "Handwritten only")

    def test_input_validation_and_stale_save(self):
        rev = self.feature("context")["revision"]
        for change in (
            {"name": "Shop\n!include remote"},
            {"system": "x```"},
            {"relationships": [["Customer", "Missing", "Calls"]]},
            {"elements": [["person", "Nobody"]]},
            {"key": "E12345"},
        ):
            self.feature(
                "--feature",
                "specs/001-cart",
                "save",
                "--revision",
                rev,
                data={**CART, **change},
                error=True,
            )
        (self.cart / "plan.md").write_text("Changed")
        self.assertIn(
            "changed",
            self.feature(
                "--feature", "specs/001-cart", "save", "--revision", rev, data=CART, error=True
            ),
        )
        self.assertFalse((self.cart / "c4.md").exists())
        (self.cart / "c4.md").symlink_to(self.cart / "plan.md")
        self.feature("context", error=True)
        self.feature("--feature", "../elsewhere", "context", error=True)
        self.assertEqual((self.cart / "plan.md").read_text(), "Changed")

    def test_conflicts_and_edited_dsl_fail_closed(self):
        first = self.save(self.cart, CART)
        second = self.init_feature("002-payments")
        for other in (
            first,
            first.replace("include *", "!script groovy"),
            self.save(second, {**BILLING, "system": "Other"}),
        ):
            request = payload({"specs/a/c4.md": first, "specs/b/c4.md": other})
            result = invoke(json.dumps(request).encode())
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, b"")

    @unittest.skipUnless(
        os.getenv("STRUCTURIZR_WAR") and shutil.which("java"), "Requires Structurizr"
    )
    def test_design_export(self):
        first = self.save(self.cart, CART)
        second = self.save(self.init_feature("002-payments"), BILLING)
        request = payload({"specs/a/c4.md": first, "specs/b/c4.md": second})
        doc = json.loads(invoke(json.dumps(request).encode()).stdout)["content"]
        path = self.root / "merged.md"
        path.write_text(doc)
        for inp in (self.cart / "c4.md", path):
            out = self.root / inp.stem
            subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "speckit_c4.export",
                    inp,
                    "--war",
                    os.environ["STRUCTURIZR_WAR"],
                    "--output",
                    out,
                ],
                cwd=ROOT,
                check=True,
                capture_output=True,
            )
            context = (out / "structurizr-SystemContext.mmd").read_text()
            containers = (out / "structurizr-Containers.mmd").read_text()
            self.assertIn("Customer", context)
            self.assertNotIn("Cart DB", context)
            self.assertIn("Cart DB", containers)
            self.assertEqual("Payments" in context, inp == path)
            self.assertEqual("Payments" in containers, inp == path)
