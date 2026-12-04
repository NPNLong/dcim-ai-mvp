import re

from django.contrib.auth.decorators import login_required
from django.core import signing
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods
from netbox.plugins import get_plugin_config

from . import llm
from .classifier import MODEL, CODE, LIMIT, norm
from .inventory import inventory, ref
from .planning import compare
from .diagram import diagram

LABELS = dict(impact="Maintenance impact", owners="Service ownership",
              hosts="Service placement", vms="Virtual machines")
UNKNOWN = "No matching record in your view. Use a visible device name or service code."
CLARIFY = "Ask about maintenance impact, ownership, service placement or virtual machines."
SALT = "dcim-assistant.selection.v1"


def entities(question, hosts, routes):
    s = " " + norm(question) + " "
    if re.search(r"\b(xoa|sua|cap nhat|ghi de|khoi dong lai|tao moi|thuc hien|delete|restart|reboot|modify|remove|execute|erase|update)\b", s):
        raise ValueError("This assistant is read-only. No changes were made.")
    index = {}
    for host in hosts.values():
        if host.name:
            index.setdefault(norm(host.name), set()).add(("device", host.pk))
    for row in routes:
        for term in (row.code, row.name):
            index.setdefault(norm(term), set()).add(("service", row.code))
    matched = []
    masked = s
    for name in sorted(index, key=len, reverse=True):
        word = " " + name + " "
        if name and word in masked:
            if len(index[name]) != 1:
                raise ValueError("This name is ambiguous. Select a device by ID or use a service code.")
            matched.append((s.index(word), *next(iter(index[name]))))
            masked = re.sub(r"(?<= )" + re.escape(name) + r"(?= )", "", masked)
    if CODE.search(masked):
        raise ValueError(UNKNOWN)
    ids = [v for _, kind, v in sorted(matched) if kind == "device"]
    services = {v for _, kind, v in matched if kind == "service"}
    if len(ids) > 2 or len(services) > 1 or (ids and services):
        raise ValueError("Choose one service or up to two devices.")
    return ids, next(iter(services), None), norm(masked)


def offline(masked, service, prior):
    if re.search(r"\b(owner|owners|owns|responsible|contact|team|phu trach|dau moi|lien he)\b", masked):
        return "owners"
    if service:
        return "hosts"
    if re.search(r"\b(vms?|virtual machines?|may ao)\b", masked):
        return "vms"
    if re.search(r"\b(compare|maintenance|down|impact|affected|services?|both|together|separate|risk|why|stop|offline|so sanh|bao tri|anh huong|dung|ca hai|vi sao)\b", masked):
        return "impact"
    if prior and re.search(r"\b(what about|how about|con|thi sao)\b", masked):
        return prior
    intent, score = MODEL.predict(masked)
    return intent if score >= LIMIT else "other"


def describe(ids, service, hosts):
    return [hosts[i].name for i in ids] or ([service] if service else [])


def previous(request, hosts, routes, token):
    if not token:
        return [], None, None
    try:
        user, ids, service, intent = signing.loads(token, salt=SALT, max_age=1800)
        if (user == request.user.pk and all(i in hosts for i in ids)
                and (not service or any(r.code == service for r in routes))):
            return ids, service, intent
    except (signing.BadSignature, ValueError, TypeError):
        pass
    raise ValueError("This conversation has expired or its records are unavailable. Start a new question.")


def risk_reference(text, old, hosts, routes, ctx):
    """Resolve an implicit service only if the current visible evidence is unambiguous."""
    first = ref(hosts[old[0]])
    second = ref(hosts[old[1]]) if len(old) == 2 else None
    result = compare(routes, first, second, ctx["today"], ctx["days"])
    split = re.search(r"\b(still|remains?|separate|staggered|split|van con|tach lich|lan luot)\b", text)
    candidates = (result["unresolved"] if split else
                  [g for g in result["groups"] if g["lost"]])
    if not candidates:
        raise ValueError("No matching at-risk service appears in this scenario. Specify a service code.")
    if len(candidates) != 1:
        raise ValueError("Several services match. Specify a service code from the previous results.")
    return candidates[0]["code"]


