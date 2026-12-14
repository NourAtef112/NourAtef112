"""Render the profile's stats and contribution cards as SVG.

Run by .github/workflows/profile-cards.yml. Reads public data from the
GitHub GraphQL API with GITHUB_TOKEN, or from a JSON file passed as the
first argument (used for local renders).
"""
import json
import math
import os
import sys
import urllib.request
from datetime import date

LOGIN = os.environ.get("PROFILE_LOGIN", "NourAtef112")
OUT_DIR = os.path.join(os.path.dirname(__file__), "..", "assets")
FONT = "'Segoe UI', Ubuntu, 'Helvetica Neue', Arial, sans-serif"

QUERY = """
query($login: String!) {
  user(login: $login) {
    followers { totalCount }
    repositories(ownerAffiliations: OWNER, privacy: PUBLIC, first: 100) {
      totalCount
      nodes { stargazerCount }
    }
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionLevel } }
      }
    }
  }
}
"""

LEVELS = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2,
          "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}


def fetch():
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": LOGIN}}).encode(),
        headers={"Authorization": f"bearer {os.environ['GITHUB_TOKEN']}",
                 "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        payload = json.load(resp)
    if payload.get("errors"):
        raise SystemExit(f"GraphQL error: {payload['errors']}")
    user = payload["data"]["user"]
    cal = user["contributionsCollection"]["contributionCalendar"]
    days = [(d["date"], LEVELS[d["contributionLevel"]])
            for w in cal["weeks"] for d in w["contributionDays"]]
    return {
        "stars": sum(r["stargazerCount"] for r in user["repositories"]["nodes"]),
        "contributions": cal["totalContributions"],
        "repos": user["repositories"]["totalCount"],
        "followers": user["followers"]["totalCount"],
        "days": days,
    }


def backdrop(w, h, uid):
    """Dark glass panel with soft colour glows, shared by both cards."""
    return f"""
  <defs>
    <filter id="blur{uid}" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="38"/></filter>
    <linearGradient id="edge{uid}" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#58a6ff" stop-opacity=".55"/>
      <stop offset=".5" stop-color="#a371f7" stop-opacity=".25"/>
      <stop offset="1" stop-color="#3fb950" stop-opacity=".45"/>
    </linearGradient>
    <clipPath id="clip{uid}"><rect width="{w}" height="{h}" rx="14"/></clipPath>
  </defs>
  <g clip-path="url(#clip{uid})">
    <rect width="{w}" height="{h}" fill="#0b0f17"/>
    <g filter="url(#blur{uid})" opacity=".55">
      <circle cx="{w*0.12:.0f}" cy="10" r="90" fill="#1f6feb"/>
      <circle cx="{w*0.62:.0f}" cy="{h+20}" r="90" fill="#8957e5"/>
      <circle cx="{w*0.95:.0f}" cy="{h*0.3:.0f}" r="80" fill="#238636"/>
    </g>
    <rect x="12" y="12" width="{w-24}" height="{h-24}" rx="11" fill="#0d1117" fill-opacity=".72" stroke="#ffffff" stroke-opacity=".08"/>
  </g>
  <rect x=".75" y=".75" width="{w-1.5}" height="{h-1.5}" rx="13.5" fill="none" stroke="url(#edge{uid})" stroke-width="1.5"/>"""


def bar_fraction(value):
    """How full a tile's bar is: the value against the next power of ten."""
    target = 10 ** max(1, math.ceil(math.log10(value + 1)))
    return max(0.04, min(1.0, value / target))


def stats_card(data):
    w, h = 860, 176
    tiles = [("STARS", data["stars"], "#58a6ff"),
             ("CONTRIBUTIONS", data["contributions"], "#39c5cf"),
             ("REPOS", data["repos"], "#a371f7"),
             ("FOLLOWERS", data["followers"], "#3fb950")]
    gap, x0, tw, th, ty = 14, 28, 0, 82, 72
    tw = (w - 2 * x0 - gap * (len(tiles) - 1)) / len(tiles)
    parts = []
    for i, (label, value, colour) in enumerate(tiles):
        x = x0 + i * (tw + gap)
        fill = (tw - 32) * bar_fraction(value)
        parts.append(f"""
  <g transform="translate({x:.1f},{ty})">
    <rect width="{tw:.1f}" height="{th}" rx="10" fill="#161b22" fill-opacity=".85" stroke="{colour}" stroke-opacity=".35"/>
    <text x="16" y="22" fill="#8b949e" font-size="10" font-weight="700" letter-spacing="1.2">{label}</text>
    <text x="16" y="52" fill="{colour}" font-size="26" font-weight="800">{value:,}</text>
    <rect x="16" y="64" width="{tw-32:.1f}" height="5" rx="2.5" fill="#30363d"/>
    <rect x="16" y="64" width="{fill:.1f}" height="5" rx="2.5" fill="{colour}"/>
  </g>""")
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" font-family="{FONT}" role="img" aria-label="GitHub stats for {LOGIN}">{backdrop(w, h, "s")}
  <text x="28" y="42" fill="#f0f6fc" font-size="19" font-weight="700">Profile Signal</text>
  <text x="28" y="59" fill="#8b949e" font-size="11" font-weight="600">Live GitHub stats for @{LOGIN}</text>{"".join(parts)}
</svg>
"""


def heatmap_card(data):
    days = data["days"]
    palette = ["#161b22", "#123a63", "#1f5fa6", "#3a86e0", "#79c0ff"]
    cell, step = 11, 14
    first_weekday = (date.fromisoformat(days[0][0]).weekday() + 1) % 7  # Sunday = 0
    weeks = (first_weekday + len(days) + 6) // 7
    w = 56 + weeks * step
    w = max(w, 860)
    grid_w = weeks * step - (step - cell)
    gx = (w - grid_w) / 2
    h = 74 + 7 * step + 22
    rects = []
    for i, (_, level) in enumerate(days):
        slot = first_weekday + i
        x = gx + (slot // 7) * step
        y = 74 + (slot % 7) * step
        rects.append(f'<rect x="{x:.1f}" y="{y}" width="{cell}" height="{cell}" rx="2.5" fill="{palette[level]}"/>')
    legend_x = w - 28 - 5 * step - 60
    legend = "".join(
        f'<rect x="{legend_x + 30 + k*step}" y="33" width="{cell}" height="{cell}" rx="2.5" fill="{palette[k]}"/>'
        for k in range(5))
    total = data["contributions"]
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" font-family="{FONT}" role="img" aria-label="{total} contributions in the last year">{backdrop(w, h, "h")}
  <text x="28" y="42" fill="#f0f6fc" font-size="19" font-weight="700">Contribution Activity</text>
  <text x="28" y="59" fill="#8b949e" font-size="11" font-weight="600">{total:,} contributions in the last year</text>
  <text x="{legend_x}" y="42" fill="#8b949e" font-size="10">Less</text>{legend}
  <text x="{legend_x + 36 + 5*step}" y="42" fill="#8b949e" font-size="10">More</text>
  {"".join(rects)}
</svg>
"""


def main():
    if len(sys.argv) > 1:
        with open(sys.argv[1]) as f:
            data = json.load(f)
    else:
        data = fetch()
    os.makedirs(OUT_DIR, exist_ok=True)
    for name, svg in (("profile-signal.svg", stats_card(data)),
                      ("contribution-activity.svg", heatmap_card(data))):
        with open(os.path.join(OUT_DIR, name), "w") as f:
            f.write(svg)
    print(f"stars={data['stars']} contributions={data['contributions']} "
          f"repos={data['repos']} followers={data['followers']} days={len(data['days'])}")


if __name__ == "__main__":
    main()
