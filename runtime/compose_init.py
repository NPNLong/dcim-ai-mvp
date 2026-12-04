"""Generate private local settings once, including for an empty clone."""
from pathlib import Path
import os
import secrets
import shutil

os.umask(0o077)
root = Path("/state")
keys = root / "auth"
keys.mkdir(exist_ok=True)
os.chown(keys, 1000, 1000)
keys.chmod(0o700)
for name in ("postgres.key", "django.key", "demo-password.txt"):
    dest = keys / name
    if not dest.exists():
        old = root / name
        value = old.read_text().strip() if name == "demo-password.txt" and old.is_file() else secrets.token_urlsafe(48)
        with dest.open("x") as f:
            f.write(value + "\n")
    if not dest.read_text().strip():
        raise RuntimeError(f"Empty local setting: {name}")
    os.chown(dest, 1000, 1000)
    dest.chmod(0o600)
public_path = root / "demo-password.txt"
if not public_path.exists():
    shutil.copyfile(keys / "demo-password.txt", public_path)
    os.chown(public_path, 1000, 1000)
    public_path.chmod(0o600)
# The official PostgreSQL entrypoint reads the password as the container's
# postgres user. Keep its copy in a separate, read-only mount.
db = root / "db-auth"
db.mkdir(exist_ok=True)
db.chmod(0o711)
if not (db / "password").exists() or (db / "password").read_bytes() != (keys / "postgres.key").read_bytes():
    shutil.copyfile(keys / "postgres.key", db / "password")
(db / "password").chmod(0o444)
media = root / "media"
media.mkdir(exist_ok=True)
os.chown(media, 1000, 1000)
