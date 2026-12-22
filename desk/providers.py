from core import *
import requests, hashlib, base64, json
from urllib.parse import urlencode
from email.utils import parsedate_to_datetime

graph = {
    "ig": "https://graph.instagram.com",
    "threads": "https://graph.threads.com",
    "x": "https://api.x.com",
}
scopes = {
    "ig": "instagram_business_basic,instagram_business_content_publish",
    "threads": "threads_basic,threads_content_publish",
    "x": "tweet.read tweet.write users.read offline.access",
}


if comments_enabled:
    scopes["ig"] += ",instagram_business_manage_comments"
    scopes["threads"] += ",threads_read_replies,threads_manage_replies"


class Fault(Exception):
    def __init__(self, msg, retry=0, uncertain=False, expired=False):
        super().__init__(msg)
        self.retry, self.uncertain, self.expired = retry, uncertain, expired


def call(method, url, token=None, **kw):
    try:
        r = requests.request(
            method,
            url,
            headers={"Authorization": "Bearer " + token} if token else {},
            timeout=(4, 16),
            allow_redirects=False,
            **kw
        )
    except requests.RequestException:
        raise Fault("Connection interrupted", 30, True) from None
    try:
        d = r.json()
    except ValueError:
        d = {}
    e = d.get("error") or {}
    code = e.get("code") if isinstance(e, dict) else None
    if r.status_code == 429 or code in (4, 17, 32, 613):
        wait = r.headers.get("Retry-After", "60")
        try:
            delay = int(wait)
        except ValueError:
            try:
                delay = int(parsedate_to_datetime(wait).timestamp()) - now() + 1
            except Exception:
                delay = 900
        reset = r.headers.get("x-rate-limit-reset", "0")
        raise Fault(
            "Rate limit", max(1, delay, int(reset) - now() if reset.isdigit() else 0)
        )
    if (
        r.status_code >= 500
        or r.status_code == 408
        or isinstance(e, dict)
        and e.get("is_transient")
    ):
        raise Fault("Provider temporarily unavailable", 30, True)
    if r.status_code == 401 or code == 190:
        raise Fault("Access expired. Reconnect this profile.", expired=True)
    if r.status_code == 403 or code in (10, 200):
        raise Fault(
            "Reconnect and allow basic access and publishing. Instagram requires Business or Creator."
        )
    if not 200 <= r.status_code < 300 or e:
        raise Fault(
            "Provider rejected request. Check media, caption and app permissions (HTTP %s)."
            % r.status_code
        )
    return d


def callback(p):
    return origin + "/callback/" + p


def authorize(p, state, verifier):
    base = {
        "ig": "https://www.instagram.com/oauth/authorize",
        "threads": "https://threads.com/oauth/authorize",
        "x": "https://x.com/i/oauth2/authorize",
    }[p]
    options = dict(
        client_id=env[p.upper() + "_ID"],
        redirect_uri=callback(p),
        response_type="code",
        scope=scopes[p],
        state=state,
    )
    if p == "x":
        options.update(
            code_challenge=base64.urlsafe_b64encode(
                hashlib.sha256(verifier.encode()).digest()
            )
            .decode()
            .rstrip("="),
            code_challenge_method="S256",
        )
    if p == "ig":
        options.update(enable_fb_login=0, force_authentication=1)
    return base + "?" + urlencode(options)


def api(p):
    return (
        graph[p] + "/" + {"ig": env.get("IG_VERSION"), "threads": "v1.0", "x": "2"}[p]
    )


