from providers import *
import channels


def handoff(j):
    return j["p"] in handoffs and (
        j["p"] not in optional or j["target"] in (None, "simulation")
    )


def too_late(j):
    """Nothing is published yet and the worker missed its moment by too long.

    Once started, count from the next planned step. A slow upload is not late."""
    if j["state"] not in ("scheduled", "processing", "ready"):
        return False
    expected = j.get("due" if j["state"] == "scheduled" else "next")
    if not expected or expected >= now() - LATE:
        return False
    with db() as c:
        return not c.execute(
            "select 1 from late_ok where job=? and until>?", (j["id"], now())
        ).fetchone()


def beat():
    with db() as c:
        c.execute("insert or replace into heartbeat values(1,?)", (now(),))


def claim():
    with db() as c:
        j = c.execute(
            """select jobs.*,asset,due from jobs join posts on post=posts.id
  where state in ('scheduled','processing','ready','sending','checking','linking')
  and next<=? and lease<=? and not exists(select 1 from limits where limits.p=jobs.p and until>?)
  order by next,jobs.id limit 1""",
            (now(), now(), now()),
        ).fetchone()
        if not j:
            return
        j = dict(j)
        j["fence"] += 1
        c.execute(
            "update jobs set lease=?,fence=? where id=?",
            (now() + (900 if j["p"] in connectors and not handoff(j) else 120), j["fence"], j["id"]),
        )
        return j


def save(j, state, note="", delay=0, hold=0, **fields):
    fields.update(state=state, note=note, next=now() + delay, lease=hold)
    with db() as c:
        return c.execute(
            "update jobs set "
            + ",".join(k + "=?" for k in fields)
            + " where id=? and fence=?",
            (*fields.values(), j["id"], j["fence"]),
        ).rowcount


def run(j):
    p, s = j["p"], j["state"]
    if handoff(j):
        return save(j, "manual")
    if too_late(j):
        # Unpublished uploads are dropped, because provider upload sessions expire.
        return save(
            j,
            "late",
            "More than 30 minutes past its time, so it was not posted.",
            container=None,
            started=None,
            tries=0,
        )
    if p in connectors:
        return channels.run(j, save)
    checking = s in ("sending", "checking")
    if checking and p == "x":
        return save(j, "review", "Check X for a possible post before taking action.")
    step = (
        "check"
        if checking
        else (
            "link"
            if s == "linking"
            else (
                "publish"
                if s == "ready" or p == "x"
                else "poll" if j["container"] else "create"
            )
        )
    )
    try:
        attempted = False
        token = ""
        if live:
            with db() as c:
                a = account(c, p)
            if (
                not configured(p)
                or not a
                or a["uid"] != j["target"]
                or a["expires"] <= now() + 30
            ):
                raise Fault("Reconnect the original profile to continue.", expired=True)
            token = (
                unpack_x(a["token"])["access"]
                if p == "x"
                else cipher.decrypt(a["token"]).decode()
            )
            if p != "x" and a["expires"] < now() + 604800:
                d = refresh(p, token)
                token = d["access_token"]
                with db() as c:
                    c.execute(
                        "update accounts set token=?,expires=? where p=? and token=?",
                        (
                            cipher.encrypt(token.encode()),
                            now() + int(d["expires_in"]),
                            p,
                            a["token"],
                        ),
                    )
        if step == "publish":
            if not save(j, "sending", hold=now() + 120, delay=120):
                return
        attempted = True
        result = provider(step, j, token)
        if not result or result == "None":
            if step != "link":
                raise Fault("Missing response ID or status", 30, True)
        if step == "create":
            return save(
                j,
                "processing",
                container=result,
                started=now(),
                delay=(30 if p == "threads" else 5) if live else 3,
                tries=0,
            )
        if step in ("check", "poll"):
            if result == "PUBLISHED":
                # Threads documents identical creation_id as an ID lookup after PUBLISHED.
                if p == "threads" and live:
                    remote = provider("publish", j, token)
                    if remote and remote != "None":
                        return save(j, "linking", remote=remote, tries=0)
                return save(
                    j,
                    "published",
                    "Provider confirmed publication. Check profile for ID and link.",
                )
            if checking:
                return save(
                    j,
                    "review",
                    "Acceptance unclear. Check the profile before posting again.",
                )
            if result == "FINISHED":
                return save(j, "ready", tries=0)
            if result == "IN_PROGRESS" and now() - j["started"] < 300:
                return save(j, "processing", delay=60)
            return save(
                j,
                "failed",
                "Processing failed or timed out. Check the file and create a new draft.",
            )
        if step == "publish":
            return save(j, "linking", remote=result, tries=0)
        return save(j, "published", link=result if safe(result) else None)
    except Exception as err:
        e = (
            err
            if isinstance(err, Fault)
            else Fault("Unexpected provider response", 30, True)
        )
        if (
            e.expired
            and live
            and a
            and a["uid"] == j["target"]
            and str(e).startswith("Access")
        ):
            with db() as c:
                c.execute(
                    "update accounts set expires=0 where p=? and token=?",
                    (p, a["token"]),
                )
        if str(e) == "Rate limit":
            with db() as c:
                c.execute(
                    "insert or replace into limits values(?,?)", (p, now() + e.retry)
                )
        if attempted and step == "publish" and e.uncertain:
            return save(j, "checking", "Verifying possible acceptance", delay=60)
        if e.retry and j["tries"] < 5:
            delay = max(e.retry, 30 * 2 ** j["tries"])
            return save(
                j,
                s,
                str(e) + ". Retrying in " + str(delay) + "s",
                delay,
                tries=j["tries"] + 1,
            )
        if step == "link":
            return save(j, "published", "Link unavailable. Use the post ID.")
        if checking:
            return save(j, "review", "Check the profile for a possible post.")
        return save(j, "reconnect" if e.expired else "failed", str(e))


