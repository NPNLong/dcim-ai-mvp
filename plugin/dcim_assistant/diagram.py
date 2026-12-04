"""Lay out visible deployment paths, drawing each host only once."""
from collections import defaultdict


def diagram(groups):
    nodes, links = [], []
    by_host = defaultdict(list)
    names = sorted({(p["row"].host.name, p["row"].host.pk)
                    for g in groups for p in g["paths"]})
    rank = {pk: i for i, (_, pk) in enumerate(names)}

    def center(group):
        positions = [rank[p["row"].host.pk] for p in group["paths"]]
        return sum(positions) / len(positions)

    def wire(x, y, end_x, end_y, state):
        mid = (x + end_x) // 2
        links.append(dict(d=f"M{x} {y} C{mid} {y} {mid} {end_y} {end_x} {end_y}", state=state))

    y = 59
    for group in sorted(groups, key=center):
        paths = sorted(group["paths"], key=lambda p: rank[p["row"].host.pk])
        middle = y + (len(paths) - 1) * 32
        status = "No alternate" if group["lost"] else "Alternate found"
        nodes.append(dict(x=484, y=middle-24, width=258, kind="service",
                          state="lost" if group["lost"] else "live",
                          name=group["name"], info=f"{group['code']} · {group['module']} · {status}",
                          url=paths[0]["row"].endpoint.url))
        for p in paths:
            row = p["row"]
            state = "stop" if p["selected"] else ("live" if row.active else "idle")
            if row.vm:
                nodes.append(dict(x=250, y=y-24, width=142, name=row.vm.name,
                                  url=row.vm.url, kind="vm", state="vm",
                                  info="Active path" if row.active else "Inactive path"))
                wire(392, y, 484, middle, state)
            by_host[row.host].append((y, state, bool(row.vm), middle))
            y += 64
        y += 6

    last = -10
    for host, paths in sorted(by_host.items(), key=lambda pair: rank[pair[0].pk]):
        cy = max(last + 57, sum(p[0] for p in paths) // len(paths))
        last = cy
        state = "stop" if paths[0][1] == "stop" else "outside"
        nodes.append(dict(x=14, y=cy-24, width=146, name=host.name, url=host.url,
                          kind="host", state=state,
                          info="In window" if state == "stop" else "Not selected"))
        for target, route, vm, middle in paths:
            if vm:
                wire(160, cy, 250, target, route)
            else:
                links.append(dict(d=f"M160 {cy} C205 {cy} 205 {target} 250 {target} "
                                    f"H392 C438 {target} 438 {middle} 484 {middle}", state=route))
    return dict(nodes=nodes, links=links, height=max(y-27, last+35))
