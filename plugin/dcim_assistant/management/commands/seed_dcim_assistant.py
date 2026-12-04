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

MARK = "DCIM Assistant • dữ liệu giả lập"
SERVICES = [
    ("VM01", "H01", "S01", "M01", "Giám sát hạ tầng", "Nhóm giám sát", 1),
    ("VM02", "H01", "S02", "M02", "Tổng hợp cảnh báo", "Nhóm điều phối cảnh báo", 15),
    ("VM03", "H02", "S01", "M01", "Giám sát hạ tầng", "Nhóm giám sát", 2),
    ("VM04", "H02", "S03", "M03", "Báo cáo dung lượng", "Nhóm hoạch định", 2),
    ("VM05", "H03", "S03", "M03", "Báo cáo dung lượng", "Nhóm hoạch định", 1),
]


def ensure(model_cls, lookup, **values):
    obj = model_cls.objects.filter(**lookup).first()
    if obj is not None:
        if obj.description != MARK:
            raise CommandError(f"Trùng đối tượng có sẵn ({model_cls.__name__}). Đã hủy toàn bộ thao tác.")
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
        field = ensure(CustomField, {"name": FIELD}, type="json", label="Thông tin bảo trì")
        if field.type != "json":
            raise CommandError("Trường dữ liệu bảo trì phải có kiểu JSON.")
        field.object_types.add(ObjectType.objects.get_for_model(Service))
        site = ensure(Site, {"slug":"dcim-assistant-lab"}, name="DCIM Lab")
        manufacturer = ensure(Manufacturer, {"slug":"dcim-lab"}, name="DCIM Lab")
        device_type = ensure(DeviceType, {"manufacturer":manufacturer, "slug":"lab-host"}, model="Lab Host")
        role = ensure(DeviceRole, {"slug":"dcim-lab-host"}, name="Máy chủ thử nghiệm", color="157a72")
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
            f"DCIM Lab sẵn sàng. H01={hosts['H01'].pk}, H02={hosts['H02'].pk}, H03={hosts['H03'].pk}. "
            "Hồ sơ mẫu đã có được giữ nguyên."
        ))
