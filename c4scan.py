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
    routers: dict[str, "Observations"] = field(default_factory=dict)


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


def constant_prefix(call):
    """An unknown prefix prevents matching form actions to route paths."""
    for kw in call.keywords:
        if kw.arg is None:
            return None
        if kw.arg == "prefix":
            if isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str):
                return kw.value.value
            return None
    return ""


@dataclass
class Router:
    prefix: str | None
    handlers: list[ast.AST] = field(default_factory=list)
    post_paths: set[str] = field(default_factory=set)


def include_router(call, apps, routers, actions, names, configs):
    if not (
        isinstance(call.func, ast.Attribute)
        and isinstance(call.func.value, ast.Name)
        and call.func.attr == "include_router"
        and call.func.value.id in apps
        and len(call.args) == 1
        and isinstance(call.args[0], ast.Name)
        and call.args[0].id in routers
    ):
        return
    app = apps[call.func.value.id]
    name = call.args[0].id
    router = routers[name]
    if not router.handlers:
        return
    # Only routes declared before registration contribute to this application.
    found = app.routers.setdefault(name, Observations(name, app.source))
    for handler in router.handlers:
        inspect_handler(handler, names, configs, found)
    mount = constant_prefix(call)
    if mount is not None and router.prefix is not None:
        for path in router.post_paths:
            found.forms.update(actions.get(mount + router.prefix + path, ()))
    app.forms.update(found.forms)
    app.services.update(found.services)
    app.inserts |= found.inserts
    app.unresolved |= found.unresolved


def inspect_module(source, tree, files, actions):
    names = imported_names(tree)
    configs = settings(tree, names, source, files)
    apps = {}
    routers = {}
    routed = set()
    for node in tree.body:
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
            app = node.targets[0].id
            routers.pop(app, None)
            apps.pop(app, None)
            routed.discard(app)
            factory = called(node.value, names)
            if factory == "fastapi.FastAPI":
                title = next(
                    (literal(k.value) for k in node.value.keywords if k.arg == "title"), ""
                )
                apps[app] = Observations(title, source["id"])
            elif factory == "fastapi.APIRouter" and re.fullmatch("[a-z][a-z_]{0,23}", app):
                routers[app] = Router(constant_prefix(node.value))
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
            include_router(node.value, apps, routers, actions, names, configs)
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
            path = literal(dec.args[0]) if dec.func.attr == "post" and dec.args else ""
            if app in apps:
                handlers.add(app)
                if path:
                    apps[app].forms.update(actions.get(path, ()))
            elif app in routers:
                handlers.add(app)
                if path:
                    routers[app].post_paths.add(path)
        for app in handlers:
            if app in apps:
                inspect_handler(node, names, configs, apps[app])
                routed.add(app)
            else:
                routers[app].handlers.append(node)
    return [apps[name] for name in sorted(apps) if name in routed or apps[name].routers]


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