def tick():
    j = claim()
    if j:
        run(j)
    return j


def maintain():
    """Renew Meta tokens even when the queue is empty."""
    if not live:
        return
    for p in ("ig", "threads"):
        with db() as c:
            a = account(c, p)
            if not configured(p) or not a or not now() < a["expires"] < now() + 864000:
                continue
            if c.execute(
                "select 1 from limits where p=? and until>?", (p, now())
            ).fetchone():
                continue
        try:
            d = refresh(p, cipher.decrypt(a["token"]).decode())
            with db() as c:
                c.execute(
                    "update accounts set token=?,expires=? where p=? and token=?",
                    (
                        cipher.encrypt(d["access_token"].encode()),
                        now() + int(d["expires_in"]),
                        p,
                        a["token"],
                    ),
                )
        except Fault as e:
            with db() as c:
                if e.expired:
                    c.execute(
                        "update accounts set expires=0 where p=? and token=?",
                        (p, a["token"]),
                    )
                if e.retry:
                    c.execute(
                        "insert or replace into limits values(?,?)",
                        (p, now() + e.retry),
                    )
        except (KeyError, ValueError):
            continue


if __name__ == "__main__":
    import threading, conversation, backup

    threading.Thread(target=conversation.loop, daemon=True).start()
    threading.Thread(target=channels.notify_loop, daemon=True).start()
    threading.Thread(target=backup.loop, daemon=True).start()
    progress = [now()]

    def pulse():
        # A long upload is still progress. A stuck loop is not.
        while True:
            try:
                if now() - progress[0] < 1000:
                    beat()
            except Exception:
                pass
            time.sleep(15)

    threading.Thread(target=pulse, daemon=True).start()
    renewal = 0
    refresh_extra = 0
    while True:
        progress[0] = now()
        if now() >= refresh_extra:
            channels.renew()
            if live:
                try:
                    renew_x()
                except Exception:
                    pass  # Never stop the queue. Try again on the next pass.
            refresh_extra = now() + 90
        if now() >= renewal:
            maintain()
            renewal = now() + 21600
        if not tick():
            time.sleep(2)
