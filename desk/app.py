from flask import (
    Flask,
    session,
    request,
    redirect,
    render_template,
    abort,
    send_file,
    flash,
)
from werkzeug.security import check_password_hash
from itsdangerous import BadSignature
from datetime import datetime
from zoneinfo import ZoneInfo
from providers import *
from validation import validate, prepare, tiktok_privacy
import logging, hmac, channels, json, backup

logging.disable(logging.CRITICAL)
app = Flask(__name__)
app.config.update(
    SECRET_KEY=env["SESSION_KEY"] + mode,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=origin.startswith("https:"),
    MAX_CONTENT_LENGTH=302000000,
    PERMANENT_SESSION_LIFETIME=43200,
)
owner = env["OWNER_HASH"]
zone = ZoneInfo("Africa/Lagos")


def local(ts, fmt="%a %d %b %Y · %H:%M"):
    return datetime.fromtimestamp(ts, zone).strftime(fmt) if ts else "Unscheduled"


@app.before_request
def guard():
    if request.endpoint in ("static", "fetch", "mcp") or (
        request.path == "/mcp" and not request.endpoint
    ):
        return
    if request.endpoint != "login" and not session.get("owner"):
        return redirect("/login")
    if request.method == "POST" and (
        request.headers.get("Origin", origin) != origin
        or not session.get("csrf")
        or not hmac.compare_digest(session["csrf"], request.form.get("csrf", ""))
    ):
        abort(403)


@app.after_request
def protect(r):
    r.headers.update(
        {
            "Cache-Control": "private, no-store",
            "Referrer-Policy": "strict-origin",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; img-src 'self' blob:; media-src 'self' blob:",
        }
    )
    return r


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        with db() as c:
            c.execute("delete from failures where at<?", (now() - 600,))
            if c.execute("select count(*) from failures").fetchone()[0] >= 8:
                abort(429)
            c.execute("insert into failures values(?)", (now(),))
        if check_password_hash(owner, request.form["password"]):
            session.clear()
            session.update(owner=True, csrf=secrets.token_hex(32))
            session.permanent = True
            return redirect("/")
        flash("Incorrect passphrase.")
    session.setdefault("csrf", secrets.token_hex(32))
    return render_template("desk.html", login=True)


@app.post("/logout")
def logout():
    session.clear()
    return redirect("/login")


@app.get("/fetch/<proof>")
def fetch(proof):
    try:
        file, end = signer.loads(proof)
    except BadSignature:
        abort(404)
    if end <= now():
        abort(404)
    return send_file(root / file, conditional=True)


@app.get("/asset/<file>")
def asset(file):
    if not re.fullmatch("[0-9a-f]{32}\\.(jpg|png|mp4)", file):
        abort(404)
    return send_file(root / file, as_attachment="download" in request.args)


@app.post("/connect/<p>")
def connect(p):
    if (p not in scopes and p not in connectors) or not configured(p):
        abort(400)
    if p in ("tg", "med"):
        try:
            save_account(p, channels.connect(p))
        except Exception as e:
            flash(
                str(e)
                if isinstance(e, Fault)
                else names[p] + " verification failed. Check the saved settings."
            )
        return redirect("/#connections")
    state = secrets.token_urlsafe()
    verifier = secrets.token_urlsafe(48)
    session["oauth"] = [p, state, verifier]
    with db() as c:
        c.execute("delete from nonces where expires<=?", (now(),))
        c.execute("insert into nonces values(?,?)", (state, now() + 600))
    return redirect(
        channels.authorization(p, state)
        if p in connectors
        else authorize(p, state, verifier)
    )


