"""Read-only, single-recording loopback API. No file browser, uploads or device control."""

from __future__ import annotations

import json
import re
from http.server import BaseHTTPRequestHandler, HTTPServer
from importlib.resources import files
from urllib.parse import urlsplit

from .analysis import analyze


def encode(data):
    return json.dumps(data, allow_nan=False, separators=(",", ":")).encode()


ASSETS = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.css": ("app.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/DM-Sans.ttf": ("DM-Sans.ttf", "font/ttf"),
    "/OFL.txt": ("OFL.txt", "text/plain; charset=utf-8"),
    "/mark.svg": ("mark.svg", "image/svg+xml"),
}


def server(recording, port=0, *, synthetic=False, first=0, count=None):
    """Analyze a controlled recording once. Bind to IPv4 loopback only."""
    if not 0 <= port <= 65535:
        raise ValueError("port must be 0..65535")
    result = analyze(recording, trace_bins=1024, limit=2048, first=first, count=count)
    result["source"] = (
        "Synthetic experiment"
        if synthetic or recording.plan.get("origin") == "synthetic"
        else "SigMF recording"
    )
    rows = result["frames"]
    summary = {k: v for k, v in result.items() if k != "frames"}
    summary.update(frame_count=len(rows))
    # JSON is immutable after bind. Never send private SigMF metadata.
    endpoints = {"/v1/summary": encode(summary), "/v1/replay": encode(result)}

    class Handler(BaseHTTPRequestHandler):
        server_version = "QuartzLab"
        sys_version = ""
        timeout = 5

        def log_message(self, *args):
            pass

        def respond(self, code, raw, content_type="application/json"):
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Cross-Origin-Resource-Policy", "same-origin")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
            )
            self.end_headers()
            if self.command != "HEAD":
                try:
                    self.wfile.write(raw)
                except (BrokenPipeError, ConnectionResetError):
                    pass

        def do_GET(self):
            host = self.headers.get("Host")
            port = self.server.server_port
            if (
                host not in {f"127.0.0.1:{port}", f"localhost:{port}"}
                or self.headers.get("Origin", "http://" + host) != "http://" + host
                or self.headers.get("Sec-Fetch-Site", "none") not in {"none", "same-origin"}
            ):
                return self.respond(403, b'{"error":"loopback only"}')
            path = urlsplit(self.path).path
            if path in ASSETS:
                name, mime = ASSETS[path]
                return self.respond(
                    200, files("quartzlab").joinpath("web", name).read_bytes(), mime
                )
            if path in endpoints:
                return self.respond(200, endpoints[path])
            match = re.fullmatch(r"/v1/frames/(0|[1-9]\d{0,5})", path)
            if match and int(match[1]) < len(rows):
                return self.respond(200, encode(rows[int(match[1])]))
            return self.respond(404, b'{"error":"unknown endpoint or frame"}')

        do_HEAD = do_GET

    return HTTPServer(("127.0.0.1", port), Handler)


def serve(path=None, port=0, *, first=0, count=None):
    import tempfile
    from pathlib import Path

    from .recording import load
    from .synthetic import demo

    with tempfile.TemporaryDirectory(prefix="quartzlab-") as directory:
        data = load(path if path else demo(Path(directory) / "demo"))
        with server(data, port, synthetic=path is None, first=first, count=count) as http:
            print(f"http://127.0.0.1:{http.server_port}/", flush=True)
            try:
                http.serve_forever()
            except KeyboardInterrupt:
                pass


def standalone(output, path=None, *, first=0, count=None):
    """Write a new self-contained replay. Data is inert JSON, never executable source."""
    import base64
    import html
    import tempfile
    from importlib import metadata
    from pathlib import Path

    from .recording import load
    from .synthetic import demo

    def asset(name):
        return files("quartzlab").joinpath("web", name)

    def inline(name, mime):
        return "data:" + mime + ";base64," + base64.b64encode(asset(name).read_bytes()).decode()

    with tempfile.TemporaryDirectory(prefix="quartzlab-") as directory:
        data = load(path if path else demo(Path(directory) / "demo"))
        report = analyze(data, trace_bins=1024, limit=2048, first=first, count=count)
        report["source"] = (
            "Synthetic experiment"
            if path is None or data.plan.get("origin") == "synthetic"
            else "SigMF recording"
        )
    web = asset("index.html").read_text(encoding="utf-8")
    css = (
        asset("app.css")
        .read_text(encoding="utf-8")
        .replace("/DM-Sans.ttf", inline("DM-Sans.ttf", "font/ttf"))
    )
    web, n = re.subn(
        r'<link rel="stylesheet" href="/app.css"\s*/?>', lambda m: "<style>" + css + "</style>", web
    )
    if n != 1:
        raise ValueError("stylesheet link missing")
    web, n = re.subn(r'<script defer src="/app.js"></script>', "", web)
    if n != 1:
        raise ValueError("app entry missing")
    web = web.replace("/mark.svg", inline("mark.svg", "image/svg+xml"))
    script = asset("app.js").read_text(encoding="utf-8")
    license_text = html.escape(asset("OFL.txt").read_text(encoding="utf-8"))
    # Retain the complete GPL in the portable distribution as well.
    bundled = Path(__file__).resolve().parents[2] / "LICENSE"
    if Path(__file__).resolve().parent.parent.name == "src" and bundled.is_file():
        gpl = bundled.read_text(encoding="utf-8")
    else:
        dist = metadata.distribution("quartzlab")
        license_path = next(f for f in dist.files if str(f).endswith(".dist-info/licenses/LICENSE"))
        gpl = dist.locate_file(license_path).read_text(encoding="utf-8")
    license_text += "\n\n" + html.escape(gpl)
    payload = encode(report).decode().replace("<", "\\u003c")
    body = (
        "<div hidden>QuartzLab GPL-3.0-or-later · https://github.com/nazeeh111/QuartzLab"
        "<pre>" + license_text + "</pre></div>"
        '<script type="application/json" id="replay-data">' + payload + "</script>"
        "<script>" + script + "</script>"
    )
    web = web.replace("</body>", body + "</body>")
    with Path(output).open("x", encoding="utf-8") as f:
        f.write(web)
    return output