def resolve(q, hosts, routes, ctx, selection):
    old, code, prior = selection
    ids, service, masked = entities(q, hosts, routes)
    if not (ids or service or old or code):
        raise ValueError(UNKNOWN)
    if not (ids or service) and old and re.search(
            r"\b(at risk|without (?:a |an )?(?:backup|alternate|alternative)|no backup|"
            r"unresolved service|chua co may thay the|khong co du phong|con rui ro)\b", masked
    ) and re.search(r"\b(owns|owner|contact|responsible|team|where|phu trach|lien he|o dau)\b", masked):
        service = risk_reference(masked, old, hosts, routes, ctx)
    plan = llm.plan(q, ctx.get("previous"), describe(ids, service, hosts))
    if not (ids or service):
        ids, service = old, code
    elif len(ids) == len(old) == 1 and ids != old:
        add = (plan and plan["combine"] == "yes") or re.search(
            r"\b(too|also|add|together|both|same time|same window|simultaneously|them|cung luc|dong thoi|ca hai)\b", masked)
        alone = re.search(r"\b(alone|only|instead|by itself|on its own|chi rieng|chi|thay vao do)\b", masked)
        if add and not alone:
            ids = old + ids
    if plan:
        intent = plan["intent"]
        ctx.update(engine="Local LLM" if llm.local() else "Hosted LLM", model=llm.model_name())
    else:
        intent = offline(masked, service, prior)
        ctx.update(engine="Offline rules", notice="Language model unavailable. Using local rules and NetBox records.")
    if intent not in LABELS:
        raise ValueError(CLARIFY)
    if service and re.search(r"\b(owns|owner|owners|contact|responsible|phu trach|lien he)\b", masked):
        intent = "owners"
    if service and intent == "impact":
        intent = "hosts"
    if (service and intent == "vms") or (ids and intent == "hosts"):
        raise ValueError("Use a service code to find its hosts, or a device name to list its virtual machines.")
    return intent, ids, service


def names(values):
    return ", ".join(sorted(set(values)))


def summary(ctx):
    if ctx.get("service"):
        return " ".join(
            f"{r.code} is recorded on {r.host.name}"
            + (f" via {r.vm.name}" if r.vm else "")
            + f". Owner: {r.owner or 'not recorded'}. "
            + ("Active placement." if r.active else "Not marked active.")
            for r in ctx["reverse_rows"])
    if ctx.get("vm_mode"):
        return " ".join(f"{v.name} is on {h.name} ({status})." for h, v, status in ctx["vm_rows"]) or "No virtual machines are visible on the selected devices."
    if not ctx["groups"]:
        return "No matching service records are visible. Check inventory coverage before planning maintenance."
    lines = []
    if ctx["intent"] == "owners":
        for g in ctx["groups"]:
            lines.append(f"{g['code']}: {names(g['owners']) or 'no owner recorded'}.")
            if g["review"]:
                lines.append("Verify this record before contacting the team.")
        return " ".join(lines)
    a, b = ctx["first"].name, ctx["second"]
    groups = "group" if ctx["count"] == 1 else "groups"
    verb = "has" if ctx["lost"] == 1 else "have"
    lines.append(f"If you take {a}" + (f" and {b.name} offline together," if b else " offline,")
                 + f" {ctx['lost']} of {ctx['count']} visible service {groups} {verb} no other active host on record.")
    for g in ctx["groups"]:
        remaining = names(h.name for h in g["remaining"])
        lines.append(f"{g['code']} ({g['module']}) " + (f"also runs on {remaining} according to inventory." if remaining else "has no visible alternate host."))
        if g["review"]:
            lines.append(f"Verify the records for {g['code']} with {names(g['owners']) or 'the service owner'}.")
    if b:
        if ctx["saved"]:
            lines.append("Use separate windows and verify recovery between them to retain a placement for "
                         + names(g["code"] for g in ctx["saved"]) + ".")
        else:
            lines.append("Separate windows do not improve recorded coverage.")
        if ctx["unresolved"]:
            lines.append("Even with separate windows, arrange alternate coverage for "
                         + names(g["code"] for g in ctx["unresolved"]) + ".")
    return " ".join(lines)


