"""Kiểm tra riêng bộ phân loại của phần mở rộng, không cần khởi động NetBox."""
import csv
import runpy
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main():
    module = runpy.run_path(str(HERE.parent / "plugin/dcim_assistant/classifier.py"))
    model, limit = module["MODEL"], module["LIMIT"]
    known = {module["norm"](q) for _, q in module["corpus"]("train.txt")}
    counts, correct = Counter(), Counter()
    accepted = right = 0
    with (HERE / "extra-questions.tsv").open(encoding="utf-8-sig") as source:
        for row in csv.DictReader(source, delimiter="\t"):
            expected, query = row["intent"], row["question"]
            if module["norm"](query) in known:
                raise ValueError(f"Câu trùng với tập huấn luyện: {query}")
            predicted, score = model.predict(query)
            counts[expected] += 1
            correct[expected] += predicted == expected
            if score >= limit:
                accepted += 1
                right += predicted == expected
            print(f"{expected:7} {predicted:7} {score:.3f} {query}")
    for label, total in counts.items():
        print(f"{label}: {correct[label]}/{total}")
    print(f"Đúng trước khi xét ngưỡng: {sum(correct.values())}/{sum(counts.values())}")
    print(f"Đúng trong nhóm có điểm từ {limit} trở lên: {right}/{accepted}")
    print("Kết quả chỉ đo phân loại ý định trên câu giả lập, chưa đo câu trả lời toàn luồng.")


if __name__ == "__main__":
    main()
