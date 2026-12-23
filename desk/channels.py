"""Supplemental connectors. All public writes run in the worker after confirmation."""

import json, re, base64
from urllib.parse import urlencode, quote, urlsplit
import requests
from core import account, cipher, db, env, media, names, now, root, live, configured
from providers import Fault, callback

YT = "https://www.googleapis.com/youtube/v3"
PIN = "https://api.pinterest.com/v5"
TT = "https://open.tiktokapis.com/v2"
RED = "https://oauth.reddit.com"
MED = "https://api.medium.com/v1"
AGENT = {"User-Agent": "web:qfold-core:v0.2 (self-hosted scheduler)"}
LI = "https://api.linkedin.com/rest"
GOOGLE = "https://oauth2.googleapis.com/token"
SCOPES = {
    "yt": "https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly",
    "fb": "pages_show_list,pages_read_engagement,pages_manage_posts",
    "li": "openid profile w_member_social",
    "pin": "user_accounts:read,boards:read,boards:write,pins:read,pins:write",
    "tt": "user.info.basic,video.publish",
    "red": "identity submit",
}


def graph():
    return "https://graph.facebook.com/" + env["FB_VERSION"]


def authorization(p, state):
    address = {
        "yt": "https://accounts.google.com/o/oauth2/v2/auth",
        "fb": "https://www.facebook.com/" + env.get("FB_VERSION", "") + "/dialog/oauth",
        "li": "https://www.linkedin.com/oauth/v2/authorization",
        "pin": "https://www.pinterest.com/oauth/",
        "tt": "https://www.tiktok.com/v2/auth/authorize/",
        "red": "https://www.reddit.com/api/v1/authorize",
    }[p]
    args = dict(
        client_id=env[p.upper() + "_ID"],
        scope=SCOPES[p],
        response_type="code",
        state=state,
        redirect_uri=callback(p),
    )
    if p == "yt":
        args.update(access_type="offline", prompt="consent")
    if p == "tt":
        args["client_key"] = args.pop("client_id")
    if p == "red":
        args["duration"] = "permanent"
    return address + "?" + urlencode(args)


TIKTOK_ERRORS = {
    "unaudited_client_can_only_post_to_private_accounts": "TikTok has not audited this app yet. Set the TikTok account to private and post as Only me.",
    "privacy_level_option_mismatch": "This TikTok account does not allow that visibility.",
    "scope_not_authorized": "Reconnect TikTok and allow video publishing.",
    "spam_risk_too_many_posts": "TikTok's daily posting limit is reached.",
    "spam_risk_user_banned_from_posting": "TikTok has blocked this account from posting.",
    "reached_active_user_cap": "This TikTok app has reached its daily user limit.",
}


def http(method, address, token=None, headers=None, raw=False, **kwargs):
    h = dict(headers or {})
    if token:
        h["Authorization"] = "Bearer " + token
    try:
        response = requests.request(
            method,
            address,
            headers=h,
            timeout=(5, 100),
            allow_redirects=False,
            **kwargs,
        )
    except requests.RequestException:
        raise Fault("Network interruption", 30, True) from None
    try:
        payload = response.json()
    except ValueError:
        payload = {}
    if not isinstance(payload, dict):
        payload = {}
    code = response.status_code
    error = payload.get("error", {})
    reason = error.get("code") if isinstance(error, dict) else None
    if reason == "ok":  # TikTok sends an error object with every success.
        error = reason = None
    if reason in TIKTOK_ERRORS:
        raise Fault(TIKTOK_ERRORS[reason])
    if code == 429 or reason in (4, 17, 32, 613, "rate_limit_exceeded"):
        delay = response.headers.get("Retry-After") or (
            payload.get("parameters") or {}
        ).get("retry_after", 60)
        raise Fault("Rate limit", int(delay) if str(delay).isdigit() else 300)
    if code >= 500 or code == 408:
        raise Fault("Temporary provider error", 45, True)
    if code == 401 or reason in (190, "access_token_invalid") or error == "invalid_grant":
        raise Fault("Access expired. Reconnect in Accounts.", expired=True)
    if code == 403:
        raise Fault("Check account permissions, app access and quota.")
    if not 200 <= code < 300 or error or payload.get("ok") is False:
        raise Fault(f"Provider rejected request ({code}). Check destination and media.")
    return response if raw else payload


