import os, tempfile, secrets, io, subprocess, time, shutil
from cryptography.fernet import Fernet
from werkzeug.security import generate_password_hash
import pytest

tmp = tempfile.TemporaryDirectory()
password = secrets.token_urlsafe()
os.environ.update(
    DATA=tmp.name,
    SESSION_KEY=secrets.token_hex(),
    TOKEN_KEY=Fernet.generate_key().decode(),
    OWNER_HASH=generate_password_hash(password),
    PUBLISH="dry",
    ORIGIN="http://127.0.0.1:8000",
    X_ENABLED="no",
)
import app as web, worker as w, providers as pr
from core import *

clock = now()
video = Path(tmp.name) / "v.mp4"
subprocess.run(
    [
        "ffmpeg",
        "-loglevel",
        "error",
        "-f",
        "lavfi",
        "-i",
        "color=blue:s=360x640:r=30:d=4",
        "-c:v",
        "libx264",
        str(video),
    ],
    check=True,
)


@pytest.fixture(autouse=True)
def setup(monkeypatch):
    global client, csrf
    monkeypatch.setattr(time, "time", lambda: clock)
    monkeypatch.setattr(
        pr.requests, "request", lambda *a, **kw: pytest.fail("Unexpected network")
    )
    web.app.testing = True
    client = web.app.test_client()
    with db() as c:
        for table in ("post_options","responses", "discussion", "watch", "studio", "notices", "jobs", "posts", "accounts", "failures", "limits"):
            c.execute("delete from " + table)
    client.get("/login")
    with client.session_transaction() as s:
        csrf = s["csrf"]
    assert post("/login", password=password).location == "/"
    with client.session_transaction() as s:
        csrf = s["csrf"]


def post(path, **data):
    return client.post(path, data=dict(csrf=csrf, **data))


def rows():
    with db() as c:
        return [dict(x) for x in c.execute("select * from jobs order by id")]


def advance(n=61):
    global clock
    clock += n


def sample(*ps):
    due = web.local(now() + 125, "%Y-%m-%dT%H:%M")
    post(
        "/draft",
        to=list(ps),
        ig="Frame",
        threads="Making of",
        tt="Manual",
        due=due,
        file=(io.BytesIO(video.read_bytes()), "test.mp4"),
    )
    j = rows()[0]
    assert j["state"] == "draft"
    print("draft", due, "WAT")
    assert client.get("/").status_code == 200
    path = "/post/" + str(j["post"])
    post(path + "/schedule", revision="0")
    assert rows()[0]["state"] == "scheduled"
    with db() as c:
        assert (
            web.local(
                c.execute("select due from posts").fetchone()[0], "%Y-%m-%dT%H:%M"
            )
            == due
        )
    assert not w.tick()
    advance(300)
    print("scheduled → overdue")
    return path


def finish():
    advance()
    for _ in range(12):
        if not w.tick():
            break


def test_claim_and_manual():
    sample("ig", "threads", "tt")
    j = w.claim()
    assert w.claim()["p"] == "threads"
    assert w.claim()["p"] == "tt"
    assert not w.claim()
    w.run(j)
    print(rows()[0]["state"])
    advance(121)
    finish()
    finish()
    first, second, tt = rows()
    print(first["state"], first["remote"])
    assert first["remote"] and second["remote"] and tt["state"] == "manual"
    assert b"Ready to post in TikTok" in client.get("/").data
    post("/manual/" + str(tt["id"]), link="https://www.tiktok.com/example")
    assert rows()[2]["state"] == "published"


def test_cancel():
    path = sample("threads")
    assert post(path + "/cancel", revision="0").status_code == 409
    post(path + "/cancel", revision="1")
    assert not w.tick()


def test_private_media():
    sample("ig")
    with db() as c:
        file = c.execute("select asset from posts").fetchone()[0]
    guest = web.app.test_client()
    for path in ["/", "/asset/" + file, "/callback/ig"]:
        assert guest.get(path).status_code == 302
    assert guest.post("/draft").status_code == 302
    assert client.post("/draft").status_code == 403
    path = url(file).removeprefix(origin)
    advance(3600)
    assert guest.get(path, headers={"Range": "bytes=0-8"}).status_code == 206
    assert guest.get(path + "bad").status_code == 404
    advance(3601)
    assert guest.get(path).status_code == 404


def test_mixed(monkeypatch):
    sample("ig", "threads")

    def action(step, j, t):
        if j["p"] == "threads":
            raise pr.Fault("invalid")
        if j["tries"] == 0 and step == "create":
            raise pr.Fault("Rate limit", 120)
        return pr.provider(step, j, t)

    monkeypatch.setattr(w, "provider", action)
    finish()
    assert rows()[0]["tries"] == 1 and rows()[1]["state"] == "failed"
    advance(119)
    assert not w.tick()
    finish()
    finish()
    assert rows()[0]["state"] == "published"


@pytest.mark.parametrize(
    "result,expected", [("FINISHED", "review"), ("PUBLISHED", "published")]
)
def test_lost(monkeypatch, result, expected):
    sample("ig")
    sent = []

    def action(step, j, t):
        if step == "publish":
            sent.append(1)
            assert rows()[0]["state"] == "sending"
            raise pr.Fault("timeout", 30, True)
        if step == "check":
            return result
        return pr.provider(step, j, t)

    monkeypatch.setattr(w, "provider", action)
    for _ in range(6):
        finish()
    assert len(sent) == 1 and rows()[0]["state"] == expected


def test_reconnect(monkeypatch):
    sample("threads")
    monkeypatch.setenv("THREADS_ID", secrets.token_hex())
    monkeypatch.setenv("THREADS_SECRET", secrets.token_hex())
    monkeypatch.setattr(w, "live", True)
    with db() as c:
        c.execute(
            "insert into accounts values(?,?,?,?,?)",
            (
                "threads",
                "simulation",
                "owner",
                cipher.encrypt(os.urandom(12)),
                now() - 1,
            ),
        )
    w.tick()
    assert rows()[0]["state"] == "reconnect"
    post("/connect/threads")
    assert client.get("/callback/threads?state=wrong").status_code == 403
    post("/connect/threads")
    with client.session_transaction() as s:
        state = s["oauth"][1]
    monkeypatch.setattr(
        web,
        "exchange",
        lambda *args: (
            "threads",
            "simulation",
            "owner",
            cipher.encrypt(secrets.token_hex().encode()),
            now() + 900000,
        ),
    )
    assert (
        client.get(
            "/callback/threads?state=" + state + "&code=" + secrets.token_hex()
        ).status_code
        == 302
    )
    finish()
    finish()
    assert rows()[0]["state"] == "published"


