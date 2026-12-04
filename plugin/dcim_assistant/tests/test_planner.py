"""Django integration tests against disposable NetBox PostgreSQL records."""
from io import StringIO
import os
from unittest.mock import patch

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
        env = patch.dict(os.environ, {'DCIM_LLM_URL': ''})
        env.start()
        self.addCleanup(env.stop)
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
        self.assertContains(r,"Review")

    def test_two_windows_and_recommendation(self):
        r=self.page(q="Bảo trì H01 và H02 ảnh hưởng dịch vụ nào?")
        self.assertEqual(r.context["intent"],"impact")
        self.assertEqual((r.context["count"],r.context["lost"],r.context["lost_split"]),(3,2,1))
        self.assertEqual([g["code"] for g in r.context["saved"]],["S01"])
        self.assertEqual([g["code"] for g in r.context["unresolved"]],["S02"])
        self.assertContains(r,"Run separately")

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
        self.assertNotContains(r,"Alert response team")
        self.assertNotContains(r,self.h2.get_absolute_url())
        denied=self.page(device=self.h2.pk)
        absent=self.page(device=999999999)
        self.assertEqual(denied.context["error"],absent.context["error"])

    def test_natural_language_and_reverse_lookup(self):
        r=self.page(q="Máy chủ nào chạy S01?")
        self.assertEqual({x.host.name for x in r.context["reverse_rows"]},{"H01","H02"})
        self.assertContains(self.page(q="Ai phụ trách H01?"),"Alert response team")
        self.assertEqual(len(self.page(q="H01 có những máy ảo nào?").context["vm_rows"]),2)

    def test_unknown_and_write_intent(self):
        self.assertContains(self.page(q="Xóa H01"),"No changes were made")
        self.assertContains(self.page(q="Ai phụ trách H99?"),"No matching record")
        self.assertEqual(Device.objects.filter(name="H01").count(),1)

    def test_direct_unlabelled_service_remains_distinct(self):
        svc=Service.objects.create(parent=self.h1,name="Infrastructure monitoring",protocol="tcp",ports=[8080])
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
        self.assertContains(self.client.post(self.url, {"q": "Compare H01 and H02"}), "S02")
        self.assertEqual(before,list(Service.objects.values_list("pk","last_updated")))
        self.assertEqual(self.client.put(self.url,{}).status_code,405)

    def test_native_device_page_has_planner_button(self):
        r=self.client.get(self.h1.get_absolute_url())
        self.assertContains(r,self.url+"?device="+str(self.h1.pk))

    def test_empty_scope_does_not_suggest_inventory(self):
        user=get_user_model().objects.create(username="no-access-test")
        self.client.force_login(user)
        r=self.page()
        self.assertContains(r,"No devices")
        self.assertNotContains(r,"H01")
        self.assertNotContains(r,"S01")

    def test_service_and_vm_links_open_native_pages(self):
        for obj in (VirtualMachine.objects.get(name="VM01"),Service.objects.filter(name__startswith="S01").first()):
            self.assertEqual(self.client.get(obj.get_absolute_url()).status_code,200)

    def test_explicit_short_comparison(self):
        for q in ("So sánh H01 và H02", "so sanh h02 voi h01", "So sánh H01, H02"):
            with self.subTest(q=q):
                r=self.page(q=q)
                self.assertEqual(r.context["engine"],"Offline rules")
                self.assertFalse(r.context["generated"])
                self.assertEqual((r.context["lost"],r.context["lost_split"]),(2,1))
                self.assertEqual([g["code"] for g in r.context["saved"]],["S01"])

    def test_context_adds_device_then_answers_owner_followup(self):
        first=self.page(q="What happens if H01 goes down?")
        second=self.page(q="What if we also stop H02?",context=first.context["followup"])
        self.assertEqual(second.context["lost"],2)
        third=self.page(q="Who should I contact?",context=second.context["followup"])
        self.assertEqual(third.context["intent"],"owners")
        self.assertIn("Alert response team",third.context["answer"])

    def test_context_rechecks_permissions_and_signature(self):
        token=self.page(device=self.h1.pk).context["followup"]
        self.assertIn("error",self.page(q="Why?",context=token+"x").context)
        user=get_user_model().objects.create(username="other-reader",is_superuser=True)
        self.client.force_login(user)
        self.assertIn("error",self.page(q="Why?",context=token).context)

    @patch.dict(os.environ, DCIM_LLM_URL="http://127.0.0.1:11434/api/chat")
    @patch("dcim_assistant.llm.chat")
    def test_model_uses_fresh_evidence_and_cannot_select_hidden_ids(self, chat):
        chat.side_effect=[{"intent":"impact","combine":"no"},{"answer":"S02 has no other visible placement."}]
        r=self.page(q="Can H01 take a break?")
        self.assertTrue(r.context["generated"])
        self.assertEqual(r.context["engine"],"Local LLM")
        self.assertIn("S02",chat.call_args.args[1]["verified_summary"])
        self.assertNotIn("S03",chat.call_args.args[1]["verified_summary"])
        self.assertIn("error",self.page(q="Check H99").context)
        self.assertEqual(chat.call_count,2)

    @patch("dcim_assistant.llm.chat")
    def test_invalid_summary_falls_back_to_computed_result(self, chat):
        chat.side_effect=[{"intent":"impact","combine":"no"},{"answer":"S02 can move to H99."}]
        r=self.page(q="What if we stop H01?")
        self.assertFalse(r.context["generated"])
        self.assertIn("S02",r.context["answer"])
        self.assertNotIn("H99",r.context["answer"])
    @patch("dcim_assistant.llm.chat")
    def test_explicit_joint_followup_overrides_model_combine(self, chat):
        first=self.page(device=self.h1.pk)
        chat.side_effect=[{"intent":"impact","combine":"no"},None]
        r=self.page(q="What if we took H02 down at the same time?",context=first.context["followup"])
        self.assertEqual(r.context["lost"],2)
        self.assertEqual(r.context["first"].name,"H01")
        self.assertEqual(r.context["second"].name,"H02")

    @patch("dcim_assistant.llm.chat")
    def test_explicit_replacement_overrides_model_combine(self, chat):
        first=self.page(device=self.h1.pk)
        chat.side_effect=[{"intent":"impact","combine":"yes"},None]
        r=self.page(q="What about H02 alone?",context=first.context["followup"])
        self.assertEqual(r.context["first"].name,"H02")
        self.assertIsNone(r.context["second"])

    def test_implicit_outstanding_service_and_ambiguous_scope(self):
        both=self.page(device=self.h1.pk,compare=self.h2.pk)
        prior=both.context["followup"]
        narrow=self.page(q="Who owns the service still at risk?",context=prior)
        self.assertEqual(narrow.context["service"],"S02")
        self.assertIn("Alert response team",narrow.context["answer"])
        self.assertNotIn("S01",narrow.context["answer"])
        ambiguous=self.page(q="Who owns the service at risk?",context=prior)
        self.assertIn("Several services",ambiguous.context["error"])

    def test_post_clarification_keeps_only_valid_context(self):
        first = self.client.post(self.url + "?q=H99", {"q": "Take H01 offline"})
        token = first.context["followup"]
        unclear = self.client.post(self.url, {"q": "What about H99?", "context": token})
        self.assertIn("error", unclear.context)
        self.assertEqual(unclear.context["followup"], token)
        retry = self.client.post(self.url, {"q": "Who owns it?", "context": token})
        self.assertEqual(retry.context["first"].name, "H01")
        self.assertEqual(retry.context["intent"], "owners")
        invalid = self.client.post(self.url, {"q": "Who owns it?", "context": token + "x"})
        self.assertIn("error", invalid.context)
        self.assertNotIn("followup", invalid.context)

    @patch("dcim_assistant.llm.chat")
    def test_schedule_verdict_and_condition_come_from_inventory(self, chat):
        plan = {"intent":"impact", "combine":"no"}
        chat.side_effect = [plan, {"answer":"S01 and S02 have no other recorded host."}]
        c = self.page(q="Should we separate H01 and H02?").context
        self.assertTrue(c["generated"])
        self.assertIn("If you take H01 and H02 offline together", c["answer"])
        self.assertIn("retain a recorded placement for S01", c["answer"])
        self.assertIn("S02 still needs alternate coverage", c["answer"])
        for bad in ("Separate windows would not help S01 and S02.",
                    "S01 and S02 remain unaffected without other hosts.",
                    "S01 has no alternate host.",
                    "H01 is offline and S01 and S02 have no other host."):
            chat.side_effect = [plan, {"answer":bad}]
            c = self.page(q="Compare H01 and H02").context
            self.assertFalse(c["generated"])
            self.assertIn("Use separate windows", c["answer"])