def grant(p, values):
    ident = env[p.upper() + "_ID"]
    secret = env[p.upper() + "_SECRET"]
    if p == "pin":
        return http("POST", PIN + "/oauth/token", auth=(ident, secret), data=values)
    if p == "red":
        return http(
            "POST",
            "https://www.reddit.com/api/v1/access_token",
            auth=(ident, secret),
            data=values,
            headers=AGENT,
        )
    if p == "tt":
        return http(
            "POST",
            TT + "/oauth/token/",
            data=dict(values, client_key=ident, client_secret=secret),
        )
    args = dict(values, client_id=ident, client_secret=secret)
    if p == "fb":
        args.pop("grant_type")
        first = http("GET", graph() + "/oauth/access_token", params=args)
        return http(
            "GET",
            graph() + "/oauth/access_token",
            params=dict(
                client_id=ident,
                client_secret=secret,
                grant_type="fb_exchange_token",
                fb_exchange_token=first["access_token"],
            ),
        )
    return http(
        "POST",
        GOOGLE if p == "yt" else "https://www.linkedin.com/oauth/v2/accessToken",
        data=args,
    )


def pack(data):
    return cipher.encrypt(json.dumps(data).encode())


def unpack(blob):
    return json.loads(cipher.decrypt(blob)) if blob else {}


def telegram(token, method, **kwargs):
    return http(
        "POST", "https://api.telegram.org/bot" + token + "/" + method, **kwargs
    )["result"]


def creator(token):
    """Current TikTok posting rules for the connected account."""
    return http("POST", TT + "/post/publish/creator_info/query/", token, json={})[
        "data"
    ]


def connect(p, code=None):
    if p == "med":
        token = env["MED_TOKEN"]
        me = http("GET", MED + "/me", token)["data"]
        return p, me["id"], me["username"], pack({"access": token}), 4102444800
    if p == "tg":
        token = env["TG_BOT_TOKEN"]
        bot = telegram(token, "getMe")
        chat = telegram(token, "getChat", data={"chat_id": env["TG_CHANNEL"]})
        member = telegram(
            token, "getChatMember", data={"chat_id": chat["id"], "user_id": bot["id"]}
        )
        if chat["type"] != "channel" or not member.get("can_post_messages"):
            raise Fault(
                "Give this bot permission to post in the configured Telegram channel."
            )
        return (
            p,
            str(chat["id"]),
            chat["title"],
            pack({"access": token, "public": chat.get("username")}),
            4102444800,
        )
    result = grant(
        p, dict(grant_type="authorization_code", code=code, redirect_uri=callback(p))
    )
    token = result["access_token"]
    ttl = int(result.get("expires_in", 3600))
    public = None
    if p == "yt":
        channel = http(
            "GET", YT + "/channels", token, params={"part": "snippet", "mine": "true"}
        ).get("items", [])
        if len(channel) != 1:
            raise Fault("Choose one YouTube channel with your Google account.")
        uid, name = channel[0]["id"], channel[0]["snippet"]["title"]
    elif p == "fb":
        uid = env["FB_PAGE_ID"]
        page = http(
            "GET", graph() + "/" + uid, token, params={"fields": "id,name,access_token"}
        )
        if str(page["id"]) != uid:
            raise Fault("Check the Facebook Page ID.")
        token, name = page["access_token"], page["name"]
        ttl = 4102444800 - now()
    elif p == "li":
        person = http("GET", "https://api.linkedin.com/v2/userinfo", token)
        uid, name = person["sub"], person["name"]
    elif p == "tt":
        if "video.publish" not in result.get("scope", "").split(","):
            raise Fault("Reconnect TikTok and allow video publishing.")
        uid, name = result["open_id"], creator(token)["creator_username"]
        public = name
    elif p == "red":
        person = http("GET", RED + "/api/v1/me", token, headers=AGENT)
        uid, name = person["id"], person["name"]
    else:
        profile = http("GET", PIN + "/user_account", token)
        uid, name = profile["id"], profile["username"]
    return (
        p,
        str(uid),
        name,
        pack(
            {
                "access": token,
                "renew": result.get("refresh_token"),
                "public": public,
            }
        ),
        now() + ttl,
    )


RENEWABLE = ("yt", "pin", "tt", "red")


