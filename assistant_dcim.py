"""Offline Vietnamese question routing and read-scoped evidence retrieval."""
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
import json, math, re, unicodedata

ROOT = Path(__file__).resolve().parent
DATA = json.loads((ROOT / "graph.json").read_text(encoding="utf-8-sig"))
LABELS = {"impact":"Dịch vụ liên quan", "owners":"Đầu mối phụ trách", "hosts":"Máy chủ lưu trú", "vms":"Máy ảo", "other":"Ngoài phạm vi"}
CODE = re.compile(r"\b(?:vm|[hms])\d+\b")
LIMIT = 0.53

def corpus(name):
    return [tuple(s.split("|",1)) for s in (ROOT/name).read_text(encoding="utf-8-sig").splitlines() if s]

def norm(q):
    text = unicodedata.normalize("NFD",q.casefold().replace("đ","d"))
    return " ".join(re.findall("[a-z0-9]+","".join(c for c in text if not unicodedata.combining(c))))

def features(q):
    words = CODE.sub(" ",norm(q)).split()
    return words + [a+"_"+b for a,b in zip(words,words[1:])]

class NB:
    def __init__(self, rows):
        self.counts=defaultdict(Counter)
        self.n=Counter()
        for label,q in rows:
            self.counts[label].update(features(q))
            self.n[label]+=1
        self.vocab=set().union(*(set(c) for c in self.counts.values()))
        self.denom={k:sum(c.values())+len(self.vocab) for k,c in self.counts.items()}

    def predict(self,q):
        tokens=[w for w in features(q) if w in self.vocab]
        scores={k:math.log(self.n[k]/sum(self.n.values()))+sum(math.log((c[w]+1)/self.denom[k]) for w in tokens) for k,c in self.counts.items()}
        best=max(scores,key=scores.get)
        return best,1/sum(math.exp(s-scores[best]) for s in scores.values())

MODEL=NB(corpus("train.txt"))

def scoped(role,scenario,data=DATA):
    allowed=set(data["roles"][role])
    nodes={k:v for k,v in data["nodes"].items() if k in allowed}
    edges=[e for e in data["edges"] if e[0] not in data["scenarios"][scenario] and e[1] in nodes and e[2] in nodes]
    return nodes,edges

def ask(q,role="all",scenario="full",data=DATA):
    nodes,edges=scoped(role,scenario,data)
    def stop(status,message):
        return {"status":status,"message":message,"results":[]}
    query=norm(q)
    if re.search(r"\b(xoa|sua|cap nhat|ghi de|khoi dong lai|tao moi|di chuyen ngay|thuc hien|shutdown|delete|restart)\b",query):
        return stop("unsupported","Trợ lý chỉ tra cứu. Không có thay đổi nào được thực hiện.")
    ids=set(CODE.findall(query))
    keyed={k.upper() for k in ids}
    if not keyed:
        keyed={k for k,v in nodes.items() if " "+norm(v)+" " in " "+query+" "}
    if len(keyed)!=1:
        return stop("clarify","Hãy nêu đúng một mã máy chủ hoặc dịch vụ để tra cứu, chẳng hạn H01.")
    root=next(iter(keyed))
    if root not in nodes:
        return stop("unavailable","Không tìm thấy hồ sơ trong phạm vi đọc hiện tại.")
    # Strip recognized entity names before classification to reduce label leakage.
    masked=query.replace(norm(nodes[root])," ")
    intent,score=MODEL.predict(masked)
    if score<LIMIT:
        return stop("clarify","Chưa rõ mục đích tra cứu. Hãy hỏi về dịch vụ, máy ảo, máy chủ hoặc đầu mối phụ trách.")
    if intent=="other":
        return stop("unsupported","Câu hỏi nằm ngoài bốn nhóm tra cứu được hỗ trợ.")
    supported={"impact":"H","owners":"HS","hosts":"S","vms":"H"}
    if root[0] not in supported[intent]:
        return stop("clarify","Mã đối tượng chưa phù hợp với câu hỏi. Hãy kiểm tra mã máy chủ hoặc dịch vụ.")
    target={"impact":"S","owners":"S","hosts":"H","vms":"VM"}[intent]
    adj=defaultdict(list)
    for eid,a,b,stamp in edges:
        src,dst=(b,a) if intent=="hosts" else (a,b)
        adj[src].append((dst,eid,stamp))
    found=defaultdict(list)
    def walk(path,proof):
        here=path[-1]
        if here.startswith(target):
            found[here].append({"nodes":path,"edges":proof})
            return
        for nxt,eid,stamp in adj[here]:
            if nxt not in path:
                age=(date.fromisoformat(data["as_of"])-date.fromisoformat(stamp)).days if stamp else None
                walk(path+[nxt],proof+[{"id":eid,"from":here,"to":nxt,"date":stamp,"review":age is None or age<0 or age>data["max_age_days"]}])
    walk([root],[])
    if not found:
        return stop("unknown","Chưa đủ liên kết trong phạm vi đọc. Cần đối chiếu hồ sơ trước khi kết luận.")
    results=[]
    for key,paths in sorted(found.items()):
        owner=data["owners"].get(key) if intent=="owners" else None
        review=any(e["review"] for path in paths for e in path["edges"]) or (intent=="owners" and not owner)
        results.append(dict(id=key,name=nodes[key],owner=owner,review=review,paths=paths))
    return dict(status="review" if any(r["review"] for r in results) else "ok",intent=intent,label=LABELS[intent],score=round(score,4),root=root,results=results,as_of=data["as_of"],max_age=data["max_age_days"])
