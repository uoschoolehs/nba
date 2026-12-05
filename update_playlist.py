import requests

def get_clean_playlist():
    base_url = "https://streamfree.top"
    user_agent = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    headers = {
        "User-Agent": user_agent,
        "Referer": "https://streamfree.top"
    }

    # Map StreamFree categories to the tvg-id format used in your tv.m3u
    tvg_id_map = {
        "soccer": "Soccer.Dummy.us",
        "basketball": "Basketball.Dummy.us",
        "hockey": "NHL.Hockey.Dummy.us",
        "football": "NFL.Dummy.us",
        "baseball": "MLB.Baseball.Dummy.us",
    }

    playlist_lines = ["#EXTM3U\n"]
    seen_urls = set()
    default_logo = "https://catbox.moe"
    channel_num = 1

    try:
        response = requests.get(f"{base_url}/streams", headers=headers, timeout=15)
        response.raise_for_status()
        data = response.json()

        for stream in data.get("streams", []):
            name = stream.get("name", "Live Match").replace('"', "'")
            league = stream.get("league", "").replace('"', "'")
            category = stream.get("category", "").lower()
            logo = stream.get("thumbnail_url") or default_logo
            tvg_id = tvg_id_map.get(category, "Live.Event.us")

            # Format title like: [Premier League] Liverpool vs Chelsea (STRMFREE)
            prefix = f"[{league}] " if league else ""

            sources = []
            if stream.get("iframe"):
                sources.append(("STRMFREE", stream["iframe"]))

            for idx, extra in enumerate(stream.get("additional_sources", []), start=2):
                if extra.get("live") and extra.get("url"):
                    quality = extra.get("quality", f"OP{idx}")
                    sources.append((f"STRMFREE {quality}", extra["url"]))

            for source_label, url in sources:
                if url not in seen_urls:
                    seen_urls.add(url)
                    display_title = f"{prefix}{name} ({source_label})"

                    entry = (
                        f'#EXTINF:-1 tvg-chno="{channel_num}" tvg-id="{tvg_id}" '
                        f'tvg-name="{display_title}" tvg-logo="{logo}" '
                        f'group-title="Live Events",{display_title}\n'
                        f'#EXTVLCOPT:http-referrer=https://streamfree.top'
                        f'#EXTVLCOPT:http-user-agent={user_agent}\n'
                        f'{url}\n'
                    )
                    playlist_lines.append(entry)
                    channel_num += 1

        with open("playlist.m3u", "w", encoding="utf-8") as f:
            f.write("\n".join(playlist_lines))
        print(f"Playlist Updated! ({len(seen_urls)} entries written)")

    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    get_clean_playlist()
