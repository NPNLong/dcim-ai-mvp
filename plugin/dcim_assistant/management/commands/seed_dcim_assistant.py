"""Create a small isolated NetBox lab without touching existing unrelated rows."""
from datetime import timedelta

from core.models import ObjectType
from dcim.models import Device, DeviceRole, DeviceType, Manufacturer, Site
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from extras.models import CustomField
from ipam.models import Service
from virtualization.models import Cluster, ClusterType, VirtualMachine

from dcim_assistant.inventory import FIELD

MARK = "DCIM Assistant • synthetic inventory"
LEGACY_MARK = "DCIM Assistant • dữ liệu giả lập"
LEGACY = {
    "Giám sát hạ tầng": "Infrastructure monitoring",
    "Tổng hợp cảnh báo": "Alert aggregation",
    "Báo cáo dung lượng": "Capacity reporting",
    "Nhóm giám sát": "Monitoring team",
    "Nhóm điều phối cảnh báo": "Alert response team",
    "Nhóm hoạch định": "Capacity planning team",
}
SERVICES = [
    ("VM01", "H01", "S01", "M01", "Infrastructure monitoring", "Monitoring team", 1),
    ("VM02", "H01", "S02", "M02", "Alert aggregation", "Alert response team", 15),
    ("VM03", "H02", "S01", "M01", "Infrastructure monitoring", "Monitoring team", 2),
    ("VM04", "H02", "S03", "M03", "Capacity reporting", "Capacity planning team", 2),
    ("VM05", "H03", "S03", "M03", "Capacity reporting", "Capacity planning team", 1),
]


def ensure(model_cls, lookup, **values):
    obj = model_cls.objects.filter(**lookup).first()
    if obj is None and model_cls is Service:
        code, _, title = lookup["name"].partition(" · ")
        old_title = next((k for k,v in LEGACY.items() if v == title), None)
        obj = Service.objects.filter(**{**lookup, "name": f"{code} · {old_title}"},
                                     description=LEGACY_MARK).first()
    if obj is not None:
        if obj.description == LEGACY_MARK:
            # Upgrade only labels created by the previous lab fixture.
            # Preserve IDs, verification dates, edits and unrelated metadata.
            obj.description = MARK
            if model_cls is Service:
                obj.name = lookup["name"]
                meta = obj.custom_field_data.get(FIELD)
                if isinstance(meta, dict):
                    for key in ("title", "owner"):
                        if isinstance(meta.get(key), str) and meta[key] in LEGACY:
                            meta[key] = LEGACY[meta[key]]
            elif model_cls is DeviceRole and obj.name == "Máy chủ thử nghiệm":
                obj.name = values["name"]
            elif model_cls is CustomField and obj.label == "Thông tin bảo trì":
                obj.label = values["label"]
            obj.full_clean()
            obj.save()
        if obj.description != MARK:
            raise CommandError(f"Existing unrelated {model_cls.__name__}. All changes rolled back.")
        return obj
    obj = model_cls(**lookup, **values, description=MARK)
    obj.full_clean()
    obj.save()
    return obj


class Command(BaseCommand):
    help = "Create isolated synthetic device, VM and service records for the DCIM Assistant lab."

    @transaction.atomic
    def handle(self, *args, **kwargs):
        day = timezone.localdate()
        field = ensure(CustomField, {"name": FIELD}, type="json", label="Maintenance details")
        if field.type != "json":
            raise CommandError("Maintenance details must be a JSON field.")
        field.object_types.add(ObjectType.objects.get_for_model(Service))
        site = ensure(Site, {"slug":"dcim-assistant-lab"}, name="DCIM Lab")
        manufacturer = ensure(Manufacturer, {"slug":"dcim-lab"}, name="DCIM Lab")
        device_type = ensure(DeviceType, {"manufacturer":manufacturer, "slug":"lab-host"}, model="Lab Host")
        role = ensure(DeviceRole, {"slug":"dcim-lab-host"}, name="Lab server", color="157a72")
        kind = ensure(ClusterType, {"slug":"dcim-lab"}, name="DCIM Lab")
        cluster = ensure(Cluster, {"name":"DCIM Lab"}, type=kind, status="active")
        hosts = {
            name:ensure(Device, {"site":site,"name":name}, device_type=device_type,
                        role=role, cluster=cluster, status="active")
            for name in ("H01","H02","H03")
        }
        vm_type = ObjectType.objects.get_for_model(VirtualMachine)
        for vm_name,host,code,module,title,owner,age in SERVICES:
            vm = ensure(VirtualMachine, {"name":vm_name,"cluster":cluster},
                        device=hosts[host], site=site, status="active", vcpus=4, memory=8192)
            meta = dict(code=code, module=module, title=title, owner=owner,
                        verified=(day-timedelta(days=age)).isoformat())
            ensure(Service, {"parent_object_type_id":vm_type.pk, "parent_object_id":vm.pk,
                             "name":f"{code} · {title}"},
                   protocol="tcp", ports=[443], custom_field_data={FIELD:meta})
        self.stdout.write(self.style.SUCCESS(
            f"DCIM Lab ready. H01={hosts['H01'].pk}, H02={hosts['H02'].pk}, H03={hosts['H03'].pk}. "
            "Existing verification dates were preserved."
        ))
