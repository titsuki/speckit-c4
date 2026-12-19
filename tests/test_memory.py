# Integration flow adapted from titsuki/speckit-memory (Apache-2.0) for C4 resync and failure cases.
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_generator import ROOT, SAMPLE

MEMORY = Path(os.getenv("SPECKIT_MEMORY_DIR", ROOT.parent / "speckit-memory")).resolve()


@unittest.skipUnless(
    shutil.which("specify") and (MEMORY / "extension.yml").exists(),
    "Install specify and set SPECKIT_MEMORY_DIR",
)
class MemoryTests(unittest.TestCase):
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