@pytest.mark.parametrize("p", ["ig", "threads"])
def test_official_flow(monkeypatch, p):
    monkeypatch.setenv("IG_VERSION", "v26.0")
    monkeypatch.setattr(pr, "live", True)
    calls = []

    def reply(method, url, **kw):
        calls.append(url)

        class Response:
            status_code = 200

            def json(self):
                return [
                    {"id": 12},
                    {"status": "FINISHED", "status_code": "FINISHED"},
                    {"id": 34},
                    {"permalink": "https://example.org/post"},
                ][len(calls) - 1]

        return Response()

    monkeypatch.setattr(pr.requests, "request", reply)
    sample(p)
    finish()
    advance(60)
    finish()
    assert (
        rows()[0]["remote"] == "34"
        and len(calls) == 4
        and calls[2].endswith("_publish")
    )
    assert rows()[0]["link"]


def test_invalid():
    with pytest.raises(ValueError):
        web.validate({"ig": "hello"}, "")
    with pytest.raises(ValueError):
        web.validate({"threads": "a" * 501}, "")
    web.validate({"threads": "just text"}, "")


@pytest.mark.parametrize("p", ["ig", "threads"])
def test_login_exchange(monkeypatch, p):
    for k in ("ID", "SECRET"):
        monkeypatch.setenv(p.upper() + "_" + k, secrets.token_hex())
    monkeypatch.setenv("IG_VERSION", "v26.0")
    token = secrets.token_hex()
    answers = iter(
        [
            dict(user_id=1, permissions=pr.scopes[p], access_token=secrets.token_hex()),
            dict(access_token=token, expires_in=5184000),
            dict(username="owner"),
        ]
    )
    monkeypatch.setattr(pr, "call", lambda *args, **kwargs: next(answers))
    post("/connect/" + p)
    with client.session_transaction() as s:
        state = s["oauth"][1]
    path = "/callback/" + p + "?state=" + state + "&code=" + secrets.token_urlsafe()
    assert client.get(path).status_code == 302
    assert client.get(path).status_code == 403
    with db() as c:
        a = account(c, p)
        assert (
            token.encode() not in a["token"]
            and cipher.decrypt(a["token"]) == token.encode()
        )
    advance(86400 * 52)
    monkeypatch.setattr(w, "live", True)
    monkeypatch.setattr(
        w,
        "refresh",
        lambda *args: dict(access_token=secrets.token_hex(), expires_in=5184000),
    )
    w.maintain()
    with db() as c:
        assert account(c, p)["expires"] > a["expires"]
    # The browser session has expired during the simulated 52 days.
    assert post("/disconnect/" + p).location == "/login"
    client.get("/login")
    with client.session_transaction() as s:
        nonce = s["csrf"]
    client.post("/login", data={"csrf": nonce, "password": password})
    with client.session_transaction() as s:
        nonce = s["csrf"]
    client.post("/disconnect/" + p, data={"csrf": nonce})
    with db() as c:
        assert not account(c, p)


def test_rate_headers(monkeypatch):
    class Reply:
        status_code = 429
        headers = {"Retry-After": "600"}

        def json(self):
            return {}

    monkeypatch.setattr(pr.requests, "request", lambda *args, **kwargs: Reply())
    with pytest.raises(pr.Fault) as e:
        pr.call("GET", "https://example.invalid")
    assert e.value.retry == 600


def test_image_edit():
    name = secrets.token_hex(16) + ".jpg"
    subprocess.run(
        [
            "ffmpeg",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "color=black:s=640x640",
            "-frames:v",
            "1",
            str(root / name),
        ],
        check=True,
    )
    web.validate({"ig": "", "threads": ""}, name)
    post(
        "/draft", to=["ig"], file=(io.BytesIO((root / name).read_bytes()), "still.jpg")
    )
    j = rows()[0]
    post("/draft", id=j["post"], revision=0, to=["ig", "threads"], ig="Edited")
    assert len(rows()) == 2 and rows()[0]["caption"] == "Edited"
    assert b"Edited" in client.get("/?edit=" + str(j["post"])).data


def test_threads_recovery(monkeypatch):
    sample("threads")
    w.tick()
    with db() as c:
        c.execute("update jobs set state='sending',lease=0,next=0")
        c.execute(
            "insert into accounts values(?,?,?,?,?)",
            (
                "threads",
                "simulation",
                "owner",
                cipher.encrypt(secrets.token_hex().encode()),
                now() + 900000,
            ),
        )
    monkeypatch.setenv("THREADS_ID", secrets.token_hex())
    monkeypatch.setenv("THREADS_SECRET", secrets.token_hex())
    monkeypatch.setattr(w, "live", True)
    steps = []

    def action(step, j, t):
        steps.append(step)
        return {"check": "PUBLISHED", "publish": "88", "link": "https://example.org/p"}[
            step
        ]

    monkeypatch.setattr(w, "provider", action)
    finish()
    assert steps == ["check", "publish", "link"] and rows()[0]["remote"] == "88"


def test_parallel_claim():
    from concurrent.futures import ThreadPoolExecutor

    sample("ig")
    with ThreadPoolExecutor(max_workers=2) as pool:
        claims = list(pool.map(lambda _: w.claim(), range(2)))
    assert sum(job is not None for job in claims) == 1


