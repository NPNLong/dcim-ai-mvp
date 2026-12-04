"""Create a reader for this dedicated lab database."""
import os
from pathlib import Path
from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from users.models import ObjectPermission

reader, created = get_user_model().objects.get_or_create(username="demo")
if created:
    reader.set_password((Path(os.environ["DCIM_LAB"]) / "demo-password.txt").read_text().strip())
    reader.save()
permission, _ = ObjectPermission.objects.get_or_create(
    name="Lab inventory reader", defaults={"actions": ["view"]}
)
permission.object_types.set(ContentType.objects.filter(app_label__in=["dcim", "virtualization", "ipam", "tenancy"]))
permission.users.add(reader)
