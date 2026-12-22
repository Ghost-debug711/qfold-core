from core import *
from fractions import Fraction
import json, subprocess


def inspect(asset, full=False):
    path = root / asset
    try:
        result = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-protocol_whitelist",
                "file",
                "-format_whitelist",
                "mov,jpeg_pipe,png_pipe,image2",
                "-show_streams",
                "-show_format",
                "-of",
                "json",
                str(path),
            ],
            capture_output=True,
            timeout=15,
            check=True,
        )
        d = json.loads(result.stdout)
        (v,) = [s for s in d["streams"] if s["codec_type"] == "video"]
        w, h = v["width"], v["height"]
        ratio = w / h
        if media(asset) == "VIDEO":
            if (
                "mov" not in d["format"]["format_name"]
                or v["codec_name"] != "h264"
                or v["pix_fmt"] != "yuv420p"
                or v.get("field_order") not in ("progressive", "unknown", None)
                or not 23 <= Fraction(v["avg_frame_rate"]) <= 60
                or w > 1920
                or not 0.1 <= ratio <= 10
                or int(v["bit_rate"]) > 25000000
            ):
                raise ValueError
            for a in d["streams"]:
                if a["codec_type"] == "audio" and (
                    a["codec_name"] != "aac"
                    or int(a["sample_rate"]) > 48000
                    or a["channels"] > 2
                ):
                    raise ValueError
            duration = float(d["format"]["duration"])
            if not 0 < duration <= 900:
                raise ValueError
        else:
            duration = 0
            if (
                path.stat().st_size > 8000000
                or v["codec_name"] != ("png" if asset.endswith(".png") else "mjpeg")
                or not 0.1 <= ratio <= 10
                or max(w, h) > 4096
            ):
                raise ValueError
        if full:
            return (
                ratio,
                duration,
                w,
                float(Fraction(v["avg_frame_rate"])) if duration else 0,
            )
        return ratio, duration, w
    except Exception:
        raise ValueError(
            "Use JPEG/PNG ≤8 MB or H.264 MP4 ≤300 MB, 23–60 fps, AAC, width ≤1920."
        ) from None


def validate_direct(p, text, opts):
    """Settings needed only when an optional connection posts by itself."""
    if p == "tt":
        if opts.get("tt_privacy") not in tiktok_privacy:
            raise ValueError("Choose who can see the TikTok video.")
        if opts.get("tt_disclosure") not in ("none", "own", "paid"):
            raise ValueError("Choose whether the TikTok video promotes anything.")
        if opts["tt_disclosure"] == "paid" and opts["tt_privacy"] == "SELF_ONLY":
            raise ValueError("TikTok does not allow private paid partnerships.")
    if p == "red" and (
        not re.fullmatch(r"[A-Za-z0-9_]{2,24}", opts.get("red_community", ""))
        or not 1 <= len(opts.get("red_title", "")) <= 300
    ):
        raise ValueError(
            "Reddit needs a community name and a title up to 300 characters."
        )
    if p == "med" and (
        not 1 <= len(opts.get("med_title", "")) <= 100
        or opts.get("med_visibility") not in ("draft", "unlisted", "public")
    ):
        raise ValueError("Medium needs a title up to 100 characters and a visibility.")


tiktok_privacy = {
    "SELF_ONLY": "Only me",
    "MUTUAL_FOLLOW_FRIENDS": "Friends",
    "FOLLOWER_OF_CREATOR": "Followers",
    "PUBLIC_TO_EVERYONE": "Everyone",
}


