"""Exercise the sample preview served by preview.py --serve, or a local export."""

import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

with sync_playwright() as x:
    b = x.chromium.launch(executable_path="/usr/bin/chromium", args=["--no-sandbox"])
    for width, height in [(390, 844), (1440, 900), (320, 640)]:
        p = b.new_page(viewport={"width": width, "height": height})
        errors = []
        p.on("pageerror", lambda e: errors.append(str(e)))
        p.set_default_timeout(6500)
        if len(sys.argv) > 1:
            p.context.set_offline(True)
            p.set_content(Path(sys.argv[1]).read_text())
        else:
            p.goto("http://127.0.0.1:3000/channels/")
        p.wait_for_timeout(400)
        assert p.evaluate("document.documentElement.scrollWidth") <= width
        if width < 850:
            p.click("#enlarge")
            p.wait_for_function(
                "document.querySelector('#watch video').currentTime>0.2"
            )
            p.click("#watch button")
        else:
            p.evaluate("document.querySelector('#peek video').play()")
            p.wait_for_function("document.querySelector('#peek video').currentTime>0.2")
        print(
            errors,
            p.evaluate(
                '[document.documentElement.scrollWidth,document.querySelector("video").duration]'
            ),
            flush=True,
        )
        for k in ["li", "pin", "tg", "sub", "med", "red"]:
            p.click(f".chips label:has(input[value={k}])")
        assert p.inner_text("#count") == "8 selected"
        p.fill("textarea[name=tg]", "Special test")
        p.click("#composer .primary")
        p.wait_for_selector("#reviewer")
        assert p.locator("#dest .result").count() == 8
        assert "Africa/Lagos" in p.inner_text("#when")
        p.click("#edit")
        assert p.input_value("textarea[name=tg]") == "Special test"
        p.click("#composer .primary")
        p.click("#run")
        p.wait_for_selector("#resetSample")
        print(p.inner_text("#dest").count("Simulated delivery"), errors)
        assert p.inner_text("#dest").count("Simulated delivery") == 5
        assert not errors and p.inner_text("#dest").count("Ready for manual") == 3
        p.close()
    b.close()
