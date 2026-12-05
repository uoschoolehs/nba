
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
        "Referer": "https://streamfree.top"
    }

    tvg_id_map = {
        "soccer": "Soccer.Dummy.us",
        "basketball": "Basketball.Dummy.us",
        "hockey": "NHL.Hockey.Dummy.us",
        "football": "NFL.Dummy.us",
        "baseball": "MLB.Baseball.Dummy.us",
    }

    playlist_lines = ["#EXTM3U"]
    seen_urls = set()
    default_logo = "https://catbox.moe"
    channel_num = 1

    try:
        # Request streams from the API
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

        # Accept either a dictionary or a list
        if isinstance(data, list):
            streams = data

        elif isinstance(data, dict):
            streams = data.get("streams", [])

        else:
            raise ValueError(
                f"Unexpected API response type: {type(data).__name__}"
            )

        if not isinstance(streams, list):
            raise ValueError(
                "API response 'streams' field is not a list"
            )

        print(f"Found {len(streams)} stream records.")

        # Process each stream
        for stream in streams:

            if not isinstance(stream, dict):
                continue

            name = str(
                stream.get("name") or "Live Match"
            ).replace('"', "'")

            league = str(
                stream.get("league") or ""
            ).replace('"', "'")

            category = str(
                stream.get("category") or ""
            ).lower()

            logo = stream.get("thumbnail_url") or default_logo

            tvg_id = tvg_id_map.get(
                category,
                "Live.Event.us"
            )

            prefix = f"[{league}] " if league else ""

            sources = []

            # Main stream
            main_url = stream.get("iframe")

            if isinstance(main_url, str) and main_url.strip():
                sources.append(("STRMFREE", main_url))

            # Additional sources
            additional_sources = stream.get("additional_sources", [])

            if not isinstance(additional_sources, list):
                additional_sources = []

            for idx, extra in enumerate(
                additional_sources,
                start=2
            ):

                if not isinstance(extra, dict):
                    continue

                extra_url = extra.get("url")

                if extra.get("live") and isinstance(extra_url, str) and extra_url.strip():

                    quality = extra.get("quality") or f"OP{idx}"

                    sources.append(
                        (f"STRMFREE {quality}", extra_url)
                    )

            # Add sources to playlist
            for source_label, url in sources:

                if url in seen_urls:
                    continue

                seen_urls.add(url)

                display_title = (
                    f"{prefix}{name} ({source_label})"
                )

                entry = (
                    f'#EXTINF:-1 tvg-chno="{channel_num}" '
                    f'tvg-id="{tvg_id}" '
                    f'tvg-name="{display_title}" '
                    f'tvg-logo="{logo}" '
                    f'group-title="Live Events",{display_title}\n'
                    f'#EXTVLCOPT:http-referrer=https://streamfree.top\n'
                    f'#EXTVLCOPT:http-user-agent={user_agent}\n'
                    f'{url}\n'
                )

                playlist_lines.append(entry)

                channel_num += 1

        # Do not overwrite the playlist with an empty result
        if not seen_urls:
            raise ValueError(
                "No valid stream URLs found. Existing playlist preserved."
            )

        # Write playlist
        with open(
            "playlist.m3u",
            "w",
            encoding="utf-8"
        ) as f:

            f.write("\n".join(playlist_lines))

        print(
            f"Playlist Updated Successfully! "
            f"({len(seen_urls)} entries written)"
        )

    except Exception as e:

        print(f"ERROR: {type(e).__name__}: {e}")

        sys.exit(1)


if __name__ == "__main__":
    get_clean_playlist()
