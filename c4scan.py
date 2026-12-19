"""Conservative static observations from eligible, masked evidence."""

import ast
import configparser
import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import PurePosixPath


@dataclass
class Observations:
    title: str
    source: str
    forms: set[str] = field(default_factory=set)
    inserts: bool = False
    services: dict[str, str] = field(default_factory=dict)
    unresolved: bool = False


class Forms(HTMLParser):
    def __init__(self):
        super().__init__()
        self.actions = set()

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        if (
            tag == "form"
            and (fields.get("method") or "").lower() == "post"
            and fields.get("action")
        ):
            self.actions.add(fields["action"])


def literal(node):
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else ""


def imported_names(tree):
    names = {}
    for node in tree.body:
        if isinstance(node, ast.Import):
            for alias in node.names:
                names[alias.asname or alias.name] = alias.name
        if isinstance(node, ast.ImportFrom) and not node.level:
            for alias in node.names:
                names[alias.asname or alias.name] = f"{node.module}.{alias.name}"
    # A reassigned import may be a stub, e.g. requests = Mock().
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    names.pop(target.id, None)
    return names


def called(call, names):
    if not isinstance(call, ast.Call):
        return ""
    func = call.func
    if isinstance(func, ast.Name):
        return names.get(func.id, "")
    if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name):
        return f"{names.get(func.value.id, '')}.{func.attr}"
    return ""


def method(call, var, name):
    return (
        isinstance(call, ast.Call)
        and isinstance(call.func, ast.Attribute)
        and call.func.attr == name
        and isinstance(call.func.value, ast.Name)
        and call.func.value.id == var
    )


def settings(tree, names, source, files):
    """Match literal ConfigParser reads to supplied INI evidence, never the filesystem."""
    configs = {}
    for node in tree.body:
        if (
            isinstance(node, ast.Assign)
            and isinstance(node.targets[0], ast.Name)
            and called(node.value, names) == "configparser.ConfigParser"
        ):
            configs[node.targets[0].id] = {}
        if not isinstance(node, ast.Expr) or not isinstance(node.value, ast.Call):
            continue
        call = node.value
        if not isinstance(call.func, ast.Attribute) or not isinstance(call.func.value, ast.Name):
            continue
        var = call.func.value.id
        if var not in configs or call.func.attr != "read" or not call.args:
            continue
        filename = literal(call.args[0])
        if not filename.endswith(".ini") or ".." in PurePosixPath(filename).parts:
            continue
        options = {str(PurePosixPath(source["path"]).parent / filename), filename}
        matches = options.intersection(files)
        if len(matches) != 1:
            continue
        ini = files[matches.pop()]
        parser = configparser.ConfigParser(interpolation=None)
        try:
            parser.read_string(ini["content"])
        except configparser.Error:
            continue
        if "external" not in parser:
            continue
        for key, value in parser["external"].items():
            if value and re.fullmatch(r"[a-z][a-z_]{0,23}", key):
                configs[var][key] = ini["id"]
    return configs


def has_insert(node, names):
    if not isinstance(node, ast.With):
        return False
    for item in node.items:
        if called(item.context_expr, names) != "psycopg.connect" or not isinstance(
            item.optional_vars, ast.Name
        ):
            continue
        for stmt in node.body:
            if isinstance(stmt, (ast.Return, ast.Raise)):
                break
            if not isinstance(stmt, ast.Expr):
                continue
            call = stmt.value
            if (
                method(call, item.optional_vars.id, "execute")
                and call.args
                and re.match(r"\s*INSERT\s+INTO\s+", literal(call.args[0]), re.IGNORECASE)
            ):
                return True
    return False


def external_binding(call, configs):
    if not call.args:
        return None
    arg = call.args[0]
    if not (
        isinstance(arg, ast.Subscript)
        and isinstance(arg.value, ast.Subscript)
        and isinstance(arg.value.value, ast.Name)
        and literal(arg.value.slice) == "external"
    ):
        return None
    key = literal(arg.slice)
    bindings = configs.get(arg.value.value.id, {})
    if key in bindings:
        return key, bindings[key]
    return None


def inspect_handler(func, names, configs, found):
    # Discard bindings shadowed by parameters or local assignments, including mocks.
    local = {
        n.id for n in ast.walk(func) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)
    }
    local.update(n.arg for n in ast.walk(func) if isinstance(n, ast.arg))
    clients = {k: v for k, v in names.items() if k not in local}
    settings_by_name = {k: v for k, v in configs.items() if k not in local}
    # Only direct statements in a route count. Ignore uncalled helpers and branches.
    for stmt in func.body:
        found.inserts |= has_insert(stmt, clients)
        if isinstance(stmt, (ast.Expr, ast.Assign, ast.Return)):
            call = stmt.value
            if (
                isinstance(call, ast.Call)
                and isinstance(call.func, ast.Attribute)
                and call.func.attr == "raise_for_status"
            ):
                call = call.func.value
            if called(call, clients) in {"requests.post", "httpx.post"}:
                binding = external_binding(call, settings_by_name)
                if binding:
                    key, ref = binding
                    found.services[key] = ref
                else:
                    found.unresolved = True
        if isinstance(stmt, (ast.Return, ast.Raise)):
            break


def inspect_module(source, tree, files, actions):
    names = imported_names(tree)
    configs = settings(tree, names, source, files)
    apps = {}
    routed = set()
    for node in tree.body:
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
            app = node.targets[0].id
            if called(node.value, names) == "fastapi.FastAPI":
                title = next(
                    (literal(k.value) for k in node.value.keywords if k.arg == "title"), ""
                )
                apps[app] = Observations(title, source["id"])
            else:
                apps.pop(app, None)
            routed.discard(app)
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        handlers = set()
        for dec in node.decorator_list:
            if not (
                isinstance(dec, ast.Call)
                and isinstance(dec.func, ast.Attribute)
                and isinstance(dec.func.value, ast.Name)
                and dec.func.attr in {"get", "post", "put", "delete", "patch"}
            ):
                continue
            app = dec.func.value.id
            if app in apps:
                handlers.add(app)
                if dec.func.attr == "post" and dec.args:
                    apps[app].forms.update(actions.get(literal(dec.args[0]), ()))
        for app in handlers:
            inspect_handler(node, names, configs, apps[app])
        routed.update(handlers)
    return [apps[app] for app in sorted(routed)]


def analyze(sources):
    files = {}
    actions = {}
    skipped = []
    for source in sources:
        path = PurePosixPath(source["path"])
        if (
            source["kind"] != "code"
            or {"tests", "test", "mocks", "fixtures"} & set(path.parts)
            or path.name.startswith(("test_", "mock_"))
            or path.name.endswith("_test.py")
        ):
            continue
        files[str(path)] = source
        if path.suffix == ".html":
            parser = Forms()
            try:
                parser.feed(source["content"])
                parser.close()
            except (ValueError, AssertionError):
                skipped.append(source["id"])
                continue
            for action in parser.actions:
                actions.setdefault(action, set()).add(source["id"])
    apps = []
    for path, source in files.items():
        if path.endswith(".py"):
            try:
                tree = ast.parse(source["content"])
            except (SyntaxError, ValueError, RecursionError):
                skipped.append(source["id"])
                continue
            apps.extend(inspect_module(source, tree, files, actions))
    return apps, skipped
