"""Owner-only inbox. Provider writes only follow an explicit reply confirmation."""

import json
from datetime import datetime
from flask import request, abort
from providers import (
    account,
    db,
    now,
    live,
    api,
    cipher,
    call,
    Fault,
    comments_enabled,
    configured,
)

KINDS = ("comments", "manual", "published", "attention", "agent")
DOTS = ("Pip", "Orbit", "Bloom", "Off")


def preferences(data):
    if not isinstance(data, dict):
        abort(400)
    allowed = dict(
        color=("peach", "iris", "sea", "lime", "rose", "sky"),
        layout=("open", "compact", "focus"),
        motion=("full", "quiet"),
    )
    settings = {}
    for k, choices in allowed.items():
        if data.get(k) not in choices:
            abort(400)
        settings[k] = data[k]
    routes = data.get("routes")
    if not isinstance(routes, dict) or any(routes.get(k) not in DOTS for k in KINDS):
        abort(400)
    settings["routes"] = {k: routes[k] for k in KINDS}
    phrases = data.get("phrases")
    if (
        not isinstance(phrases, list)
        or len(phrases) > 8
        or any(
            not isinstance(s, str) or not 1 <= len(s.strip()) <= 500 for s in phrases
        )
    ):
        abort(400)
    settings["phrases"] = phrases
    return settings


def seed(c):
    if live:
        abort(403)
    for p, r, user, subject, body in [
        (
            "ig",
            "sample-1",
            "ada.frames",
            "First light on the ridge.",
            "That light is beautiful. What time did you start filming?",
        ),
        (
            "threads",
            "sample-2",
            "sol.studio",
            "Where do you watch the sunrise?",
            "From the ferry. Do you plan the shot or wait for the light?",
        ),
        (
            "ig",
            "sample-3",
            "ife.creates",
            "First light on the ridge.",
            "Can you show us how you made the camera move?",
        ),
    ]:
        c.execute(
            "insert or ignore into discussion(p,uid,origin_id,remote,parent,author,body,stamp,subject) values(?,?,?,?,?,?,?,?,?)",
            (p, "simulation", p + "-demo", r, "", user, body, now(), subject),
        )


def attach(app):
    @app.get("/studio")
    def dashboard():
        with db() as c:

            def rows(sql):
                return [dict(r) for r in c.execute(sql)]

            prefs = c.execute("select prefs from studio").fetchone()
            items = rows(
                """select d.*,r.body as reply,r.state as delivery,r.remote as receipt
                from discussion d left join responses r on r.comment=d.id
                order by d.stamp desc,d.id desc"""
            )
            return dict(
                prefs=json.loads(prefs[0]) if prefs else None,
                items=items,
                events=rows("select * from notices order by id desc limit 80"),
                sync=rows("select * from watch"),
                live=live,
                enabled=comments_enabled,
            )

    @app.post("/studio/<action>")
    def mutate(action):
        with db() as c:
            if action == "prefs":
                try:
                    data = json.loads(request.form.get("prefs", "")[:20000])
                except ValueError:
                    abort(400)
                c.execute(
                    "insert or replace into studio values(1,?)",
                    (json.dumps(preferences(data)),),
                )
            elif action == "sample":
                seed(c)
            elif action in ("done", "open", "reply"):
                row = c.execute(
                    "select * from discussion where id=? and mine=0",
                    (request.form.get("id"),),
                ).fetchone()
                if not row:
                    abort(404)
                if action != "reply":
                    c.execute(
                        "update discussion set done=? where id=?",
                        (int(action == "done"), row["id"]),
                    )
                else:
                    body = request.form.get("body", "").strip()
                    if (
                        not body
                        or len(body.encode()) > 500
                        or request.form.get("confirm")
                        != ("send" if live else "simulate")
                    ):
                        abort(400)
                    if live:
                        if not comments_enabled:
                            abort(403)
                        try:
                            auth(c, row["p"], row["uid"])
                        except Fault:
                            abort(409)
                    if not c.execute(
                        "insert or ignore into responses(comment,body,state,due) values(?,?,?,?)",
                        (row["id"], body, "queued" if live else "simulated", now()),
                    ).rowcount:
                        abort(409)
                    if not live:
                        c.execute(
                            "update discussion set done=1 where id=?", (row["id"],)
                        )
            else:
                abort(404)
        return "", 204


def auth(c, p, uid=None):
    a = account(c, p)
    if (
        not a
        or not configured(p)
        or (uid and uid != a["uid"])
        or a["expires"] <= now() + 30
    ):
        raise Fault("Connect the original account with comment permissions.")
    return a, cipher.decrypt(a["token"]).decode()


def collect(p, token, media):
    # Follow provider cursors only, never absolute URLs from a response.
    ig = p == "ig"
    fields = (
        "id,text,timestamp,from,replies{id,text,timestamp,from}"
        if ig
        else "id,text,timestamp,username,replied_to"
    )
    params = {"fields": fields, "limit": 50}
    for page in range(3):
        packet = call(
            "GET",
            api(p) + "/" + media + ("/comments" if ig else "/conversation"),
            token,
            params=params,
        )
        for x in packet["data"]:
            yield x, str((x.get("replied_to") or {}).get("id", ""))
            if ig:
                for y in x.get("replies", {}).get("data", []):
                    yield y, str(x["id"])
        paging = packet.get("paging") or {}
        after = paging.get("cursors", {}).get("after")
        if not paging.get("next") or not after:
            break
        params = dict(params, after=after)


