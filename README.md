# Spec Kit C4

Spec Kit C4 builds a C4 model from your project's implementation each time you sync
[Spec Kit Memory](https://github.com/titsuki/speckit-memory). The resulting
`.specify/memory/c4.md` contains a Structurizr DSL workspace with System Context and
Container views, evidence IDs for each element and relationship, and a list of
what the analysis could not confirm.

You can sync without Java, a cloud service, or a hand-written model.

[Order example](examples/orders/) · [Generated c4.md](examples/c4.md) · [View the diagrams](examples/views.md) · [Why Structurizr](docs/adr/0001-model.md)

## Installation and sync

You will need Python 3.11 or later, Spec Kit 1.0.4 or later in the 1.x series,
and Spec Kit Memory 2.0.4. The extension has been tested on Linux with Codex
and Spec Kit 1.0.4.

Get trusted local copies of both extensions. Run these commands from the root
of a project already initialized with Spec Kit. Skip the first line if you
already have Memory installed.

```bash
specify extension add /path/to/speckit-memory --dev
specify extension add /path/to/speckit-c4 --dev
python3 .specify/extensions/memory/scripts/speckit_memory.py plugins
```

Check that the output lists `c4` as the provider of `c4.md`. Both extensions run
from their installed copies. To update an extension, repeat its `add` command
with `--force`. Restart your agent session if needed.

| Agent command | What it does |
| --- | --- |
| `$speckit-memory-sync` | `speckit.memory.sync` updates the C4 model along with the required Memory documents. |
| `$speckit-c4-refresh` | `speckit.c4.refresh` checks that Memory is installed and runs the same sync once. |
| `$speckit-memory-read c4.md` | `speckit.memory.read` loads the required documents and the C4 model. |

If your agent uses slash commands, use the corresponding form, such as
`/speckit-memory-sync`. C4 relies on Memory's existing hooks to read documents
before planning and implementation and to sync after implementation.

Keep handwritten notes outside the managed region of `c4.md`. Memory replaces
that region on each sync.

Memory discovers plugins by their manifests. To stop generating the model,
remove the C4 extension. Move `c4.md` out of the memory directory if you want
to archive it. Memory treats any remaining copy as a generic document.

## Try the order example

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

To try the bundled example instead, run
`python3 -m speckit_c4.export examples/c4.md --war "$war" --output views`
from the root of the Spec Kit C4 repository.

The exporter reconstructs the DSL from a restricted set of values in the
generated comment. It runs Structurizr's `validate` and `export -format mermaid`
commands in a temporary directory only if the reconstructed DSL matches the
document. This checks the input format. It cannot establish authenticity or
verify that the model is accurate. Never pass untrusted DSL directly to Java.

The export produces three files.

| File | Contents |
| --- | --- |
| `views/workspace.dsl` | The validated Structurizr workspace |
| `views/structurizr-SystemContext.mmd` | System Context diagram |
| `views/structurizr-Containers.mmd` | Container diagram |

Open the `.mmd` files in a local editor with Mermaid support, or paste each
diagram into a fenced `mermaid` block in Markdown, as in the
[rendered example](examples/views.md).

## What the first release detects

| Element | Evidence required |
| --- | --- |
| System and API | A module-level FastAPI instance in Python with a `get`, `post`, `put`, `delete`, or `patch` route. The system name comes from a safe `title` or defaults to `Web system`. |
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

- The generator creates a model only when it finds exactly one supported
  application. It excludes test directories and does not infer communication
  from filenames or dependency declarations alone. It cites specifications
  by ID only as evidence of intent.
- Static analysis identifies calls in the code. It cannot confirm runtime
  reachability, user identity, transaction outcomes, or who owns a configured
  destination. Dynamic routes, helpers in other modules, ORMs, runtime
  substitutions, multiple systems, and Component and Code views are outside
  the scope of this release.
- The generator analyzes only the masked input supplied by Memory. It never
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

The integration test installs both extensions in a temporary project. It
supplies test drafts only for the required documents that the agent normally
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
