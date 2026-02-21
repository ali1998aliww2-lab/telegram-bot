import asyncio
import yt_dlp
import os
import re

class YoutubeDownloader:
    def __init__(self):
        self.ydl_opts = {
            'format': 'bestaudio/best',
            'geo_bypass': True,
            'nocheckcertificate': True,
            'outtmpl': 'downloads/%(id)s.%(ext)s',
            'quiet': True,
            'no_warnings': True,
            'noplaylist': True,
            'postprocessors': [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': 'mp3',
                'preferredquality': '192',
            }],
            'logger': None, # Disable default logger
        }

    async def download(self, url: str, bot_username: str) -> str or None:
        try:
            # Ensure downloads directory exists for this bot
            download_dir = f"downloads/{bot_username}"
            os.makedirs(download_dir, exist_ok=True)
            self.ydl_opts['outtmpl'] = os.path.join(download_dir, '%(id)s.%(ext)s')

            with yt_dlp.YoutubeDL(self.ydl_opts) as ydl:
                info = await asyncio.to_thread(ydl.extract_info, url, download=True)
                if info:
                    # Find the actual downloaded file path
                    for f in info.get('requested_downloads', []):
                        if f.get('filepath') and os.path.exists(f['filepath']):
                            return f['filepath']
                    # Fallback for single file download
                    if 'filepath' in info and os.path.exists(info['filepath']):
                        return info['filepath']
            return None
        except Exception as e:
            print(f"[ERROR]: YouTube download failed for {url}: {e}")
            return None

class YoutubeSearcher:
    def __init__(self):
        self.ydl_opts = {
            'format': 'bestaudio/best',
            'geo_bypass': True,
            'nocheckcertificate': True,
            'quiet': True,
            'no_warnings': True,
            # 'extract_flat': True, # To get metadata without downloading
        }

    async def search(self, query: str) -> dict or None:
        try:
            with yt_dlp.YoutubeDL(self.ydl_opts) as ydl:
                info = await asyncio.to_thread(ydl.extract_info, f"ytsearch1:{query}", download=False)
                if info and 'entries' in info and len(info['entries']) > 0:
                    entry = info['entries'][0]
                    return {
                        'videoid': entry.get('id'),
                        'title': entry.get('title'),
                        'duration': entry.get('duration_string'),
                        'views': entry.get('view_count'),
                        'channel': entry.get('channel'),
                        'thumb_url': entry.get('thumbnail'),
                        'webpage_url': entry.get('webpage_url')
                    }
            return None
        except Exception as e:
            print(f"[ERROR]: YouTube search failed for {query}: {e}")
            return None

youtube_downloader = YoutubeDownloader()
youtube_searcher = YoutubeSearcher()

async def is_youtube_url(url: str) -> bool:
    youtube_regex = (
        r'(https?://)?(www\.)?'
        '(youtube|youtu|youtube-nocookie)\.(com|be)/'
        '(watch\?v=|embed/|v/|.+\?v=)?([^&]{11})'
    )
    return re.match(youtube_regex, url) is not None
