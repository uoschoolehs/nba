#!/usr/bin/env python3
"""Build sportsurge.m3u from Sportsurge's public event-page listings.

This collects browser event-page URLs (/watch/... and /event/...). It does not
extract direct media files, inspect player streams, or bypass access controls.

Run:
    py -3 sportsurge_scraper.py
    py -3 sportsurge_scraper.py --input-html isportsurge_home.html
"""

from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
import re
import sys
from urllib.parse import unquote, urljoin, urlparse

import requests

HOME_URL = "https://isportsurge.ws/index16"
ALLOWED_HOSTS = {"isportsurge.ws", "www.isportsurge.ws"}
OUTPUT_FILE = Path(__file__).resolve().with_name("sportsurge.m3u")
SAVED_HTML = Path(__file__).resolve().with_name("sportsurge_home_latest.html")
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0.0.0 Safari/537.36"
)

CATEGORY_NAMES = {
    "nba": "NBA",
    "nfl": "NFL",
    "mlb": "MLB",
    "nhl": "NHL",
    "ncaa": "NCAA Men",
    "ncaa-women": "NCAA Women",
    "cfb": "NCAAF",
    "f1": "F1",
    "wwe": "WWE",
    "mma": "MMA",
    "wnba": "WNBA",
    "soccer": "Soccer",
    "boxing": "Boxing",
    "other": "Other",
}


def is_event_url(url: str) -> bool:
    parsed = urlparse(url)
    path_parts = [part for part in parsed.path.split("/") if part]
    return (
        parsed.scheme in {"http", "https"}
        and parsed.hostname in ALLOWED_HOSTS
        and len(path_parts) >= 2
        and path_parts[0] in {"watch", "event"}
    )