def test_x_text_only(monkeypatch):
    assert not configured("x")
    monkeypatch.setattr(pr, "live", True)
    calls = []

    def simulated(method, endpoint, token, **kw):
        calls.append((method, endpoint, kw))
        return {"data": {"id": "42"}}

    monkeypatch.setattr(pr, "call", simulated)
    j = dict(p="x", target="owner", caption="Text only", asset="ignored.mp4")
    assert pr.provider("publish", j, secrets.token_hex()) == "42"
    assert calls == [
        ("POST", "https://api.x.com/2/tweets", {"json": {"text": "Text only"}})
    ]


def test_threads_text_payload(monkeypatch):
    monkeypatch.setattr(pr, "live", True)

    def simulated(method, endpoint, token, **kw):
        assert kw["data"] == {"media_type": "TEXT", "text": "One line"}
        return {"id": "123"}

    monkeypatch.setattr(pr, "call", simulated)
    j = dict(p="threads", target="owner", caption="One line", asset="")
    assert pr.provider("create", j, secrets.token_hex()) == "123"


def test_agent_mcp():
    import json

    remote = web.app.test_client()
    assert client.post("/mcp", base_url=origin, json={}).status_code == 401
    assert client.post("/agent/key", data={"scope": "schedule"}).status_code == 403

    def issue(scope):
        token = post("/agent/key", scope=scope).json["token"]
        assert token not in client.get("/").text
        return {"Authorization": "Bearer " + token}

    headers = issue("schedule")

    def rpc(method, **params):
        return remote.post(
            "/mcp",
            base_url=origin,
            headers=headers,
            json=dict(jsonrpc="2.0", id=1, method=method, params=params),
        ).json

    def call(name, **args):
        return rpc("tools/call", name=name, arguments=args)["result"]

    def get(name, **args):
        return json.loads(call(name, **args)["content"][0]["text"])["result"]

    assert (
        remote.post(
            "/mcp",
            base_url=origin,
            headers={**headers, "Origin": "https://other.example"},
        ).status_code
        == 403
    )
    assert (
        rpc("initialize", protocolVersion="2025-06-18")["result"]["protocolVersion"]
        == "2025-06-18"
    )
    assert len(rpc("tools/list")["result"]["tools"]) == 5
    assert (
        remote.post(
            "/mcp",
            base_url=origin,
            headers=headers,
            json={"jsonrpc": "2.0", "method": "notifications/initialized"},
        ).status_code
        == 202
    )
    draft = dict(text="Hello", request_key=secrets.token_hex())
    t = get("create_threads_draft", **draft)
    assert get("create_threads_draft", **draft) == t
    assert len(rows()) == 1
    post(
        "/draft",
        to=["ig", "tt", "threads"],
        ig="Still",
        tt="Manual",
        threads="Motion",
        file=(io.BytesIO(video.read_bytes()), "a.mp4"),
    )
    n = get("drafts")[0]["post"]
    args = dict(
        post=n,
        revision=0,
        lagos=web.local(clock + 180, "%Y-%m-%dT%H:%M"),
        request_key=secrets.token_hex(),
    )
    assert call("schedule", **{**args, "revision": 1})["isError"]
    assert call("schedule", **{**args, "lagos": "2020-01-01T10:00"})["isError"]
    assert get("status", post=n)["revision"] == 0
    info = get("schedule", **args)
    assert info["lagos"] == args["lagos"] and get("schedule", **args) == info
    assert call("schedule", **{**args, "request_key": secrets.token_hex()})["isError"]
    assert not get("reminders")
    advance(300)
    finish()
    finish()
    assert get("status", post=n)["channels"]["ig"]["state"] == "published"
    old = headers
    headers = issue("reminders")
    assert remote.post("/mcp", base_url=origin, headers=old).status_code == 401
    assert "error" in rpc("tools/call", name="schedule", arguments=args)
    assert [t["name"] for t in rpc("tools/list")["result"]["tools"]] == ["reminders"]
    (reminder,) = get("reminders")
    assert "caption" not in reminder and reminder["planner"].endswith("#post" + str(n))
    assert (
        remote.post("/manual/" + str(reminder["job"]), headers=headers).status_code
        != 200
    )
    post("/manual/" + str(reminder["job"]))
    assert not get("reminders")
    post("/agent/key", scope="revoke")
    assert remote.post("/mcp", base_url=origin, headers=headers).status_code == 401
    headers = issue("schedule")
    advance(31 * 86400)
    assert remote.post("/mcp", base_url=origin, headers=headers).status_code == 401


def test_inbox_controls():
    import json
    assert web.app.test_client().get('/studio').status_code==302
    assert client.post('/studio/sample').status_code==403
    assert post('/studio/sample').status_code==204
    post('/studio/sample')
    data=client.get('/studio').json
    assert len(data['items'])==len(data['events'])==3
    item=data['items'][0]
    assert post('/studio/reply',id=item['id'],body='Morning',confirm='send').status_code==400
    assert post('/studio/reply',id=item['id'],body='Morning',confirm='simulate').status_code==204
    assert post('/studio/reply',id=item['id'],body='Again',confirm='simulate').status_code==409
    assert client.get('/studio').json['items'][0]['delivery']=='simulated'
    prefs=dict(routes=dict(comments='Off',manual='Orbit',attention='Pip',published='Bloom',agent='Pip'),color='iris',layout='compact',motion='full',phrases=['Thanks!'])
    assert post('/studio/prefs',prefs=json.dumps(prefs)).status_code==204
    assert client.get('/studio').json['prefs']==prefs
    prefs['color']='invalid'
    assert post('/studio/prefs',prefs=json.dumps(prefs)).status_code==400


