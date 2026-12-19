# Spec Kit C4

Run `$speckit-c4` to create System Context (L1), Container (L2) and, where
the design describes internal responsibilities, Component (L3) views for
one Spec Kit feature. All views share a Structurizr DSL workspace in
`specs/<feature>/c4.md`. You can generate and export this document without
installing Memory. [Compare all three levels for checkout](examples/checkout-views.md).

With [Spec Kit Memory](https://github.com/titsuki/speckit-memory) installed,
a separate sync combines feature designs into a project workspace in
`.specify/memory/c4.md`. Java is only required for validation and export.

## Create a feature design

Install C4 from a trusted local checkout in a project initialized with Spec Kit.
Use Python 3.11 or later and Spec Kit 1.0.4 or later in the 1.x series.
To update an existing installation, append `--force` and reopen your agent
session if needed.

```bash
specify extension add /path/to/speckit-c4 --dev
```

After writing a feature spec and plan, run one of these in your coding agent.

```text
$speckit-c4
$speckit-c4 --feature specs/001-checkout
```

The command (`speckit.c4.run`, alias `speckit.c4`) selects the first available
option in the following sequence. It checks `--feature`, `SPECIFY_FEATURE_DIRECTORY`, the
`feature_directory` field in `.specify/feature.json`, `SPECIFY_FEATURE`, or
the only directory matching `specs/*/spec.md`. Select a feature explicitly
when the choice is ambiguous.

The agent reads the selected `spec.md`, `plan.md` and optional `tasks.md`,
then supplies structured design data to the [feature helper](scripts/feature.py).
When available, Memory's public reader can help the agent reuse project names.
The helper checks the revision and writes only that feature's `c4.md`.
Run the command again after a design change. Keep notes outside the managed
region. The helper rejects edited managed content and stale saves.
The [command instructions](commands/feature.md) include a JSON example.

### Component views

Describe the responsibilities inside each container and their interactions
in the feature plan. Run the same command to regenerate the design. The
agent supplies optional `components` entries in the form
`[container name, component name, responsibility]`. Each parent must be a
declared container. Use a unique name across the project for each component.
When sharing one, reuse its name, parent and responsibility exactly.

For example, in the [checkout design](examples/checkout.md) the checkout
handler calls the order service inside the Order API. Only the API's L3 view
shows that call. The order service also calls Payments. L2 shows the Order API
calling Payments and L1 shows the Shop calling Payments. Specify the most
detailed supported call once. The generator derives the higher-level calls.
For a call between components in different containers, each L3 view shows
the other container as a single node.

Each container with components gets one L3 view. Existing L1 and L2 reports
remain valid. Regenerate a feature to add detail when its plan supports it.

## Save project knowledge with Memory

Install Memory 2.0.4 if needed and check that `c4` provides `c4.md`.

```bash
specify extension add /path/to/speckit-memory --dev
python3 .specify/extensions/memory/scripts/speckit_memory.py plugins
```

| Agent command | What it does |
| --- | --- |
| `$speckit-memory-sync` | Collects eligible feature reports, updates the project model and saves the required Memory documents. |
| `$speckit-c4-refresh` | Checks that Memory is installed and runs the same sync once. It does not regenerate feature reports. |
| `$speckit-memory-read c4.md` | Loads the required documents and the saved project model. |

C4 registers no extra hooks. Memory's existing hooks read before planning
and implementation and sync after implementation. Only Memory writes the bank.

### What survives a sync

- The plugin imports the validated design from each eligible
  `specs/<feature>/c4.md`. It omits local links and handwritten notes.
  Memory still collects the full file, so keep private data out of reports.
- Use one system name across features. Identical element names and kinds
  identify shared elements. Identical directed relationships appear once.
  Each feature section lists its elements, relationships and current evidence ID.
  These views describe **design intent**. Check the code for implemented behavior.
- A new report with the same feature key replaces that feature's contribution.
  Duplicate current keys, conflicting element kinds or component definitions, different system names
  or damaged models stop generation. Correct the source and start a new sync.
- **Sync and verify the project model before discarding feature files.**
  A later sync retains missing designs from the managed Memory document as
  previously synced knowledge, without reusing obsolete evidence IDs. The
  workspace includes these retained designs. Deleting a feature file does
  not retire it. To revise an archived design, reuse its key.
- If Memory has no current or saved feature designs, it uses the
  [code-based workflow](#code-based-fallback) from 0.1.0. Memory requires at
  least one eligible input for a sync. Existing knowledge remains readable
  even when there are no inputs.

### Keep feature files out of commits

Memory 2.0.4 uses `git ls-files --cached --others --exclude-standard` at
a Git project root. A report can be **untracked** and still be collected.
An **ignored, untracked** report is invisible to Memory. The plugin reads
only the filtered input Memory supplies. It never changes Git settings.

If your project ignores all of `/specs/`, one option is to replace that
rule with these patterns to expose just the feature reports for collection.

```gitignore
/specs/*
!/specs/*/
/specs/*/*
!/specs/*/c4.md
```

This makes the reports visible to Git as well. Stage the intended files
explicitly, such as `git add .specify/memory/c4.md`, and avoid `git add -A`
while the reports are present. Other Memory exclusions still apply.

Keep handwritten project notes outside the managed region of the bank
document. To stop generating the model, remove the C4 extension. Move the
bank document out of the memory directory if you want to archive it.
Memory treats any remaining copy as a generic document.

## Code-based fallback

[Order example](examples/orders/) · [Generated c4.md](examples/c4.md) · [View the diagrams](examples/views.md) · [Why Structurizr](docs/adr/0001-model.md)

Replace the two paths with absolute paths to your local repositories.
The example is for static analysis. You can run it without starting a server
or contacting a payment provider.

```bash
C4=/path/to/speckit-c4
MEMORY=/path/to/speckit-memory
demo=$(mktemp -d)
cd "$demo"
specify init --here --non-interactive --integration codex --ignore-agent-tools
specify extension add "$MEMORY" --dev
specify extension add "$C4" --dev
cp "$C4"/examples/orders/* .
```

Open the demo directory in your agent and run `$speckit-memory-sync`.
Check the two views in `.specify/memory/c4.md`.

- **System Context** shows the form submitter sending a request to the order
  system, which in turn calls the external payment service.
- **Container** places the Web API and PostgreSQL inside the order system
  boundary. The form submitter calls the API, which writes to PostgreSQL and
  calls the payment service.

To test an update, append a note to the end of `c4.md`, delete the
`requests.post(...)` line from `app.py`, and sync again. The payment service,
its relationships, and the reference to `services.ini` should disappear.
Your note should remain. You can inspect the result from the command line.

```bash
python3 .specify/extensions/memory/scripts/speckit_memory.py read --document c4.md
```

## Export diagrams locally

Only validation and export require Java and the
[official Structurizr binary](https://docs.structurizr.com/binaries).
Structurizr requires Java 21. The tested combination was OpenJDK 25 and
Structurizr 2026.10.26. Download the WAR from a trusted source and check the
version because the download URL can serve newer builds. The
[decision record](docs/adr/0001-model.md) includes the hash of the tested WAR.

```bash
mkdir -p "$HOME/.local/share/structurizr"
war="$HOME/.local/share/structurizr/structurizr.war"
curl -fL https://download.structurizr.com/structurizr.war -o "$war"
java -jar "$war" version
```

From the target project root, choose an output directory that does not yet exist.

```bash
project=$PWD
(cd .specify/extensions/c4 && python3 -m speckit_c4.export \
  "$project/.specify/memory/c4.md" --war "$war" --output "$project/views")
```

To export an individual feature, replace `$project/.specify/memory/c4.md`
with `$project/specs/001-checkout/c4.md` and choose a fresh output directory.
To try all three levels, run
`python3 -m speckit_c4.export examples/checkout.md --war "$war" --output views`
from the root of the Spec Kit C4 repository. Use `examples/c4.md` for the
two-level code example.

The exporter reconstructs the DSL from a restricted set of values in the
generated comment. It runs Structurizr's `validate` and `export -format mermaid`
commands in a temporary directory only if the reconstructed DSL matches the
document. This checks the input format. It cannot establish authenticity or
verify that the model is accurate. Never pass untrusted DSL directly to Java.

The export includes a workspace, two overview diagrams and a diagram for each
container with components. Component filenames use the stable container ID
from the DSL. Each diagram title includes the container name.

| File | Contents |
| --- | --- |
| `views/workspace.dsl` | The validated Structurizr workspace |
| `views/structurizr-SystemContext.mmd` | System Context diagram |
| `views/structurizr-Containers.mmd` | Container diagram |
| `views/structurizr-Components_<id>.mmd` | Component diagram for one container |

Open the `.mmd` files in a local editor with Mermaid support, or paste each
diagram into a fenced `mermaid` block in Markdown, as in the
[rendered example](examples/views.md).

## What the code-based fallback detects

| Element | Evidence required |
| --- | --- |
| System and API | A module-level FastAPI instance in Python with a `get`, `post`, `put`, `delete`, or `patch` route declared directly or through a supported router. The system name comes from a safe `title` or defaults to `Web system`. |
| Web API components | A module-level `orders = APIRouter()` with a decorated route followed by `app.include_router(orders)` in the same module. Router names follow the service key rules below. Literal router and registration prefixes contribute to form matching. Unknown prefixes prevent matching. |
| Form submitter | The `action` of an HTML POST form matches the route's literal path. |
| PostgreSQL | A route handler directly contains a `with psycopg.connect(...) as conn` block where `conn.execute` receives a SQL string starting with `INSERT INTO`. |
| External service | A route handler calls `requests.post` or `httpx.post` directly with `settings["external"]["key"]` as the first argument. The key must appear in the `[external]` section of an INI file loaded through `ConfigParser`. |

The INI file's relative path must resolve unambiguously from the project root
or the Python module's directory. Service keys must start with a lowercase
ASCII letter and contain at most 24 lowercase ASCII letters or underscores.
The generator omits configuration values and URLs. Model identifiers and
service keys stay independent of the evidence IDs that Memory assigns on
each sync.

### Limitations and privacy

- The code-based fallback creates a model only when it finds exactly one supported
  application. It excludes test directories and does not infer communication
  from filenames or dependency declarations alone. It cites specifications
  by ID only as evidence of intent.
- Static analysis identifies calls in the code. It cannot confirm runtime
  reachability, user identity, transaction outcomes, or who owns a configured
  destination. Dynamic routes, helpers in other modules, ORMs, runtime
  substitutions, imported or nested routers, multiple systems and Code (L4)
  views are outside the scope of this release. Without a supported router,
  code analysis produces L1 and L2 only.
- The Memory plugin analyzes only the masked input supplied by Memory. It never
  executes project code, rereads source files, makes network requests, or
  writes directly to memory. Memory plugins run with your operating system
  permissions, so verify their source before installation.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| `c4.md` is missing | Run the `plugins` command above, update both extensions, and remove duplicate plugin IDs or competing declarations of `c4.md`. |
| Evidence is missing | Check masking, exclusions, syntax errors, and the supported patterns above. Memory stops if no evidence is eligible. Never invent evidence IDs or bypass exclusions. |
| Sync fails | Memory allows 60 seconds for generation and 256,000 bytes for the final document. Check the size of the input and handwritten notes. Start a fresh sync after fixing the cause or if the evidence or generator changed during the run. |
| Export fails | Check that the document contains a model, the generated region is unchanged, the WAR version is compatible, and the output directory does not exist yet. Sync again if needed. |

## Development and release preparation

Run these checks from the root of the Spec Kit C4 repository. You need Git
and the tools listed above. Set `war` to the absolute path of the downloaded
WAR if you are using a new shell.

```bash
export SPECKIT_MEMORY_DIR=/absolute/path/to/speckit-memory
export STRUCTURIZR_WAR="$war"
python3 -m unittest discover -s tests -v
python3 .agents/skills/bump-version/scripts/release.py check
python3 .agents/skills/bump-version/scripts/release.py notes
```

The integration tests install both extensions in temporary projects. They
supply test drafts only for the required documents that the agent normally
writes. If any integration tests are skipped, install the missing tools or
correct their paths and rerun the suite.

The [release workflow](.agents/skills/bump-version/SKILL.md) uses
`titsuki/speckit-c4` as the provisional repository until you verify `origin`.
Local preparation requires no credentials. Use `SPECKIT_C4_RELEASE_TOKEN`
only for authorized remote writes.

## License

[Apache-2.0](LICENSE). The release skill, helper script, and related tests
were adapted for C4 from the Apache-2.0 release of
[Spec Kit Memory](https://github.com/titsuki/speckit-memory).
Structurizr binaries and the libraries evaluated during tool selection are
distributed separately.
