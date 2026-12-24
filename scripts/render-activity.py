"""Prepare contribution artwork and render public GitHub counts as local SVGs."""

import argparse
import json
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path


SVG = "{http://www.w3.org/2000/svg}"
PALETTES = {
    "light": {
        "background": "#f4f8fb",
        "border": "#d6e3ee",
        "text": "#355470",
        "blue": "#184983",
        "mint": "#11695d",
    },
    "dark": {
        "background": "#101d30",
        "border": "#28415e",
        "text": "#a7bbd0",
        "blue": "#a7ccff",
        "mint": "#79e8c2",
    },
}


def github_json(*arguments):
    result = subprocess.run(
        ["gh", "api", *arguments], check=True, stdout=subprocess.PIPE, text=True,
        encoding="utf-8", timeout=90,
    )
    return json.loads(result.stdout)


def public_counts(username):
    pages = github_json(
        "--paginate", "--slurp", f"users/{username}/repos?type=owner&per_page=100"
    )
    repositories = [repo for page in pages for repo in page if repo["private"] is False]
    pull_requests = github_json(
        "--method", "GET", "search/issues",
        "-f", f"q=author:{username} is:pr is:public", "-F", "per_page=1",
    )
    if pull_requests["incomplete_results"]:
        raise ValueError("GitHub returned an incomplete public pull request count")

    return (
        len(repositories),
        sum(repo["stargazers_count"] for repo in repositories),
        pull_requests["total_count"],
    )


def stats_svg(counts, palette):
    columns = []
    labels = ("Public repos", "Stars received", "Public PRs")
    for index, (label, count) in enumerate(zip(labels, counts, strict=True)):
        x = 30 + index * 258
        accent = palette["mint"] if index == 1 else palette["blue"]
        number = f"{count:,}"
        size = min(48, 360 // len(number))
        columns.append(f'''  <g transform="translate({x} 0)">
    <text class="value" x="0" y="67" fill="{accent}" font-size="{size}">{number}</text>
    <text class="label" x="0" y="106">{label}</text>
  </g>''')

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="780" height="134" viewBox="0 0 780 134" role="img" aria-labelledby="title description">
  <title id="title">GitHub public activity</title>
  <desc id="description">{counts[0]:,} owned public repositories, {counts[1]:,} stars on those repositories, and {counts[2]:,} pull requests opened in public repositories.</desc>
  <style>
    .value {{ font-family: ui-monospace, Consolas, monospace; font-weight: 600; }}
    .label {{ font: 500 23px system-ui, sans-serif; fill: {palette['text']}; }}
  </style>
  <rect x="0.5" y="0.5" width="779" height="133" rx="14" fill="{palette['background']}" stroke="{palette['border']}"/>
  <path d="M258 27v80m258-80v80" stroke="{palette['border']}"/>
{chr(10).join(columns)}
</svg>
'''


def prepare_snake(path):
    markup = path.read_text(encoding="utf-8")
    root = ET.fromstring(markup)
    if root.tag != f"{SVG}svg" or root.find(f"{SVG}style") is None or "@keyframes" not in markup:
        raise ValueError(f"Expected animated snake SVG in {path.name}")

    # Keep the intact contribution grid visible when the viewer reduces motion.
    reduced_motion = (
        "<style>@media(prefers-reduced-motion:reduce){"
        "*{animation:none!important}.s{display:none}}</style>"
    )
    return markup.replace("</svg>", f"{reduced_motion}</svg>", 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("username")
    parser.add_argument("directory", type=Path, help="directory containing both snake SVGs")
    args = parser.parse_args()

    outputs = {
        f"snake-{theme}.svg": prepare_snake(args.directory / f"snake-{theme}.svg")
        for theme in PALETTES
    }
    counts = public_counts(args.username)
    outputs.update({
        f"stats-{theme}.svg": stats_svg(counts, palette)
        for theme, palette in PALETTES.items()
    })
    for name, markup in outputs.items():
        ET.fromstring(markup)
        (args.directory / name).write_text(markup, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