def credentials(p, target):
    with db() as c:
        a = account(c, p)
    if not a or not configured(p) or a["uid"] != target:
        raise Fault("Reconnect the original account.", expired=True)
    data = unpack(a["token"])
    if a["expires"] <= now() + 120:
        if p not in RENEWABLE or not data.get("renew"):
            raise Fault("Access expired. Reconnect this profile.", expired=True)
        result = grant(p, dict(grant_type="refresh_token", refresh_token=data["renew"]))
        data.update(
            access=result["access_token"],
            renew=result.get("refresh_token", data["renew"]),
        )
        with db() as c:
            if not c.execute(
                "update accounts set token=?,expires=? where p=? and token=?",
                (pack(data), now() + int(result["expires_in"]), p, a["token"]),
            ).rowcount:
                raise Fault("Account changed. Retrying.", 10)
    return data


def options(c, id):
    row = c.execute("select settings from post_options where post=?", (id,)).fetchone()
    return json.loads(row[0]) if row else {}


def form_options(f, caps):
    fields = {
        "yt": ["yt_title", "yt_visibility", "yt_audience"],
        "pin": ["pin_title", "pin_board", "pin_link"],
        "tt": ["tt_privacy", "tt_disclosure", "tt_comment", "tt_duet", "tt_stitch"],
        "red": ["red_community", "red_title"],
        "med": ["med_title", "med_visibility"],
    }
    chosen = {k: f.get(k, "").strip() for p in caps for k in fields.get(p, [])}
    if "red_community" in chosen:
        chosen["red_community"] = re.sub(r"^/?r/", "", chosen["red_community"])
    return chosen


def upload_address(address, domains):
    u = urlsplit(address)
    if (
        u.scheme != "https"
        or not u.hostname
        or not any(u.hostname == d or u.hostname.endswith("." + d) for d in domains)
    ):
        raise Fault("Provider returned an unexpected upload destination.")
    return address


def li_headers():
    return {"LinkedIn-Version": env["LI_VERSION"], "X-Restli-Protocol-Version": "2.0.0"}


def tiktok_chunks(size):
    """One request up to 64 MB. Otherwise 32 MB parts, the last taking the rest."""
    if size <= 64000000:
        return size, 1
    return 32000000, size // 32000000


def prepare_upload(j, opt, t):
    p = j["p"]
    path = root / j["asset"]
    size = path.stat().st_size
    if p == "tt":
        info = creator(t)
        if opt["tt_privacy"] not in info["privacy_level_options"]:
            raise Fault(TIKTOK_ERRORS["privacy_level_option_mismatch"])
        from validation import inspect

        limit = info.get("max_video_post_duration_sec", 600)
        if inspect(j["asset"])[1] > limit:
            raise Fault(f"This TikTok account allows videos up to {limit} seconds.")
        chunk, count = tiktok_chunks(size)
        r = http(
            "POST",
            TT + "/post/publish/video/init/",
            t,
            json={
                "post_info": {
                    "title": j["caption"],
                    "privacy_level": opt["tt_privacy"],
                    "disable_comment": opt.get("tt_comment") != "yes",
                    "disable_duet": opt.get("tt_duet") != "yes",
                    "disable_stitch": opt.get("tt_stitch") != "yes",
                    "brand_organic_toggle": opt["tt_disclosure"] == "own",
                    "brand_content_toggle": opt["tt_disclosure"] == "paid",
                },
                "source_info": {
                    "source": "FILE_UPLOAD",
                    "video_size": size,
                    "chunk_size": chunk,
                    "total_chunk_count": count,
                },
            },
        )["data"]
        # TikTok publishes once the last byte arrives, so publish() does the upload.
        return dict(
            url=upload_address(r["upload_url"], ["tiktokapis.com"]),
            id=r["publish_id"],
            step="ready",
        )
    if p == "yt":
        r = http(
            "POST",
            "https://www.googleapis.com/upload/youtube/v3/videos",
            t,
            params={
                "part": "snippet,status",
                "uploadType": "resumable",
                "notifySubscribers": "false",
            },
            headers={
                "X-Upload-Content-Length": str(size),
                "X-Upload-Content-Type": "video/mp4",
            },
            json={
                "snippet": {
                    "title": opt["yt_title"],
                    "description": j["caption"],
                    "categoryId": "1",
                },
                "status": {
                    "privacyStatus": opt["yt_visibility"],
                    "selfDeclaredMadeForKids": opt["yt_audience"] == "yes",
                },
            },
            raw=True,
        )
        return dict(
            url=upload_address(r.headers["Location"], ["googleapis.com"]), step="ready"
        )
    if p == "fb":
        r = http(
            "POST",
            graph() + "/" + j["target"] + "/video_reels",
            t,
            data={"upload_phase": "start"},
        )
        return dict(
            url=upload_address(r["upload_url"], ["rupload.facebook.com"]),
            id=str(r["video_id"]),
            step="upload",
        )
    if p == "pin":
        r = http("POST", PIN + "/media", t, json={"media_type": "video"})
        return dict(
            url=upload_address(r["upload_url"], ["amazonaws.com", "pinterest.com"]),
            id=r["media_id"],
            fields=r["upload_parameters"],
            step="upload",
        )
    video = media(j["asset"]) == "VIDEO"
    args = dict(owner="urn:li:person:" + j["target"])
    if video:
        args.update(fileSizeBytes=size, uploadCaptions=False, uploadThumbnail=False)
    r = http(
        "POST",
        LI + ("/videos" if video else "/images"),
        t,
        headers=li_headers(),
        params={"action": "initializeUpload"},
        json={"initializeUploadRequest": args},
    )["value"]
    if video:
        return dict(
            step="upload",
            id=r["video"],
            parts=r["uploadInstructions"],
            etags=[],
            key=r.get("uploadToken", ""),
        )
    return dict(step="upload", id=r["image"], url=r["uploadUrl"])


