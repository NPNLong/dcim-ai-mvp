"""Django integration tests against disposable NetBox PostgreSQL records."""
from io import StringIO

from core.models import ObjectType
from dcim.models import Device
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings
from django.urls import reverse
from ipam.models import Service
from users.models import ObjectPermission
from virtualization.models import VirtualMachine

from dcim_assistant.inventory import FIELD


@override_settings(EXEMPT_VIEW_PERMISSIONS=[])
class PlannerTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_dcim_assistant", stdout=StringIO())
        cls.user=get_user_model().objects.create(username="planner-test",is_superuser=True,is_staff=True)
        cls.h1=Device.objects.get(name="H01")
        cls.h2=Device.objects.get(name="H02")
        cls.url=reverse("plugins:dcim_assistant:planner")

    def setUp(self):
        self.client.force_login(self.user)

    def page(self,**params):
        response=self.client.get(self.url,params)
        self.assertEqual(response.status_code,200)
        return response

    def test_requires_authentication(self):
        self.client.logout()
        self.assertIn(self.client.get(self.url).status_code,(302,403))

    def test_idempotent_seed_and_no_refresh(self):
        before=list(Service.objects.values_list("pk","last_updated"))
        call_command("seed_dcim_assistant",stdout=StringIO())
        self.assertEqual(before,list(Service.objects.values_list("pk","last_updated")))
        self.assertEqual(len(before),5)

    def test_seed_refuses_unrelated_record(self):
        Device.objects.filter(pk=self.h1.pk).update(description="Unrelated")
        with self.assertRaises(CommandError):
            call_command("seed_dcim_assistant",stdout=StringIO())
        self.assertEqual(Device.objects.get(pk=self.h1.pk).description,"Unrelated")

    def test_single_window_and_links(self):
        r=self.page(device=self.h1.pk)
        self.assertEqual((r.context["count"],r.context["lost"],r.context["review"]),(2,1,1))
        for obj in (self.h1, VirtualMachine.objects.get(name="VM01"), Service.objects.get(parent_object_id=VirtualMachine.objects.get(name="VM01").pk,name__startswith="S01")):
            self.assertContains(r,obj.get_absolute_url())
        self.assertContains(r,"Cần xác minh")

    def test_two_windows_and_recommendation(self):
        r=self.page(q="Bảo trì H01 và H02 ảnh hưởng dịch vụ nào?")
        self.assertEqual(r.context["intent"],"impact")
        self.assertEqual((r.context["count"],r.context["lost"],r.context["lost_split"]),(3,2,1))
        self.assertEqual([g["code"] for g in r.context["saved"]],["S01"])
        self.assertEqual([g["code"] for g in r.context["unresolved"]],["S02"])
        self.assertContains(r,"Tách thành hai đợt bảo trì")

    def test_netbox_edits_affect_next_request(self):
        VirtualMachine.objects.filter(name="VM03").update(status="offline")
        r=self.page(device=self.h1.pk,compare=self.h2.pk)
        self.assertFalse(r.context["saved"])
        self.assertEqual(r.context["lost_split"],2)

    def test_permission_filter_blocks_hidden_vm_and_host(self):
        user=get_user_model().objects.create(username="scoped-test")
        for model,filter_ in [(Device,{"name":"H01"}),(VirtualMachine,{"name":"VM01"}),(Service,None)]:
            perm=ObjectPermission.objects.create(name=model.__name__,actions=["view"],constraints=filter_)
            perm.object_types.add(ObjectType.objects.get_for_model(model))
            user.object_permissions.add(perm)
        self.client.force_login(user)
        r=self.page(device=self.h1.pk)
        self.assertEqual(r.context["count"],1)
        self.assertEqual(r.context["lost"],1)
        self.assertNotContains(r,"VM02")
        self.assertNotContains(r,"Nhóm điều phối cảnh báo")
        self.assertNotContains(r,self.h2.get_absolute_url())
        denied=self.page(device=self.h2.pk)
        absent=self.page(device=999999999)
        self.assertEqual(denied.context["error"],absent.context["error"])

    def test_natural_language_and_reverse_lookup(self):
        r=self.page(q="Máy chủ nào chạy S01?")
        self.assertEqual({x.host.name for x in r.context["reverse_rows"]},{"H01","H02"})
        self.assertContains(self.page(q="Ai phụ trách H01?"),"Nhóm điều phối cảnh báo")
        self.assertEqual(len(self.page(q="H01 có những máy ảo nào?").context["vm_rows"]),2)

    def test_unknown_and_write_intent(self):
        self.assertContains(self.page(q="Xóa H01"),"Không có thay đổi")
        self.assertContains(self.page(q="Ai phụ trách H99?"),"Không xác định")
        self.assertEqual(Device.objects.filter(name="H01").count(),1)

    def test_direct_unlabelled_service_remains_distinct(self):
        svc=Service.objects.create(parent=self.h1,name="Giám sát hạ tầng",protocol="tcp",ports=[8080])
        r=self.page(device=self.h1.pk)
        self.assertEqual(r.context["count"],3)
        self.assertContains(r,svc.get_absolute_url())
        self.assertContains(r,f"NB-{svc.pk}")

    def test_same_service_different_modules_not_interchangeable(self):
        svc=Service.objects.get(parent_object_id=VirtualMachine.objects.get(name="VM03").pk,name__startswith="S01")
        svc.custom_field_data[FIELD]["module"]="M99"
        svc.save()
        r=self.page(device=self.h1.pk,compare=self.h2.pk)
        self.assertFalse(r.context["saved"])
        self.assertEqual(r.context["count"],4)

    def test_no_maintenance_writes(self):
        before=list(Service.objects.values_list("pk","last_updated"))
        self.page(device=self.h1.pk,compare=self.h2.pk)
        self.assertEqual(before,list(Service.objects.values_list("pk","last_updated")))
        self.assertEqual(self.client.post(self.url,{}).status_code,405)

    def test_native_device_page_has_planner_button(self):
        r=self.client.get(self.h1.get_absolute_url())
        self.assertContains(r,self.url+"?device="+str(self.h1.pk))

    def test_empty_scope_does_not_suggest_inventory(self):
        user=get_user_model().objects.create(username="no-access-test")
        self.client.force_login(user)
        r=self.page()
        self.assertContains(r,"Không có máy chủ")
        self.assertNotContains(r,"H01")
        self.assertNotContains(r,"S01")

    def test_service_and_vm_links_open_native_pages(self):
        for obj in (VirtualMachine.objects.get(name="VM01"),Service.objects.filter(name__startswith="S01").first()):
            self.assertEqual(self.client.get(obj.get_absolute_url()).status_code,200)

    def test_explicit_short_comparison(self):
        for q in ("So sánh H01 và H02", "so sanh h02 voi h01", "So sánh H01, H02"):
            with self.subTest(q=q):
                r=self.page(q=q)
                self.assertContains(r,"So sánh trực tiếp hai máy chủ")
                self.assertNotContains(r,"Naive Bayes nhận diện")
                self.assertEqual((r.context["lost"],r.context["lost_split"]),(2,1))
                self.assertEqual([g["code"] for g in r.context["saved"]],["S01"])