@pytest.mark.parametrize('p', ['ig','threads'])
def test_conversation_sync_and_reply(monkeypatch,p):
    import conversation as conv
    monkeypatch.setattr(conv,'live',True)
    monkeypatch.setattr(conv,'comments_enabled',True)
    monkeypatch.setattr(conv,'configured',lambda p:True)
    monkeypatch.setenv('IG_VERSION','v27.0')
    with db() as c:
        c.execute("insert into accounts values(?,?,?,?,?)",(p,'owner','studio',cipher.encrypt(secrets.token_bytes().hex().encode()),now()+86400))
        c.execute("insert into posts(id) values(9)")
        c.execute("insert into jobs(post,p,state,target,remote,caption) values(9,?,'published','owner','media','The shoot')",(p,))
    calls=[]
    def simulate(method,url,token,**options):
        calls.append((method,url,options))
        if url.endswith(('/comments','/conversation')):
            m=dict(id='c123',text='Nice shot',timestamp='2026-05-02T10:00:00+0000')
            m.update({'from':{'username':'rain'}} if p=='ig' else {'username':'rain'})
            return {'data':[m]}
        if method=='GET':return {'status':'FINISHED'}
        if url.endswith('/threads'):
            assert options['data']['reply_to_id']=='c123'
            return {'id':'container'}
        if p=='ig':
            assert url.endswith('/c123/replies') and options['data']['message']=='Thank you!'
        else:assert options['data']=={'creation_id':'container'}
        return {'id':'reply'}
    monkeypatch.setattr(conv,'call',simulate)
    conv.scan(p)
    advance(310)
    conv.scan(p)
    assert post('/studio/sample').status_code==403
    rows=client.get('/studio').json['items']
    assert len(rows)==1 and rows[0]['author']=='rain'
    assert post('/studio/reply',id=rows[0]['id'],body='Thank you!',confirm='send').status_code==204
    assert conv.deliver()
    if p=='threads':
        assert not conv.deliver()
        advance(31)
        assert conv.deliver()
    assert not conv.deliver()
    assert client.get('/studio').json['items'][0]['receipt']=='reply'


def test_inbox_unknown_response(monkeypatch):
    import conversation as conv
    post('/studio/sample')
    with db() as c:
        c.execute("insert into accounts values(?,?,?,?,?)",('ig','simulation','studio',cipher.encrypt(secrets.token_hex().encode()),now()+86400))
        c.execute("insert into responses(comment,body,state,due) select id,'Thanks','queued',0 from discussion where p='ig' limit 1")
    assert not conv.deliver()
    monkeypatch.setattr(conv,'live',True)
    monkeypatch.setattr(conv,'comments_enabled',True)
    monkeypatch.setenv('IG_VERSION','v27.0')
    monkeypatch.setattr(conv,'configured',lambda p:True)
    def lost(*args,**kwargs):raise pr.Fault('Lost',30,True)
    monkeypatch.setattr(conv,'call',lost)
    assert conv.deliver()
    advance(600)
    assert not conv.deliver()
    with db() as c:
        assert c.execute("select state from responses").fetchone()[0]=='review'


def test_extra_draft_edit_and_delivery():
    import channels as ch

    due = web.local(now() + 3600, "%Y-%m-%dT%H:%M")
    data = dict(
        to=list(extra),
        due=due,
        yt_title="A new frame",
        yt_visibility="private",
        yt_audience="no",
        pin_title="Light",
        pin_board="234",
        pin_link="https://example.org/film",
        **{p: "test " + p for p in extra},
    )
    post(
        "/draft",
        file=(io.BytesIO(Path("static/tour.mp4").read_bytes()), "sample.mp4"),
        **data,
    )
    id = rows()[0]["post"]
    assert len(rows()) == 5
    assert client.get("/?edit=" + str(id)).status_code == 200
    post("/draft", id=id, revision=0, **dict(data, yt_title="Revised"))
    with db() as c:
        assert ch.options(c, id)["yt_title"] == "Revised"
    post(f"/post/{id}/schedule", revision=1)
    assert {r["state"] for r in rows()} == {"scheduled"}
    advance(3700)
    for _ in range(30):
        if not w.tick():
            advance(2)
    assert all(
        r["state"] == "published" and r["remote"].startswith("sim-") for r in rows()
    )
    assert client.get("/").status_code == 200


@pytest.mark.parametrize("platform", list(extra))
def test_extra_real_wire_without_network(monkeypatch, platform):
    import channels as ch
    from types import SimpleNamespace

    monkeypatch.setattr(ch, "live", True)
    monkeypatch.setattr(ch, "configured", lambda p: True)
    monkeypatch.setenv("LI_VERSION", "202610")
    monkeypatch.setenv("FB_VERSION", "v27.0")
    uid = "123"
    (root / "fixture.mp4").write_bytes(video.read_bytes())
    with db() as c:
        c.execute(
            "insert into accounts values(?,?,?,?,?)",
            (
                platform,
                uid,
                "owner",
                ch.pack({"access": secrets.token_urlsafe(), "public": "sample"}),
                now() + 10000,
            ),
        )
        c.execute(
            "insert into posts(id,asset,due) values(1,?,?)", ("fixture.mp4", now())
        )
        c.execute(
            "insert into jobs(post,p,caption,state,target,next) values(1,?,'sample','scheduled',?,?)",
            (platform, uid, now()),
        )
        c.execute(
            "insert into post_options values(1,?)",
            (
                ch.json.dumps(
                    dict(
                        yt_title="Frame",
                        yt_visibility="private",
                        yt_audience="no",
                        pin_title="Frame",
                        pin_board="12345",
                        pin_link="",
                    )
                ),
            ),
        )
    writes = []

    def fake(method, address, *args, **kw):
        if "upload/youtube" in address:
            assert kw["json"]["status"] == dict(
                privacyStatus="private", selfDeclaredMadeForKids=False
            )
            return SimpleNamespace(
                headers={"Location": "https://www.googleapis.com/upload-session"}
            )
        if address.endswith("/upload-session"):
            if kw["headers"].get("Content-Range"):
                return {"id": "vid"}
            writes.append(1)
            raise pr.Fault("lost", 30, True)
        if address == ch.YT + "/videos":
            return {"items": [{"status": {"uploadStatus": "processed"}}]}
        if address.endswith("/video_reels"):
            if kw["data"]["upload_phase"] == "start":
                return {
                    "video_id": "vid",
                    "upload_url": "https://rupload.facebook.com/video",
                }
            assert kw["data"]["video_id"] == "vid"
            writes.append(1)
            return {"success": True}
        if address == "https://rupload.facebook.com/video":
            return {"success": True}
        if address.endswith("/vid"):
            return {
                "status": {
                    "video_status": "ready",
                    "publishing_phase": {"status": "complete"},
                }
            }
        if address == ch.LI + "/videos":
            if kw["params"]["action"] == "initializeUpload":
                return {
                    "value": {
                        "video": "urn:li:video:1",
                        "uploadInstructions": [
                            dict(
                                firstByte=0,
                                lastByte=4,
                                uploadUrl="https://www.linkedin.com/chunk",
                            )
                        ],
                        "uploadToken": "",
                    }
                }
            assert kw["json"]["finalizeUploadRequest"]["uploadedPartIds"] == ["tag"]
            return {}
        if address.endswith("/chunk"):
            return SimpleNamespace(headers={"ETag": "tag"})
        if address.startswith(ch.LI + "/videos/"):
            return {"status": "AVAILABLE"}
        if address.endswith("/posts"):
            assert kw["json"]["content"]["media"]["id"] == "urn:li:video:1"
            writes.append(1)
            return SimpleNamespace(headers={"x-restli-id": "urn:li:share:12"})
        if address == ch.PIN + "/media":
            return {
                "media_id": "234",
                "upload_url": "https://s3.amazonaws.com/upload",
                "upload_parameters": {},
            }
        if address.endswith("/upload"):
            return {}
        if address.endswith("/media/234"):
            return {"status": "succeeded"}
        if address.endswith("/pins"):
            assert kw["json"]["board_id"] == "12345"
            writes.append(1)
            return {"id": "pin"}
        if address.endswith("/sendVideo"):
            writes.append(1)
            assert kw["data"]["chat_id"] == uid
            return {"result": {"message_id": 67}}
        pytest.fail("unexpected provider operation")

    monkeypatch.setattr(ch, "http", fake)
    for _ in range(12):
        w.tick()
        advance(65)
    j = rows()[0]
    assert (
        len(writes) == 1
        and j["state"] == "published"
        and j["link"].startswith("https://")
    ), j["note"]


