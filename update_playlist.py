
import json
import sys
import requests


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

        # Validate API response
        if not isinstance(data, dict):
            raise ValueError(
                f"Expected API dictionary, received {type(data).__name__}"
            )

        streams = data.get("streams", [])

        if not isinstance(streams, list):
            raise ValueError(
                "API streams field is not a list"
            )

        print(f"Retrieved {len(streams)} stream records.")

        # Process streams
        for stream in streams:

            if not isinstance(stream, dict):
                print("Skipping invalid stream record.")
                continue

            title = clean_text(
                stream.get("name"),
                "Live Match"
            )

            league = clean_text(
                stream.get("league")
            )

            category = clean_text(
                stream.get("category"),
                "Sports"
            ).lower()

            logo = clean_text(
                stream.get("thumbnail_url"),
                default_logo
            )

            if not logo:
                logo = default_logo

            tvg_id = tvg_id_map.get(
                category,
                "Live.Event.us"
            )

            # Match the event naming style of tv.m3u
            display_title = (
                f"[{league}] {title}"
                if league else title
            )

            sources = []

            # Primary source
            main_url = stream.get("iframe")

            if isinstance(main_url, str) and main_url.strip():
                sources.append(("Main", main_url.strip()))

            # Additional sources
            additional_sources = stream.get(
                "additional_sources", []
            )

            if not isinstance(additional_sources, list):
                additional_sources = []

            for idx, extra in enumerate(
                additional_sources,
                start=2
            ):

                # Prevent .get() errors on string or invalid items
                if not isinstance(extra, dict):
                    continue

                extra_url = extra.get("url")

                if (
                    extra.get("live")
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

            # Generate M3U entries
            for label, url in sources:

                if url in seen_urls:
                    continue

                seen_urls.add(url)

                source_title = (
                    f"{display_title} ({label})"
                )

                # Match the tv.m3u EXTINF structure
                playlist_lines.append(
                    f'#EXTINF:-1 '
                    f'tvg-chno="{channel_num}" '
                    f'tvg-id="{tvg_id}" '
                    f'tvg-name="{clean_text(source_title)}" '
                    f'tvg-logo="{logo}" '
                    f'x-open="browser" '
                    f'group-title="Live Events",'
                    f'{clean_text(source_title)}'
                )

                # Separate VLC options, no pipe characters
                playlist_lines.append(
                    "#EXTVLCOPT:http-referrer=https://streamfree.top/"
                )

                playlist_lines.append(
                    f"#EXTVLCOPT:http-user-agent={user_agent}"
                )

                # Stream URL on its own line
                playlist_lines.append(url)

                # Blank line between entries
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
            "playlist.m3u",
            "w",
            encoding="utf-8",
            newline="\n"
        ) as f:
            f.write("\n".join(playlist_lines))

        print("--------------------------------")
        print("PLAYLIST UPDATED SUCCESSFULLY")
        print(f"Total entries: {len(seen_urls)}")
        print("Output file: playlist.m3u")
        print("--------------------------------")

    except Exception as e:
        print(f"ERROR: {type(e).__name__}: {e}")
        sys.exit(1)


if __name__ == "__main__":
    get_clean_playlist()
