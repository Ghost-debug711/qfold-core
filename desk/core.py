import os, time, sqlite3, secrets, re
from pathlib import Path
from contextlib import contextmanager
from cryptography.fernet import Fernet
from itsdangerous import URLSafeSerializer

env = os.environ
if len(env.get("SESSION_KEY", "")) < 32:
    raise SystemExit("Set SESSION_KEY using init.py")
now = lambda: int(time.time())
live = env.get("PUBLISH") == "live"
origin = env.get("ORIGIN", "http://127.0.0.1:8000").rstrip("/")
if live and not origin.startswith("https://"):
    raise SystemExit("Live requires HTTPS")
mode = "live" if live else "dry"
os.umask(0o077)
root = Path(env.get("DATA", "state")).resolve() / mode
root.mkdir(parents=True, exist_ok=True)
cipher = Fernet(env["TOKEN_KEY"])
signer = URLSafeSerializer(env["SESSION_KEY"], "ingest-" + mode)
names = {"ig": "Instagram", "threads": "Threads", "x": "X", "tt": "TikTok"}


extra = {
    "yt": (
        "YouTube",
        "Video or Short",
        "YT_ID YT_SECRET",
        "Enable YouTube Data API v3. Create a web OAuth client in Google Cloud and authorize the channel owner.",
    ),
    "fb": (
        "Facebook",
        "Page · Text, photo or Reel",
        "FB_ID FB_SECRET FB_VERSION FB_PAGE_ID",
        "In Meta for Developers enable Facebook Login and add the Page ID and Graph version. Sign in as a Page admin.",
    ),
    "li": (
        "LinkedIn",
        "Member · Text, photo or video",
        "LI_ID LI_SECRET LI_VERSION",
        "Enable Sign In with LinkedIn using OpenID Connect and Share on LinkedIn. Use an active API month.",
    ),
    "pin": (
        "Pinterest",
        "Image or video Pin",
        "PIN_ID PIN_SECRET",
        "Create a Pinterest developer app. Authorize your account and enter the board ID in Compose.",
    ),
    "tg": (
        "Telegram",
        "Channel · Text, photo or video",
        "TG_BOT_TOKEN TG_CHANNEL",
        "Create a bot using BotFather. Give it permission to post in your channel. Set the token and channel ID or @handle on the server.",
    ),
}
names.update({p: spec[0] for p, spec in extra.items()})


editorial = {"sub": "Substack", "med": "Medium", "red": "Reddit"}
names.update(editorial)
handoffs = ("tt", *editorial)


def configured(p):
    if p in extra:
        return all(env.get(k) for k in extra[p][2].split())
    return (
        p in handoffs
        or (p != "x" or env.get("X_ENABLED") == "yes")
        and all(
            env.get(p.upper() + "_" + k)
            for k in (["ID", "SECRET", "VERSION"] if p == "ig" else ["ID", "SECRET"])
        )
    )


@contextmanager
def db():
    c = sqlite3.connect(root / "desk.db", timeout=10)
    c.row_factory = sqlite3.Row
    try:
        with c:
            c.execute("begin immediate")
            yield c
    finally:
        c.close()


with db() as c:
    for f in sorted(Path("migrations").glob("*.sql")):
        c.executescript(f.read_text())


def url(asset):
    return origin + "/fetch/" + signer.dumps([asset, now() + 7200])


def account(c, p):
    return c.execute("select * from accounts where p=?", (p,)).fetchone()


def media(asset):
    return "VIDEO" if asset.endswith(".mp4") else "IMAGE" if asset else "TEXT"


def safe(link):
    return bool(re.fullmatch(r"https://[A-Za-z0-9.-]+/[^\s]*", link))


comments_enabled = env.get("COMMENTS") == "yes"