@pytest.mark.parametrize("p", ["yt", "li", "fb", "pin"])
def test_extra_oauth(monkeypatch, p):
    from urllib.parse import urlparse, parse_qs
    import channels as ch

    for k in extra[p][2].split():
        monkeypatch.setenv(k, secrets.token_hex())
    monkeypatch.setenv("FB_PAGE_ID", "123")
    monkeypatch.setenv("FB_VERSION", "v27.0")
    token = secrets.token_urlsafe()

    def fake(method, address, *args, **kw):
        if address.endswith("/channels"):
            return {"items": [{"id": "123", "snippet": {"title": "Sample"}}]}
        if address.endswith("/123"):
            return {"id": "123", "name": "Sample", "access_token": token}
        if address.endswith("userinfo"):
            return {"sub": "123", "name": "Sample"}
        if address.endswith("user_account"):
            return {"id": "123", "username": "Sample"}
        return {
            "access_token": token,
            "refresh_token": secrets.token_hex(),
            "expires_in": 5000,
        }

    monkeypatch.setattr(ch, "http", fake)

    def start():
        r = post("/connect/" + p)
        q = parse_qs(urlparse(r.location).query)
        assert q["scope"] == [ch.SCOPES[p]]
        return q["state"][0]

    callback = "/callback/" + p
    start()
    assert client.get(callback, query_string={"state": "wrong"}).status_code == 403
    args = {"state": start(), "code": secrets.token_urlsafe()}
    assert client.get(callback, query_string=args).status_code == 302
    assert client.get(callback, query_string=args).status_code == 403
    with db() as c:
        a = account(c, p)
        assert a["uid"] == "123" and token.encode() not in a["token"]
        assert ch.unpack(a["token"])["access"] == token
    post("/disconnect/" + p)
    with db() as c:
        assert not account(c, p)


def test_telegram_verification(monkeypatch):
    import channels as ch

    monkeypatch.setenv("TG_BOT_TOKEN", secrets.token_urlsafe())
    monkeypatch.setenv("TG_CHANNEL", "@example")
    replies = {
        "getMe": {"id": 8},
        "getChat": {"id": -100, "type": "channel", "title": "example"},
        "getChatMember": {"can_post_messages": False},
    }
    monkeypatch.setattr(ch, "telegram", lambda t, m, **k: replies[m])
    post("/connect/tg")
    with db() as c:
        assert not account(c, "tg")
    replies["getChatMember"]["can_post_messages"] = True
    post("/connect/tg")
    with db() as c:
        assert account(c, "tg")["uid"] == "-100"


def test_three_manual_handoffs(monkeypatch):
    monkeypatch.setattr(web, "live", True)
    due = web.local(now() + 3600, "%Y-%m-%dT%H:%M")
    post("/draft", to=list(editorial), due=due, **{k: "Draft " + k for k in editorial})
    jobs = rows()
    assert len(jobs) == 3
    post(f"/post/{jobs[0]['post']}/schedule", revision=0)
    assert all(j["state"] == "scheduled" for j in rows())
    assert post(f"/manual/{jobs[0]['id']}").status_code == 409
    advance(3700)
    for _ in editorial:
        w.tick()
    assert not w.tick()
    assert all(j["state"] == "manual" and not j["remote"] for j in rows())
    html = client.get("/").text
    for j in jobs:
        assert "Ready to post in " + names[j["p"]] in html
        assert (
            post(f"/manual/{j['id']}", link="https://example.org/story").status_code
            == 302
        )
    assert all(j["state"] == "published" and j["link"] for j in rows())


def test_private_telegram_alerts(monkeypatch):
    import channels as ch

    monkeypatch.setenv("TG_ALERTS", "yes")
    monkeypatch.setenv("TG_BOT_TOKEN", secrets.token_urlsafe())
    monkeypatch.setenv("TG_OWNER_CHAT", "-1100")
    with db() as c:
        c.execute("insert or replace into alert_cursor values(1,0)")
        c.execute("insert into notices(kind,detail) values('manual','private details')")
    sent = []
    monkeypatch.setattr(ch, "telegram", lambda t, m, **kw: sent.append(kw["data"]))
    assert not ch.alert_once()
    monkeypatch.setattr(ch, "live", True)
    assert not ch.alert_once()
    monkeypatch.setenv("TG_OWNER_CHAT", "12345")
    assert ch.alert_once() and not ch.alert_once()
    assert (
        len(sent) == 1
        and sent[0]["chat_id"] == "12345"
        and "private details" not in sent[0]["text"]
    )
    with db() as c:
        c.execute(
            "insert into studio(prefs) values(?)",
            (ch.json.dumps({"routes": {"manual": "Off"}}),),
        )
        c.execute("insert into notices(kind,detail) values('manual','another draft')")
    assert ch.alert_once() and len(sent) == 1


