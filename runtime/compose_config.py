"""Settings for the local Docker Compose lab."""
from pathlib import Path

keys = Path("/run/lab")
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "testserver"]
SECRET_KEY = (keys / "django.key").read_text().strip()
DATABASES = {"default": {
    "ENGINE": "django.db.backends.postgresql", "HOST": "db", "PORT": 5432,
    "NAME": "netbox_lab", "USER": "netbox",
    "PASSWORD": (keys / "postgres.key").read_text().strip(),
}}
REDIS = {role: {"HOST": "redis", "PORT": 6379, "DATABASE": i, "SSL": False}
         for i, role in enumerate(("tasks", "caching"))}
PLUGINS = ["dcim_assistant"]
TIME_ZONE = "Asia/Ho_Chi_Minh"
LOGIN_REQUIRED = True
RELEASE_CHECK_URL = None
MEDIA_ROOT = "/var/lib/netbox/media"
