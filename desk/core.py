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


# Automatic when connected. Otherwise these fall back to a manual handoff.
optional = {
    "tt": (
        "TikTok",
        "Video",
        "TT_ID TT_SECRET",
        "In TikTok for Developers create an app with Login Kit and the Content Posting API, and turn on Direct Post. Enter the client key as ID. Until TikTok audits your app, it only allows private posts.",
    ),
    "red": (
        "Reddit",
        "Community text post",
        "RED_ID RED_SECRET",
        "Request API access from Reddit, then create a web app at reddit.com/prefs/apps. Follow each community's rules on automated posts.",
    ),
    "med": (
        "Medium",
        "Story · Text",
        "MED_TOKEN",
        "Medium no longer issues new integration tokens. Use this only if your account already has one. Otherwise keep the manual handoff.",
    ),
}
connectors = {**extra, **optional}


editorial = {"sub": "Substack", "med": "Medium", "red": "Reddit"}
names.update(editorial)
handoffs = ("tt", *editorial)


def setup_keys(p):
    """Names of the provider settings the owner can save from Accounts."""
    if p in connectors:
        return connectors[p][2].split()
    return {
        "ig": ["IG_ID", "IG_SECRET", "IG_VERSION"],
        "threads": ["THREADS_ID", "THREADS_SECRET"],
        "x": ["X_ID", "X_SECRET", "X_ENABLED"],
    }.get(p, [])


def configured(p):
    if p == "x" and env.get("X_ENABLED") != "yes":
        return False
    return all(env.get(k) for k in setup_keys(p))


def automatic(p, a):
    """Whether a destination with account row a publishes without a handoff."""
    if p not in handoffs:
        return True
    return bool(p in optional and a and configured(p) and a["expires"] > now())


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


class Settings:
    """Provider settings saved in Accounts, falling back to the environment."""

    allowed = frozenset(k for p in names for k in setup_keys(p)) | {"SB_URL", "SB_KEY"}

    def get(self, k, default=None):
        if k in self.allowed:
            # Read each time so the web and worker processes agree without a restart.
            c = sqlite3.connect(root / "desk.db", timeout=10)
            try:
                row = c.execute("select v from credentials where k=?", (k,)).fetchone()
            finally:
                c.close()
            if row:
                return cipher.decrypt(row[0]).decode()
        return os.environ.get(k, default)

    def __getitem__(self, k):
        value = self.get(k)
        if value is None:
            raise KeyError(k)
        return value


env = Settings()


LATE = 1800  # A post later than this waits for the owner.


def worker_alive():
    with db() as c:
        row = c.execute("select at from heartbeat").fetchone()
    return bool(row and row[0] > now() - 120)


def url(asset):
    return origin + "/fetch/" + signer.dumps([asset, now() + 7200])


def account(c, p):
    return c.execute("select * from accounts where p=?", (p,)).fetchone()


def media(asset):
    return "VIDEO" if asset.endswith(".mp4") else "IMAGE" if asset else "TEXT"


def safe(link):
    return bool(re.fullmatch(r"https://[A-Za-z0-9.-]+/[^\s]*", link))


comments_enabled = env.get("COMMENTS") == "yes"