def test_telegram_no_replay_on_lost_response(monkeypatch):
    import channels as ch

    monkeypatch.setattr(ch, "live", True)
    monkeypatch.setattr(ch, "configured", lambda p: True)
    with db() as c:
        c.execute(
            "insert into accounts values(?,?,?,?,?)",
            (
                "tg",
                "123",
                "owner",
                ch.pack({"access": secrets.token_urlsafe()}),
                now() + 10000,
            ),
        )
        c.execute("insert into posts(id,asset,due) values(1,'',?)", (now(),))
        c.execute(
            "insert into jobs(post,p,caption,state,target,next) values(1,'tg','sample','scheduled','123',?)",
            (now(),),
        )
    writes = []

    def lost(*a, **kw):
        writes.append(1)
        raise pr.Fault("Lost", 30, True)

    monkeypatch.setattr(ch, "http", lost)
    for _ in range(6):
        w.tick()
        advance(1000)
    assert rows()[0]["state"] == "review" and len(writes) == 1


def test_channel_limits():
    from validation import validate

    for key in ("yt", "pin", "med", "sub", "red", "li", "fb", "tg"):
        with pytest.raises(ValueError):
            validate({key: ""}, "")
    with pytest.raises(ValueError):
        validate({"tg": "a" * 4097}, "")
    (root / "fixture.mp4").write_bytes(video.read_bytes())
    with pytest.raises(ValueError, match="Facebook Reel"):
        validate({"fb": "a"}, "fixture.mp4")
    with pytest.raises(ValueError, match="visibility"):
        validate({"yt": "a"}, "fixture.mp4", {"yt_title": "Hello"})


@pytest.fixture
def optional_live(monkeypatch):
    """Live mode with connected TikTok, Reddit and Medium accounts."""
    import channels as ch

    for module in (web, w, pr, ch):
        monkeypatch.setattr(module, "live", True)
    for p in optional:
        for k in setup_keys(p):
            monkeypatch.setenv(k, secrets.token_hex())
    with db() as c:
        for p in optional:
            c.execute(
                "insert into accounts values(?,?,?,?,?)",
                (p, "uid-" + p, "owner", ch.pack({"access": "t", "public": "owner"}), now() + 90000),
            )
    return ch


OPTIONS = dict(
    tt_privacy="SELF_ONLY", tt_disclosure="none", tt_comment="yes",
    red_community="r/test", red_title="Hello", med_title="Story", med_visibility="draft",
)


def queue(*ps, **options):
    due = web.local(now() + 3600, "%Y-%m-%dT%H:%M")
    data = dict(to=list(ps), due=due, **{p: "text " + p for p in ps}, **options)
    if "tt" in ps:
        data["file"] = (io.BytesIO(video.read_bytes()), "v.mp4")
    post("/draft", **data)
    id = rows()[-1]["post"]
    post(f"/post/{id}/schedule", revision=0)
    return id


def provider_reply(calls, statuses):
    def fake(method, address, token=None, **kw):
        calls.append((address, kw))
        if "creator_info" in address:
            return {"data": {"privacy_level_options": ["SELF_ONLY"], "max_video_post_duration_sec": 60}}
        if address.endswith("/video/init/"):
            return {"data": {"publish_id": "pub", "upload_url": "https://open-upload.tiktokapis.com/x"}}
        if "open-upload" in address:
            return {}
        if "status/fetch" in address:
            return {"data": statuses.pop(0)}
        if address.endswith("/api/submit"):
            return {"json": {"errors": [], "data": {"id": "abc"}}}
        if address.endswith("/posts"):
            return {"data": {"id": "m1"}}
        pytest.fail("unexpected " + address)
    return fake


def run_queue():
    advance(3700)
    for _ in range(12):
        w.tick()
        advance(65)


def test_optional_direct_delivery(monkeypatch, optional_live):
    calls = []
    done = [{"status": "PROCESSING_UPLOAD"}, {"status": "PUBLISH_COMPLETE", "publicaly_available_post_id": [9]}]
    monkeypatch.setattr(optional_live, "http", provider_reply(calls, done))
    queue("tt", "red", "med", **OPTIONS)
    assert client.get("/").status_code == 200
    assert all(j["target"] == "uid-" + j["p"] for j in rows())
    run_queue()
    jobs = {j["p"]: j for j in rows()}
    assert {j["state"] for j in jobs.values()} == {"published"}, [j["note"] for j in jobs.values()]
    assert jobs["tt"]["link"] == "https://www.tiktok.com/@owner/video/9"
    assert jobs["red"]["link"].endswith("/comments/abc/")
    submit = next(k for a, k in calls if a.endswith("/api/submit"))
    info = next(k for a, k in calls if a.endswith("/video/init/"))["json"]["post_info"]
    assert info["privacy_level"] == "SELF_ONLY" and not info["disable_comment"] and info["disable_duet"]
    assert submit["data"]["sr"] == "test"
    uploads = [k for a, k in calls if "open-upload" in a]
    assert len(uploads) == 1
    saved = uploads[0]["headers"]["Content-Range"]
    assert saved.startswith("bytes 0-") and int(saved.split("/")[1]) == len(uploads[0]["data"])


def test_optional_needs_choices_and_never_reposts(monkeypatch, optional_live):
    queue("tt", **dict(OPTIONS, tt_privacy=""))
    assert rows()[0]["state"] == "draft"
    queue("red", **dict(OPTIONS, red_title=""))
    assert rows()[1]["state"] == "draft"
    writes = []

    def lost(method, address, *a, **kw):
        writes.append(address)
        raise pr.Fault("Lost", 30, True)

    monkeypatch.setattr(optional_live, "http", lost)
    queue("red", **OPTIONS)
    run_queue()
    assert rows()[2]["state"] == "review" and len(writes) == 1


