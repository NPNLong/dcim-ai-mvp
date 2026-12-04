"""Seed only a new demo database. A restored inventory is authoritative."""
from pathlib import Path
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import transaction
from dcim.models import Device

with transaction.atomic():
    if not get_user_model().objects.filter(username="demo").exists():
        if Device.objects.exists() or get_user_model().objects.exists():
            print("Existing inventory or users found. Skipping demo setup.")
        else:
            call_command("seed_dcim_assistant")
            exec(Path("/opt/runtime/account.py").read_text(), globals())
