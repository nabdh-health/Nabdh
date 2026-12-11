"""Local test server that applies the headers from netlify.toml (same rules Netlify will apply)."""
import fnmatch, http.server, sys, tomllib, os
from pathlib import Path
REPO = Path(sys.argv[1]); PORT = int(sys.argv[2])
CONF = tomllib.loads((REPO / "netlify.toml").read_text())
PUB = REPO / CONF["build"]["publish"]
class H(http.server.SimpleHTTPRequestHandler):
    def __init__(s, *a, **k): super().__init__(*a, directory=str(PUB), **k)
    def end_headers(s):
        path = s.path.split("?")[0]
        for rule in CONF.get("headers", []):
            pat = rule["for"]
            if fnmatch.fnmatch(path, pat) or path == pat:
                for k, v in rule["values"].items(): s.send_header(k, v)
        super().end_headers()
    def send_head(s):
        p = s.path.split("?")[0]
        if not (PUB / p.lstrip("/")).exists():
            s.send_response(404); s.send_header("Content-Type", "text/html; charset=utf-8"); s.end_headers()
            s.wfile.write((PUB / "404.html").read_bytes()); return None
        return super().send_head()
    def log_message(s, *a): pass
http.server.ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