def validate(caps, asset, opts=None, direct=()):
    opts = opts or {}
    if not caps:
        raise ValueError("Choose a destination.")
    kind = media(asset)
    if asset:
        ratio, duration, w, fps = inspect(asset, True)
    for p, text in caps.items():
        if p in direct:
            validate_direct(p, text, opts)
        if p in editorial and not 1 <= len(text) <= 40000:
            raise ValueError(names[p] + " requires 1–40,000 characters of draft text.")
        if p == "yt":
            title = opts.get("yt_title", "")
            if (
                kind != "VIDEO"
                or not 1 <= len(title) <= 100
                or len(text.encode()) > 5000
                or any(ch in title + text for ch in "<>")
            ):
                raise ValueError(
                    "YouTube needs MP4, a title up to 100 characters and a description up to 5,000 bytes, without angle brackets."
                )
            if opts.get("yt_visibility") not in (
                "private",
                "unlisted",
                "public",
            ) or opts.get("yt_audience") not in ("yes", "no"):
                raise ValueError(
                    "Choose YouTube visibility and whether the video is made for kids."
                )
        if p == "fb":
            if kind == "TEXT" and not text or len(text) > 2200:
                raise ValueError(
                    "Facebook needs media or text. QFold limits captions to 2,200 characters."
                )
            if kind == "VIDEO" and (
                abs(ratio - 9 / 16) > 0.002
                or w < 540
                or not 3 <= duration <= 90
                or fps < 24
            ):
                raise ValueError(
                    "Use a vertical 9:16 Facebook Reel, at least 540×960, 24–60 fps and 3–90 seconds."
                )
        if p == "li" and (
            not text
            or len(text) > 3000
            or kind == "VIDEO"
            and (
                duration < 3 or duration > 600 or (root / asset).stat().st_size < 75000
            )
        ):
            raise ValueError(
                "Write a LinkedIn post of 1–3,000 characters. Videos must be 3–600 seconds and at least 75 KB."
            )
        if p == "pin":
            if (
                not re.fullmatch(r"[0-9]{1,30}", opts.get("pin_board", ""))
                or not 1 <= len(opts.get("pin_title", "")) <= 100
                or len(text) > 500
            ):
                raise ValueError(
                    "Pinterest needs a numeric board ID, a title up to 100 characters and up to 500 description characters."
                )
            if opts.get("pin_link") and (
                not safe(opts["pin_link"]) or len(opts["pin_link"]) > 2048
            ):
                raise ValueError("Use a full HTTPS Pin destination link.")
            if (
                kind == "TEXT"
                or kind == "VIDEO"
                and (duration < 4 or not 0.5 <= ratio <= 1.91)
            ):
                raise ValueError(
                    "Choose a Pin image or a video of at least 4 seconds with aspect ratio 1:2 to 1.91:1."
                )
        if p == "tg" and (
            kind == "TEXT"
            and not text
            or len(text) > (4096 if kind == "TEXT" else 1024)
            or kind == "VIDEO"
            and (root / asset).stat().st_size > 50000000
        ):
            raise ValueError(
                "Telegram supports 4,096 text characters, 1,024 with media and videos up to 50 MB."
            )
        if p == "ig":
            if len(text) > 2200 or text.count("#") > 30 or text.count("@") > 20:
                raise ValueError(
                    "Instagram allows 2,200 characters, 30 hashtags and 20 mentions."
                )
            if (
                kind == "TEXT"
                or kind == "IMAGE"
                and (
                    not asset.endswith(".jpg")
                    or not 0.8 <= ratio <= 1.91
                    or not 320 <= w <= 1440
                )
                or kind == "VIDEO"
                and duration < 3
            ):
                raise ValueError(
                    "Instagram needs JPEG 4:5–1.91:1, width 320–1440, or a 3–900 second Reel."
                )
        if p == "threads" and (
            len(text.encode()) > 500
            or len(re.findall(r"https?://", text, re.I)) > 5
            or kind == "TEXT"
            and not text.strip()
            or kind == "VIDEO"
            and duration > 300
        ):
            raise ValueError(
                "Threads needs text or media. Limit 500 UTF-8 bytes, five links and five minutes."
            )
        if p == "x" and (
            not text.strip()
            or sum(
                (
                    max(23, len(x.encode()))
                    if x.startswith(("http://", "https://"))
                    else len(x.encode())
                )
                for x in re.split(r"(https?://\S+)", text)
            )
            > 280
        ):
            raise ValueError("X is text only, up to 280 weighted bytes.")
        if p == "tt" and (kind != "VIDEO" or len(text) > 2200):
            raise ValueError("TikTok needs MP4 and at most 2,200 characters.")


def prepare(asset):
    """Make an ingestion copy with a front-loaded index and no MP4 edit list."""
    inspect(asset)
    if media(asset) != "VIDEO":
        return
    path = root / asset
    temp = path.with_suffix(".tmp.mp4")
    try:
        subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-loglevel",
                "error",
                "-protocol_whitelist",
                "file",
                "-format_whitelist",
                "mov",
                "-i",
                str(path),
                "-map",
                "0:v:0",
                "-map",
                "0:a:0?",
                "-map_metadata",
                "-1",
                "-c:v",
                "copy",
                "-c:a",
                "aac",
                "-b:a",
                "128k",
                "-use_editlist",
                "0",
                "-movflags",
                "+faststart",
                str(temp),
            ],
            check=True,
            timeout=150,
            capture_output=True,
        )
        if temp.stat().st_size > 300000000:
            raise ValueError
        temp.replace(path)
        inspect(asset)
    except Exception:
        raise ValueError(
            "Could not prepare the MP4. Try exporting H.264 with AAC under 300 MB."
        ) from None
    finally:
        temp.unlink(missing_ok=True)