def transfer(j, data, t):
    p = j["p"]
    path = root / j["asset"]
    with path.open("rb") as f:
        if p == "fb":
            r = http(
                "POST",
                data["url"],
                headers={
                    "Authorization": "OAuth " + t,
                    "offset": "0",
                    "file_size": str(path.stat().st_size),
                    "Content-Type": "application/octet-stream",
                },
                data=f,
            )
            if not r.get("success"):
                raise Fault("Reel upload incomplete.")
        elif p == "pin":
            http(
                "POST",
                data["url"],
                data=data["fields"],
                files={"file": ("clip.mp4", f, "video/mp4")},
            )
        elif "parts" not in data:
            http(
                "PUT",
                upload_address(data["url"], ["linkedin.com", "licdn.com"]),
                t,
                headers={"Content-Type": "application/octet-stream"},
                data=f,
            )
            return {"step": "ready", "id": data["id"]}
        else:
            part = data["parts"][len(data["etags"])]
            f.seek(part["firstByte"])
            r = http(
                "PUT",
                upload_address(part["uploadUrl"], ["linkedin.com", "licdn.com"]),
                headers={"Content-Type": "application/octet-stream"},
                data=f.read(part["lastByte"] - part["firstByte"] + 1),
                raw=True,
            )
            data["etags"].append(r.headers["ETag"])
            if len(data["etags"]) == len(data["parts"]):
                data["step"] = "finalize"
            return data
    return dict(step="poll", id=data["id"])


def prepared(j, data, t):
    p = j["p"]
    if p == "pin":
        status = http("GET", PIN + "/media/" + data["id"], t)["status"]
        if status == "failed":
            raise Fault("Pinterest could not process the video.")
        return status == "succeeded"
    if p == "fb":
        status = http(
            "GET", graph() + "/" + data["id"], t, params={"fields": "status"}
        )["status"]
        if status["video_status"] in ("expired", "error", "upload_failed"):
            raise Fault("Facebook could not process the Reel.")
        # The finish request may start transcoding. Check processing again after finish.
        if any(
            status.get(k, {}).get("status") == "error"
            for k in ("uploading_phase", "processing_phase")
        ):
            raise Fault("Facebook could not process the Reel.")
        return status["video_status"] == "ready" or any(
            status.get(k, {}).get("status") in ("complete", "completed")
            for k in ("uploading_phase", "processing_phase")
        )
    v = http(
        "GET", LI + "/videos/" + quote(data["id"], safe=""), t, headers=li_headers()
    )
    if v["status"] == "PROCESSING_FAILED":
        raise Fault("LinkedIn could not process the video.")
    return v["status"] == "AVAILABLE"


