"""Build a permission-scoped projection of native NetBox 4.4 records."""
from django.contrib.contenttypes.models import ContentType
from dcim.models import Device
from ipam.models import Service
from virtualization.models import VirtualMachine
from .planning import Ref, Route

FIELD = "dcim_assistant"


def ref(obj):
    return Ref(obj.pk, obj.name or f"#{obj.pk}", obj.get_absolute_url())


def text(data, key, default=""):
    value = data.get(key)
    return value.strip()[:140] if isinstance(value, str) and value.strip() else default


def inventory(user):
    # Filter each node type before joining. An accessible endpoint never grants
    # access to its parent. No traversal of implicit unfiltered ORM relations.
    hosts = {x.pk:x for x in Device.objects.restrict(user, "view").order_by("name","pk")}
    vms = {x.pk:x for x in VirtualMachine.objects.restrict(user,"view").filter(device_id__in=hosts).order_by("name","pk")}
    host_type = ContentType.objects.get_for_model(Device).pk
    vm_type = ContentType.objects.get_for_model(VirtualMachine).pk
    routes = []
    for service in Service.objects.restrict(user,"view").filter(parent_object_type_id__in=[host_type,vm_type]):
        vm = None
        if service.parent_object_type_id == vm_type:
            vm = vms.get(service.parent_object_id)
            if vm is None:
                continue
            host = hosts[vm.device_id]
        else:
            host = hosts.get(service.parent_object_id)
            if host is None:
                continue
        meta = (service.custom_field_data or {}).get(FIELD)
        if not isinstance(meta, dict):
            meta = {}
        code = text(meta,"code")
        module = text(meta,"module")
        if not code or not module:
            code, module = f"NB-{service.pk}", "Standalone"
        routes.append(Route(
            ref(host), ref(vm) if vm else None, ref(service), code, text(meta,"title",service.name),
            module, text(meta,"owner"), text(meta,"verified"),
            host.status=="active" and (vm is None or vm.status=="active"),
        ))
    return hosts, vms, routes
