"""Local, accessible demo. Run: python demo_app.py --db demo_items.db"""
import argparse
from datetime import timezone
from html import escape
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import secrets
import time
from urllib.parse import parse_qs

from robot_memory import DEFAULT_DB, ItemMemory, MIN_CONFIDENCE, SCENARIOS, SimulatedDetector, field_text

STYLE = """
:root{color-scheme:light;--ink:#18272f;--muted:#536772;--blue:#164c68;--bg:#f0f5f5;--line:#c6d7d9}
*{box-sizing:border-box}body{margin:0;color:var(--ink);background:var(--bg);font:1.05rem/1.65 system-ui,sans-serif}
main{max-width:960px;margin:auto;padding:28px 18px 56px}header{border-bottom:1px solid var(--line);margin-bottom:18px}
h1{font-size:clamp(1.8rem,5vw,2.8rem);line-height:1.2;margin:.3em 0}h2{font-size:1.45rem;margin:.1em 0 .4em}
p{margin:.3em 0 .9em}.badge{display:inline-block;color:white;background:var(--blue);border-radius:1em;padding:.15em .7em;font-weight:700}
small,.muted{color:var(--muted)}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,320px),1fr));gap:14px}
section{background:white;border:1px solid var(--line);border-radius:14px;padding:22px;margin:0 0 14px}
form{margin:.6em 0}label{font-weight:650;display:block;margin-top:.55em}input,select,button{font:inherit}
input,select{display:block;width:100%;padding:.66em;border-radius:7px;border:1px solid #809ca3;background:white;color:var(--ink)}
button{display:inline-block;background:var(--blue);color:white;border:2px solid var(--blue);border-radius:7px;padding:.6em 1em;font-weight:700;cursor:pointer;margin-top:.9em;min-height:48px}
button.secondary{background:white;color:var(--blue)}button.danger{background:white;border-color:#8c352b;color:#8c352b}
button:disabled{background:#e5ebec;color:#536772;border-color:#c6d7d9;cursor:not-allowed}
a:focus-visible,button:focus-visible,input:focus-visible,select:focus-visible{outline:3px solid #cb691b;outline-offset:3px}
.notice{border-left:5px solid #146365;padding:12px 16px;background:#e1f1ee;margin:0 0 14px}
.error{border-color:#8c352b;background:#fbe8e2}.record{border-top:1px solid var(--line);padding:.8em 0}
.actions{display:flex;gap:12px;flex-wrap:wrap}details{margin-top:.5em}summary{font-weight:700;cursor:pointer}
"""


def safe(value):
    return escape(str(value), quote=True)


def timestamp(dt):
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def record_time_text(observation):
    prefix = "Entry recorded" if observation.source == "manual" else "Sample observation"
    return f"{prefix}: {timestamp(observation.observed_at)}"