def publish(j, opt, data, creds):
    p = j["p"]
    t = creds["access"]
    text = j["caption"]
    kind = media(j["asset"])
    path = root / j["asset"]
    if p == "tt":
        size = path.stat().st_size
        chunk, count = tiktok_chunks(size)
        with path.open("rb") as f:
            for n in range(count):
                start = n * chunk
                end = size if n == count - 1 else start + chunk
                http(
                    "PUT",
                    data["url"],
                    headers={
                        "Content-Type": "video/mp4",
                        "Content-Range": f"bytes {start}-{end - 1}/{size}",
                    },
                    data=f.read(end - start),
                )
        return data["id"]
    if p == "red":
        r = http(
            "POST",
            RED + "/api/submit",
            t,
            headers=AGENT,
            data={
                "api_type": "json",
                "kind": "self",
                "sr": opt["red_community"],
                "title": opt["red_title"],
                "text": text,
            },
        )["json"]
        if r.get("errors"):
            reason = r["errors"][0]
            if reason[0] == "RATELIMIT":
                raise Fault("Rate limit", 600)
            raise Fault("Reddit declined the post: " + str(reason[1])[:200])
        return r["data"]["id"]
    if p == "med":
        return http(
            "POST",
            MED + "/users/" + quote(j["target"], safe="") + "/posts",
            t,
            json={
                "title": opt["med_title"],
                "contentFormat": "markdown",
                "content": "# " + opt["med_title"] + "\n\n" + text,
                "publishStatus": opt["med_visibility"],
            },
        )["data"]["id"]
    if p == "yt":
        with path.open("rb") as f:
            v = http(
                "PUT", data["url"], t, headers={"Content-Type": "video/mp4"}, data=f
            )
        return v["id"]
    if p == "fb":
        base = graph() + "/" + j["target"]
        if kind == "VIDEO":
            r = http(
                "POST",
                base + "/video_reels",
                t,
                data={
                    "upload_phase": "finish",
                    "video_id": data["id"],
                    "video_state": "PUBLISHED",
                    "description": text,
                },
            )
            return data["id"] if r.get("success") else None
        if kind == "TEXT":
            return http("POST", base + "/feed", t, data={"message": text})["id"]
        with path.open("rb") as f:
            r = http(
                "POST",
                base + "/photos",
                t,
                data={"caption": text},
                files={"source": ("photo" + path.suffix, f)},
            )
        return r.get("post_id") or r["id"]
    if p == "li":
        body = dict(
            author="urn:li:person:" + j["target"],
            commentary=re.sub(r"([\\|{}@\[\]()<>#*_~])", r"\\\1", text),
            visibility="PUBLIC",
            distribution={
                "feedDistribution": "MAIN_FEED",
                "targetEntities": [],
                "thirdPartyDistributionChannels": [],
            },
            lifecycleState="PUBLISHED",
            isReshareDisabledByAuthor=False,
        )
        if kind != "TEXT":
            body["content"] = {"media": {"id": data["id"]}}
        return http(
            "POST", LI + "/posts", t, json=body, headers=li_headers(), raw=True
        ).headers["x-restli-id"]
    if p == "pin":
        source = (
            {
                "source_type": "video_id",
                "media_id": data["id"],
                "cover_image_key_frame_time": 1,
            }
            if kind == "VIDEO"
            else {
                "source_type": "image_base64",
                "content_type": "image/jpeg" if path.suffix == ".jpg" else "image/png",
                "data": base64.b64encode(path.read_bytes()).decode(),
            }
        )
        args = dict(
            board_id=opt["pin_board"],
            description=text,
            title=opt["pin_title"],
            media_source=source,
        )
        if opt["pin_link"]:
            args["link"] = opt["pin_link"]
        return http("POST", PIN + "/pins", t, json=args)["id"]
    if kind == "TEXT":
        r = telegram(t, "sendMessage", data={"chat_id": j["target"], "text": text})
    else:
        key = "photo" if kind == "IMAGE" else "video"
        with path.open("rb") as f:
            r = telegram(
                t,
                "send" + key.title(),
                data={"chat_id": j["target"], "caption": text},
                files={key: ("file" + path.suffix, f)},
            )
    return str(r["message_id"])


def tiktok_status(publish_id, token):
    return http(
        "POST",
        TT + "/post/publish/status/fetch/",
        token,
        json={"publish_id": publish_id},
    )["data"]