def test_optional_account_loss(optional_live):
    with db() as c:
        c.execute("update accounts set expires=0 where p='red'")
        c.execute("delete from accounts where p='med'")
    queue("red", **OPTIONS)
    assert rows()[0]["state"] == "draft"  # Expired: reconnect, never a silent change.
    queue("med", **OPTIONS)
    run_queue()
    assert rows()[1]["state"] == "manual"  # Never connected: handoff.


def test_agent_cannot_post_tiktok_directly(optional_live):
    raw = post("/agent/key", scope="schedule").json["token"]
    due = web.local(now() + 3600, "%Y-%m-%dT%H:%M")
    post("/draft", to=["tt"], tt="clip", file=(io.BytesIO(video.read_bytes()), "v.mp4"))
    r = client.post("/mcp", base_url="http://127.0.0.1:8000", headers={"Authorization": "Bearer " + raw},
        json=dict(jsonrpc="2.0", id=1, method="tools/call", params=dict(name="schedule",
            arguments=dict(post=rows()[0]["post"], revision=0, lagos=due, request_key="direct-tiktok-1"))))
    assert "isError" not in r.json["result"], r.json
    advance(3700)
    w.tick()
    assert rows()[0]["state"] == "manual"


def test_tiktok_chunks():
    import channels as ch

    assert ch.tiktok_chunks(1000) == (1000, 1)
    for size in (64000001, 95999999, 300000000):
        chunk, count = ch.tiktok_chunks(size)
        assert chunk * count <= size and size - chunk * (count - 1) < 128000000


def test_tiktok_error_envelope(monkeypatch):
    import channels as ch
    from types import SimpleNamespace

    def reply(status, code):
        return lambda *a, **k: SimpleNamespace(
            status_code=status, headers={}, json=lambda: {"data": {}, "error": {"code": code}})

    monkeypatch.setattr(ch.requests, "request", reply(200, "ok"))
    assert ch.http("POST", "https://x.test")["data"] == {}
    monkeypatch.setattr(ch.requests, "request", reply(401, "access_token_invalid"))
    with pytest.raises(pr.Fault) as e:
        ch.http("POST", "https://x.test")
    assert e.value.expired
    monkeypatch.setattr(ch.requests, "request", reply(403, "unaudited_client_can_only_post_to_private_accounts"))
    with pytest.raises(pr.Fault, match="audited"):
        ch.http("POST", "https://x.test")


@pytest.mark.parametrize("p", ["tt", "red"])
def test_setup_in_accounts_then_oauth(monkeypatch, p):
    import channels as ch
    from urllib.parse import urlparse, parse_qs

    ident, secret = setup_keys(p)
    value = secrets.token_hex()
    assert not configured(p)
    post("/setup/" + p, **{ident: "bad value"})
    assert not env.get(ident)
    post("/setup/" + p, **{ident: "client-1"})
    assert not configured(p)
    r = post("/setup/" + p, **{secret: value})
    q = parse_qs(urlparse(r.location).query)
    assert q["client_key" if p == "tt" else "client_id"] == ["client-1"]
    page = client.get("/").text
    assert value not in page and "client-1" not in page
    with db() as c:
        assert value.encode() not in c.execute("select v from credentials where k=?", (secret,)).fetchone()[0]

    def fake(method, address, *a, **k):
        if "creator_info" in address:
            return {"data": {"creator_username": "owner"}}
        if address.endswith("/me"):
            return {"id": "u1", "name": "owner"}
        return dict(access_token="a", refresh_token="r", expires_in=86400, open_id="u1", scope=ch.SCOPES[p])

    monkeypatch.setattr(ch, "http", fake)
    client.get("/callback/" + p, query_string=dict(state=q["state"][0], code="c"))
    with db() as c:
        assert account(c, p)["uid"] == "u1"
    page = client.get("/").text
    assert ("tt_privacy" if p == "tt" else "red_community") in page
    post("/setup/" + p, clear="1")
    assert not configured(p)


def test_setup_rejects_unknown_and_unsigned():
    assert post("/setup/sub").status_code == 404
    assert post("/setup/SESSION_KEY", SESSION_KEY="x").status_code == 404
    assert client.post("/setup/tt", data={"TT_ID": "x"}).status_code == 403
    post("/setup/tt", SESSION_KEY="x")
    with db() as c:
        assert not c.execute("select 1 from credentials").fetchone()


def test_x_renewal(monkeypatch):
    for k, v in dict(X_ID="id", X_SECRET="s", X_ENABLED="yes").items():
        monkeypatch.setenv(k, v)

    def held(token):
        with db() as c:
            c.execute("insert or replace into accounts values('x','1','owner',?,?)", (token, now() + 60))

    def current():
        with db() as c:
            return account(c, "x")

    held(cipher.encrypt(b"legacy"))
    pr.renew_x()  # No refresh token and no network call.
    assert pr.unpack_x(current()["token"]) == {"access": "legacy"}
    held(pr.pack_x(dict(access_token="a", refresh_token="one")))
    monkeypatch.setattr(pr, "call", lambda *a, **k: dict(access_token="b", refresh_token="two", expires_in=7200))
    pr.renew_x()
    assert pr.unpack_x(current()["token"]) == {"access": "b", "renew": "two"}
    assert current()["expires"] == now() + 7200
    held(pr.pack_x(dict(access_token="a", refresh_token="one")))

    def refuse(*a, **k):
        raise pr.Fault("Provider rejected")

    monkeypatch.setattr(pr, "call", refuse)
    pr.renew_x()
    assert current()["expires"] == 0


