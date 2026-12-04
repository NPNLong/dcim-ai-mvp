"""Layout a three-column dependency graph. Labels stay in the HTML template."""
from collections import defaultdict


def diagram(groups):
    nodes, links = [], []
    y = 56
    for g in groups:
        first = y
        for p in g["paths"]:
            row = p["row"]
            state = "stop" if p["selected"] else ("live" if row.active else "idle")
            nodes.append(dict(x=12,y=y,name=row.host.name,url=row.host.url,kind="host",state=state,
                              info="Bảo trì" if p["selected"] else ("Hoạt động" if row.active else "Kiểm tra")))
            if row.vm:
                nodes.append(dict(x=367,y=y,name=row.vm.name,url=row.vm.url,kind="vm",state="vm",info="Máy ảo"))
                links.append(dict(d=f"M260 {y+32}H367",state=state))
            y+=82
        middle=(first+y-82)//2
        nodes.append(dict(x=731,y=middle,name=g["name"],url=g["paths"][0]["row"].endpoint.url,
                          kind="service",state="lost" if g["lost"] else "live",
                          info=g["code"]+"  ·  "+g["module"]))
        for i,p in enumerate(g["paths"]):
            row=p["row"]
            state="stop" if p["selected"] else ("live" if row.active else "idle")
            sy=first+i*82+32
            start=615 if row.vm else 260
            links.append(dict(d=f"M{start} {sy} C674 {sy} 670 {middle+32} 731 {middle+32}",state=state))
        y+=12
    return dict(nodes=nodes,links=links,height=y-5)
