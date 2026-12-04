"""Pure maintenance simulation. Only pass rows already scoped by NetBox."""
from collections import defaultdict
from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Ref:
    pk: int
    name: str
    url: str


@dataclass(frozen=True)
class Route:
    host: Ref
    vm: Ref | None
    endpoint: Ref
    code: str
    name: str
    module: str
    owner: str
    verified: str
    active: bool

    @property
    def key(self):
        # Never merge unrelated endpoints on display name alone.
        return self.code, self.module

    def stale(self, today, days):
        try:
            age = (today - date.fromisoformat(self.verified)).days
            return not 0 <= age <= days
        except (TypeError, ValueError):
            return True


def assess(routes, stopped, today, days):
    """Count distinct eligible host IDs, not VM or endpoint count."""
    groups = defaultdict(list)
    for row in routes:
        groups[row.key].append(row)
    result = {}
    for key, rows in sorted(groups.items()):
        impacted = [r for r in rows if r.host.pk in stopped]
        if not impacted:
            continue
        survivors = {r.host.pk: r.host for r in rows if r.host.pk not in stopped and r.active}
        paths = [
            {"row": r, "selected": r.host.pk in stopped, "stale": r.stale(today, days)}
            for r in sorted(rows, key=lambda r: (r.host.pk not in stopped, r.host.name, r.endpoint.pk))
        ]
        names = sorted(set(r.name for r in rows))
        owners = sorted(set(r.owner for r in rows if r.owner))
        missing = any(not r.owner for r in rows)
        stale = any(p["stale"] for p in paths)
        result[key] = {
            "code": key[0], "module": key[1], "name": " / ".join(names),
            "owners": owners, "missing": missing, "conflict": len(names)>1 or len(owners)>1,
            "remaining": list(survivors.values()), "lost": not survivors, "paths": paths,
            "stale": stale, "review": stale or missing or len(names)>1 or len(owners)>1,
        }
    return result


def compare(routes, first, second, today, days):
    """Compare one window to two separate windows, restoring each host in between."""
    a = assess(routes, {first.pk}, today, days)
    b = assess(routes, {second.pk}, today, days) if second else {}
    joint = assess(routes, {first.pk, second.pk}, today, days) if second else a
    lost_a = {k for k,v in a.items() if v["lost"]}
    lost_b = {k for k,v in b.items() if v["lost"]}
    lost_joint = {k for k,v in joint.items() if v["lost"]}
    separate = lost_a | lost_b
    saved = lost_joint - separate
    return {
        "groups": list(joint.values()), "count":len(joint), "lost":len(lost_joint),
        "review":sum(v["review"] for v in joint.values()), "remaining":len(joint)-len(lost_joint),
        "lost_a":len(lost_a), "lost_b":len(lost_b), "lost_split":len(separate),
        "saved":[joint[k] for k in sorted(saved)],
        "unresolved":[joint[k] for k in sorted(separate)],
    }
