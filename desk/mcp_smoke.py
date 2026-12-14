"""Run separately with the optional MCP Python SDK. Uses only a temporary dry-run DB."""

import asyncio
import json
import os
import secrets
import tempfile
import threading
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from cryptography.fernet import Fernet
from werkzeug.security import generate_password_hash
from werkzeug.serving import make_server
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client


async def exercise(url, token):
    async with streamablehttp_client(
        url, headers={"Authorization": "Bearer " + token}
    ) as (reader, writer, _):
        async with ClientSession(reader, writer) as client:
            hello = await client.initialize()
            assert hello.serverInfo.name == "QFold"
            tools = await client.list_tools()
            assert len(tools.tools) == 5
            print(hello.protocolVersion, [t.name for t in tools.tools])

            async def call(name, **args):
                reply = await client.call_tool(name, args)
                assert not reply.isError
                result = json.loads(reply.content[0].text)
                assert result["mode"] == "dry"
                return result["result"]

            draft = await call(
                "create_threads_draft",
                text="Simulated sunrise",
                request_key=secrets.token_hex(),
            )
            assert await call("drafts") == [draft]
            due = datetime.now(ZoneInfo("Africa/Lagos")) + timedelta(minutes=10)
            args = dict(
                post=draft["post"],
                revision=draft["revision"],
                lagos=due.strftime("%Y-%m-%dT%H:%M"),
                request_key=secrets.token_hex(),
            )
            scheduled = await call("schedule", **args)
            assert await call("schedule", **args) == scheduled
            assert scheduled["channels"]["threads"]["state"] == "scheduled"
            assert await call("status", post=draft["post"]) == scheduled
            assert await call("reminders") == []
            print("PASS · draft, schedule, retry, status, reminders")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        password = secrets.token_urlsafe()
        server = make_server("127.0.0.1", 0, None, threaded=True)
        url = f"http://127.0.0.1:{server.server_port}"
        os.environ.update(
            DATA=folder,
            PUBLISH="dry",
            ORIGIN=url,
            SESSION_KEY=secrets.token_hex(),
            TOKEN_KEY=Fernet.generate_key().decode(),
            OWNER_HASH=generate_password_hash(password),
        )
        from app import app

        server.app = app
        web = app.test_client()
        web.get("/login")

        def submit(path, **fields):
            with web.session_transaction() as session:
                fields["csrf"] = session["csrf"]
            return web.post(path, data=fields)

        assert submit("/login", password=password).status_code == 302
        token = submit("/agent/key", scope="schedule").json["token"]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            asyncio.run(exercise(url + "/mcp", token))
        finally:
            server.shutdown()
            thread.join()
            server.server_close()
