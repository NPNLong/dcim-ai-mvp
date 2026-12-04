"""Vietnamese intent classifier. Keep corpus and features aligned with the standalone baseline."""
from collections import Counter, defaultdict

from pathlib import Path
import math, re, unicodedata

ROOT = Path(__file__).resolve().parent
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
