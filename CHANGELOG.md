# New in 0.2.0:

+ Improvements:
    + Validate and export both feature and project diagrams with the same local Structurizr tools. [57e7488]
    + Memory continues to analyze code when no current or previously synced feature designs are available. [57e7488]
+ Removals:
    + None.
+ Additions:
    + Run `$speckit-c4` to create System Context and Container views in `specs/<feature>/c4.md` from a feature spec and plan. This works without Memory. [57e7488]
    + Sync eligible feature designs into one project workspace in `.specify/memory/c4.md`. Shared elements and relationships appear once. Memory 2.0.4 can collect untracked reports unless Git ignores them. [57e7488]
    + Keep previously synced designs in the project workspace after removing local feature files. Reuse a feature key to update its design. [57e7488]
+ Fixes:
    + None.

https://github.com/titsuki/speckit-c4/tree/0.2.0

# New in 0.1.0:

+ Improvements:
    + None.
+ Removals:
    + None.
+ Additions:
    + Generate System Context and Container views in `.specify/memory/c4.md` during Spec Kit Memory sync. Each element and relationship links to its supporting evidence. [b993495]
    + Detect FastAPI routes, matching HTML forms, PostgreSQL inserts, and calls to external services configured in INI files. [b993495]
    + Run `$speckit-c4-refresh` to update the model while preserving handwritten notes outside the managed region. [b993495]
    + Validate the generated Structurizr DSL and export both diagrams to Mermaid locally. Only validation and export require Java. [b993495]
+ Fixes:
    + None.

https://github.com/titsuki/speckit-c4/tree/0.1.0