def explain(ctx, question, facts):
    if ctx["intent"] != "impact" or ctx.get("service"):
        answer = llm.explain(question, facts)
        if answer and ctx.get("service") and ctx["service"].casefold() not in answer.casefold():
            answer = f"{ctx['service']} · {answer}"
        return answer
    groups = ctx["groups"]
    codes = [g["code"] for g in groups]
    # A service with multiple modules needs the full per-module NetBox summary.
    if not groups or len(set(codes)) != len(codes):
        return None
    hosts = [ctx["first"].name] + ([ctx["second"].name] if ctx["second"] else [])
    lost = [g["code"] for g in groups if g["lost"]]
    window = dict(devices=hosts, services=codes, no_alternate=lost)
    selected = "Simulated maintenance only. No alternate host on record: " + (names(lost) or "none")
    sentence = llm.explain(question, selected, window=window)
    if not sentence:
        return None
    parts = []
    if ctx["second"]:
        if ctx["saved"]:
            saved = names(g["code"] for g in ctx["saved"])
            parts.append(f"Use separate windows and verify recovery between them to retain a recorded placement for {saved}.")
        else:
            parts.append("Separate windows do not improve recorded coverage.")
    condition = " and ".join(hosts) + (" offline together" if ctx["second"] else " offline")
    clause = sentence if lost else sentence[:1].lower() + sentence[1:]
    parts.append(f"If you take {condition}, {clause.rstrip('.')}.")
    if ctx["second"] and ctx["unresolved"]:
        unresolved = names(g["code"] for g in ctx["unresolved"])
        parts.append(f"Even with separate windows, {unresolved} still needs alternate coverage."
                     if len(ctx["unresolved"]) == 1 else
                     f"Even with separate windows, arrange alternate coverage for {unresolved}.")
    if not ctx["second"]:
        for g in groups:
            if g["remaining"]:
                parts.append(f"NetBox also lists {g['code']} on {names(h.name for h in g['remaining'])}.")
    for g in groups:
        if g["review"]:
            parts.append(f"Verify {g['code']} with {names(g['owners']) or 'the service owner'}.")
    return " ".join(parts)


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def planner(request):
    hosts, vms, routes = inventory(request.user)
    today = timezone.localdate()
    days = int(get_plugin_config("dcim_assistant", "max_age_days"))
    params = request.POST if request.method == "POST" else request.GET
    q = params.get("q", "").strip()
    ctx = dict(hosts=hosts.values(), today=today, days=days, q=q, engine="NetBox",
               hosted=not llm.local() and llm.external_enabled(),
               model="", previous="", notice="", suggestions=[], answer="")
    visible = [h.name for h in hosts.values() if h.name][:2]
    examples = []
    if len(visible) == 2:
        a, b = visible
        examples.append((f"Compare {a} and {b}", f"What if we take {a} and {b} offline together?"))
    if visible:
        examples.append(("Find owners", f"Who owns the services on {visible[0]}?"))
    if routes:
        code = min(r.code for r in routes)
        examples.append((f"Locate {code}", f"Where does {code} run?"))
    if visible:
        examples.append(("List VMs", f"Which VMs run on {visible[0]}?"))
    ctx["examples"] = examples
    try:
        if not hosts:
            raise ValueError("No devices are visible to your account.")
        token = params.get("context", "")
        selection = previous(request, hosts, routes, token)
        if selection[2]:
            # Keep only a revalidated selection on clarification, never an invalid token.
            ctx["followup"] = token
            ctx["previous"] = LABELS[selection[2]] + " · " + ", ".join(
                describe(selection[0], selection[1], hosts))
        if request.method == "POST" and not q and "device" not in params:
            raise ValueError("Enter a question to continue.")
        if len(q) > 300:
            raise ValueError("Keep your question under 301 characters.")
        if q:
            intent, ids, service = resolve(q, hosts, routes, ctx, selection)
        else:
            intent, service = "impact", None
            ids = [int(params.get("device") or next(iter(hosts)))]
            if params.get("compare"):
                ids.append(int(params["compare"]))
            if any(pk not in hosts for pk in ids):
                raise ValueError(UNKNOWN)
        ctx.update(intent=intent, label=LABELS[intent], score=None)
        if service:
            ctx.update(service=service, reverse_rows=[r for r in routes if r.code == service])
        else:
            if len(set(ids)) != len(ids):
                raise ValueError("Select two different devices.")
            first = ref(hosts[ids[0]])
            second = ref(hosts[ids[1]]) if len(ids) == 2 else None
            ctx.update(first=first, second=second)
            if intent == "vms":
                ctx.update(vm_mode=True, vm_rows=[(ref(hosts[v.device_id]), ref(v), v.status)
                                                  for v in vms.values() if v.device_id in ids])
            else:
                ctx.update(compare(routes, first, second, today, days))
                ctx["graph"] = diagram(ctx["groups"])
        facts = summary(ctx)
        answer = None
        if ctx["model"]:
            answer = explain(ctx, q, facts)
            if not answer:
                ctx["notice"] = "The model interpreted your question. NetBox supplied the summary directly."
        ctx["generated"] = bool(answer)
        ctx["answer"] = answer or (facts if len(facts) <= 900 else facts[:850].rsplit(" ",1)[0] + "… See the records below.")
        ctx["followup"] = signing.dumps([request.user.pk, ids, service, intent], salt=SALT)
        suggestions = ["Who should I contact?"] if intent != "owners" else []
        if service:
            suggestions.append("Where does it run?")
        else:
            suggestions += ["Which virtual machines are involved?", "What is the maintenance risk?"]
            if len(ids) == 2 and intent == "impact":
                suggestions.insert(0, "Would separate maintenance windows help?")
                if len(ctx["unresolved"]) == 1:
                    suggestions.insert(1, "Who owns the service still at risk?")
            if len(ids) == 1:
                other = next((h.name for h in hosts.values() if h.pk not in ids and h.name), None)
                if other:
                    suggestions.insert(0, f"What if we also stop {other} at the same time?")
        ctx.update(ready=True, suggestions=suggestions)
    except ValueError as exc:
        ctx["error"] = str(exc) if not str(exc).startswith("invalid literal") else "Invalid device ID."
    return render(request, "dcim_assistant/planner.html", ctx)
