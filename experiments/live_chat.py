"""Run via bash runtime/demo.sh manage shell < experiments/live_chat.py in the seeded lab."""
import json
import os
import time
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import Client
from django.test.utils import setup_test_environment
from django.urls import reverse

from dcim_assistant import llm


def run():
    if settings.DATABASES["default"]["NAME"] != "netbox_lab" or not llm.local():
        raise RuntimeError("Use the isolated demo database and a local model.")
    setup_test_environment()
    client = Client(HTTP_HOST="localhost")
    user = get_user_model().objects.get(username="demo")
    if user.is_superuser:
        raise RuntimeError("Use the read-only demo account.")
    client.force_login(user)
    url = reverse("plugins:dcim_assistant:planner")
    results = []

    def ask(prompt, expected, prior="", mode="live"):
        params = {"q": prompt}
        if prior:
            params["context"] = prior
        start = time.monotonic()
        response = client.post(url, params)
        assert response.status_code == 200, response.status_code
        c = response.context
        def value(k, default=None):
            return c[k] if k in c else default
        result = dict(prompt=prompt, follow_up=bool(prior), mode=mode,
                      seconds=round(time.monotonic()-start, 2),
                      engine=value("engine"), model=value("model"),
                      generated=value("generated", False), intent=value("intent"),
                      hosts=[value(k).name for k in ("first","second") if value(k)],
                      lost=sorted(g["code"] for g in value("groups",[]) if g["lost"]),
                      split=sorted(g["code"] for g in value("unresolved",[])),
                      placements=sorted(r.host.name for r in value("reverse_rows",[])),
                      vms=sorted(v.name for h,v,status in value("vm_rows",[])),
                      rejected=bool(value("error")), answer=value("answer") or value("error"))
        result["matched"] = all(result[k] == v for k,v in expected.items())
        if mode == "live":
            result["matched"] &= bool(result["model"])
        print(json.dumps(result, ensure_ascii=False), flush=True)
        results.append(result)
        return value("followup","")

    try:
        first = ask("What would be affected if we took H01 offline tonight?",
                    dict(intent="impact",hosts=["H01"],lost=["S02"]))
        both = ask("What if we took H02 down at the same time?",
                   dict(intent="impact",hosts=["H01","H02"],lost=["S01","S02"],split=["S02"]),first)
        ask("Would separate maintenance windows help?",dict(intent="impact",hosts=["H01","H02"],split=["S02"]),both)
        ask("Who should I contact?",dict(intent="owners",hosts=["H01"]),first)
        ask("Where is S01 deployed?",dict(intent="hosts",placements=["H01","H02"]))
        ask("H02 đang chạy những máy ảo nào?",dict(intent="vms",vms=["VM03","VM04"]))
        ask("What depends on H99?",dict(rejected=True),"","unknown")
        with patch.dict(os.environ, DCIM_LLM_URL="http://127.0.0.1:1/api/chat"):
            ask("What services are affected by H01 maintenance?",
                dict(intent="impact",hosts=["H01"],lost=["S02"],generated=False),"","unavailable")
    finally:
        client.logout()
    if not all(r["matched"] for r in results):
        raise AssertionError("Review the unmatched cases above.")
    print("All scope and routing checks passed. Review generated wording separately.")


run()
