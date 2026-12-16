#!/usr/bin/env python3
"""Generate compact public GitHub statistics cards without external image services."""

import argparse
import json
import os
from pathlib import Path
from urllib.request import Request, urlopen

OWNER = "prof-sd1"
ROOT = Path(__file__).resolve().parents[1]
THEMES = {
    "light": {
        "bg": "#F7FAF7",
        "fg": "#142925",
        "muted": "#465C56",
        "accent": "#087E69",
        "border": "#D8E2DE",
        "panel": "#E9F2ED"
    },
    "dark": {
        "bg": "#0D171B",
        "fg": "#F1F5F2",
        "muted": "#B1C0BE",
        "accent": "#65D2B2",
        "border": "#293B40",
        "panel": "#122329"
    }
}


def collect():
    """Read only public owner repositories, following pagination."""
    repos = []
    page = 1
    while True:
        url = f"https://api.github.com/users/{OWNER}/repos?type=owner&per_page=100&page={page}"
        headers = {"Accept": "application/vnd.github+json", "User-Agent": "ByteNile-profile-stats"}
        if token := os.environ.get("GITHUB_TOKEN"):
            headers["Authorization"] = f"Bearer {token}"
        with urlopen(Request(url, headers=headers), timeout=30) as response:
            batch = json.load(response)
        if not isinstance(batch, list):
            raise ValueError("Unexpected GitHub API response")
        repos.extend(r for r in batch if r["private"] is False and r["owner"]["login"].lower() == OWNER.lower())
        if len(batch) < 100:
            break
        page += 1
    originals = [r for r in repos if r["fork"] is False]
    return (len(repos), len(originals), sum(r["stargazers_count"] for r in originals))


def render(values, theme):
    p = THEMES[theme]
    labels = ("Public repositories", "Non-fork repositories", "Stars on non-fork repos")
    fields = []
    for x, number, label in zip((42, 442, 842), values, labels):
        fields.append(f'<text x="{x}" y="85" font-size="52" font-weight="700" fill="{p["fg"]}">{number:,}</text>')
        fields.append(f'<text x="{x}" y="119" font-size="19" fill="{p["muted"]}">{label}</text>')
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="162" viewBox="0 0 1200 162" role="img" aria-labelledby="title">
<title id="title">{values[0]} public repositories, {values[1]} non-fork public repositories, {values[2]} stars across non-fork public repositories</title>
<rect x="1" y="1" width="1198" height="160" rx="16" fill="{p["bg"]}" stroke="{p["border"]}" stroke-width="2"/>
<g font-family="Arial, Helvetica, sans-serif">
<path d="M400 27V135M800 27V135" stroke="{p["border"]}"/>
<path d="M42 27H83M442 27H483M842 27H883" stroke="{p["accent"]}" stroke-width="4" stroke-linecap="round"/>
{chr(10).join(fields)}
</g></svg>
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", nargs=3, type=int, metavar=("PUBLIC", "NON_FORK", "STARS"), help="Render a verified offline snapshot")
    args = parser.parse_args()
    values = tuple(args.snapshot) if args.snapshot is not None else collect()
    if any(v < 0 for v in values) or values[1] > values[0]:
        raise ValueError("Invalid repository statistics")
    for name in THEMES:
        path = ROOT / "assets" / f"profile-stats-{name}.svg"
        path.parent.mkdir(exist_ok=True)
        path.write_text(render(values, name), encoding="utf-8")


if __name__ == "__main__":
    main()
