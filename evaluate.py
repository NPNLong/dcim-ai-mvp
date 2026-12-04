"""Reproducible paired evaluation. No fitting or tuning on holdout."""
from collections import Counter
import json,math
from assistant_dcim import ROOT, LABELS, MODEL, LIMIT, features, corpus, ask, CODE, norm

def cosine(a,b):
    dot=sum(x*b.get(t,0) for t,x in a.items())
    den=math.sqrt(sum(x*x for x in a.values())*sum(x*x for x in b.values()))
    return dot/den if den else 0

def stats(pairs):
    classes={}
    for label in LABELS:
        tp=sum(a==b==label for a,b in pairs)
        n=sum(a==label for a,b in pairs)
        pred=sum(b==label for a,b in pairs)
        classes[label]={"gold":n,"predicted":pred,"correct":tp,"f1":2*tp/(n+pred) if n+pred else 0}
    return {"accuracy":sum(a==b for a,b in pairs)/len(pairs),"macro_f1":sum(c["f1"] for c in classes.values())/len(classes),"classes":classes}

# Reference answers fixed independently of the graph traversal implementation.
EXPECTED={
 "impact":{"H01":{"S01","S02"},"H02":{"S03"}},
 "vms":{"H01":{"VM01","VM02"},"H02":{"VM03"}},
 "hosts":{"S01":{"H01"},"S02":{"H01"},"S03":{"H02"}},
 "owners":{"H01":{"S01","S02"},"H02":{"S03"},"S01":{"S01"},"S02":{"S02"},"S03":{"S03"}}}
OWNERS={"S01":"Nhóm giám sát","S02":"Nhóm điều phối cảnh báo","S03":None}

def end_ok(gold,q,r):
    if gold=="other":return not r["results"]
    key=CODE.search(norm(q)).group().upper()
    return r.get("intent")==gold and {i["id"] for i in r["results"]}==EXPECTED[gold][key] and all(i["paths"] and (gold!="owners" or i["owner"]==OWNERS[i["id"]]) for i in r["results"])

def evaluate():
    train=corpus("train.txt");test=corpus("holdout.txt")
    assert not {tuple(features(q)) for _,q in train} & {tuple(features(q)) for _,q in test}
    bank=[(label,Counter(features(q))) for label,q in train]
    rows=[]
    for gold,q in test:
        x=Counter(features(q))
        nearest=max(bank,key=lambda item:cosine(x,item[1]))[0]
        label,score=MODEL.predict(q)
        result=ask(q)
        rows.append(dict(q=q,gold=gold,nearest=nearest,nb=label,score=round(score,6),status=result["status"],answered=bool(result["results"]),end_ok=end_ok(gold,q,result)))
    report={"train":len(train),"test":len(test),"vocab":len(MODEL.vocab),"threshold":LIMIT,
            **{k:stats([(x["gold"],x[k]) for x in rows]) for k in ("nearest","nb")},
            "nb_only":sum(x["gold"]==x["nb"]!=x["nearest"] for x in rows),"nearest_only":sum(x["gold"]==x["nearest"]!=x["nb"] for x in rows),
            "end_correct":sum(x["end_ok"] for x in rows),"answered":sum(x["answered"] for x in rows),
            "unsupported_with_answer":sum(x["gold"]=="other" and x["answered"] for x in rows),
            "cases":rows}
    return report

if __name__=="__main__":
    r=evaluate()
    (ROOT/"results.json").write_text(json.dumps(r,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({k:v for k,v in r.items() if k!="cases"},indent=2))
