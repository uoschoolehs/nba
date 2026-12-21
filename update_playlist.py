import json
import re
import sys
import time
import requests


SITE = "https://streamfree.top"


def page_sources(session, category, stream_key, headers):
    """Direct and Back up sources from the stream's watch page.

    The API only lists StreamFree's own feeds. The Back up sources (third-party
    embeds such as "NBC HD") are written into the watch page server-side as
    `const BACKUP_SOURCES = [...]`, next to `const INITIAL_SOURCES = [...]`.
    Returns (direct, backups); both empty if the page can't be read.
    """
    url = f"{SITE}/player/{category}/{stream_key}"
    try:
        r = session.get(url, headers=headers, timeout=10)
        r.raise_for_status()
        html = r.text
    except Exception as e:
        print(f"  (no watch page for {stream_key}: {type(e).__name__})")
        return [], []

    def read_list(name):
        m = re.search(r"const " + name + r"\s*=\s*(\[.*?\]);", html)
        if not m:
            return []
        try:
            value = json.loads(m.group(1))
        except ValueError:
            return []
        return [x for x in value if isinstance(x, dict) and isinstance(x.get("url"), str) and x["url"].strip()]

    return read_list("INITIAL_SOURCES"), read_list("BACKUP_SOURCES")


def get_clean_playlist():
    base_url = "https://streamfree.top/api/v1"

    user_agent = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )

    headers = {
        "User-Agent": user_agent,
        "Referer": "https://streamfree.top/"
    }

    default_logo = (
        "https://cdn-icons-png.flaticon.com/512/5351/5351486.png"
    )

    tvg_id_map = {
        "soccer": "Soccer.Dummy.us",
        "basketball": "Basketball.Dummy.us",
        "hockey": "NHL.Hockey.Dummy.us",
        "football": "NFL.Dummy.us",
        "baseball": "MLB.Baseball.Dummy.us",
    }

    playlist_lines = ["#EXTM3U"]
    seen_urls = set()
    channel_num = 1

    def clean_text(value, default=""):
        """Prevent quotes and newlines from breaking M3U attributes."""
        if value is None:
            return default

        return (
            str(value)
            .replace('"', "'")
            .replace("\r", " ")
            .replace("\n", " ")
            .strip()
        )

    try:
        print("Connecting to stream API...")

        response = requests.get(
            f"{base_url}/streams",
            headers=headers,
            timeout=15
        )

        response.raise_for_status()

        data = response.json()

        # Handle double-encoded JSON
        if isinstance(data, str):
            data = json.loads(data)

        if not isinstance(data, dict):
            raise ValueError(
                f"Expected API dictionary, received {type(data).__name__}"
            )

        streams = data.get("streams", [])

        if not isinstance(streams, list):
            raise ValueError("API streams field is not a list")

        print(f"Retrieved {len(streams)} stream records.")

        # One session, and one watch-page request per stream with a short pause:
        # the site asks for its server to be treated gently.
        session = requests.Session()

        for stream in streams:

            if not isinstance(stream, dict):
                print("Skipping invalid stream record.")
                continue

            title = clean_text(
                stream.get("name"),
                "Live Match"
            )

            league = clean_text(stream.get("league"))

            category = clean_text(
                stream.get("category"),
                "Sports"
            ).lower()

            logo = clean_text(
                stream.get("thumbnail_url"),
                default_logo
            ) or default_logo

            tvg_id = tvg_id_map.get(
                category,
                "Live.Event.us"
            )

            display_title = (
                f"[{league}] {title}"
                if league else title
            )

            sources = []

            # Primary event-specific embed URL
            main_url = stream.get("iframe")

            if isinstance(main_url, str) and main_url.strip():
                sources.append(("Main", main_url.strip()))

            # Additional live sources
            additional_sources = stream.get(
                "additional_sources", []
            )

            if not isinstance(additional_sources, list):
                additional_sources = []

            for idx, extra in enumerate(
                additional_sources,
                start=2
            ):

                if not isinstance(extra, dict):
                    continue

                extra_url = extra.get("url")

                if (
                    extra.get("live") is True
                    and isinstance(extra_url, str)
                    and extra_url.strip()
                ):
                    quality = clean_text(
                        extra.get("quality"),
                        f"Source {idx}"
                    )

                    sources.append(
                        (quality, extra_url.strip())
                    )

            # Watch page: more Direct sources, and the Back up ones the API never lists.
            # Back ups go last, as on the site, where they're never picked automatically.
            stream_key = stream.get("stream_key")
            if isinstance(stream_key, str) and stream_key and category:
                direct, backups = page_sources(session, category, stream_key, headers)
                time.sleep(0.3)
                have = {u for _, u in sources}
                for idx, d in enumerate(direct, start=1):
                    u = d["url"].strip()
                    if u not in have and d.get("live") is not False:
                        sources.append((f"Direct {idx} {clean_text(d.get('quality'))}".strip(), u))
                        have.add(u)
                for b in backups:
                    u = b["url"].strip()
                    if u not in have:
                        name = " ".join(x for x in (clean_text(b.get("name")), clean_text(b.get("quality"))) if x)
                        sources.append((f"Back up: {name or 'source'}", u))
                        have.add(u)

            # Generate M3U entries
            for label, url in sources:

                if url in seen_urls:
                    continue

                seen_urls.add(url)

                source_title = (
                    f"{display_title} ({label})"
                )

                safe_title = clean_text(source_title)
                safe_logo = clean_text(logo)

                # Explicitly tell the app to open the
                # event-specific embed URL in its browser.
                playlist_lines.append(
                    f'#EXTINF:-1 '
                    f'tvg-chno="{channel_num}" '
                    f'tvg-id="{tvg_id}" '
                    f'tvg-name="{safe_title}" '
                    f'tvg-logo="{safe_logo}" '
                    f'x-open="browser" '
                    f'group-title="Live Events",'
                    f'{safe_title}'
                )

                # Referer and User-Agent remain metadata,
                # never destination URLs.
                playlist_lines.append(
                    "#EXTVLCOPT:http-referrer=https://streamfree.top/"
                )

                playlist_lines.append(
                    f"#EXTVLCOPT:http-user-agent={user_agent}"
                )

                # Actual event-specific destination
                playlist_lines.append(url)

                playlist_lines.append("")

                channel_num += 1

        # Never overwrite an existing playlist with empty results
        if not seen_urls:
            raise ValueError(
                "No valid stream URLs found. "
                "Existing playlist was not overwritten."
            )

        # Save playlist
        with open(
            "streamfree.m3u",
            "w",
            encoding="utf-8",
            newline="\n"
        ) as f:
            f.write("\n".join(playlist_lines))

        print("--------------------------------")
        print("PLAYLIST UPDATED SUCCESSFULLY")
        print(f"Total entries: {len(seen_urls)} "
              f"({sum('(Back up' in l for l in playlist_lines if l.startswith('#EXTINF'))} back up)")
        print("Browser mode: Enabled for all entries")
        print("Output file: streamfree.m3u")
        print("--------------------------------")

    except Exception as e:
        print(f"ERROR: {type(e).__name__}: {e}")
        sys.exit(1)


if __name__ == "__main__":
    get_clean_playlist()