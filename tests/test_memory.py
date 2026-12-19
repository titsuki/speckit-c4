# Integration flow adapted from titsuki/speckit-memory (Apache-2.0) for C4 resync and failure cases.
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_components import CHECKOUT, PAYMENT
from test_feature import BILLING, CART, FeatureHelpers
from test_generator import ROOT, SAMPLE

MEMORY = Path(os.getenv("SPECKIT_MEMORY_DIR", ROOT.parent / "speckit-memory")).resolve()


@unittest.skipUnless(
    shutil.which("specify") and (MEMORY / "extension.yml").exists(),
    "Install specify and set SPECKIT_MEMORY_DIR",
)
class MemoryTests(FeatureHelpers, unittest.TestCase):
    def command(self, *args, error=False):
        result = subprocess.run(
            args, cwd=self.root, text=True, capture_output=True, check=False, timeout=90
        )
        self.assertEqual(result.returncode != 0, error, result.stdout + result.stderr)
        return result.stderr if error else result.stdout

    def memory(self, *args, error=False):
        out = self.command(
            sys.executable,
            ".specify/extensions/memory/scripts/speckit_memory.py",
            *args,
            error=error,
        )
        return out if error else json.loads(out)

    def sync(self):
        run = self.memory("prepare")
        generated = self.memory("generate", "--run", run["run"])
        self.assertEqual(generated["generated"], ["c4.md"])
        self.assertEqual(set(generated["agent_documents"]), {"spec.md", "plan.md"})
        ctx = json.loads((self.root / run["context"]).read_text())
        for doc in ctx["documents"]:
            if doc["target"] in generated["agent_documents"]:
                (self.root / run["drafts"] / doc["target"]).write_text(
                    "# Order handling\n\nHTTP form submission " + doc["evidence"][0]
                )
        self.memory("commit", "--run", run["run"], "--check")
        self.memory("commit", "--run", run["run"])
        result = self.memory("read", "--document", "c4.md")
        self.assertFalse(result["missing"])
        return next(d["content"] for d in result["documents"] if d["plugin"] == "c4")

    def test_install_and_resync(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.command(
            "specify",
            "init",
            "--here",
            "--non-interactive",
            "--integration",
            "codex",
            "--ignore-agent-tools",
        )
        bank = self.root / ".specify/memory"
        constitution = (bank / "constitution.md").read_bytes()
        self.command("specify", "extension", "add", ROOT, "--dev")
        ext = self.root / ".specify/extensions/c4"
        self.assertFalse((ext / "tests").exists())
        self.assertFalse((ext / ".agents").exists())
        check = (sys.executable, ext / "scripts/check_memory.py")
        self.assertIn("specify extension add", self.command(*check, error=True))
        self.assertFalse((bank / "c4.md").exists())
        self.command("specify", "extension", "add", MEMORY, "--dev")
        self.command(*check)
        skill = self.root / ".agents/skills/speckit-c4-refresh/SKILL.md"
        self.assertIn("speckit.memory.sync", skill.read_text())
        self.assertEqual(
            (self.root / ".specify/extensions.yml")
            .read_text()
            .count("command: speckit.memory.sync"),
            1,
        )
        self.assertIn("c4.md", str(self.memory("plugins")))
        shutil.copytree(SAMPLE, self.root, dirs_exist_ok=True)
        (self.root / ".env").write_text("PRIVATE=NEVER_PRINT")
        (self.root / "specs").mkdir()
        (self.root / "specs/private.md").write_text("Planned queue")
        config = self.root / "services.ini"
        config.write_text(config.read_text() + "password = NEVER_PRINT\n")
        doc = self.sync()
        for text in (
            "api -> db",
            "api -> ext_payment",
            "actor -> system",
            "system -> ext_payment",
            "actor -> api",
            "services.ini",
            "意図",
        ):
            self.assertIn(text, doc)
        for text in ("NEVER_PRINT", "example.test", "specs/", "private.md", "queue"):
            self.assertNotIn(text, doc)
        self.assertEqual(doc, self.sync())
        target = bank / "c4.md"
        target.write_text("Manual note\n" + target.read_text() + "\nKeep this too\n")
        old = {p: p.read_bytes() for p in bank.glob("*.md")}
        run = self.memory("prepare")
        module = ext / "c4model.py"
        module.write_text(module.read_text() + "\n# update\n")
        self.memory("generate", "--run", run["run"], error=True)
        self.assertEqual(old, {p: p.read_bytes() for p in bank.glob("*.md")})
        # A failure inside the installed generator must not overwrite any document.
        saved = module.read_bytes()
        module.write_text("raise RuntimeError('do not forward this error')\n")
        run = self.memory("prepare")
        error = self.memory("generate", "--run", run["run"], error=True)
        self.assertNotIn("do not forward", error)
        self.assertEqual(old, {p: p.read_bytes() for p in bank.glob("*.md")})
        module.write_bytes(saved)
        app = self.root / "app.py"
        app.write_text(
            "\n".join(s for s in app.read_text().splitlines() if "requests.post" not in s)
        )
        updated = self.sync()
        for text in ("Manual note", "Keep this too", "api -> db", "actor -> api"):
            self.assertIn(text, updated)
        self.assertNotIn("payment", updated.lower())
        self.assertNotIn("services.ini", updated)
        self.assertEqual(constitution, (bank / "constitution.md").read_bytes())

    def test_feature_reports_untracked_ignored_and_archived(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.command(
            "specify",
            "init",
            "--here",
            "--non-interactive",
            "--integration",
            "codex",
            "--ignore-agent-tools",
        )
        self.command("git", "init", "-q")
        self.command("specify", "extension", "add", ROOT, "--dev")
        self.assertTrue((self.root / ".agents/skills/speckit-c4/SKILL.md").is_file())
        self.helper = self.root / ".specify/extensions/c4/scripts/feature.py"
        cart = self.init_feature("001-cart")
        billing = self.init_feature("002-billing")
        self.save(cart, CART)
        self.save(billing, PAYMENT)
        notes = billing / "c4.md"
        notes.write_text(notes.read_text() + "PRIVATE_MANUAL_TEXT\n")
        self.assertFalse((self.root / ".specify/memory/c4.md").exists())
        self.command("specify", "extension", "add", MEMORY, "--dev")
        (self.root / "README.md").write_text("Test project")
        ignore = self.root / ".gitignore"
        ignore.write_text("/specs/\n")
        self.assertNotIn("Shopping cart", self.sync())
        ignore.write_text("/specs/*\n!/specs/*/\n/specs/*/*\n!/specs/*/c4.md\n")
        self.assertEqual(self.command("git", "ls-files", "specs"), "")
        policy = self.root / ".specify/memory-sync.toml"
        policy.write_text('exclude = ["specs/002-billing/c4.md"]\n')
        filtered = self.sync()
        self.assertIn("Shopping cart", filtered)
        self.assertNotIn("Billing", filtered)
        policy.unlink()
        doc = self.sync()
        self.assertIn('= component "Gateway"', doc)
        self.save(cart, CHECKOUT)
        doc = self.sync()
        self.assertEqual(self.sync(), doc)
        self.assertEqual(doc.count('= component "Cart service"'), 1)
        self.assertEqual(doc.count('"Components_'), 2)
        self.assertEqual(doc.count('container "Web API"'), 1)
        self.assertEqual(doc.count("workspace {"), 1)
        for word in ("Shopping cart", "Billing", "Stores item", "Requests payment"):
            self.assertIn(word, doc)
        for word in ("PRIVATE_MANUAL_TEXT", "specs/", "001-cart", "Previously synced"):
            self.assertNotIn(word, doc)
        self.assertEqual(doc.count("Feature design · E"), 2)
        bank = self.root / ".specify/memory/c4.md"
        before = bank.read_bytes()
        original = notes.read_text()
        notes.write_text(original.replace("include *", "!include bad"))
        run = self.memory("prepare")
        self.memory("generate", "--run", run["run"], error=True)
        self.assertEqual(bank.read_bytes(), before)
        notes.write_text(original)
        bank.write_text("Remember this\n" + bank.read_text())
        shutil.rmtree(cart)
        self.save(billing, {**BILLING, "relationships": [["Web API", "Payments", "Refunds"]]})
        partial = self.sync()
        self.assertIn("Previously synced", partial)
        self.assertIn("Stores item", partial)
        self.assertIn("Refunds", partial)
        self.assertEqual(partial.count('"Components_'), 1)
        self.assertNotIn("Gateway", partial)
        self.assertIn('= component "Cart handler"', partial)
        self.assertNotIn("Requests payment", partial)
        self.assertEqual(partial.count("Feature design · E"), 1)
        shutil.rmtree(billing)
        archived = self.sync()
        self.assertIn("Remember this", archived)
        self.assertIn("Stores item", archived)
        self.assertIn("Refunds", archived)
        self.assertNotIn("Feature design · E", archived)
        self.assertEqual(self.sync(), archived)
        self.assertEqual(self.command("git", "ls-files", "specs"), "")
        restored = self.init_feature("003-restored")
        self.save(restored, {**BILLING, "relationships": [["Web API", "Payments", "Charges"]]})
        updated = self.sync()
        self.assertIn("Charges", updated)
        self.assertNotIn("Refunds", updated)
        self.assertIn("Stores item", updated)
        self.assertEqual(updated.count("## Billing"), 1)
