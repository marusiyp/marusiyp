"""Render your GitHub contribution calendar as an animated SVG with a trend line on top.

Runs in a GitHub Action (see .github/workflows/contrib-fit.yml).
Usage:  python contrib_fit.py <username> <out_dir>            (needs GITHUB_TOKEN)
        python contrib_fit.py --demo <out_dir>                (synthetic data)
"""
import json
import math
import os
import random
import sys
import urllib.request

QUERY = """query($login:String!){user(login:$login){contributionsCollection{contributionCalendar{
  totalContributions weeks{contributionDays{contributionCount date}}}}}}"""


def fetch(login):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        headers={"Authorization": f"bearer {os.environ['GITHUB_TOKEN']}", "Content-Type": "application/json"},
    )
    cal = json.load(urllib.request.urlopen(req))["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    return [[d["contributionCount"] for d in w["contributionDays"]] for w in cal["weeks"]], cal["totalContributions"]


def demo():
    random.seed(11)
    weeks = []
    for i in range(53):
        base = 0.4 + 2.6 * (i / 52) + 1.2 * math.sin(i / 6)
        weeks.append([max(0, int(random.gauss(base, 1.6))) if random.random() > 0.25 else 0 for _ in range(7)])
    return weeks, sum(map(sum, weeks))


def smooth(y, bw=0.18):
    """Gaussian kernel regression (a simple LOESS stand-in, no numpy needed)."""
    n, out = len(y), []
    for i in range(n):
        ws = [math.exp(-(((i - j) / (bw * n)) ** 2)) for j in range(n)]
        out.append(sum(w * v for w, v in zip(ws, y)) / sum(ws))
    return out


def linfit(y):
    n = len(y); xm = (n - 1) / 2; ym = sum(y) / n
    b = sum((i - xm) * (v - ym) for i, v in enumerate(y)) / sum((i - xm) ** 2 for i in range(n))
    return b, ym - b * xm


PALETTES = {
    "dark":  dict(empty="#161B22", lv=["#252A4A", "#33386B", "#454B8F", "#5B61B5"], fg="#E6EDF3", muted="#8B949E"),
    "light": dict(empty="#EBEDF0", lv=["#E6E8FB", "#CDD1F7", "#B0B5F0", "#9097E6"], fg="#1F2328", muted="#59636E"),
}


def render(weeks, total, mode):
    p = PALETTES[mode]
    cell, gap, ox, oy = 13, 3, 30, 46
    mx = max(max(w) for w in weeks) or 1
    rects = []
    for i, w in enumerate(weeks):
        for j, c in enumerate(w):
            col = p["empty"] if c == 0 else p["lv"][min(3, int(4 * c / (mx + 1)))]
            delay = (i * 0.018 + j * 0.01)
            rects.append(f'<rect x="{ox+i*(cell+gap)}" y="{oy+j*(cell+gap)}" width="{cell}" height="{cell}" rx="2.5" '
                         f'fill="{col}" opacity="0"><animate attributeName="opacity" to="1" dur="0.3s" begin="{delay:.2f}s" fill="freeze"/></rect>')
    weekly = [sum(w) for w in weeks]
    fit = smooth(weekly)
    b, a = linfit(weekly)
    top, bot = oy, oy + 7 * (cell + gap) - gap
    ymax = max(fit) * 1.15 or 1
    pts = [(ox + i * (cell + gap) + cell / 2, bot - (v / ymax) * (bot - top)) for i, v in enumerate(fit)]
    path = "M " + " L ".join(f"{x:.1f} {y:.1f}" for x, y in pts)
    trend = "↗" if b > 0 else "↘"
    W = ox * 2 + len(weeks) * (cell + gap)
    H = oy + 7 * (cell + gap) + 10
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">
  <defs><linearGradient id="g" x1="0" x2="1"><stop offset="0" stop-color="#6366F1"/><stop offset="1" stop-color="#14B8A6"/></linearGradient>
  <style>.m{{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}}
  .fit{{stroke-dasharray:2000;stroke-dashoffset:2000;animation:d 2.4s ease-out 1.4s forwards}}@keyframes d{{to{{stroke-dashoffset:0}}}}</style></defs>
  <text x="{ox}" y="26" class="m" font-size="12" fill="{p['fg']}">my learning curve</text>
  <text x="{W-ox}" y="26" class="m" font-size="12" fill="{p['muted']}" text-anchor="end">{total} contributions this year</text>
  {''.join(rects)}
  <path class="fit" d="{path}" fill="none" stroke="url(#g)" stroke-width="2.5" stroke-linecap="round"/>
</svg>'''


if __name__ == "__main__":
    if sys.argv[1] == "--demo":
        weeks, total = demo(); out = sys.argv[2]
    else:
        weeks, total = fetch(sys.argv[1]); out = sys.argv[2]
    os.makedirs(out, exist_ok=True)
    for m in ("dark", "light"):
        open(os.path.join(out, f"contrib-fit-{m}.svg"), "w").write(render(weeks, total, m))