@pytest.fixture
def supabase(monkeypatch):
    import backup
    from types import SimpleNamespace

    store = dict(buckets=[], files={}, status=200)

    def fake(method, address, headers=None, **kw):
        assert address.startswith("https://demo.supabase.co/storage/v1/")
        assert headers["apikey"] == "sb_secret_abcdefgh"
        path = address.split("/storage/v1")[1]
        if store["status"] == 200 and method == "POST":
            if path == "/bucket":
                store["buckets"].append(kw["json"])
            else:
                assert headers["x-upsert"] == "true"
                store["files"][path] = kw["data"]
        return SimpleNamespace(status_code=store["status"], json=lambda: store["buckets"])

    monkeypatch.setattr(backup.requests, "request", fake)
    with db() as c:
        c.execute("delete from backup_log")
    yield store
    with db() as c:
        c.execute("delete from credentials")
        c.execute("delete from backup_log")


SB = dict(SB_URL="https://demo.supabase.co/", SB_KEY="sb_secret_abcdefgh")


def test_backup_and_restore(supabase):
    import backup, sqlite3

    post("/draft", to=["threads"], threads="private caption", due=web.local(now() + 3600, "%Y-%m-%dT%H:%M"))
    post(f"/post/{rows()[0]['post']}/schedule", revision=0)
    post("/draft", to=["threads", "li"], threads="one", li="two")
    with db() as c:
        c.execute("update jobs set state='published' where caption='one'")
        c.execute("update jobs set state='sending' where caption='two'")
    post("/backup/setup", **SB)
    assert supabase["buckets"][0]["public"] is False and len(supabase["files"]) == 2
    data = list(supabase["files"].values())[0]
    assert b"private caption" not in data
    page = client.get("/").text
    assert "Last saved" in page and SB["SB_KEY"] not in page
    assert post("/backup/other").status_code == 404
    post("/backup/off")
    assert not backup.configured()
    source, target = Path(tmp.name) / "b.qfold", Path(tmp.name) / "restored.db"
    target.unlink(missing_ok=True)
    source.write_bytes(data)
    backup.restore(source, target)
    c = sqlite3.connect(target)
    states = dict(c.execute("select caption,state from jobs"))
    c.close()
    assert states == {"private caption": "draft", "one": "published", "two": "review"}
    with pytest.raises(SystemExit):
        backup.restore(source, target)
    source.write_bytes(b"damaged")
    with pytest.raises(SystemExit):
        backup.restore(source, Path(tmp.name) / "other.db")


def test_backup_schedule_and_refusals(supabase):
    import backup

    assert not backup.due()
    post("/backup/setup", SB_URL="https://evil.example", SB_KEY=SB["SB_KEY"])
    post("/backup/setup", SB_URL=SB["SB_URL"], SB_KEY="sb_publishable_abcdefgh")
    assert not backup.configured()
    supabase["buckets"].append(dict(id=backup.BUCKET, public=True))
    post("/backup/setup", **SB)
    assert not supabase["files"] and "public" in backup.status()["note"]
    assert not backup.due()
    advance(3601)
    assert backup.due()
    supabase["buckets"][0]["public"] = False
    assert backup.save() == "" and not backup.due()
    saved = backup.status()["saved"]
    advance(86401)
    assert backup.due()
    supabase["status"] = 401
    assert "key" in backup.save() and backup.status()["saved"] == saved


def test_retry_failed_delivery():
    sample("ig", "threads")
    old = rows()
    assert post(f"/retry/{old[0]['id']}").status_code == 409
    with db() as c:
        c.execute("update jobs set state='failed',note='Too long' where id=?", (old[0]["id"],))
    assert "Edit and try again" in client.get("/").text
    r = post(f"/retry/{old[0]['id']}")
    assert client.get(r.location).status_code == 200
    first, second, copy = rows()
    assert first["state"] == "cancelled" and "Too long" in first["note"]
    assert copy["state"] == "draft" and copy["p"] == "ig" and copy["caption"] == "Frame"
    assert second["state"] == "scheduled" and len(rows()) == 3
    assert post(f"/retry/{old[0]['id']}").status_code == 409


def test_late_posts_wait_for_the_owner():
    sample("threads", "tt")
    with db() as c:
        c.execute("update posts set due=?", (now() - 1600,))
    finish()
    advance(200)  # Past 30 minutes, but already under way.
    finish()
    assert rows()[0]["state"] == "published"  # Within 30 minutes.
    sample_id = len(rows())
    due = web.local(now() + 120, "%Y-%m-%dT%H:%M")
    post("/draft", to=["threads", "li", "sub"], threads="a", li="b", sub="c", due=due)
    id = rows()[-1]["post"]
    post(f"/post/{id}/schedule", revision=0)
    advance(4000)
    for _ in range(6):
        w.tick()
    jobs = {j["p"]: j for j in rows()[sample_id:]}
    assert jobs["threads"]["state"] == jobs["li"]["state"] == "late"
    assert jobs["sub"]["state"] == "manual"  # A reminder is still useful.
    page = client.get("/").text
    assert "Missed its time" in page and "Post now" in page
    post(f"/late/{jobs['threads']['id']}")
    finish()
    advance(40)
    finish()
    assert [j for j in rows() if j["id"] == jobs["threads"]["id"]][0]["state"] == "published"
    assert post(f"/late/{jobs['threads']['id']}").status_code == 409
    post(f"/retry/{jobs['li']['id']}")
    assert rows()[-1]["p"] == "li" and rows()[-1]["state"] == "draft"


def test_late_permission_expires_and_uploads_are_dropped():
    sample("threads")
    advance(4000)
    w.tick()
    j = rows()[0]
    post(f"/late/{j['id']}")
    advance(1900)  # The worker was down again.
    w.tick()
    assert rows()[0]["state"] == "late"
    with db() as c:
        c.execute("update jobs set state='ready',container='old',next=?,lease=0", (now() - 1900,))
    w.tick()
    assert rows()[0]["state"] == "late" and rows()[0]["container"] is None


def test_worker_warning():
    with db() as c:
        c.execute("delete from heartbeat")
    assert client.get("/worker").json == {"alive": False}
    assert 'id="workerDown" role="alert" >' in client.get("/").text
    w.beat()
    assert client.get("/worker").json == {"alive": True}
    assert 'id="workerDown" role="alert" hidden>' in client.get("/").text
    advance(121)
    assert client.get("/worker").json == {"alive": False}