def exchange(p, code, verifier):
    i, s = env[p.upper() + "_ID"], env[p.upper() + "_SECRET"]
    data = dict(
        code=code,
        grant_type="authorization_code",
        redirect_uri=callback(p),
        client_id=i,
    )
    if p == "x":
        data.update(code_verifier=verifier)
        d = call("POST", api(p) + "/oauth2/token", data=data, auth=(i, s))
        profile = call("GET", api(p) + "/users/me", d["access_token"])["data"]
        uid = profile["id"]
    else:
        data.update(client_secret=s)
        start = call(
            "POST",
            ("https://api.instagram.com" if p == "ig" else graph[p])
            + "/oauth/access_token",
            data=data,
        )
        if "data" in start:
            start = start["data"][0]
        perms = start.get("permissions")
        if perms is not None and not set(scopes[p].split(",")) <= set(
            perms.split(",") if isinstance(perms, str) else perms
        ):
            raise Fault(
                "Reconnect and grant all requested permissions, including comment access when enabled."
            )
        uid = start["user_id"]
        d = call(
            "GET",
            graph[p] + "/access_token",
            params=dict(
                grant_type=("ig" if p == "ig" else "th") + "_exchange_token",
                client_secret=s,
                access_token=start["access_token"],
            ),
        )
        profile = call(
            "GET",
            api(p) + "/me",
            d["access_token"],
            params={"fields": "username,account_type" if p == "ig" else "id,username"},
        )
        if profile.get("account_type") == "PERSONAL":
            raise Fault("Switch to an Instagram Business or Creator profile.")
    return (
        p,
        str(uid),
        profile["username"],
        pack_x(d) if p == "x" else cipher.encrypt(d["access_token"].encode()),
        now() + int(d["expires_in"]),
    )


def pack_x(d, renew=None):
    return cipher.encrypt(
        json.dumps(
            {"access": d["access_token"], "renew": d.get("refresh_token", renew)}
        ).encode()
    )


def unpack_x(blob):
    raw = cipher.decrypt(blob).decode()
    # Grants saved before renewal support hold only the access token.
    return json.loads(raw) if raw.startswith("{") else {"access": raw}


def renew_x():
    """X access lasts about two hours. Refresh tokens are single use."""
    with db() as c:
        a = account(c, "x")
        if (
            not a
            or not configured("x")
            or not a["expires"]
            or a["expires"] > now() + 300
            or c.execute(
                "select 1 from limits where p='x' and until>?", (now(),)
            ).fetchone()
        ):
            return
    held = unpack_x(a["token"]).get("renew")
    if not held:
        return
    try:
        d = call(
            "POST",
            api("x") + "/oauth2/token",
            data=dict(
                grant_type="refresh_token", refresh_token=held, client_id=env["X_ID"]
            ),
            auth=(env["X_ID"], env["X_SECRET"]),
        )
        token, expires = pack_x(d, held), now() + int(d["expires_in"])
    except Fault as e:
        if e.retry:
            with db() as c:
                c.execute(
                    "insert or replace into limits values('x',?)", (now() + e.retry,)
                )
            return
        token, expires = a["token"], 0
    with db() as c:
        c.execute(
            "update accounts set token=?,expires=? where p='x' and token=?",
            (token, expires, a["token"]),
        )


def refresh(p, token):
    return call(
        "GET",
        graph[p] + "/refresh_access_token",
        params={
            "grant_type": ("ig" if p == "ig" else "th") + "_refresh_token",
            "access_token": token,
        },
    )


def provider(step, j, token):
    p = j["p"]
    if not live:
        return {
            "create": "sim-container-" + str(j["id"]),
            "poll": "FINISHED",
            "publish": "sim-" + str(j["id"]),
            "link": "",
            "check": "UNKNOWN",
        }[step]
    base = api(p) + "/"
    user = base + j["target"] + "/"
    ig = p == "ig"
    if step == "create":
        kind = media(j["asset"])
        args = {"caption" if ig else "text": j["caption"]}
        if not ig or kind == "VIDEO":
            args["media_type"] = "REELS" if ig else kind
        if kind != "TEXT":
            args[kind.lower() + "_url"] = url(j["asset"])
        return str(
            call("POST", user + ("media" if ig else "threads"), token, data=args)["id"]
        )
    if step in ("poll", "check"):
        field = "status_code" if ig else "status"
        return call("GET", base + j["container"], token, params={"fields": field})[
            field
        ]
    if step == "publish":
        if p == "x":
            return str(
                call("POST", base + "tweets", token, json={"text": j["caption"]})[
                    "data"
                ]["id"]
            )
        return str(
            call(
                "POST",
                user + ("media_publish" if ig else "threads_publish"),
                token,
                data={"creation_id": j["container"]},
            )["id"]
        )
    if p == "x":
        return "https://x.com/i/status/" + j["remote"]
    return call("GET", base + j["remote"], token, params={"fields": "permalink"})[
        "permalink"
    ]
