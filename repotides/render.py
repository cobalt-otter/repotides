"""Produce one portable document. No interpolated HTML from repository data."""

import base64
import hashlib
import json
from importlib.resources import files


def html(history):
    web = files("repotides").joinpath("web")
    script = web.joinpath("app.js").read_text(encoding="utf-8")
    digest = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
    css = web.joinpath("app.css").read_text(encoding="utf-8")
    # The inert JSON script is still parsed as raw HTML text by the browser.
    data = json.dumps(history, ensure_ascii=True, separators=(",", ":"))
    for char in "<>&":
        data = data.replace(char, f"\\u{ord(char):04x}")
    template = web.joinpath("index.html").read_text(encoding="utf-8")
    return (
        template.replace("{{digest}}", digest)
        .replace("{{style}}", css)
        .replace("{{script}}", script)
        .replace("{{data}}", data)
    )