patterns = {
    "IG_VERSION": r"v[0-9]{1,3}\.[0-9]",
    "FB_VERSION": r"v[0-9]{1,3}\.[0-9]",
    "LI_VERSION": r"20[0-9]{4}",
    "FB_PAGE_ID": r"[0-9]{1,30}",
    "TG_CHANNEL": r"@[A-Za-z0-9_]{4,32}|-?[0-9]{1,20}",
    "X_ENABLED": r"yes",
    "SB_URL": r"https://[a-z0-9-]{1,63}\.supabase\.co",
    "SB_KEY": r"sb_secret_[A-Za-z0-9_-]{8,500}|eyJ[A-Za-z0-9._-]{20,2000}",
}


@app.post("/setup/<p>")
def setup(p):
    """Save provider settings encrypted, then continue to the provider."""
    keys = setup_keys(p) if p in names else []
    if not keys:
        abort(404)
    if "clear" in request.form:
        with db() as c:
            c.executemany("delete from credentials where k=?", [(k,) for k in keys])
        flash("Removed the saved " + names[p] + " settings.")
        return redirect("/#connections")
    fresh = {k: request.form.get(k, "").strip() for k in keys}
    fresh = {k: v for k, v in fresh.items() if v}
    for k, v in fresh.items():
        if not re.fullmatch(patterns.get(k, r"[\x21-\x7e]{1,2048}"), v):
            flash("Check the format of " + k + ". Nothing was saved.")
            return redirect("/#connections")
    with db() as c:
        c.executemany(
            "insert or replace into credentials values(?,?)",
            [(k, cipher.encrypt(v.encode())) for k, v in fresh.items()],
        )
    if not configured(p):
        missing = [k for k in keys if not env.get(k) or env.get(k) == "no"]
        flash(names[p] + " still needs " + ", ".join(missing) + ".")
        return redirect("/#connections")
    return connect(p)


@app.post("/backup/<action>")
def backups(action):
    keys = ["SB_URL", "SB_KEY"]
    if action == "off":
        with db() as c:
            c.executemany("delete from credentials where k=?", [(k,) for k in keys])
        flash("Backups are off. Existing copies stay in Supabase.")
        return redirect("/#connections")
    if action == "setup":
        fresh = {k: request.form.get(k, "").strip().rstrip("/") for k in keys}
        fresh = {k: v for k, v in fresh.items() if v}
        if not all(re.fullmatch(patterns[k], v) for k, v in fresh.items()):
            flash("Use your project URL and its secret key, not the publishable key.")
            return redirect("/#connections")
        with db() as c:
            c.executemany(
                "insert or replace into credentials values(?,?)",
                [(k, cipher.encrypt(v.encode())) for k, v in fresh.items()],
            )
    elif action != "now":
        abort(404)
    if not backup.configured():
        flash("Backups need both the project URL and the secret key.")
    else:
        flash(backup.save() or "Backup saved to Supabase.")
    return redirect("/#connections")


@app.get("/callback/<p>")
def finish(p):
    auth = session.pop("oauth", None)
    if (
        not auth
        or p != auth[0]
        or not hmac.compare_digest(auth[1], request.args.get("state", ""))
    ):
        abort(403)
    with db() as c:
        if not c.execute(
            "delete from nonces where id=? and expires>?", (auth[1], now())
        ).rowcount:
            abort(403)
    try:
        record = (
            channels.connect(p, request.args["code"])
            if p in connectors
            else exchange(p, request.args["code"], auth[2])
        )
        save_account(p, record)
    except Exception as e:
        flash(
            str(e)
            if isinstance(e, Fault)
            else "Connection failed. Check your permissions and account type."
        )
    return redirect("/#connections")


def save_account(p, record):
    with db() as c:
        c.execute("insert or replace into accounts values(?,?,?, ?,?)", record)
        c.execute(
            "update jobs set state='scheduled',next=?,note='' where state='reconnect' and p=? and target=?",
            (now(), p, record[1]),
        )
    flash("Connected · " + record[2])


@app.post("/disconnect/<p>")
def disconnect(p):
    with db() as c:
        c.execute("delete from accounts where p=?", (p,))
    return redirect("/#connections")


