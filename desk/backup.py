"""Encrypted database backups to a private Supabase Storage bucket.

Restore: ./run restore BACKUP_FILE NEW_DATABASE_FILE
Media is not included. The matching TOKEN_KEY from .env is required to restore.
"""

import gzip, sqlite3, sys, tempfile, time
from datetime import datetime, timezone
from pathlib import Path
import requests
from core import cipher, db, env, mode, now, root
from providers import Fault

BUCKET = "qfold-backups"
LIMIT = 50000000  # Free Supabase projects reject larger files.
DAY = 86400


def configured():
    return bool(env.get("SB_URL") and env.get("SB_KEY"))


def call(method, path, **kw):
    key = env["SB_KEY"]
    headers = {"apikey": key, "Authorization": "Bearer " + key, **kw.pop("headers", {})}
    try:
        r = requests.request(
            method,
            env["SB_URL"] + "/storage/v1" + path,
            headers=headers,
            timeout=(5, 100),
            allow_redirects=False,
            **kw,
        )
    except requests.RequestException:
        raise Fault("Could not reach Supabase. The project may be paused.") from None
    if r.status_code in (401, 403):
        raise Fault("Supabase refused the key. Use the project's secret key.")
    if not 200 <= r.status_code < 300:
        raise Fault(f"Supabase rejected the request (HTTP {r.status_code}).")
    return r


def bucket():
    """Create the bucket if needed. Never write to a public one."""
    found = [b for b in call("GET", "/bucket").json() if b["id"] == BUCKET]
    if not found:
        call("POST", "/bucket", json=dict(id=BUCKET, name=BUCKET, public=False))
    elif found[0].get("public"):
        raise Fault(f"The {BUCKET} bucket is public. Make it private in Supabase.")


def snapshot():
    """A consistent copy taken while the website and worker keep running."""
    with tempfile.NamedTemporaryFile(dir=root, suffix=".backup") as f:
        source, target = sqlite3.connect(root / "desk.db"), sqlite3.connect(f.name)
        try:
            source.backup(target)
        finally:
            source.close()
            target.close()
        return cipher.encrypt(gzip.compress(Path(f.name).read_bytes()))


def names():
    """Seven daily slots and twelve monthly ones, each overwritten in turn."""
    day = datetime.fromtimestamp(now(), timezone.utc)
    return [f"{mode}/daily-{day.isoweekday()}.qfold", f"{mode}/month-{day:%m}.qfold"]


def save():
    try:
        data = snapshot()
        if len(data) > LIMIT:
            raise Fault("The database is over 50 MB and was not backed up.")
        bucket()
        for name in names():
            call(
                "POST",
                f"/object/{BUCKET}/{name}",
                data=data,
                headers={
                    "x-upsert": "true",
                    "Content-Type": "application/octet-stream",
                },
            )
        note = ""
    except Fault as e:
        note = str(e)
    except Exception:
        note = "Unexpected response from Supabase."
    with db() as c:
        c.execute(
            """insert into backup_log values(1,?,?,?) on conflict(owner) do update
            set saved=coalesce(excluded.saved,saved),tried=excluded.tried,note=excluded.note""",
            (None if note else now(), now(), note),
        )
    return note


def status():
    with db() as c:
        return c.execute("select * from backup_log").fetchone()


def due():
    if not configured():
        return False
    s = status()
    # Daily after a success, hourly after a failure.
    return not s or s["tried"] <= now() - (3600 if s["note"] else DAY)


def loop():
    while True:
        try:
            if due():
                save()
        except Exception:
            pass
        time.sleep(300)


def restore(source, target):
    """Write a new database file in which nothing can publish by itself."""
    target = Path(target)
    if target.exists():
        raise SystemExit(f"{target} already exists. Choose a new file name.")
    try:
        data = gzip.decompress(cipher.decrypt(Path(source).read_bytes()))
    except Exception:
        raise SystemExit("Cannot open this backup. Check TOKEN_KEY in .env.") from None
    target.write_bytes(data)
    c = sqlite3.connect(target)
    with c:
        # Posts may have gone out after the backup, so the owner confirms each again.
        c.execute(
            """update jobs set state='draft',target=null,container=null,lease=0,tries=0,
            note='Restored. Check that this was not already posted.'
            where post not in (select post from jobs where state not in
            ('draft','scheduled','reconnect','processing','ready','manual','late'))
            and state!='draft'"""
        )
        c.execute(
            """update jobs set state='review',lease=0,
            note='Restored. Check the profile before posting again.'
            where state in ('scheduled','reconnect','processing','ready','manual','late','sending','checking','linking')"""
        )
        c.execute("delete from agent")
    c.close()


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("Usage: ./run restore BACKUP_FILE NEW_DATABASE_FILE")
    restore(*sys.argv[1:])
    print("Restored to " + sys.argv[2])
