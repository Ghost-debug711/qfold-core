"""Offline smoke test with temporary owner, local server, worker and real Chromium."""

import tempfile, subprocess, os, secrets, time, sqlite3, shutil
from pathlib import Path
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from playwright.sync_api import sync_playwright
from cryptography.fernet import Fernet
from werkzeug.security import generate_password_hash

with tempfile.TemporaryDirectory() as folder:
    origin = "http://127.0.0.1:18786"
    password = secrets.token_urlsafe()
    config = dict(
        os.environ,
        DATA=folder,
        PUBLISH="dry",
        ORIGIN=origin,
        SESSION_KEY=secrets.token_hex(),
        TOKEN_KEY=Fernet.generate_key().decode(),
        OWNER_HASH=generate_password_hash(password),
    )
    file = folder + "/sample.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "testsrc2=s=360x640:r=30:d=4",
            "-c:v",
            "libx264",
            file,
        ],
        check=True,
    )
    procs = []
    try:
        for cmd in [
            "python -m gunicorn -b 127.0.0.1:18786 app:app",
            "python worker.py",
        ]:
            procs.append(subprocess.Popen(cmd.split(), env=config))
            time.sleep(0.8)
        with sync_playwright() as pl:
            b = pl.chromium.launch(executable_path=shutil.which("chromium"))
            page = b.new_page(
                viewport={"width": 390, "height": 844},
                is_mobile=True,
                timezone_id="America/New_York",
            )
            page.set_default_timeout(7000)
            page.goto(origin)
            page.wait_for_timeout(1100)
            page.screenshot(path="/tmp/access.png")
            home_mode = ".qbar .appearance select"
            dashboard_mode = "header .appearance select"
            def theme(browser_page):
                return browser_page.locator("html").get_attribute("data-theme")
            page.emulate_media(color_scheme="dark")
            page.wait_for_selector("html[data-theme=dark]",state="attached")
            assert theme(page) == "dark"
            page.select_option(home_mode, "light")
            page.reload()
            assert theme(page) == "light"
            page.select_option(home_mode, "dark")
            page.emulate_media(color_scheme="light")
            assert theme(page) == "dark"
            page.wait_for_timeout(500)
            page.screenshot(path="/tmp/qfold-night-phone.png")
            page.emulate_media(reduced_motion="reduce")
            page.click("[data-guided]")
            page.wait_for_selector('#story.guided[data-page="2"]')
            page.click(".free")
            page.click(".faqOpen")
            page.click("#answers .playTour")
            page.wait_for_timeout(1300)
            assert page.locator('#tour video').evaluate('v=>v.currentTime > 0.2')
            page.click("#tour .exit")
            # Interactions in the signed-out tour only affect the sample post.
            page.emulate_media(reduced_motion="reduce")
            page.click("#answers details:nth-of-type(2) summary")
            assert page.is_visible("#answers details:nth-of-type(2) p")
            page.click("#answers .exit")
            page.click("[data-exit-tour]")
            page.click("[data-lab='7']")
            page.select_option("#labStep", "0")
            page.locator(".demoConnect").first.click()
            assert page.locator(".demoConnect").first.inner_text() == "Connected"
            page.select_option("#labStep", "2")
            page.fill('[data-caption="threads"]', "Sample only")
            page.click(".example:visible .demoNext")
            page.click('[data-preview="threads"]')
            assert page.inner_text(".captionResult") == "Sample only"
            page.select_option("#labStep", "4")
            page.click('[data-hour="13:00"]')
            page.click(".example:visible .demoNext")
            page.wait_for_selector(".example:visible h3:has-text('13:00 WAT')")
            page.click(".example:visible [data-simulate]")
            page.wait_for_selector(".example:visible [data-state]:has-text('Scheduled')")
            page.select_option("#labStep", "7")
            page.locator("[data-scope]").last.click()
            assert "Schedule eligible" in page.inner_text(".scopeResult")
            page.select_option("#labStep", "10")
            page.locator("[data-chart]").last.click()
            assert page.inner_text(".total") == "7 scheduled"
            page.select_option("#labStep", "11")
            page.locator("[data-device]").last.click()
            assert page.is_visible(".device.phone")
            page.click(".labHead .exit")
            page.emulate_media(reduced_motion="no-preference")
            page.click(".qbar .signin")
            page.fill("[type=password]", password)
            page.click("#owner .primary")
            page.wait_for_selector('.qbar a[href="#overview"]')
            page.click('[data-guided]')
            page.wait_for_selector('#story.guided[data-page="2"]')
            for _ in range(35):
                if page.locator("video.clip").first.evaluate("v=>v.currentTime>.2"):
                    break
                page.wait_for_timeout(100)
            else:
                raise AssertionError("Guided video failed to play")
            page.mouse.wheel(0, 860)
            page.wait_for_timeout(320)
            assert page.get_attribute("#story", "data-page") == "2"
            page.locator(".nextFilm").first.click()
            page.wait_for_selector('#story:not(.guided)[data-page="3"]')
            page.locator(".tryHere").nth(1).click()
            assert page.input_value("#labStep") == "1"
            page.click(".labHead .exit")
            page.click(".word")
            page.click('.qbar a[href="#overview"]')
            page.wait_for_selector('#overview')
            page.wait_for_timeout(1100)
            assert theme(page) == "dark"
            assert page.input_value(dashboard_mode) == "dark"
            page.screenshot(path="/tmp/qfold-dark-mobile.png")
            assert page.inner_text('#volume')=='0'
            page.screenshot(path='/tmp/empty.png')
            page.click('.personal[href="#inbox/style"]')
            page.click('#swatches [value="iris"]')
            page.wait_for_selector('#studioStatus:has-text("saved")')
            page.click('#layouts [value="compact"]')
            page.click('.studioTabs [data-panel="alerts"]')
            page.select_option('#routing select[aria-label="New comments"]','Bloom')
            page.click('.studioTabs [data-panel="talk"]')
            page.click('#examples')
            page.locator('#threadsList button').first.click()
            page.fill('#answer', 'We woke up before dawn.')
            page.click('#savePhrase')
            page.click('#sendAnswer')
            page.click('#confirmed')
            page.wait_for_selector('#timeline .mine')
            page.reload()
            page.locator('#threadsList button').first.click()
            page.wait_for_selector('#timeline .mine')
            assert page.get_attribute('body','data-color')=='iris'
            assert page.input_value('#routing select[aria-label="New comments"]')=='Bloom'
            assert page.evaluate("document.documentElement.scrollWidth<=390")
            page.screenshot(path='/tmp/qInbox.png')
            page.click('nav a[href="#connections"]')
            page.locator('#connections summary').first.click()
            assert page.is_visible('#connections details[open] code')
            assert '/callback/ig' in page.inner_text('#connections details[open]')
            page.click('nav a[href="#agent"]')
            page.wait_for_selector("#copyUrl", state="visible")
            assert page.evaluate("document.querySelector('#copyUrl').getBoundingClientRect().width>=76")
            assert page.evaluate("document.documentElement.scrollWidth<=390")
            page.on("dialog",lambda d:d.accept())
            page.click('#issue button')
            page.wait_for_selector("#keyDialog[open]")
            token=page.input_value("#keyDialog input")
            reply=page.request.post(origin+"/mcp",headers={"Authorization":"Bearer "+token},data={"jsonrpc":"2.0","id":1,"method":"tools/list"})
            assert [t["name"] for t in reply.json()["result"]["tools"]]==["reminders"]
            page.click('#doneKey')
            page.wait_for_selector(".bridge:has-text('Agent seen')")
            page.click('form[action="/agent/key"]:not(#issue) button')
            page.wait_for_selector(".bridge:has-text('No key issued')")
            page.click('nav a[href="#overview"]')
            page.click('.new')
            assert not page.is_visible('.chips label:has(input[value=yt])')
            page.click('#moreChannels')
            for key in ('yt','pin','sub'):
                page.click(f'.chips label:has(input[value={key}])')
            page.fill('#caption_all', 'First words')
            page.click('#tab_threads')
            page.fill('#caption_threads', 'Keep this version')
            page.click('#tab_all')
            page.fill('#caption_all', 'Base caption')
            assert 'Threads' in page.inner_text('#sharedHint')
            assert page.input_value('#caption_yt') == 'Base caption'
            assert page.input_value('#caption_threads') == 'Keep this version'
            assert page.input_value('#caption_fb') == ''
            assert page.text_content('#yt output').startswith('12 /')
            page.click('#tab_yt')
            page.fill('[name=yt_title]', 'Test reel')
            page.select_option('[name=yt_audience]', 'no')
            page.click('#tab_pin')
            page.fill('[name=pin_board]', '2345')
            page.click('#review')
            page.select_option('#proof select','yt')
            assert 'Test reel · private' in page.inner_text('#extraProof')
            page.select_option('#proof select','pin')
            assert 'Board 2345' in page.inner_text('#extraProof')
            page.select_option('#proof select','sub')
            assert 'Manual' in page.inner_text('#proof small')
            page.click('#proof button')
            for key in ('yt','pin','sub'):
                page.click(f'.chips label:has(input[value={key}])')
            page.click('#tab_ig')
            page.fill("[name=ig]", "A study in light.")
            page.click('#tab_threads')
            page.fill("[name=threads]", "What catches your eye first?")
            page.locator("#composer h1").click()
            page.wait_for_timeout(1100)
            page.screenshot(path="/tmp/compose.png")
            page.click('[data-tomorrow="20:00"]')
            tomorrow = datetime.now(ZoneInfo('Africa/Lagos')).date()+timedelta(days=1)
            assert page.input_value('[name=due]') == tomorrow.isoformat() + 'T20:00'
            page.fill('[name=due]', '')
            page.select_option(dashboard_mode, "system")
            assert theme(page) == "light"
            assert page.input_value(home_mode) == "system"
            page.select_option(dashboard_mode, "dark")
            assert page.input_value("[name=ig]") == "A study in light."
            page.click("#review")
            page.select_option("#proof select","threads")
            assert "What catches" in page.inner_text("#proof p")
            page.click("#proof button")
            page.click("nav a[href='#queue']")
            page.click("#next")
            page.click('#useDate')
            page.wait_for_selector('#composer')
            assert page.input_value('[name=due]').endswith('T12:00')
            page.click("nav a[href='#queue']")
            page.click("#reset")
            page.click("nav a[href='#composer']")
            assert page.input_value("[name=ig]")=="A study in light."
            page.wait_for_timeout(300)  # Changing tabs returns to the top first.
            page.locator("#composer .primary").evaluate("b=>b.scrollIntoView({block:'center'})")
            page.wait_for_timeout(500)
            assert page.evaluate("document.querySelector('#composer .primary').getBoundingClientRect().bottom <= document.querySelector('nav').getBoundingClientRect().top")
            page.set_viewport_size({"width":320,"height":640})
            assert page.evaluate("document.documentElement.scrollWidth<=320")
            page.set_viewport_size({"width":390,"height":844})
            page.set_input_files("[name=file]", file)
            page.click("#clear")
            assert page.locator("#preview video").count()==0
            page.set_input_files("[name=file]", file)
            due = datetime.fromtimestamp(time.time() + 3600, ZoneInfo("Africa/Lagos"))
            page.fill("[name=due]", due.strftime("%Y-%m-%dT%H:%M"))
            assert page.locator("#preview video").count() == 1
            assert page.evaluate("document.documentElement.scrollWidth<=390")
            page.click("#composer .primary")
            page.wait_for_selector("article")
            assert due.strftime("%H:%M WAT") in page.inner_text("article")
            page.click("article .primary")
            page.wait_for_selector(".scheduled")
            assert page.evaluate("document.documentElement.scrollWidth<=390")
            page.select_option("#status","draft")
            assert page.locator("article:visible").count()==0
            page.select_option("#status","scheduled")
            page.select_option("#platform","ig")
            assert page.locator("article:visible").count()==1
            page.click("#reset")
            page.wait_for_timeout(400)
            page.screenshot(path="/tmp/desk-mobile.png")
            desktop=b.new_page(viewport={"width":1440,"height":1050},storage_state=page.context.storage_state())
            desktop.goto(origin+"/#overview")
            desktop.wait_for_timeout(1100)
            desktop.screenshot(path="/tmp/desktop.png",full_page=True)
            assert desktop.locator(".scheduled").count()==2
            desktop.select_option("#range","-7")
            desktop.wait_for_timeout(1150)
            assert desktop.inner_text('#volume')=='2'
            assert theme(desktop) == "dark"
            desktop.screenshot(path="../QFold-Dark.png",full_page=True)
            desktop.select_option(dashboard_mode, "light")
            desktop.wait_for_timeout(350)
            desktop.screenshot(path="../QFold-Light.png",full_page=True)
            assert theme(desktop) == "light"
            desktop.click('#key .threads')
            desktop.wait_for_timeout(1150)
            assert desktop.inner_text('#volume')=='1'
            desktop.click('#upcoming a')
            desktop.wait_for_selector('#queue article')
            desktop.click("nav a[href='#agent']")
            desktop.wait_for_timeout(600)
            desktop.screenshot(path="../QFold-Agent.png",full_page=True)
            desktop.click("nav a[href='#queue']")
            desktop.emulate_media(reduced_motion="reduce")
            desktop.reload()
            assert desktop.evaluate("document.getAnimations().filter(a=>a.playState==='running').length")==0
            desktop.close()
            with sqlite3.connect(folder + "/dry/desk.db") as c:
                assert c.execute("select due from posts").fetchone()[0] == int(
                    due.replace(second=0).timestamp()
                )
                c.execute("update jobs set next=0")
            page.close()
            time.sleep(8)
            with sqlite3.connect(folder + "/dry/desk.db") as c:
                assert (
                    c.execute(
                        "select count(*) from jobs where state='published' and remote like 'sim-%'"
                    ).fetchone()[0]
                    == 2
                )
            print(
                "PASS · 390px composer, Lagos conversion, simulated server publishing after tab closed"
            )
            b.close()
    finally:
        for p in procs:
            p.terminate()
        for p in procs:
            p.wait()
