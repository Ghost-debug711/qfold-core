import getpass, secrets, shlex
from pathlib import Path
from werkzeug.security import generate_password_hash
from cryptography.fernet import Fernet

p = getpass.getpass("Set owner passphrase (14+ characters): ")
if len(p) < 14:
    raise SystemExit("Too short")
s = Path(".env.example").read_text()
for k, v in dict(
    OWNER_HASH=generate_password_hash(p),
    SESSION_KEY=secrets.token_hex(32),
    TOKEN_KEY=Fernet.generate_key().decode(),
).items():
    s = s.replace(k + "=", k + "=" + shlex.quote(v))
import os

os.umask(0o077)
with open(".env", "x") as f:
    f.write(s)