class EventAnchorParser(HTMLParser):
    """Collect every event-page anchor, without relying on CSS class names."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.events: list[dict[str, object]] = []
        self.current: dict[str, object] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attrs_dict = dict(attrs)

        if tag == "a":
            if self.current is not None:
                return
            href = (attrs_dict.get("href") or "").strip()
            if href and is_event_url(urljoin(HOME_URL, href)):
                self.current = {
                    "href": href,
                    "classes": (attrs_dict.get("class") or "").split(),
                    "image_alts": [],
                    "heading_parts": [],
                    "text_parts": [],
                    "inside_h4": False,
                }
            return

        if self.current is None:
            return

        if tag == "h4":
            self.current["inside_h4"] = True
        elif tag == "img":
            alt = (attrs_dict.get("alt") or "").strip()
            if alt:
                self.current["image_alts"].append(alt)  # type: ignore[union-attr]

    def handle_endtag(self, tag: str) -> None:
        if self.current is None:
            return

        if tag == "h4":
            self.current["inside_h4"] = False
        elif tag == "a":
            self.events.append(self.current)
            self.current = None

    def handle_data(self, data: str) -> None:
        if self.current is None:
            return
        cleaned = " ".join(data.split())
        if not cleaned:
            return
        self.current["text_parts"].append(cleaned)  # type: ignore[union-attr]
        if self.current.get("inside_h4"):
            self.current["heading_parts"].append(cleaned)  # type: ignore[union-attr]


def category_for_url(url: str) -> str:
    parts = [part for part in urlparse(url).path.split("/") if part]
    if len(parts) >= 2:
        key = parts[1].lower()
        return CATEGORY_NAMES.get(key, key.replace("-", " ").title())
    return "Sports"


def title_for_event(event: dict[str, object], url: str) -> str:
    image_alts = event.get("image_alts", [])
    if isinstance(image_alts, list):
        # Best source: explicit image alt such as "Watch NBA: Team A vs Team B".
        for alt in image_alts:
            if isinstance(alt, str) and alt.lower().startswith("watch "):
                title = re.sub(r"^watch\s+[^:]+:\s*", "", alt, flags=re.IGNORECASE)
                if title.strip():
                    return title.strip()

        # Team logos often provide each team's name in alt text.
        team_names = [
            alt.strip() for alt in image_alts
            if isinstance(alt, str)
            and alt.strip()
            and alt.strip().lower() not in CATEGORY_NAMES
            and not alt.strip().lower().startswith("watch ")
        ]
        if len(team_names) >= 2:
            return f"{team_names[0]} vs {team_names[1]}"

    heading_parts = event.get("heading_parts", [])
    if isinstance(heading_parts, list):
        heading = " ".join(str(part) for part in heading_parts).strip()
        if heading:
            return heading

    path_parts = [part for part in urlparse(url).path.split("/") if part]
    if len(path_parts) >= 3:
        slug = path_parts[2]
        slug = re.sub(r"-\d+$", "", slug)
        slug = re.sub(r"-live-streaming-links$", "", slug, flags=re.IGNORECASE)
        return unquote(slug).replace("-", " ").title()
    return url


def collect_events(html: str, page_url: str = HOME_URL) -> tuple[list[tuple[str, str, str]], int]:
    parser = EventAnchorParser()
    parser.feed(html)

    results: list[tuple[str, str, str]] = []
    seen: set[str] = set()
    class_card_count = 0

    for event in parser.events:
        classes = event.get("classes", [])
        if isinstance(classes, list) and "MaclariListele" in classes:
            class_card_count += 1

        href = str(event.get("href") or "").strip()
        if not href:
            continue
        absolute_url = urljoin(page_url, href)
        if not is_event_url(absolute_url) or absolute_url in seen:
            continue

        seen.add(absolute_url)
        results.append((category_for_url(absolute_url), title_for_event(event, absolute_url), absolute_url))

    return results, class_card_count


def m3u_escape(value: str) -> str:
    return value.replace('"', "'").replace("\r", " ").replace("\n", " ").strip()


def build_m3u(events: list[tuple[str, str, str]]) -> str:
    timestamp = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")
    lines = [
        "#EXTM3U",
        f"# Last updated: {timestamp}",
        "# Browser-page directory: entries open event webpages, not direct media streams.",
    ]
    for category, title, url in events:
        lines.append(f'#EXTINF:-1 group-title="{m3u_escape(category)}",{m3u_escape(title)}')
        lines.append(url)
    return "\n".join(lines) + "\n"


def get_homepage() -> str:
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Cache-Control": "no-cache",
        "Pragma": "no-cache",
    }
    response = requests.get(HOME_URL, headers=headers, timeout=30)
    response.raise_for_status()
    content_type = response.headers.get("Content-Type", "")
    if "html" not in content_type.lower():
        raise RuntimeError(f"Expected HTML but received Content-Type: {content_type!r}")
    if len(response.text) < 1000:
        raise RuntimeError(f"Homepage response looks too small: {len(response.text)} characters")
    return response.text


def main() -> int:
    arg_parser = argparse.ArgumentParser(description="Build sportsurge.m3u from public event-page links.")
    arg_parser.add_argument("--input-html", help="Parse a saved HTML file instead of requesting the live homepage.")
    args = arg_parser.parse_args()

    try:
        if args.input_html:
            source_path = Path(args.input_html).expanduser().resolve()
            html = source_path.read_text(encoding="utf-8", errors="replace")
            source_description = str(source_path)
        else:
            html = get_homepage()
            source_description = HOME_URL
            SAVED_HTML.write_text(html, encoding="utf-8")

        events, class_card_count = collect_events(html)
        if not events:
            raise RuntimeError("No public event-page links were found; existing sportsurge.m3u was not changed.")

        OUTPUT_FILE.write_text(build_m3u(events), encoding="utf-8", newline="\n")

        print(f"Source: {source_description}")
        print(f"Raw event-page anchors found: {len(events)}")
        print(f"Anchors using the site's MaclariListele class: {class_card_count}")
        print(f"Output: {OUTPUT_FILE}")
        if not args.input_html:
            print(f"Saved fetched HTML: {SAVED_HTML}")
        print("\nAll extracted events:")
        for category, title, url in events:
            print(f"  [{category}] {title}\n    {url}")
        counts = Counter(category for category, _, _ in events)
        print("\nCounts by category:")
        for category, count in sorted(counts.items()):
            print(f"  {category}: {count}")
        print("\nDone. These are browser event pages, not direct media streams.")
        return 0

    except requests.RequestException as exc:
        print(f"REQUEST ERROR: {exc}", file=sys.stderr)
    except (OSError, UnicodeError, RuntimeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
