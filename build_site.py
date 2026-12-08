#!/usr/bin/env python3
"""Build a static, videos-only gallery into docs/ for GitHub Pages.

    python3 build_site.py            # copy videos as-is
    python3 build_site.py --crf 32   # re-encode smaller with ffmpeg

Only video.mp4, a small poster JPG, the title and the one-line verdict are
published. Frames, reviews, maker notes and code stay local.
"""

import argparse
import shutil
import subprocess
from pathlib import Path

import serve

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "docs"

STYLE_EXTRA = """
  .vtabs { display: flex; gap: 6px; flex-wrap: wrap; margin: 2px 0 4px; }
  .vtabs button {
    font: 11px/1 ui-sans-serif, system-ui, sans-serif; letter-spacing: 0.04em;
    background: transparent; color: var(--wait);
    border: 1px solid var(--line); border-radius: 999px; padding: 4px 9px; cursor: pointer;
  }
  .vtabs button.ship { color: var(--ship); border-color: #2e5a40; }
  .vtabs button.revise { color: var(--revise); border-color: #6a4030; }
  .vtabs button.on { background: var(--text); color: var(--bg); border-color: var(--text); }
  .card { display: flex; flex-direction: column; background: var(--card);
    border: 1px solid var(--line); border-radius: 14px; overflow: hidden; }
  .card video { border-radius: 0; max-height: none; aspect-ratio: 16 / 9; }
  .verdict { margin: 0; font-size: 12px; }
"""

SCRIPT = """
<script>
document.querySelectorAll(".card").forEach(card => {
  const video = card.querySelector("video");
  const line = card.querySelector(".verdict");
  card.querySelectorAll(".vtabs button").forEach(btn => {
    btn.addEventListener("click", () => {
      card.querySelectorAll(".vtabs button").forEach(b => b.classList.remove("on"));
      btn.classList.add("on");
      video.poster = btn.dataset.poster;
      video.src = btn.dataset.src;
      line.textContent = btn.dataset.verdict;
      line.className = "verdict " + btn.dataset.kind;
    });
  });
});
</script>
"""


def export_video(src, dst, crf):
    if crf is None:
        shutil.copy2(src, dst)
        return
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-i", str(src),
         "-c:v", "libx264", "-preset", "slow", "-crf", str(crf),
         "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an", str(dst)],
        check=True,
    )


def export_poster(src, dst):
    # Last frame, small: the finished picture reads best as a thumbnail.
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-sseof", "-0.1", "-i", str(src),
         "-frames:v", "1", "-vf", "scale=640:-2", "-q:v", "5", str(dst)],
        check=True,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--crf", type=int, default=None,
                        help="re-encode with this x264 CRF (higher = smaller)")
    args = parser.parse_args()

    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "v").mkdir(parents=True)

    cards = []
    total = 0
    for run in serve.scan():
        versions = [v for v in run["versions"] if v["video"]]
        if not versions:
            continue
        buttons = []
        for i, v in enumerate(versions):
            src = serve.RUNS / run["id"] / v["name"] / "video.mp4"
            name = f'{run["id"]}-{v["name"]}'
            export_video(src, OUT / "v" / f"{name}.mp4", args.crf)
            export_poster(src, OUT / "v" / f"{name}.jpg")
            total += (OUT / "v" / f"{name}.mp4").stat().st_size
            kind = serve.kind_of(v["verdict"])
            label = v["name"] + (" · " + v["verdict"] if v["verdict"] else "")
            verdict = ("VERDICT: " + v["verdict_line"]) if v["verdict_line"] else "No review."
            on = " on" if i == len(versions) - 1 else ""
            buttons.append(
                f'<button type="button" class="{kind}{on}" data-src="v/{serve.esc(name)}.mp4" '
                f'data-poster="v/{serve.esc(name)}.jpg" data-kind="{kind}" '
                f'data-verdict="{serve.esc(verdict)}">{serve.esc(label)}</button>'
            )
        latest = versions[-1]
        name = f'{run["id"]}-{latest["name"]}'
        kind = serve.kind_of(latest["verdict"])
        verdict = ("VERDICT: " + latest["verdict_line"]) if latest["verdict_line"] else "No review."
        cards.append(
            '<div class="card">'
            f'<video controls preload="none" playsinline poster="v/{serve.esc(name)}.jpg" '
            f'src="v/{serve.esc(name)}.mp4"></video>'
            '<div class="body">'
            f'<h2>{serve.esc(run["title"])}</h2>'
            f'<p class="desc">{serve.esc(run["blurb"])}</p>'
            f'<div class="vtabs">{"".join(buttons)}</div>'
            f'<p class="verdict {kind}">{serve.esc(verdict)}</p>'
            "</div></div>"
        )

    body = (
        '<header class="bar"><h1>Analisi 1 — animations</h1>'
        f'<span class="count">{len(cards)}</span></header>'
        f'<main><div class="grid">{"".join(cards)}</div></main>{SCRIPT}'
    )
    html = serve.PAGE.format(title="Analisi 1 — animations", body=body)
    html = html.replace("</style>", STYLE_EXTRA + "</style>", 1)
    (OUT / "index.html").write_text(html, encoding="utf-8")
    (OUT / ".nojekyll").write_text("")
    print(f"{len(cards)} runs, videos {total / 1e6:.1f} MB -> {OUT}")


if __name__ == "__main__":
    main()
