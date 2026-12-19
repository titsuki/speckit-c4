import json
import shutil
import tempfile
import unittest
from pathlib import Path

from test_export import WAR, diagram
from test_feature import BILLING, CART, FeatureHelpers
from test_generator import ROOT, fixture, generate

from c4design import identifier, read_design, report, validate_feature, workspace
from speckit_c4.export import canonical_workspace, export, export_plan

CHECKOUT = {
    **CART,
    "components": [
        ["Web API", "Cart handler", "Accepts requests"],
        ["Web API", "Cart service", "Manages items"],
    ],
    "relationships": [
        ["Customer", "Cart handler", "Adds item"],
        ["Cart handler", "Cart service", "Validates cart"],
        ["Cart service", "Cart DB", "Stores item"],
    ],
}
PAYMENT = {
    **BILLING,
    "elements": BILLING["elements"] + [["container", "Billing API"]],
    "components": [
        CHECKOUT["components"][1],
        ["Billing API", "Gateway", "Handles payments"],
    ],
    "relationships": [
        ["Cart service", "Gateway", "Bills customer"],
        ["Gateway", "Payments", "Requests payment"],
    ],
}


class ComponentTests(FeatureHelpers, unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.helper = ROOT / "scripts/feature.py"
        self.cart = self.init_feature("001-cart")

    def test_upgrade_and_remove_components(self):
        old = self.save(self.cart, CART)
        self.assertNotIn("components", self.feature("context")["previous"])
        self.assertEqual(len(export_plan(old)[1]), 2)
        doc = self.save(self.cart, CHECKOUT)
        self.assertEqual(self.feature("context")["previous"], validate_feature(CHECKOUT))
        self.assertIn("| Web API | Cart handler | Accepts requests |", doc)
        self.assertEqual(self.save(self.cart, CHECKOUT), doc)
        self.assertEqual(self.save(self.cart, CART), old)

    def test_invalid_components(self):
        for components in (
            None,
            ["Web API"],
            [["Web API", "Handler"]],
            [["Missing", "Handler", "Accepts requests"]],
            [["Customer", "Handler", "Accepts requests"]],
            [["Web API", "Cart DB", "Stores items"]],
            [["Web API", "Shop", "Stores items"]],
            [["Web API", "Handler", "Bad\n!include remote"]],
            CHECKOUT["components"] * 2,
        ):
            with (
                self.subTest(components=components),
                self.assertRaises((TypeError, ValueError)),
            ):
                validate_feature({**CART, "components": components})
        for other in ("Cart service", "Web API", "Missing"):
            with self.subTest(other=other), self.assertRaises(ValueError):
                validate_feature({**CHECKOUT, "relationships": [["Cart service", other, "Calls"]]})

    def test_merge_and_conflicts(self):
        records = [CHECKOUT, PAYMENT]
        dsl = workspace(records)
        self.assertEqual(dsl, workspace(records[::-1]))
        self.assertEqual(dsl.count('= component "Cart service"'), 1)
        self.assertEqual(dsl.count('"Components_'), 2)
        self.assertIn(f"{identifier('Cart service')} -> {identifier('Gateway')}", dsl)
        self.assertNotIn(f"{identifier('Web API')} -> {identifier('Web API')}", dsl)
        for extra in (
            {"components": [["Web API", "Cart service", "Different role"]]},
            {"components": [["Billing API", "Cart service", "Manages items"]]},
            {"elements": BILLING["elements"] + [["external", "Cart service"]]},
        ):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                workspace([CHECKOUT, {**PAYMENT, "relationships": [], **extra}])
        edited = report(records).replace("Components_", "Edited_")
        for reader in (read_design, canonical_workspace):
            with self.assertRaises(ValueError):
                reader(edited)

    def test_example(self):
        example = json.loads(
            (ROOT / "commands/feature.md").read_text().split("```json")[1].split("```")[0]
        )
        self.assertEqual(
            report([validate_feature(example)]), (ROOT / "examples/checkout.md").read_text()
        )

    @unittest.skipUnless(WAR and shutil.which("java"), "Requires Structurizr")
    def test_component_boundaries_in_project_export(self):
        doc = generate(
            {
                "specs/a/c4.md": self.save(self.cart, CHECKOUT),
                "specs/b/c4.md": self.save(self.init_feature("002-payment"), PAYMENT),
            }
        )
        out = self.root / "views"
        export(doc, Path(WAR), out)
        self.assertEqual(len(list(out.glob("*.mmd"))), 4)
        expected = {
            "SystemContext": {("Customer", "Shop"), ("Shop", "Payments")},
            "Containers": {
                ("Customer", "Web API"),
                ("Web API", "Cart DB"),
                ("Web API", "Billing API"),
                ("Billing API", "Payments"),
            },
            "Components_" + identifier("Web API"): {
                ("Customer", "Cart handler"),
                ("Cart handler", "Cart service"),
                ("Cart service", "Cart DB"),
                ("Cart service", "Billing API"),
            },
            "Components_" + identifier("Billing API"): {
                ("Web API", "Gateway"),
                ("Gateway", "Payments"),
            },
        }
        for key, pairs in expected.items():
            with self.subTest(key=key):
                _, labels, edges = diagram(out / f"structurizr-{key}.mmd")
                self.assertEqual(edges, pairs)
                self.assertEqual(set(labels.values()), {n for pair in pairs for n in pair})


def router_fixture():
    files = fixture()
    files["app.py"] = (
        files["app.py"]
        .replace("from fastapi import FastAPI", "from fastapi import APIRouter, FastAPI")
        .replace("@app.post", 'orders = APIRouter(prefix="/shop")\n@orders.post')
        + '\napp.include_router(orders, prefix="/v1")\n'
    )
    files["checkout.html"] = files["checkout.html"].replace("/orders", "/v1/shop/orders")
    return files


class RouterTests(unittest.TestCase):
    def test_evidence_and_registration(self):
        files = router_fixture()
        doc = generate(files)
        self.assertEqual(doc, generate(files))
        self.assertIn('component api "Components_api"', canonical_workspace(doc))
        for item, evidence in (
            ("router_orders", "E00001"),
            ("actor -> router_orders", "E00001, E00002"),
            ("router_orders -> db", "E00001"),
            ("router_orders -> ext_payment", "E00001, E00003"),
        ):
            (row,) = [r for r in doc.splitlines() if r.startswith(f"| `{item}`")]
            self.assertTrue(row.endswith(f"| {evidence} |"), row)
        files["app.py"] = files["app.py"].split("app.include_router")[0]
        for suffix in (
            "",
            "orders = Mock()\napp.include_router(orders)",
            "app.include_router(other)",
        ):
            sparse = generate({**files, "app.py": files["app.py"] + suffix})
            self.assertNotIn("Components_", sparse)
            self.assertNotIn("api -> db", sparse)
            self.assertNotIn("ext_payment", sparse)

    def test_router_only_and_unknown_prefix(self):
        files = router_fixture()
        files["app.py"] = (
            files["app.py"]
            .replace("@app.get", "@unrelated.get")
            .replace('prefix="/v1"', "prefix=variable")
        )
        doc = generate(files)
        self.assertNotIn("actor", doc)
        self.assertIn("router_orders -> db", doc)
        for modified in (
            doc.replace('"orders":', '"!include":'),
            doc.replace('["db","ext_payment"]', '["db","ext_missing"]'),
        ):
            with self.assertRaises(ValueError):
                canonical_workspace(modified)

    @unittest.skipUnless(WAR and shutil.which("java"), "Requires Structurizr")
    def test_router_export(self):
        out = Path(self.enterContext(tempfile.TemporaryDirectory())) / "views"
        export(generate(router_fixture()), Path(WAR), out)
        _, labels, edges = diagram(out / "structurizr-Components_api.mmd")
        self.assertEqual(
            edges,
            {
                ("Form submitter", "Router orders"),
                ("Router orders", "PostgreSQL"),
                ("Router orders", "External payment"),
            },
        )
        self.assertNotIn("Web API", labels.values())
        _, labels, _ = diagram(out / "structurizr-Containers.mmd")
        self.assertNotIn("Router orders", labels.values())