def getpost(c, id):
    row = c.execute("select * from posts where id=?", (id,)).fetchone()
    if not row:
        abort(404)
    jobs = c.execute("select * from jobs where post=?", (id,)).fetchall()
    return dict(
        row,
        jobs=jobs,
        options=channels.options(c, id),
        caps={j["p"]: j["caption"] for j in jobs},
        editable=all(
            j["state"]
            in ("draft", "scheduled", "reconnect", "processing", "ready", "manual", "late")
            and j["lease"] <= now()
            for j in jobs
        ),
    )


@app.get("/")
def home():
    with db() as c:
        posts = [
            getpost(c, r[0])
            for r in c.execute("select id from posts order by due is null,due,id desc")
        ]
        agent_info = c.execute("select scope,expires,seen from agent").fetchone()
        agent_history = c.execute(
            "select post,action,created from agent_actions order by rowid desc limit 5"
        ).fetchall()
        endpoint = origin + "/mcp"
        accounts = {a["p"]: a for a in c.execute("select * from accounts")}
        edit = getpost(c, request.args["edit"]) if "edit" in request.args else None
        if edit and not edit["editable"]:
            abort(409)
    return render_template(
        "desk.html",
        **locals(),
        live=live,
        names=names,
        extra=extra,
        alive=worker_alive(),
        backup_on=backup.configured(),
        backup_status=backup.status(),
        connectors=connectors,
        manual=[p for p in names if not automatic(p, accounts.get(p))],
        setup_keys=setup_keys,
        tiktok_privacy=tiktok_privacy,
        saved=lambda k: bool(env.get(k)),
        tg_alerts=channels.alert_enabled(),
        configured=configured,
        local=local,
        media=media,
        now=now()
    )


def check(c, id):
    row = getpost(c, id)
    if not row["editable"] or str(row["revision"]) != request.form["revision"]:
        abort(409)
    c.execute("update posts set revision=revision+1 where id=?", (id,))
    return row


@app.post("/draft")
def draft():
    f = request.form
    id = f.get("id")
    caps = {p: f.get(p, "").strip() for p in names if p in f.getlist("to")}
    file = request.files.get("file")
    fresh = None
    try:
        if not caps:
            raise ValueError("Choose a destination.")
        if file:
            ext = Path(file.filename).suffix.lower()
            if ext == ".jpeg":
                ext = ".jpg"
            if ext not in (".mp4", ".jpg", ".png"):
                raise ValueError("Choose JPEG, PNG or MP4.")
            fresh = secrets.token_hex(16) + ext
            file.save(root / fresh)
            if (root / fresh).stat().st_size > 300000000:
                raise ValueError("300 MB maximum.")
            prepare(fresh)
        due = (
            int(
                datetime.strptime(f["due"], "%Y-%m-%dT%H:%M")
                .replace(tzinfo=zone)
                .timestamp()
            )
            if f.get("due")
            else None
        )
        with db() as c:
            if id:
                old = check(c, id)
                file = fresh or ("" if f.get("remove") else old["asset"])
                c.execute("update posts set asset=?,due=? where id=?", (file, due, id))
                c.execute("delete from jobs where post=?", (id,))
            else:
                id = c.execute(
                    "insert into posts(asset,due) values(?,?)", (fresh or "", due)
                ).lastrowid
            c.execute(
                "insert or replace into post_options values(?,?)",
                (id, json.dumps(channels.form_options(f, caps))),
            )
            c.executemany(
                "insert into jobs(post,p,caption) values(?,?,?)",
                [(id, p, t) for p, t in caps.items()],
            )
        fresh = None
        return redirect("/#post" + str(id))
    except ValueError as e:
        flash(str(e))
        return redirect("/")
    finally:
        if fresh:
            (root / fresh).unlink(missing_ok=True)