def reconcile(j, data, t):
    p = j["p"]
    if p == "tt" and data.get("id"):
        # verify() follows this ID. Never upload again after an ambiguous response.
        return data["id"]
    if p == "yt":
        # A status probe has no video content. Never re-upload after an ambiguous PUT.
        total = (root / j["asset"]).stat().st_size
        r = http(
            "PUT",
            data["url"],
            t,
            headers={"Content-Range": f"bytes */{total}", "Content-Length": "0"},
            data=b"",
        )
        return r.get("id")
    if p == "fb" and data.get("id"):
        info = http("GET", graph() + "/" + data["id"], t, params={"fields": "status"})[
            "status"
        ]
        if info.get("publishing_phase", {}).get("status") in ("complete", "completed"):
            return data["id"]


def verify(j, creds):
    p = j["p"]
    identifier = j["remote"]
    token = creds["access"]
    if p == "tt":
        r = tiktok_status(identifier, token)
        if r["status"] == "FAILED":
            raise Fault(
                "TikTok could not publish: " + str(r.get("fail_reason", "unknown"))[:80]
            )
        if r["status"] != "PUBLISH_COMPLETE":
            return None
        # TikTok's API spells this field "publicaly". Private posts have no public ID.
        ids = r.get("publicaly_available_post_id") or []
        if ids and creds.get("public"):
            return f"https://www.tiktok.com/@{creds['public']}/video/{ids[0]}"
        return ""
    if p == "red":
        return "https://www.reddit.com/comments/" + identifier + "/"
    if p == "med":
        return "https://medium.com/p/" + identifier
    if p == "yt":
        items = http(
            "GET", YT + "/videos", token, params={"part": "status", "id": identifier}
        )["items"]
        if not items:
            return None
        status = items[0]["status"]["uploadStatus"]
        if status in ("failed", "rejected", "deleted"):
            raise Fault("YouTube rejected the video. Check Studio.")
        if status != "processed":
            return None
        return "https://www.youtube.com/watch?v=" + identifier
    if p == "fb":
        if media(j["asset"]) == "VIDEO":
            info = http(
                "GET", graph() + "/" + identifier, token, params={"fields": "status"}
            )["status"]
            phase = info.get("publishing_phase", {})
            if phase.get("status") == "error" or info.get("video_status") in (
                "error",
                "expired",
            ):
                raise Fault("Facebook Reel failed. Check the Page.")
            if (
                phase.get("status") not in ("complete", "completed")
                or phase.get("publish_status", "published") != "published"
            ):
                return None
            return "https://www.facebook.com/reel/" + identifier
        return "https://www.facebook.com/" + identifier.replace("_", "/posts/")
    if p == "li":
        return "https://www.linkedin.com/feed/update/" + identifier + "/"
    if p == "pin":
        return "https://www.pinterest.com/pin/" + identifier + "/"
    return (
        "https://t.me/" + creds["public"] + "/" + identifier
        if creds.get("public")
        else ""
    )


