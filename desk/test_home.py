"""Isolated browser checks for the public-facing tour. No accounts or scheduler."""
import shutil
import threading
import pytest
import preview


@pytest.fixture(scope="module")
def sample():
    from werkzeug.serving import make_server
    api = pytest.importorskip("playwright.sync_api")
    if not shutil.which("chromium"):
        pytest.skip("Chromium is required to exercise video playback")
    server = make_server("127.0.0.1", 0, preview.preview_server(), threaded=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with api.sync_playwright() as runtime:
            browser = runtime.chromium.launch(executable_path=shutil.which("chromium"))
            yield browser, f"http://127.0.0.1:{server.server_port}"
            browser.close()
    finally:
        server.shutdown()
        server.server_close()


@pytest.mark.parametrize("width, height", [(390, 844), (1440, 960)])
def test_landing(sample, width, height):
    browser, base = sample
    tab = browser.new_page(viewport=dict(width=width, height=height),
                           is_mobile=width<700, has_touch=width<700, reduced_motion="reduce")
    tab.set_default_timeout(6500)
    errors = []
    tab.on("pageerror", lambda e: errors.append(str(e)))
    tab.on("request", lambda r: errors.append(r.method) if r.method != "GET" or
           not r.url.startswith((base + "/", "blob:", "data:")) else None)
    tab.goto(base)
    assert tab.evaluate("document.documentElement.scrollWidth<=innerWidth")
    tab.click(".qbar [data-lab]")
    assert tab.input_value("#labStep") == "0"
    tab.click(".labHead .exit")
    tab.click("#qplay")
    tab.wait_for_function("document.querySelector('#qfeature').currentTime>.1")
    tab.click("#qplay")
    tab.click(".qlead [data-workflow]")
    tab.wait_for_function("document.querySelector('#qrecord video').currentTime>.1")
    tab.wait_for_timeout(300)
    assert 26 < tab.locator('#qrecord video').evaluate('v=>v.duration') < 28
    assert tab.locator('#qrecord video').bounding_box()['height'] > height * .67
    tab.click("#qrecord button")
    tab.click('[data-hero="2"]')
    assert tab.inner_text('#qposttype') == "TikTok handoff"
    tab.click(".qlead [data-jump]")
    tab.fill("#qcopy", "Save the latte clip for Saturday.")
    assert tab.inner_text('#qmanual') == 'Save the latte clip for Saturday.'
    tab.click('[data-feed="0"]')
    tab.fill("#qcopy", "Save this recipe.")
    tab.click('[data-feed="1"]')
    tab.fill("#qcopy", "₦" * 200)
    tab.click("#qsave")
    assert tab.is_visible(".qnotice.bad")
    tab.fill("#qcopy", "Oat or coconut milk?")
    tab.click('[data-feed="0"]')
    assert tab.inner_text("#qcaption") == "Save this recipe."
    tab.fill("#qtime", "21:06")
    tab.click("#qsave")
    assert tab.locator("[data-clock]").all_inner_texts() == ['9:06 PM WAT'] * 3
    tab.click("#qconfirm")
    tab.click("#qconfirm")
    tab.click("#qhandoff")
    assert tab.inner_text("#qhandofftime") == "9:06 PM"
    assert tab.inner_text("#qmanual") == "Save the latte clip for Saturday."
    tab.click("#qgrab")
    tab.wait_for_function("document.querySelector('#qcopyinfo').textContent.startsWith('Caption ')")
    with tab.expect_download() as action:
        tab.click(".qpacket a[download]")
    assert action.value.path().read_bytes() == (preview.HERE / "static/latte.mp4").read_bytes()
    tab.click("#qerror")
    assert tab.inner_text("#qresult") == "Reconnect"
    assert "Instagram is already published" in tab.inner_text(".qnotice")
    tab.click("#qreset")
    assert tab.input_value("#qtime") == "20:00"
    if width < 700:
        tab.click(".qmenu")
    tab.click(".qbar [data-jump=routes]")
    assert tab.locator("[data-network]").count() == 12
    for button in tab.locator("[data-network]").all():
        button.click()
        assert tab.locator("[data-guide]:visible").get_attribute("data-guide")==button.get_attribute("data-network")
    tab.click("[data-network=tt]")
    tab.click("[data-lab='9']")
    assert tab.is_visible(".example:visible h3:has-text('Ready to post in TikTok')")
    tab.click(".labHead .exit")
    tab.click("[data-ask='2']")
    assert "Finish in TikTok" in tab.inner_text(".qanswer")
    tab.click("[data-buddy=Orbit]")
    assert "Orbit" in tab.inner_text(".qalert")
    tab.click("[data-lab='7']")
    assert tab.input_value("#labStep") == "7"
    tab.click(".labHead .exit")
    tab.click("#q-faq summary")
    assert tab.is_visible("#q-faq details[open] p")
    tab.select_option(".qbar .appearance select","dark")
    assert tab.get_attribute("html","data-theme") == "dark"
    tab.click("[data-reel]")
    tab.wait_for_function("document.querySelector('#qcinema video').currentTime>.05")
    tab.click("#qcinema button")
    for button in tab.locator('[data-clip]').all():
        button.click()
        tab.wait_for_function("document.querySelector('.qplayer video').currentTime>.05")
        assert tab.locator('.qplayer video').get_attribute("src").endswith(button.get_attribute("data-clip")+".mp4")
    for mode in ["wide","tour"]:
        tab.locator("[data-screen="+mode+"]").first.click()
        tab.wait_for_function("document.querySelector('#tour video').currentTime>.05")
        tab.click("#tour .exit")
    tab.click("[data-guided]")
    tab.wait_for_selector('#story.guided[data-page="2"]')
    tab.keyboard.press("Escape")
    assert tab.is_visible(".qbar")
    tab.click(".qinbox a")
    tab.wait_for_selector("#routing")
    assert not errors
    tab.close()


def test_portable(sample):
    browser, _ = sample
    tab = browser.new_page(offline=True, reduced_motion="reduce")
    errors = []
    tab.on("pageerror",lambda e:errors.append(str(e)))
    tab.on("request",lambda r:errors.append(r.url[:60]) if r.url.startswith("http") else None)
    tab.set_content(preview.page())
    tab.click("#qsave", timeout=5000)
    assert tab.is_visible("#qconfirm")
    tab.click("[data-reel]")
    tab.wait_for_function("document.querySelector('#qcinema video').currentTime>.05",timeout=6500)
    assert not errors
    tab.close()
