"""Build the portable demonstration, or run its private media-enabled preview."""

import base64
import sys
from pathlib import Path
from jinja2 import Template

HERE = Path(__file__).resolve().parent
CLIPS = ("connect", "compose", "captions", "check", "plan", "delegate", "deliver")
MEDIA = {
    "day.mp4": "video/mp4",
    "latte.mp4": "video/mp4",
    "workflow.mp4": "video/mp4",
    "pour.webp": "image/webp",
    "creator.webp": "image/webp",
    **{name + ".mp4": "video/mp4" for name in (*CLIPS, "wide", "tour")},
    **{name + "-poster.jpg": "image/jpeg" for name in CLIPS},
    "wide.jpg": "image/jpeg",
    "tour.jpg": "image/jpeg",
    "ridge.jpg": "image/jpeg",
    "theme.js": "application/javascript",
    **{n + ".css": "text/css" for n in ("theme", "pulse", "desk", "channels")},
    "manrope.woff2": "font/woff2",
    "dm-sans.woff2": "font/woff2",
}



def page(hosted=False):
    s = (HERE / "templates/desk.html").read_text()
    templates = HERE / "templates"
    html = Template(
        s[s.index("{% macro appearance") : s.index("{% macro sculpture")]
        + (templates / "home.html").read_text()
        + (templates / "welcome.html").read_text()
        + """<header><a href="#home" class="brand"><strong>‹ QFold</strong></a><b>Dry run</b>{{appearance()}}</header><main>"""
        + (templates / "studio.html").read_text()
        + "</main>"
    ).render(standalone=True, hosted=hosted)
    assets = HERE / "static"
    css = "\n".join(
        (assets / (p + ".css")).read_text()
        for p in ["desk", "pulse", "story", "theme", "studio", "welcome"]
    )
    for font in ("dm-sans", "manrope"):
        css = css.replace(font + ".woff2", "/static/" + font + ".woff2")
        css += "\n/*" + (assets / (font + "-OFL.txt")).read_text() + "*/"
    js = (assets / "story.js").read_text() + "\n;" + (assets / "studio.js").read_text() + "\n;" + (assets / "welcome.js").read_text()
    result = (
        '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>QFold</title><script>'
        + (assets / "theme.js").read_text()
        + "</script><style>"
        + css
        + '</style><body data-tab="home">'
        + html
        + "<script>"
        + js
        + "</script></body></html>"
    )
    if not hosted:
        for name, mime in MEDIA.items():
            result = result.replace(
                "/static/" + name,
                "data:"
                + mime
                + ";base64,"
                + base64.b64encode((assets / name).read_bytes()).decode(),
            )
    return result


def preview_server():
    from flask import Flask, abort, send_file, request

    app = Flask(__name__, static_folder=None)
    index = page(hosted=True)

    @app.get("/")
    def home():
        return index

    @app.get("/static/<name>")
    def media(name):
        if name not in MEDIA:
            abort(404)
        return send_file(HERE / "static" / name, mimetype=MEDIA[name], conditional=True)

    @app.get("/channels/")
    def channels():
        s = (HERE / "templates/desk.html").read_text()
        source = (
            (HERE / "templates/channels.html")
            .read_text()
            .replace(
                "{% include 'destinations.html' %}",
                (HERE / "templates/destinations.html").read_text(),
            )
        )
        return Template(
            s[s.index("{% macro appearance") : s.index("{% macro sculpture")] + source
        ).render(
            names={
                "yt": "YouTube",
                "fb": "Facebook",
                "li": "LinkedIn",
                "pin": "Pinterest",
                "tg": "Telegram",
                "sub": "Substack",
                "med": "Medium",
                "red": "Reddit",
            },
            edit=None,
        )

    @app.after_request
    def secure(response):
        response.headers["Cache-Control"] = "private, no-cache"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response

    return app


def portable_channels():
    """Embed only the demo assets. This file can run without the preview host."""
    response = preview_server().test_client().get("/channels/")
    if response.status_code != 200:
        raise RuntimeError("Cannot render channel preview")
    html = response.get_data(as_text=True)
    assets = HERE / "static"
    html = html.replace(
        '<script src="/static/theme.js"></script>',
        "<script>" + (assets / "theme.js").read_text() + "</script>",
    )
    for key in ("desk", "pulse", "theme", "channels"):
        css = (assets / (key + ".css")).read_text()
        html = html.replace(
            f'<link rel="stylesheet" href="/static/{key}.css">',
            "<style>" + css + "</style>",
        )
    for font in ("manrope", "dm-sans"):
        html = html.replace(
            "url(" + font + ".woff2)", "url(/static/" + font + ".woff2)"
        )
        html += "<!--" + (assets / (font + "-OFL.txt")).read_text() + "-->"
    for name, mime in MEDIA.items():
        ref = "/static/" + name
        if ref in html:
            html = html.replace(
                ref,
                "data:"
                + mime
                + ";base64,"
                + base64.b64encode((assets / name).read_bytes()).decode(),
            )
    return (
        html.replace('href="/"', 'href=""')
        .replace('href="/channels/"', 'href=""')
        .replace('<a href="/updates/">Videos</a>', "")
    )


if __name__ == "__main__":
    if "--serve" in sys.argv:
        preview_server().run(host="0.0.0.0", port=3000, threaded=True, debug=False)
    else:
        (HERE.parent / "QFold.html").write_text(page())
        (HERE.parent / "QFold-Channels.html").write_text(portable_channels())