def run(j, save):
    """Each call performs one stage under the job lease and fence."""
    p, s = j["p"], j["state"]
    uncertain = s in ("sending", "checking")
    reviewing = uncertain or s == "linking"
    try:
        if not live:
            if s == "scheduled":
                return save(j, "processing", container="sim-" + str(j["id"]), delay=1)
            if s == "processing":
                return save(j, "ready")
            if s == "ready":
                return save(j, "linking", remote="sim-" + str(j["id"]))
            if s == "linking":
                return save(j, "published", "Simulated delivery")
            return save(j, "review", "Unverified simulation")
        creds = credentials(p, j["target"])
        token = creds["access"]
        with db() as c:
            opt = options(c, j["post"])
        data = unpack(j["container"])
        if uncertain:
            receipt = reconcile(j, data, token)
            if not receipt:
                return save(
                    j,
                    "review",
                    "Check the profile for a possible post. Automatic resend stopped.",
                )
            return save(j, "linking", remote=str(receipt), tries=0, started=now())
        if s == "linking":
            link = verify(j, creds)
            if link is None:
                if now() - j["started"] > 3600:
                    return save(j, "review", "Check processing on the platform.")
                return save(j, "linking", "Waiting for provider confirmation", delay=60)
            return save(j, "published", link=link or None, container=None)
        if s == "ready":
            if not save(j, "sending", hold=now() + 900, delay=900):
                return
            uncertain = True
            result = publish(j, opt, data, creds)
            if not result:
                raise Fault("No receipt", 30, True)
            return save(
                j, "linking", remote=str(result), tries=0, started=now(), delay=5
            )
        if not data:
            kind = media(j["asset"])
            if p in ("tg", "red", "med") or kind == "TEXT" or (p in ("fb", "pin") and kind == "IMAGE"):
                return save(j, "ready")
            data = prepare_upload(j, opt, token)
        elif data["step"] == "upload":
            data = transfer(j, data, token)
        elif data["step"] == "finalize":
            http(
                "POST",
                LI + "/videos",
                token,
                headers=li_headers(),
                params={"action": "finalizeUpload"},
                json={
                    "finalizeUploadRequest": {
                        "video": data["id"],
                        "uploadToken": data["key"],
                        "uploadedPartIds": data["etags"],
                    }
                },
            )
            data = {"id": data["id"], "step": "poll"}
        elif data["step"] == "poll":
            if now() - j["started"] > 3600:
                raise Fault("Media processing timed out.")
            if prepared(j, data, token):
                data["step"] = "ready"
        return save(
            j,
            "ready" if data["step"] == "ready" else "processing",
            container=pack(data),
            tries=0,
            started=j["started"] or now(),
            delay=15 if data["step"] == "poll" else 0,
        )
    except Exception as err:
        e = (
            err
            if isinstance(err, Fault)
            else Fault("Unexpected provider response", 30, True)
        )
        if str(e) == "Rate limit":
            with db() as c:
                c.execute(
                    "insert or replace into limits values(?,?)", (p, now() + e.retry)
                )
        if uncertain and not reviewing and e.uncertain:
            return save(j, "checking", "Verifying possible acceptance", delay=60)
        if e.retry and j["tries"] < 5:
            return save(
                j,
                s,
                str(e) + ". Retrying.",
                delay=max(e.retry, 30 * 2 ** j["tries"]),
                tries=j["tries"] + 1,
            )
        if reviewing:
            return save(
                j, "review", "Check the platform before trying again. " + str(e)
            )
        if e.expired:
            with db() as c:
                c.execute(
                    "update accounts set expires=0 where p=? and uid=?",
                    (p, j["target"]),
                )
        return save(j, "reconnect" if e.expired else "failed", str(e))


def renew():
    if not live:
        return
    for p in RENEWABLE:
        with db() as c:
            a = account(c, p)
        if a and a["expires"] and a["expires"] <= now() + 120:
            try:
                if unpack(a["token"]).get("renew"):
                    credentials(p, a["uid"])
            except Fault as error:
                if error.expired:
                    with db() as c:
                        c.execute(
                            "update accounts set expires=0 where p=? and token=?",
                            (p, a["token"]),
                        )
            except Exception:
                continue


# Telegram alerts are isolated from the channel used for publication.
ALERT_COPY = {
    "comments": "A new comment is waiting in Inbox.",
    "manual": "A manual post is ready. Open Planner for your handoff.",
    "attention": "A delivery needs your attention.",
    "agent": "Your agent updated the queue.",
    "published": "A delivery completed.",
}


def alert_enabled():
    return bool(
        live
        and env.get("TG_ALERTS") == "yes"
        and env.get("TG_BOT_TOKEN")
        and re.fullmatch(r"[1-9][0-9]{0,17}", env.get("TG_OWNER_CHAT", ""))
    )


def alert_once():
    # Reserve before sending, since bot messages cannot be safely retried after a timeout.
    if not alert_enabled():
        return False
    with db() as c:
        row = c.execute(
            "select * from notices where id>(select last_id from alert_cursor where owner=1) order by id limit 1"
        ).fetchone()
        if not row:
            return False
        c.execute("update alert_cursor set last_id=? where owner=1", (row["id"],))
        prefs = c.execute("select prefs from studio").fetchone()
        chosen = (
            json.loads(prefs[0])["routes"]
            if prefs
            else dict(
                comments="Pip",
                manual="Orbit",
                attention="Pip",
                agent="Orbit",
                published="Bloom",
            )
        )
    buddy = chosen.get(row["kind"], "Off")
    if buddy != "Off":
        telegram(
            env["TG_BOT_TOKEN"],
            "sendMessage",
            data={
                "chat_id": env["TG_OWNER_CHAT"],
                "text": buddy + " · " + ALERT_COPY[row["kind"]],
            },
        )
    return True


def notify_loop():
    import time

    if not alert_enabled():
        return
    with db() as c:
        c.execute(
            "insert or replace into alert_cursor values(1,(select coalesce(max(id),0) from notices))"
        )
    while True:
        try:
            alert_once()
        except Exception:
            pass
        time.sleep(4)
