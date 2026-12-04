"""Thí nghiệm Chương 6. Chạy bằng Python 3, chỉ dùng thư viện chuẩn.
Dữ liệu dưới đây hoàn toàn giả lập. Chương trình không kết nối mạng.
"""
from collections import defaultdict
from itertools import combinations
from math import comb
import sys

SERVICES = {"S01": "Giám sát hạ tầng", "S02": "Tổng hợp cảnh báo", "S03": "Báo cáo dung lượng"}
# Tập đáp án xác lập theo kịch bản nghiệp vụ, độc lập với thuật toán duyệt.
EXPECTED = {"H01": {"S01", "S02"}, "H02": {"S03"}}
EDGES = (
    ("H01", "VM01"), ("H01", "VM02"), ("H02", "VM03"),
    ("VM01", "M01"), ("VM02", "M02"), ("VM03", "M03"),
    ("M01", "S01"), ("M02", "S01"), ("M02", "S02"), ("M03", "S03")
)

def trace(host, edges):
    graph = defaultdict(set)
    for a, b in edges:
        graph[a].add(b)
    todo, seen = [host], set()
    while todo:
        u = todo.pop()
        if u not in seen:
            seen.add(u)
            todo.extend(graph[u] - seen)
    return seen.intersection(SERVICES)

def score(edges):
    hit = extra = missed = exact = 0
    for host, truth in EXPECTED.items():
        result = trace(host, edges)
        hit += len(truth & result)
        extra += len(result - truth)
        missed += len(truth - result)
        exact += int(result == truth)
    return hit, extra, missed, exact

def report(label, graphs):
    results = list(map(score, graphs))
    n = len(results)
    tp, fp, fn, exact = map(sum, zip(*results))
    assert tp + fn == n * sum(map(len, EXPECTED.values()))
    print(label, n, tp, fp, fn, exact, f"{tp/(tp+fp):.4%}" if tp+fp else "NA",
          f"{tp/(tp+fn):.4%}", f"{exact/(n*len(EXPECTED)):.4%}", sep="\t")
    return n

def main():
    print("Python", sys.version.split()[0])
    graph = set(EDGES)
    assert len(graph) == 10 and score(graph) == (3, 0, 0, 2)
    assert trace("H01", graph - {("H01","VM02")}) == {"S01"}
    assert trace("H01", graph - {("M01","S01")}) == {"S01","S02"}
    print("Nhóm\tĐồ thị\tTP\tFP\tFN\tKhớp\tChính xác\tBao phủ\tTỷ lệ khớp")
    for k in range(4):
        n = report(f"Bỏ {k} cạnh", (graph.difference(rem) for rem in combinations(EDGES, k)))
        assert n == comb(len(EDGES), k)
    stale = graph | {("H01","VM03")}
    assert score(stale) == (3, 1, 0, 1)
    report("Thừa cạnh cũ", [stale])

if __name__ == "__main__":
    main()
