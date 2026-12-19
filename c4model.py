"""Small fixed DSL template shared by generation and safe offline export."""

import json
import re
from dataclasses import asdict, dataclass, field

PREFIX = "// speckit-c4 "


def safe_title(title):
    if (
        isinstance(title, str)
        and 1 <= len(title) <= 60
        and title[0].isalnum()
        and all(c.isalnum() or c in " -" for c in title)
        and not re.search(r"E[0-9]{5}|[0-9]{8}", title)
        and not title.lower().startswith(("external ", "form submitter"))
    ):
        return title
    return "Web system"


@dataclass(frozen=True)
class Model:
    title: str
    form: bool
    database: bool
    services: list[str]
    routers: dict[str, list[str]] = field(default_factory=dict)

    def validate(self):
        if (
            safe_title(self.title) != self.title
            or type(self.form) is not bool
            or type(self.database) is not bool
            or not isinstance(self.services, list)
            or any(
                not isinstance(s, str) or not re.fullmatch(r"[a-z][a-z_]{0,23}", s)
                for s in self.services
            )
            or self.services != sorted(set(self.services))
            or not isinstance(self.routers, dict)
        ):
            raise ValueError("Invalid C4 data")
        peers = {"ext_" + name for name in self.services}
        if self.form:
            peers.add("actor")
        if self.database:
            peers.add("db")
        for name, targets in self.routers.items():
            if (
                not re.fullmatch("[a-z][a-z_]{0,23}", name)
                or not isinstance(targets, list)
                or not set(targets) <= peers
                or targets != sorted(set(targets))
            ):
                raise ValueError("Invalid router component")

    def edges(self):
        if self.form:
            yield "actor", "system", "Submits form"
            yield "actor", "api", "Submits form"
        if self.database:
            yield "api", "db", "Inserts records"
        for name in self.services:
            for source in ("system", "api"):
                yield source, "ext_" + name, "Requests " + name.replace("_", " ") + " via POST"
        for name, targets in sorted(self.routers.items()):
            for peer in targets:
                if peer == "actor":
                    yield peer, "router_" + name, "Submits form"
                elif peer == "db":
                    yield "router_" + name, peer, "Inserts records"
                else:
                    yield (
                        "router_" + name,
                        peer,
                        "Requests " + peer[4:].replace("_", " ") + " via POST",
                    )

    def workspace(self):
        return self.build_workspace()[0]

    def build_workspace(self):
        self.validate()
        data = asdict(self)
        if self.routers:
            data["routers"] = dict(sorted(self.routers.items()))
        else:
            del data["routers"]  # Preserve the canonical form of pre-L3 documents.
        lines = [
            PREFIX + json.dumps(data, ensure_ascii=False, separators=(",", ":")),
            "workspace {",
            "    !impliedRelationships false",
            "    model {",
        ]
        if self.form:
            lines.append('        actor = person "Form submitter"')
        lines += [
            f'        system = softwareSystem "{self.title}" {{',
            '            api = container "Web API" "HTTP routes" "FastAPI"',
        ]
        if self.routers:
            lines[-1] += " {"
            for name in sorted(self.routers):
                lines.append(
                    f'                router_{name} = component "Router {name}" "FastAPI routes" "APIRouter"'
                )
            lines.append("            }")
        if self.database:
            lines.append('            db = container "PostgreSQL" "Data store" "PostgreSQL"')
        lines.append("        }")
        for name in self.services:
            lines.append(f'        ext_{name} = softwareSystem "External {name}"')
        for src, dst, purpose in self.edges():
            lines.append(f'        {src} -> {dst} "{purpose}"')
        return finish_workspace(lines, ["api"] if self.routers else [])


def view_specs(containers=()):
    yield "systemContext", "system", "SystemContext"
    yield "container", "system", "Containers"
    for container in sorted(containers):
        yield "component", container, "Components_" + container


def finish_workspace(lines, containers):
    """Return the canonical DSL and its exact list of expected export keys."""
    lines += ["    }", "    views {"]
    keys = []
    for kind, scope, key in view_specs(containers):
        keys.append(key)
        lines += [
            f'        {kind} {scope} "{key}" {{',
            "            include *",
            "            autoLayout lr",
            "        }",
        ]
    return "\n".join(lines + ["    }", "}", ""]), keys
