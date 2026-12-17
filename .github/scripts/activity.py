"""Render a rolling year of GitHub activity using the workflow's read scope."""

import json
import subprocess
from datetime import datetime, timedelta, timezone
from itertools import groupby
from pathlib import Path
from string import Template

ROOT = Path(__file__).resolve().parents[2]
QUERY = """
query($from: DateTime!, $to: DateTime!) {
  user(login: "sandeepsuri") {
    contributionsCollection(from: $from, to: $to) {
      totalCommitContributions
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}
"""


def fetch(first, last):
    response = subprocess.check_output([
        "gh", "api", "graphql", "-f", f"query={QUERY}",
        "-f", f"from={first}T00:00:00Z", "-f", f"to={last}T23:59:59Z",
    ])
    return json.loads(response)["data"]["user"]["contributionsCollection"]


def render(collection, last):
    calendar = collection["contributionCalendar"]
    days = [day for week in calendar["weeks"] for day in week["contributionDays"]]
    dates = [last - timedelta(days=i) for i in reversed(range(365))]
    counts = [day["contributionCount"] for day in days]
    if ([day["date"] for day in days] != [day.isoformat() for day in dates]
            or sum(counts) != calendar["totalContributions"]):
        raise ValueError("Incomplete GitHub calendar. Keeping the previous graphic.")

    streak = max((len(list(group)) for active, group in groupby(counts, bool) if active),
                 default=0)
    recent = counts[-56:]
    peak = max(recent) or 1
    bars = []
    for i, count in enumerate(recent):
        # Equal increments in height represent equal numbers of contributions.
        height = 12 + 160 * count / peak
        color = "#d8d6d3" if not count else "#ff4694"
        opacity = 0.4 + 0.6 * count / peak if count else 1
        bars.append(
            f'<rect x="{44 + i * 20}" y="{200 - height / 2:.1f}" width="12" '
            f'height="{height:.1f}" rx="6" fill="{color}" opacity="{opacity:.2f}">'
            f'<title>{dates[i - 56]} · {count}</title></rect>'
        )

    template = Template(Path(__file__).with_name("activity.svg.tmpl").read_text())
    return template.substitute(
        bars="\n".join(bars),
        start=dates[-56].strftime("%b %d").upper(),
        end=last.strftime("%b %d").upper(),
        through=last.strftime("%b %d, %Y").upper(),
        total=f"{sum(counts):,}",
        commits=f'{collection["totalCommitContributions"]:,}',
        streak=streak,
    )


if __name__ == "__main__":
    yesterday = datetime.now(timezone.utc).date() - timedelta(days=1)
    data = fetch(yesterday - timedelta(days=364), yesterday)
    (ROOT / "assets/activity.svg").write_text(render(data, yesterday))