def scan(p):
    if not live or not comments_enabled:
        return
    with db() as c:
        c.execute("insert or ignore into watch(p,due,note) values(?,0,'')", (p,))
        if not c.execute(
            "update watch set due=?,note='Checking comments…' where p=? and due<=?",
            (now() + 900, p, now()),
        ).rowcount:
            return
    wait = 300
    try:
        with db() as c:
            a, token = auth(c, p)
            jobs = c.execute(
                """select remote,caption from jobs where p=? and target=? and state='published'
                and remote is not null order by id desc limit 10""",
                (p, a["uid"]),
            ).fetchall()
        for j in jobs:
            for msg, parent in collect(p, token, j["remote"]):
                author = (
                    (msg.get("from") or {}).get("username")
                    or msg.get("username")
                    or "anonymous"
                )
                own = author.casefold() == a["handle"].casefold()
                stamp = int(
                    datetime.fromisoformat(
                        msg["timestamp"].replace("Z", "+00:00")
                    ).timestamp()
                )
                with db() as c:
                    c.execute(
                        """insert or ignore into discussion(p,uid,origin_id,remote,parent,author,body,stamp,subject,mine)
                     values(?,?,?,?,?,?,?,?,?,?)""",
                        (
                            p,
                            a["uid"],
                            j["remote"],
                            str(msg["id"]),
                            parent,
                            author,
                            msg.get("text") or "[Media]",
                            stamp,
                            j["caption"] or "Media post",
                            int(own),
                        ),
                    )
        note = f"Checked {len(jobs)} posts"
    except Fault as e:
        wait = max(wait, e.retry)
        note = (
            "Rate limited. Waiting."
            if e.retry
            else "Check account and comment permissions."
        )
    except Exception:
        note = "Could not read replies. Check the connection."
    with db() as c:
        c.execute(
            "update watch set due=?,note=?,checked=? where p=?",
            (now() + wait, note, now(), p),
        )


def deliver():
    if not live or not comments_enabled:
        return False
    with db() as c:
        r = c.execute(
            """select r.*,d.uid,d.p,d.remote as parent_id,d.parent from responses r join discussion d on r.comment=d.id
         where r.state in ('queued','processing','sending') and r.due<=? and r.lease<=? order by r.id limit 1""",
            (now(), now()),
        ).fetchone()
        if not r:
            return False
        lease = now() + 120
        c.execute("update responses set lease=? where id=?", (lease, r["id"]))

    def update(state, delay=0, container=None, remote=None):
        with db() as c:
            if not c.execute(
                """update responses set state=?,due=?,lease=0,container=coalesce(?,container),remote=?,
                attempts=attempts+1 where id=? and lease=?""",
                (state, now() + delay, container, remote, r["id"], lease),
            ).rowcount:
                return
            if state == "sent":
                c.execute("update discussion set done=1 where id=?", (r["comment"],))
            if state in ("review", "failed", "sent"):
                c.execute(
                    "insert into notices(kind,detail) values(?,?)",
                    (
                        "published" if state == "sent" else "attention",
                        f"Reply #{r['comment']} · {state}",
                    ),
                )

    if r["state"] == "sending":
        update("review")
        return True
    p = r["p"]
    writing = False
    try:
        with db() as c:
            a, token = auth(c, p, r["uid"])
        base = api(p) + "/"
        if p == "threads":
            if not r["container"]:
                created = call(
                    "POST",
                    base + a["uid"] + "/threads",
                    token,
                    data={
                        "media_type": "TEXT",
                        "reply_to_id": r["parent_id"],
                        "text": r["body"],
                    },
                )
                update("processing", 30, container=str(created["id"]))
                return True
            status = call(
                "GET", base + r["container"], token, params={"fields": "status"}
            )["status"]
            if status != "FINISHED":
                if status == "IN_PROGRESS" and r["attempts"] < 20:
                    update("processing", 30)
                else:
                    update("review")
                return True
            target = a["uid"] + "/threads_publish"
            args = {"creation_id": r["container"]}
        else:
            target = (r["parent"] or r["parent_id"]) + "/replies"
            args = {"message": r["body"]}
        with db() as c:
            auth(c, p, r["uid"])
            if not c.execute(
                "update responses set state='sending' where id=? and lease=?",
                (r["id"], lease),
            ).rowcount:
                return True
        writing = True
        result = call("POST", base + target, token, data=args)
        if not result.get("id"):
            update("review")
        else:
            update("sent", remote=str(result["id"]))
    except Fault as e:
        if writing and e.uncertain:
            update("review")
        elif e.retry and r["attempts"] < 5:
            update(r["state"], max(e.retry, 30 * 2 ** r["attempts"]))
        else:
            update("failed")
    except Exception:
        update("review" if writing else "failed")
    return True


def loop():
    import time

    if not live or not comments_enabled:
        return
    while True:
        try:
            if not deliver():
                for p in ("ig", "threads"):
                    scan(p)
        except Exception:
            pass
        time.sleep(4)
