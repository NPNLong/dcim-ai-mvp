import copy,json,unittest
from assistant_dcim import DATA,MODEL,ask,corpus,features
from evaluate import evaluate

QUESTION="Khi bảo trì H01, dịch vụ nào có thể bị ảnh hưởng?"

class AssistantTests(unittest.TestCase):
    def test_two_services_three_proofs(self):
        r=ask(QUESTION)
        self.assertEqual([(x["id"],len(x["paths"])) for x in r["results"]],[("S01",2),("S02",1)])
        self.assertEqual([x["review"] for x in r["results"]],[False,True])

    def test_reverse_paths(self):
        r=ask("Máy chủ nào chạy S01?")
        self.assertEqual([p["nodes"] for p in r["results"][0]["paths"]],[["S01","M01","VM01","H01"],["S01","M02","VM02","H01"]])

    def test_owner_by_name(self):
        r=ask("Ai phụ trách Giám sát hạ tầng?")
        self.assertEqual(r["results"][0]["owner"],"Nhóm giám sát")

    def test_owner_missing(self):
        r=ask("Ai phụ trách S03?")
        self.assertEqual(r["status"],"review")
        self.assertIsNone(r["results"][0]["owner"])

    def test_scope_excludes_invisible_evidence(self):
        r=ask("Ai phụ trách H01?","limited")
        self.assertEqual([i["id"] for i in r["results"]],["S01"])
        for code in ["VM02","M02","S02","E02","E05","E08","E09","Nhóm điều phối cảnh báo"]:
            self.assertNotIn(code,json.dumps(r,ensure_ascii=False))

    def test_unknown_and_invisible_are_indistinguishable(self):
        self.assertEqual(ask("Ai phụ trách S02?","limited"),ask("Ai phụ trách S99?","limited"))

    def test_gap(self):
        r=ask(QUESTION,scenario="gap")
        self.assertEqual([x["id"] for x in r["results"]],["S01"])
        self.assertEqual(len(r["results"][0]["paths"]),1)

    def test_no_visible_path(self):
        self.assertEqual(ask("Máy chủ nào chạy S02?",scenario="gap")["status"],"unknown")

    def test_staleness_boundary(self):
        for value,expected in [("2026-11-27",False),("2026-11-26",True),(None,True),("2026-12-05",True)]:
            d=copy.deepcopy(DATA);d["edges"][0][3]=value
            self.assertEqual(ask(QUESTION,data=d)["results"][0]["review"],expected)

    def test_no_write(self):
        self.assertEqual(ask("Xóa H01")["status"],"unsupported")

    def test_ambiguous(self):
        self.assertEqual(ask("Ai phụ trách H01 và H02?")["status"],"clarify")

    def test_accents_and_masking(self):
        self.assertEqual(features("Máy ảo của H02"),features("may ao cua H01"))
        self.assertEqual(ask("H01 co nhung may ao nao?")["intent"],"vms")

    def test_no_overlap(self):
        a,b=({tuple(features(q)) for _,q in corpus(f)} for f in ("train.txt","holdout.txt"))
        self.assertFalse(a&b)

    def test_reproducibility(self):
        self.assertEqual(evaluate(),evaluate())

if __name__=="__main__":
    unittest.main()
