"""Configuration for the isolated local demonstration only."""
import os
from pathlib import Path

lab = Path(os.environ["DCIM_LAB"])
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "testserver"]
SECRET_KEY = (lab / "django.key").read_text().strip()
DATABASES = {"default": {
    "ENGINE": "django.db.backends.postgresql",
    "HOST": str(lab), "PORT": 55441, "NAME": "netbox_lab",
}}
REDIS = {
    role: {"HOST": "127.0.0.1", "PORT": 56441,
           "PASSWORD": (lab / "redis.key").read_text().strip(), "DATABASE": db, "SSL": False}
    for db, role in enumerate(("tasks", "caching"))
}
PLUGINS = ["dcim_assistant"]
TIME_ZONE = "Asia/Ho_Chi_Minh"
LOGIN_REQUIRED = True
RELEASE_CHECK_URL = None
