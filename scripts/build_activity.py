"""Draw the activity card for the profile README from live GitHub data.

Local draft only. Requires an authenticated GitHub CLI (`gh auth login`).
Writes assets/activity-light.svg and assets/activity-dark.svg.
"""
import json
import subprocess
from datetime import date
from pathlib import Path

ASSETS = Path(__file__).resolve().parent.parent / "assets"
QUERY = """
query($from: DateTime!, $to: DateTime!) {
  user(login: "sandeepsuri") {
    contributionsCollection(from: $from, to: $to) {
      totalCommitContributions
      totalPullRequestContributions
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}
"""

THEMES = {
    # GitHub's own text/border tokens so the card sits on the page natively.
    "light": {"text": "#1f2328", "muted": "#59636e", "grid": "#d1d9e0", "bar": "#257de0"},
    "dark": {"text": "#f0f6fc", "muted": "#9198a1", "grid": "#3d444d", "bar": "#338ced"},
}
FONT = "-apple-system, BlinkMacSystemFont, 'Segoe UI', 'Noto Sans', Helvetica, Arial, sans-serif"


MONTHS = 4  # current month plus the three before it


def window_start(today):
    y, m = today.year, today.month - (MONTHS - 1)
    while m < 1:
        y, m = y - 1, m + 12
    return date(y, m, 1)


def fetch():
    today = date.today()
    start = window_start(today)
    out = subprocess.check_output([
        "gh", "api", "graphql", "-f", f"query={QUERY}",
        "-f", f"from={start}T00:00:00Z", "-f", f"to={today}T23:59:59Z",
    ])
    c = json.loads(out)["data"]["user"]["contributionsCollection"]
    days = [d for w in c["contributionCalendar"]["weeks"] for d in w["contributionDays"]]
    weeks = [(w["contributionDays"][0]["date"], sum(d["contributionCount"] for d in w["contributionDays"]))
             for w in c["contributionCalendar"]["weeks"]]
    return {
        "start": start,
        "total": c["contributionCalendar"]["totalContributions"],
        "commits": c["totalCommitContributions"],
        "prs": c["totalPullRequestContributions"],
        "active": sum(1 for d in days if d["contributionCount"] > 0),
        "weeks": weeks,
        "through": date.fromisoformat(days[-1]["date"]),
    }


def nice_max(v):
    for step in (50, 100, 200, 250, 500, 1000, 2000):
        if v / step <= 4:
            return step * -(-v // step), step
    return v, v


def bar_path(x, base, w, h, r=4):
    """Column with 4px rounded data-end, square at the baseline."""
    if h <= 0:
        return ""
    r = min(r, h, w / 2)
    top = base - h
    return (f"M{x},{base}V{top + r}Q{x},{top} {x + r},{top}H{x + w - r}"
            f"Q{x + w},{top} {x + w},{top + r}V{base}Z")


def svg(data, theme):
    t = THEMES[theme]
    W, H = 900, 300
    plot_l, plot_r, plot_t, base = 44, W, 128, 262
    series = data["weeks"]
    top, step = nice_max(max(v for _, v in series))
    slot = (plot_r - plot_l) / len(series)
    bw = 24

    grid = []
    for tick in range(0, top + 1, step):
        y = base - (base - plot_t) * tick / top
        grid.append(f'<line x1="{plot_l}" x2="{plot_r}" y1="{y:.1f}" y2="{y:.1f}" stroke="{t["grid"]}" stroke-width="1"/>')
        grid.append(f'<text x="{plot_l - 10}" y="{y + 4:.1f}" text-anchor="end" font-size="12" fill="{t["muted"]}">{tick:,}</text>')

    peak = max(range(len(series)), key=lambda i: series[i][1])
    last = len(series) - 1
    bars, labels, seen = [], [], set()
    for i, (wk, v) in enumerate(series):
        d = date.fromisoformat(wk)
        cx = plot_l + slot * i + slot / 2
        h = (base - plot_t) * v / top
        bars.append(f'<path d="{bar_path(cx - bw / 2, base, bw, h)}" fill="{t["bar"]}"><title>Week of {d:%b %-d}: {v:,}</title></path>')
        # month label under the first week that starts in (or opens) each month
        key = max(d, data["start"]).strftime("%Y-%m")
        if key not in seen:
            seen.add(key)
            labels.append(f'<text x="{cx - bw / 2:.1f}" y="{base + 20}" font-size="12" fill="{t["muted"]}">{max(d, data["start"]):%b}</text>')
        if i in (peak, last):
            labels.append(f'<text x="{cx:.1f}" y="{base - h - 8:.1f}" text-anchor="middle" font-size="12" font-weight="600" fill="{t["text"]}">{v:,}</text>')

    avg = round(data["total"] / len(data["weeks"]))
    best = max(v for _, v in data["weeks"])
    stats = [(f"{avg:,}", "per week, on average"), (f"{best:,}", "best week"), (f'{data["active"]:,}', "active days")]
    stat_svg = []
    x = W
    for value, label in reversed(stats):
        stat_svg.append(
            f'<text x="{x}" y="46" text-anchor="end" font-size="22" font-weight="600" fill="{t["text"]}">{value}</text>'
            f'<text x="{x}" y="68" text-anchor="end" font-size="13" fill="{t["muted"]}">{label}</text>')
        x -= 170

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H + 10}" viewBox="0 0 {W} {H + 10}" font-family="{FONT}">
<title>{data["total"]:,} contributions since {data["start"]:%B %-d}, by week. Best week {best:,}; {data["active"]:,} active days</title>
<text x="0" y="52" font-size="48" font-weight="600" letter-spacing="-1.5" fill="{t["text"]}">{data["total"]:,}</text>
<text x="2" y="78" font-size="14" fill="{t["muted"]}">contributions since {data["start"]:%b %-d} · updated {data["through"]:%b %-d, %Y}</text>
{''.join(stat_svg)}
{''.join(grid)}
{''.join(bars)}
{''.join(labels)}
</svg>
"""


if __name__ == "__main__":
    data = fetch()
    ASSETS.mkdir(exist_ok=True)
    for theme in THEMES:
        (ASSETS / f"activity-{theme}.svg").write_text(svg(data, theme))
    print(f'{data["total"]:,} contributions since {data["start"]} · {data["commits"]} commits · {data["prs"]} PRs · {data["active"]} active days')
