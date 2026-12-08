#!/usr/bin/env python3
"""Gallery for animation runs. Stdlib only.

    python3 serve.py
    open http://127.0.0.1:8765
"""

import argparse
import html
import mimetypes
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

ROOT = Path(__file__).resolve().parent
RUNS = ROOT / "runs"

PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>
  :root {{
    --bg: #101014;
    --card: #18181d;
    --card2: #1f1f26;
    --line: #2c2c34;
    --text: #f2efe8;
    --muted: #9b968c;
    --gold: #e4c15c;
    --ship: #8fd0a8;
    --revise: #e3946a;
    --wait: #8d8a96;
  }}
  * {{ box-sizing: border-box; }}
  html, body {{ margin: 0; background: var(--bg); color: var(--text); }}
  body {{
    font: 15px/1.5 "Iowan Old Style", Palatino, "Palatino Linotype", Georgia, serif;
    min-height: 100vh;
  }}
  a {{ color: inherit; }}
  header.bar {{
    display: flex; align-items: baseline; gap: 16px;
    padding: 22px 28px 8px;
  }}
  header.bar h1 {{
    font-weight: 500; font-size: 22px; letter-spacing: -0.02em; margin: 0;
  }}
  header.bar .count {{ color: var(--muted); font-size: 14px; }}
  header.bar a.back {{
    color: var(--gold); text-decoration: none; font-size: 14px;
  }}
  main {{ padding: 12px 28px 48px; max-width: 1180px; }}
  .grid {{
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
    gap: 16px;
  }}
  a.card {{
    display: flex; flex-direction: column;
    background: var(--card);
    border: 1px solid var(--line);
    border-radius: 14px;
    overflow: hidden;
    text-decoration: none;
    min-height: 100%;
  }}
  a.card:hover {{ border-color: #4a4638; }}
  .thumb {{
    background: #000;
    aspect-ratio: 16 / 9;
    overflow: hidden;
  }}
  .thumb img {{
    width: 100%; height: 100%;
    object-fit: cover; object-position: left top;
    display: block;
  }}
  .thumb.empty {{
    display: grid; place-items: center;
    color: var(--muted); font-size: 13px;
  }}
  .body {{ padding: 14px 16px 16px; display: flex; flex-direction: column; gap: 8px; flex: 1; }}
  .kicker {{
    color: var(--gold); font-size: 12px; letter-spacing: 0.08em;
    text-transform: uppercase;
    font-family: ui-sans-serif, system-ui, sans-serif;
  }}
  .body h2 {{ margin: 0; font-size: 18px; font-weight: 500; letter-spacing: -0.02em; }}
  .desc {{ margin: 0; color: var(--muted); font-size: 14px; }}
  .pills {{ display: flex; flex-wrap: wrap; gap: 6px; margin-top: auto; padding-top: 6px; }}
  .pill {{
    font-family: ui-sans-serif, system-ui, sans-serif;
    font-size: 11px; letter-spacing: 0.04em;
    border-radius: 999px; padding: 3px 8px;
    border: 1px solid var(--line); color: var(--wait);
  }}
  .pill.ship {{ color: var(--ship); border-color: #2e5a40; }}
  .pill.revise {{ color: var(--revise); border-color: #6a4030; }}
  .lead {{ color: var(--muted); max-width: 68ch; margin: 4px 0 18px; }}
  .tabs {{ display: flex; gap: 8px; margin-bottom: 14px; flex-wrap: wrap; }}
  .tabs button {{
    font: 13px/1 ui-sans-serif, system-ui, sans-serif;
    background: var(--card); color: var(--text);
    border: 1px solid var(--line); border-radius: 999px;
    padding: 7px 12px; cursor: pointer;
  }}
  .tabs button.on {{ background: var(--text); color: var(--bg); border-color: var(--text); }}
  .verdict {{
    font-family: ui-sans-serif, system-ui, sans-serif;
    font-size: 13px; margin: 0 0 12px; color: var(--revise);
  }}
  .verdict.ship {{ color: var(--ship); }}
  .verdict.wait {{ color: var(--wait); }}
  video {{
    width: 100%; max-height: 540px; background: #000;
    border-radius: 12px; display: block;
  }}
  .sheets {{ display: grid; gap: 10px; margin-top: 14px; }}
  .sheets img {{
    width: 100%; height: auto; border-radius: 10px; background: #000; display: block;
  }}
  .prose h1, .prose h2, .prose h3 {{
    font-weight: 500; letter-spacing: -0.02em; margin: 1.2em 0 0.4em;
  }}
  .prose h1 {{ font-size: 22px; }}
  .prose h2 {{ font-size: 18px; }}
  .prose h3 {{ font-size: 16px; }}
  .prose p {{ margin: 0.4em 0; }}
  .prose ul {{ margin: 0.3em 0 0.6em; padding-left: 1.2em; }}
  .prose code {{
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    font-size: 0.9em; background: var(--card2); padding: 0 4px; border-radius: 4px;
  }}
  details {{
    margin-top: 18px; border-top: 1px solid var(--line); padding-top: 10px;
  }}
  summary {{
    cursor: pointer; color: var(--muted);
    font-family: ui-sans-serif, system-ui, sans-serif; font-size: 13px;
  }}
  .panel {{ display: none; }}
  .panel.on {{ display: block; }}
  .missing {{ color: var(--muted); }}
</style>
</head>
<body>
{body}
</body>
</html>
"""


def esc(s):
    return html.escape(s or "", quote=True)


def inline(s):
    s = esc(s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    return s


def md_to_html(src):
    out = []
    in_ul = False

    def close_ul():
        nonlocal in_ul
        if in_ul:
            out.append("</ul>")
            in_ul = False

    for raw in src.splitlines():
        line = raw.rstrip()
        if line.startswith("### "):
            close_ul()
            out.append(f"<h3>{inline(line[4:])}</h3>")
        elif line.startswith("## "):
            close_ul()
            out.append(f"<h2>{inline(line[3:])}</h2>")
        elif line.startswith("# "):
            close_ul()
            out.append(f"<h1>{inline(line[2:])}</h1>")
        elif re.match(r"^[-*] ", line):
            if not in_ul:
                out.append("<ul>")
                in_ul = True
            out.append(f"<li>{inline(line[2:])}</li>")
        elif not line.strip():
            close_ul()
        else:
            close_ul()
            out.append(f"<p>{inline(line)}</p>")
    close_ul()
    return "\n".join(out)


def read_text(path):
    if path.is_file():
        return path.read_text(encoding="utf-8", errors="replace")
    return ""


def first_heading(text):
    for line in text.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return ""


def blurb(text):
    lines = []
    started = False
    for line in text.splitlines():
        if line.startswith("# ") and not started:
            continue
        if line.lower().startswith("audience:"):
            break
        if not line.strip():
            if started:
                break
            continue
        started = True
        if line.lower().startswith("description:"):
            line = line.split(":", 1)[1].strip()
        lines.append(line.strip())
    paragraph = " ".join(lines)
    if len(paragraph) > 220:
        paragraph = paragraph[:217].rsplit(" ", 1)[0] + "…"
    return paragraph


def verdict_of(text):
    m = re.search(r"^VERDICT:\s*(.+)$", text, re.M)
    if not m:
        return None, ""
    line = m.group(1).strip()
    word = line.split()[0].strip(".:").upper() if line else ""
    return word, line


def kind_of(word):
    if word == "SHIP":
        return "ship"
    if word == "REVISE":
        return "revise"
    return "wait"


def list_frames(version_dir, pattern):
    frames = version_dir / "frames"
    if not frames.is_dir():
        return []
    return sorted(p.name for p in frames.glob(pattern))


def scan():
    runs = []
    if not RUNS.is_dir():
        return runs
    for folder in sorted(p for p in RUNS.iterdir() if p.is_dir()):
        task = read_text(folder / "TASK.md")
        title = first_heading(task) or folder.name
        versions = []
        for vdir in sorted(p for p in folder.iterdir() if p.is_dir() and re.fullmatch(r"v\d+", p.name)):
            review = read_text(vdir / "review.md")
            word, line = verdict_of(review)
            sheets = list_frames(vdir, "sheet_*.png")
            frames = list_frames(vdir, "frame_*.png")
            thumb = sheets[0] if sheets else (frames[0] if frames else None)
            versions.append({
                "name": vdir.name,
                "verdict": word,
                "verdict_line": line,
                "review": review,
                "notes": read_text(vdir / "maker_notes.md"),
                "video": (vdir / "video.mp4").is_file(),
                "sheets": sheets,
                "thumb": thumb,
            })
        runs.append({
            "id": folder.name,
            "title": title,
            "blurb": blurb(task),
            "task": task,
            "versions": versions,
        })
    return runs


def page(title, body):
    return PAGE.format(title=esc(title), body=body).encode("utf-8")


def media_url(run_id, *parts):
    return "/media/" + "/".join([run_id, *parts])


def index_html(runs):
    cards = []
    for run in runs:
        latest = run["versions"][-1] if run["versions"] else None
        if latest and latest["thumb"]:
            thumb = (
                f'<div class="thumb"><img src="{esc(media_url(run["id"], latest["name"], "frames", latest["thumb"]))}" alt=""></div>'
            )
        else:
            thumb = '<div class="thumb empty">no frames</div>'
        pills = []
        for v in run["versions"]:
            label = v["name"]
            if v["verdict"]:
                label += " · " + v["verdict"]
            else:
                label += " · pending"
            pills.append(f'<span class="pill {kind_of(v["verdict"])}">{esc(label)}</span>')
        cards.append(
            f'<a class="card" href="/run/{esc(run["id"])}">'
            f"{thumb}"
            f'<div class="body">'
            f'<div class="kicker">{esc(run["id"])}</div>'
            f'<h2>{esc(run["title"])}</h2>'
            f'<p class="desc">{esc(run["blurb"])}</p>'
            f'<div class="pills">{"".join(pills)}</div>'
            f"</div></a>"
        )
    body = (
        '<header class="bar"><h1>Runs</h1>'
        f'<span class="count">{len(runs)}</span></header>'
        f'<main><div class="grid">{"".join(cards) or "<p class=missing>No runs yet.</p>"}</div></main>'
    )
    return page("Runs", body)


def run_html(run):
    panels = []
    buttons = []
    for i, v in enumerate(run["versions"]):
        on = " on" if i == len(run["versions"]) - 1 else ""
        kind = kind_of(v["verdict"])
        buttons.append(
            f'<button type="button" class="{on.strip()}" data-tab="{v["name"]}">{esc(v["name"])}'
            f' · {esc(v["verdict"] or "pending")}</button>'
        )
        if v["verdict_line"]:
            verdict = f'<p class="verdict {kind}">VERDICT: {esc(v["verdict_line"])}</p>'
        else:
            verdict = '<p class="verdict wait">No review yet.</p>'
        if v["video"]:
            src = esc(media_url(run["id"], v["name"], "video.mp4"))
            video = f'<video controls preload="metadata" src="{src}"></video>'
        else:
            video = '<p class="missing">No video.</p>'
        sheets = "".join(
            f'<img src="{esc(media_url(run["id"], v["name"], "frames", name))}" alt="{esc(name)}">'
            for name in v["sheets"]
        )
        notes = ""
        if v["notes"].strip():
            notes = f'<details><summary>Maker notes</summary><div class="prose">{md_to_html(v["notes"])}</div></details>'
        review = md_to_html(v["review"]) if v["review"].strip() else "<p class=missing>Review not written.</p>"
        panels.append(
            f'<section class="panel{on}" id="{esc(v["name"])}">'
            f"{verdict}{video}"
            f'<div class="sheets">{sheets}</div>'
            f'<div class="prose">{review}</div>'
            f"{notes}</section>"
        )
    script = """
<script>
document.querySelectorAll(".tabs button").forEach(btn => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".tabs button").forEach(b => b.classList.remove("on"));
    document.querySelectorAll(".panel").forEach(p => p.classList.remove("on"));
    btn.classList.add("on");
    document.getElementById(btn.dataset.tab).classList.add("on");
  });
});
</script>
"""
    task = ""
    if run["task"].strip():
        task = f'<details><summary>Task</summary><div class="prose">{md_to_html(run["task"])}</div></details>'
    empty = '<p class="missing">No versions yet.</p>' if not run["versions"] else ""
    body = (
        '<header class="bar"><a class="back" href="/">← runs</a>'
        f'<h1>{esc(run["title"])}</h1></header>'
        f'<main><p class="lead">{esc(run["blurb"])}</p>'
        f'<div class="tabs">{"".join(buttons)}</div>'
        f'{"".join(panels)}{empty}{task}{script}</main>'
    )
    return page(run["title"], body)


def resolve_media(parts):
    if not parts:
        return None
    path = RUNS.joinpath(*parts).resolve()
    try:
        path.relative_to(RUNS.resolve())
    except ValueError:
        return None
    if path.is_file():
        return path
    return None


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        print("%s %s" % (self.address_string(), fmt % args))

    def do_GET(self):
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        if path == "/":
            return self._html(index_html(scan()))
        if path.startswith("/run/"):
            run_id = path[len("/run/"):].strip("/")
            for run in scan():
                if run["id"] == run_id:
                    return self._html(run_html(run))
            return self._html(page("Not found", "<main><p>No such run.</p></main>"), 404)
        if path.startswith("/media/"):
            rel = [p for p in path[len("/media/"):].split("/") if p and p != "."]
            file_path = resolve_media(rel)
            if file_path is None:
                return self._html(page("Not found", "<main><p>Missing file.</p></main>"), 404)
            return self._file(file_path)
        return self._html(page("Not found", "<main><p>Not found.</p></main>"), 404)

    def _html(self, data, status=200):
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _file(self, path):
        size = path.stat().st_size
        ctype = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        start, end = 0, size - 1
        status = 200
        range_header = self.headers.get("Range")
        if range_header and range_header.startswith("bytes="):
            spec = range_header[6:].split(",", 1)[0].strip()
            if "-" in spec:
                a, b = spec.split("-", 1)
                try:
                    if a == "":
                        length = int(b)
                        start = max(0, size - length)
                    else:
                        start = int(a)
                        end = int(b) if b else size - 1
                    if 0 <= start <= end < size:
                        status = 206
                    else:
                        start, end, status = 0, size - 1, 200
                except ValueError:
                    start, end, status = 0, size - 1, 200
        length = end - start + 1
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(length))
        if status == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.end_headers()
        with path.open("rb") as f:
            f.seek(start)
            remaining = length
            while remaining:
                chunk = f.read(min(65536, remaining))
                if not chunk:
                    break
                self.wfile.write(chunk)
                remaining -= len(chunk)


def main():
    parser = argparse.ArgumentParser(description="Browse animation runs")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    httpd = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"http://{args.host}:{args.port}  ({len(scan())} runs)", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print()


if __name__ == "__main__":
    main()