@app.post("/post/<int:id>/<action>")
def change(id, action):
    try:
        with db() as c:
            row = check(c, id)
            if action == "cancel":
                c.execute(
                    "update jobs set state='cancelled',note='' where post=?", (id,)
                )
            elif action == "schedule":
                schedule(c, row)
            else:
                abort(404)
    except ValueError as e:
        flash(str(e))
    return redirect("/#post" + str(id))


@app.post("/manual/<int:id>")
def manual(id):
    link = request.form.get("link", "")
    if link and not safe(link):
        abort(400)
    with db() as c:
        if not c.execute(
            "update jobs set state='published',link=? where id=? and p in ('tt','sub','med','red') and state='manual'",
            (link, id),
        ).rowcount:
            abort(409)
    return redirect("/#queue")


@app.post("/late/<int:id>")
def post_late(id):
    """The owner still wants this one. Allow it for another 30 minutes."""
    with db() as c:
        if not c.execute(
            "update jobs set state='scheduled',next=?,note='' where id=? and state='late'",
            (now(), id),
        ).rowcount:
            abort(409)
        c.execute("insert or replace into late_ok values(?,?)", (id, now() + LATE))
    return redirect("/#queue")


@app.get("/worker")
def worker_status():
    return {"alive": worker_alive()}


@app.post("/retry/<int:id>")
def retry(id):
    """Copy one failed or missed delivery to a new draft. Neither was ever accepted."""
    with db() as c:
        j = c.execute("select * from jobs where id=? and state in ('failed','late')", (id,)).fetchone()
        if not j:
            abort(409)
        fresh = c.execute(
            "insert into posts(asset) select asset from posts where id=?", (j["post"],)
        ).lastrowid
        c.execute(
            "insert into jobs(post,p,caption) values(?,?,?)", (fresh, j["p"], j["caption"])
        )
        c.execute(
            "insert into post_options select ?,settings from post_options where post=?",
            (fresh, j["post"]),
        )
        c.execute(
            "update jobs set state='cancelled',note=? where id=?",
            (("Failed" if j["state"] == "failed" else "Missed its time") + f". Copied to #{fresh:03d}. " + (j["note"] or ""), id),
        )
    return redirect(f"/?edit={fresh}#composer")


@app.post("/stop/<int:id>")
def stop(id):
    with db() as c:
        if not c.execute(
            """update jobs set state='cancelled',note='' where id=?
          and state in ('reconnect','scheduled','processing','ready','manual','late') and lease<=? and remote is null""",
            (id, now()),
        ).rowcount:
            abort(409)
        c.execute(
            "update posts set revision=revision+1 where id=(select post from jobs where id=?)",
            (id,),
        )
    return redirect("/#queue")


def schedule(c, row, manual=()):
    id = row["id"]
    if any(j["state"] != "draft" for j in row["jobs"]):
        abort(409)
    if not row["due"] or row["due"] <= now():
        raise ValueError("Edit the draft to choose a future Lagos time.")
    direct = [
        p for p in row["caps"] if p not in manual and automatic(p, account(c, p))
    ]
    validate(row["caps"], row["asset"], row["options"], direct)
    for p in row["caps"]:
        a = account(c, p)
        if live and p in optional and a and p not in direct and p not in manual:
            raise ValueError(
                "Reconnect "
                + names[p]
                + " first, or disconnect it to use the manual handoff."
            )
        if p == "x" and not configured(p):
            raise ValueError("X is disabled.")
        if live and p not in handoffs and (not a or not configured(p) or a["expires"] <= now()):
            raise ValueError("Connect " + names[p] + " first.")
        c.execute(
            "update jobs set target=?,next=?,state='scheduled' where post=? and p=?",
            (
                (
                    a["uid"]
                    if a and p in direct and (live or p in optional)
                    else "simulation"
                ),
                row["due"],
                id,
                p,
            ),
        )


from agent import attach

attach(app, getpost, schedule, local)

import conversation

conversation.attach(app)
