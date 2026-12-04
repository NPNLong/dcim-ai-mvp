from django.contrib.auth.decorators import login_required

from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET
from netbox.plugins import get_plugin_config

from .classifier import MODEL, CODE, LABELS, LIMIT, norm
from .inventory import inventory, ref
from .planning import compare
from .diagram import diagram


def resolve(question, hosts, routes):
    """Resolve only names visible in the scoped projection. Never look up hidden IDs."""
    import re
    s = " " + norm(question) + " "
    if re.search(r"\b(xoa|sua|cap nhat|ghi de|khoi dong lai|tao moi|thuc hien|shutdown|delete|restart)\b", s):
        raise ValueError("Trợ lý chỉ đọc dữ liệu. Không có thay đổi nào được thực hiện.")

    index = {}
    for host in hosts.values():
        if host.name:
            index.setdefault(norm(host.name),set()).add(host.pk)
    matched = []
    masked = s
    for name in sorted(index,key=len,reverse=True):
        if " "+name+" " in masked:
            if len(index[name])!=1:
                raise ValueError("Có nhiều máy cùng tên. Hãy chọn đúng hồ sơ theo mã NetBox trong biểu mẫu.")
            matched.append(next(iter(index[name])))
            masked=masked.replace(" "+name+" "," ")
    services = set()
    for row in routes:
        for term in (row.code,row.name):
            word=" "+norm(term)+" "
            if word in s:
                services.add(row.code)
                masked=masked.replace(word," ")
    if set(CODE.findall(masked)) or (not matched and not services):
        raise ValueError("Không xác định được đối tượng trong phạm vi đọc. Hãy dùng tên máy hoặc mã dịch vụ đang hiển thị trong NetBox.")
    if len(services)>1 or len(matched)>2 or (services and matched):
        raise ValueError("Hãy hỏi về một dịch vụ hoặc tối đa hai máy chủ trong mỗi lần tra cứu.")
    ordered = sorted(matched,key=lambda k:s.find(" "+norm(hosts[k].name)+" "))
    # Explicit comparison is a deterministic command. Do not label it as ML.
    if len(ordered)==2 and re.fullmatch(r"so sanh(?: hai)?(?: may chu| may)?(?: va| voi)?", norm(masked)):
        return "impact", ordered, None, None
    intent,score=MODEL.predict(masked)
    if score<LIMIT:
        raise ValueError("Câu hỏi chưa đủ rõ. Hãy nêu tên máy và hỏi về dịch vụ liên quan, máy ảo hoặc nhóm phụ trách.")
    if intent=="other":
        raise ValueError("Câu hỏi nằm ngoài phạm vi tra cứu của trợ lý.")
    if (services and intent not in {"hosts","owners"}) or (matched and intent=="hosts"):
        raise ValueError("Ý định nhận diện chưa phù hợp với loại hồ sơ. Hãy chọn máy chủ trong biểu mẫu hoặc hỏi rõ hơn.")
    return intent, ordered, next(iter(services),None), round(score,3)


@never_cache
@login_required
@require_GET
def planner(request):
    hosts,vms,routes=inventory(request.user)
    today=timezone.localdate()
    days=int(get_plugin_config("dcim_assistant","max_age_days"))
    q=request.GET.get("q","").strip()
    ctx=dict(hosts=hosts.values(),today=today,days=days,q=q)
    # Suggest only visible inventory names. Resolve all choices server-side again.
    names = [h.name for h in hosts.values() if h.name][:2]
    examples = []
    if len(names) == 2:
        a,b=names
        examples.append((f"So sánh {a} và {b}", f"Bảo trì {a} và {b} ảnh hưởng dịch vụ nào?"))
    if names:
        examples.append(("Tìm đầu mối", f"Ai phụ trách {names[0]}?"))
    if routes:
        code=min(r.code for r in routes)
        examples.append((f"Truy ngược {code}", f"Máy chủ nào chạy {code}?"))
    if names:
        examples.append(("Liệt kê máy ảo", f"{names[0]} có những máy ảo nào?"))
    ctx["examples"]=examples
    try:
        if not hosts:
            raise ValueError("Không có máy chủ trong phạm vi đọc hiện tại.")
        if len(q)>300:
            raise ValueError("Câu hỏi dài tối đa 300 ký tự.")
        if q:
            intent,ids,service,score=resolve(q,hosts,routes)
            ctx.update(intent=intent,label=LABELS[intent],score=score)
        else:
            intent,service="impact",None
            ids=[int(request.GET.get("device") or next(iter(hosts)))]
            if request.GET.get("compare"):
                ids.append(int(request.GET["compare"]))
            if any(pk not in hosts for pk in ids):
                raise ValueError("Không tìm thấy máy trong phạm vi đọc hiện tại.")
        if service:
            rows=[r for r in routes if r.code==service]
            ctx.update(service=service,reverse_rows=rows)
        else:
            if len(set(ids))!=len(ids):
                raise ValueError("Chọn hai máy khác nhau để so sánh.")
            first=ref(hosts[ids[0]])
            second=ref(hosts[ids[1]]) if len(ids)==2 else None
            ctx.update(first=first,second=second)
            if intent=="vms":
                ctx.update(vm_mode=True,vm_rows=[(ref(hosts[v.device_id]),ref(v),v.status) for v in vms.values() if v.device_id in ids])
            else:
                ctx.update(compare(routes,first,second,today,days))
                ctx["graph"]=diagram(ctx["groups"])
        ctx["ready"]=True
    except ValueError as exc:
        ctx["error"]=str(exc) if not str(exc).startswith("invalid literal") else "Mã máy chủ không hợp lệ."
    return render(request,"dcim_assistant/planner.html",ctx)
