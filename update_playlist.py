import requests

def get_clean_playlist():
    base_url = "https://streamfree.top/api/v1"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Referer": "https://streamfree.top/"
    }
    
    playlist_content = "#EXTM3U\n"
    seen_urls = set()
    default_logo = "https://cdn-icons-png.flaticon.com/512/5351/5351486.png"

    try:
        # Fetch all streams in a single request to avoid excessive polling
        response = requests.get(f"{base_url}/streams", headers=headers, timeout=15)
        response.raise_for_status()
        data = response.json()

        for stream in data.get("streams", []):
            title = stream.get("name", "Live Match")
            league = stream.get("league", "")
            category = stream.get("category", "Sports").upper()
            logo = stream.get("thumbnail_url") or default_logo
            
            display_title = f"{title} ({league})" if league else title

            # Collect the primary iframe URL and any live additional sources
            sources = []
            if stream.get("iframe"):
                sources.append(("Main", stream["iframe"]))

            for idx, extra in enumerate(stream.get("additional_sources", []), start=2):
                if extra.get("live") and extra.get("url"):
                    quality = extra.get("quality", f"Source {idx}")
                    sources.append((quality, extra["url"]))

            for label, url in sources:
                if url not in seen_urls:
                    seen_urls.add(url)
                    clean_url = f"{url}|Referer=https://streamfree.top"
                    playlist_content += (
                        f'#EXTINF:-1 tvg-logo="{logo}" group-title="{category}", '
                        f'{display_title} [{label}]\n{clean_url}\n'
                    )

        with open("playlist.m3u", "w", encoding="utf-8") as f:
            f.write(playlist_content)
        print(f"Playlist Updated! ({len(seen_urls)} entries written)")

    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    get_clean_playlist()