class DemoServer(HTTPServer):
    """A single local user, with bounded in-memory candidate tokens."""
    def __init__(self, address, db_path):
        self.memory = ItemMemory(db_path)
        self.detector = SimulatedDetector()
        self.csrf = secrets.token_urlsafe(32)
        self.pending = {}
        super().__init__(address, Handler)

    def candidate(self, observation):
        cutoff = time.monotonic() - 600
        self.pending = {k: v for k, v in self.pending.items() if v[0] >= cutoff}
        while len(self.pending) >= 32:
            del self.pending[next(iter(self.pending))]
        identifier = secrets.token_urlsafe(20)
        self.pending[identifier] = (time.monotonic(), observation)
        return identifier

    def get_candidate(self, identifier):
        value = self.pending.get(identifier)
        if not value or time.monotonic() - value[0] > 600:
            self.pending.pop(identifier, None)
            raise ValueError("This suggestion expired. Generate a new simulated scene.")
        return value[1]


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        # Don't write names or locations to request logs.
        pass

    def _allowed_host(self):
        port = self.server.server_port
        return self.headers.get("Host", "") in {f"127.0.0.1:{port}", f"localhost:{port}"}

    def _send(self, page, status=200):
        body = page.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.wfile.write(body)

    def form(self, action, body):
        return f'<form method="post" action="/"><input type="hidden" name="csrf" value="{safe(self.server.csrf)}"><input type="hidden" name="action" value="{safe(action)}">{body}</form>'

    def render(self, notice="", error=False, candidate=None, lookup=None):
        memory = self.server.memory
        notice_html = (f'<div class="notice{" error" if error else ""}" role="{"alert" if error else "status"}">{safe(notice)}</div>'
                       if notice else "")
        scenario_options = "".join(f'<option value="{safe(k)}">{safe(v[3])}</option>'
                                   for k, v in SCENARIOS.items())
        simulate_form = self.form("simulate", f"""
            <label for="scene">Choose a sample scene</label>
            <select name="scene" id="scene">{scenario_options}</select>
            <button type="submit">Simulate observation</button>""")
        manual_form = self.form("manual", """
            <label for="manual-item">Item name</label>
            <input id="manual-item" name="label" maxlength="120" required placeholder="e.g. house keys">
            <label for="manual-location">Last seen location</label>
            <input id="manual-location" name="location" maxlength="120" required placeholder="e.g. kitchen table">
            <button type="submit">Save manual record</button>""")
        find_form = self.form("lookup", """
            <label for="find-item">Item name</label>
            <input id="find-item" name="label" maxlength="120" required placeholder="e.g. house keys">
            <button type="submit">Find last known location</button>""")
        review = ""
        if candidate:
            identifier, obs = candidate
            confidence = round(obs.confidence * 100)
            hidden = f'<input type="hidden" name="candidate" value="{safe(identifier)}">'
            if obs.confidence < MIN_CONFIDENCE:
                buttons = '<p><strong>Too uncertain to save.</strong> Reject this suggestion and use the manual form if you know the location.</p>'
            else:
                buttons = self.form("confirm", hidden + f"""
                    <label for="candidate-label">Review item name</label>
                    <input id="candidate-label" name="label" maxlength="120" required value="{safe(obs.label)}">
                    <label for="candidate-location">Review last seen location</label>
                    <input id="candidate-location" name="location" maxlength="120" required value="{safe(obs.location)}">
                    <button type="submit">Confirm and save sample</button>""")
            reject = self.form("reject", hidden + '<button class="secondary" type="submit">Reject suggestion</button>')
            review = f"""<section><h2>Review simulated suggestion</h2>
                <p><strong>{safe(obs.label)}</strong> · {safe(obs.location)}</p>
                <p>Simulated confidence: <strong>{confidence}%</strong>. The score is a fixed demonstration value, not actual recognition.</p>
                <p class="muted">Nothing has been saved. Observation time: {safe(timestamp(obs.observed_at))}.</p>
                {buttons}{reject}</section>"""
        lookup_html = ""
        if lookup is not None:
            term, record = lookup
            if record is None:
                lookup_html = f'<div class="notice" role="status">No confirmed location recorded for <strong>{safe(term)}</strong> yet.</div>'
            else:
                obs = record.observation
                lookup_html = f'<div class="notice" role="status"><strong>{safe(obs.label)}</strong> was last confirmed seen at <strong>{safe(obs.location)}</strong> ({safe(record_time_text(obs))}). Source: {safe(obs.source)}. It may have moved since then.</div>'
        entries = []
        for rec in memory.recent():
            obs = rec.observation
            forget = self.form("forget", f'<input type="hidden" name="label" value="{safe(obs.label)}"><button class="danger" type="submit">Forget {safe(obs.label)}</button>')
            score = "" if obs.confidence is None else f" · sample confidence {round(obs.confidence*100)}%"
            entries.append(f"""<article class="record"><strong>{safe(obs.label)}</strong>
                <div>Last confirmed seen: {safe(obs.location)}</div>
                <small>{safe(record_time_text(obs))} · {safe(obs.source)}{score}</small>
                <details><summary>Remove this local record</summary><p>Forgetting deletes the latest record for this item.</p>{forget}</details></article>""")
        recent = "".join(entries) or '<p class="muted">Nothing saved yet. Try a sample or add a manual record.</p>'
        return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
            <meta name="viewport" content="width=device-width, initial-scale=1"><title>Assistive Robot — Item Memory</title><style>{STYLE}</style>
            </head><body><main><header><span class="badge">Phase 1 · Software simulation</span>
            <h1>Find everyday items</h1><p>Record a last-seen location and retrieve it later. This demo does not know where an item currently is.</p>
            <p class="muted">Offline prototype · local sample database · no camera, microphone, motors, or live AI recognition</p></header>
            {notice_html}{review}<div class="grid"><section><h2>1. Simulate a camera scene</h2>
            <p>Choose a fixed scenario and review the suggested item before saving it.</p>{simulate_form}</section>
            <section><h2>2. Enter a location manually</h2><p>Use this when you already know where you last saw something. The timestamp is the entry time, not a verified sighting time.</p>{manual_form}</section></div>
            <section><h2>3. Find an item</h2>{find_form}{lookup_html}</section>
            <section><h2>Last confirmed records</h2><p class="muted">Sample and manually entered records are stored only on this computer. Anyone who can read the database can see locations.</p>{recent}</section>
            <footer><small>Educational prototype. Do not rely on it for health, safety, or real-time tracking. Use fictional locations for demonstrations.</small></footer>
            </main></body></html>"""

    def do_GET(self):
        if not self._allowed_host():
            self._send("Host not allowed.", 403)
            return
        if self.path != "/":
            self._send("Not found.", 404)
            return
        self._send(self.render())

    def do_POST(self):
        if not self._allowed_host() or self.path != "/":
            self._send("Request not allowed.", 403)
            return
        origin = self.headers.get("Origin")
        if origin and origin != f"http://{self.headers['Host']}":
            self._send("Origin not allowed.", 403)
            return
        if self.headers.get_content_type() != "application/x-www-form-urlencoded":
            self._send("Unsupported form.", 415)
            return
        try:
            size = int(self.headers.get("Content-Length", "-1"))
            if not 0 <= size <= 8192:
                raise ValueError()
            values = parse_qs(self.rfile.read(size).decode("utf-8"), keep_blank_values=True, max_num_fields=12)
        except (ValueError, UnicodeDecodeError):
            self._send("Invalid form.", 400)
            return
        if any(len(v) != 1 for v in values.values()):
            self._send("Duplicate form field.", 400)
            return
        get = lambda name: values.get(name, [""])[0]
        if not secrets.compare_digest(get("csrf").encode(), self.server.csrf.encode()):
            self._send("Invalid or expired local form. Reload the page.", 403)
            return
        memory = self.server.memory
        action = get("action")
        try:
            if action == "simulate":
                observations = self.server.detector.detect(get("scene"))
                if not observations:
                    self._send(self.render("The simulated detector returned no item. Nothing was saved."))
                    return
                obs = observations[0]
                identifier = self.server.candidate(obs)
                self._send(self.render(candidate=(identifier, obs)))
                return
            if action == "confirm":
                identifier = get("candidate")
                obs = self.server.get_candidate(identifier)
                rec = memory.confirm(obs, label=get("label"), location=get("location"))
                self.server.pending.pop(identifier, None)
                self._send(self.render(f"Saved sample: {rec.observation.label} — last confirmed seen at {rec.observation.location}."))
                return
            if action == "reject":
                identifier = get("candidate")
                self.server.get_candidate(identifier)
                self.server.pending.pop(identifier, None)
                self._send(self.render("Suggestion rejected. No saved record was changed."))
                return
            if action == "manual":
                rec = memory.record_manual(get("label"), get("location"))
                self._send(self.render(f"Saved manual record: {rec.observation.label} — last confirmed seen at {rec.observation.location}."))
                return
            if action == "lookup":
                label = field_text(get("label"), "item name")
                self._send(self.render(lookup=(label, memory.lookup(label))))
                return
            if action == "forget":
                deleted = memory.forget(get("label"))
                # Remove old pending suggestions for forgotten item as well.
                for identifier, (_, obs) in list(self.server.pending.items()):
                    if obs.label.casefold() == get("label").strip().casefold():
                        self.server.pending.pop(identifier, None)
                self._send(self.render("Local record forgotten." if deleted else "There was no record to forget."))
                return
            self._send(self.render("Unknown action.", error=True), 400)
        except ValueError as exc:
            self._send(self.render(str(exc), error=True), 400)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB, help="Separate local demo SQLite file")
    parser.add_argument("--port", type=int, default=8000, help="Local port (default 8000)")
    args = parser.parse_args()
    if not 0 <= args.port <= 65535:
        parser.error("Port must be between 0 and 65535.")
    with DemoServer(("127.0.0.1", args.port), args.db) as server:
        print(f"Open http://127.0.0.1:{server.server_port} in your browser. Press Ctrl+C to stop.", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
