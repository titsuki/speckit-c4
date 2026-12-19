"""Memory plugin API 2.0 request and citation handling."""

import re

from c4design import aggregate
from c4model import Model, safe_title
from c4scan import analyze


def validate(request):
    doc = request["document"]
    sources = request["sources"]
    if (
        request["schema_version"] != "2.0"
        or request["plugin"] != "c4"
        or doc["target"] != "c4.md"
        or not isinstance(sources, list)
        or not sources
        or not isinstance(doc["evidence"], list)
    ):
        raise ValueError("Invalid request")
    ids = set()
    for s in sources:
        if (
            not re.fullmatch(r"E[0-9]{5}", s["id"])
            or s["id"] in ids
            or s["kind"] not in ("spec", "code")
            or not isinstance(s["content"], str)
            or not isinstance(s["path"], str)
            or not s["path"]
        ):
            raise ValueError("Invalid evidence")
        ids.add(s["id"])
    if ids != set(doc["evidence"]):
        raise ValueError("Ineligible evidence")
    return sorted(sources, key=lambda s: s["id"])


def cite(ids):
    ordered = sorted(ids)
    return ", ".join(ordered[:8]) + (" ほか" if len(ordered) > 8 else "")


def describe(obs):
    routers = {}
    for name, router in obs.routers.items():
        peers = ["ext_" + service for service in router.services]
        if router.forms:
            peers.append("actor")
        if router.inserts:
            peers.append("db")
        routers[name] = sorted(peers)
    model = Model(
        safe_title(obs.title), bool(obs.forms), obs.inserts, sorted(obs.services), routers
    )
    refs = {"system": {obs.source}, "api": {obs.source}}
    if model.form:
        refs["actor"] = {obs.source, *obs.forms}
    if model.database:
        refs["db"] = {obs.source}
    for service, source in sorted(obs.services.items()):
        refs["ext_" + service] = {source, obs.source}
    lines = [
        f"対象は {model.title}。HTTP ルートから確認した構成を示す。",
        "",
        "## System Context / Container" + (" / Component" if routers else ""),
        "",
        "```structurizr",
        model.workspace() + "```",
        "",
        "## 根拠",
        "",
        "| 要素・関係 | 観測内容 | 証拠 |",
        "| --- | --- | --- |",
    ]
    descriptions = {
        "system": "対象システム",
        "api": "FastAPI のルート",
        "actor": "POST 先と一致するフォームの利用者",
        "db": "PostgreSQL への INSERT",
    }
    for name in sorted(routers):
        refs["router_" + name] = {obs.source}
        descriptions["router_" + name] = "Web API に登録された FastAPI の APIRouter"
    for node, evidence in refs.items():
        lines.append(
            f"| `{node}` | {descriptions.get(node, '外部サービス設定と POST')} | {cite(evidence)} |"
        )
    for src, dst, purpose in model.edges():
        evidence = refs[src] | refs[dst]
        if src == "actor" and dst.startswith("router_"):
            evidence = refs[dst] | obs.routers[dst.removeprefix("router_")].forms
        lines.append(f"| `{src} -> {dst}` | {purpose} | {cite(evidence)} |")
    return lines


def observations(sources):
    apps, skipped = analyze(sources)
    lines = ["# C4 モデル", ""]
    unknown = ["静的な観測に基づく。稼働状況、通信の成功、利用者の権限は未確認。"]
    if len(apps) == 1:
        obs = apps[0]
        lines.extend(describe(obs))
        if not obs.forms:
            unknown.append("利用者を特定できるフォームは未確認。")
        if not obs.inserts:
            unknown.append("保存先は未確認。")
        if obs.unresolved:
            unknown.append(f"POST の接続先を設定と照合できない。{obs.source}")
    elif apps:
        lines.append("複数のアプリがあり、対象を一つに絞れない。" + cite({a.source for a in apps}))
    else:
        code = [s["id"] for s in sources if s["kind"] == "code"]
        lines.append("対象アプリを特定できない。モデルの生成を保留。" + cite(code))
    specs = [s["id"] for s in sources if s["kind"] == "spec"]
    if specs:
        lines += ["", "## 仕様上の意図", "", "補足資料の実装状況は未確認。" + cite(specs)]
    if skipped:
        unknown.append("構文を解析できなかった資料 " + cite(skipped))
    lines += ["", "## 未確認事項", "", *("- " + note for note in unknown)]
    return "\n".join(lines) + "\n"


def generate(request):
    sources = validate(request)
    content = aggregate(sources, request["document"].get("existing", "")) or observations(sources)
    if len(content.encode()) > 256_000:
        raise ValueError("Document too large")
    return {
        "schema_version": "2.0",
        "target": request["document"]["target"],
        "content": content,
    }
