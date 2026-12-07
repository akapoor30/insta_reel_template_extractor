"""Validate the URL and fetch the video and caption."""

import argparse
import re
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

import yt_dlp

from .exceptions import DownloadError, InvalidURLError, ReelAnalyzerError


@dataclass
class Reel:
    video: Path
    caption: str


def normalize_url(url: str) -> str:
    """Return the canonical reel URL, dropping tracking parameters."""
    parsed = urlparse(url.strip())
    match = re.fullmatch(r"/(?:reel|reels|p)/([A-Za-z0-9_-]+)/?", parsed.path)
    hosts = {"instagram.com", "www.instagram.com"}
    if parsed.scheme != "https" or parsed.hostname not in hosts or not match:
        raise InvalidURLError(f"Not an Instagram reel link: {url}")
    return f"https://www.instagram.com/reel/{match.group(1)}/"


def download(url: str, folder: Path, browser: str | None = None) -> Reel:
    """Download a reel into folder. browser: take login cookies from it."""
    options = {
        "outtmpl": str(folder / "%(id)s.%(ext)s"),
        # Prefer one file with sound, so ffmpeg is not needed to merge.
        "format": "best/bestvideo+bestaudio",
        "quiet": True,
        "noprogress": True,
        "noplaylist": True,
    }
    if browser:
        options["cookiesfrombrowser"] = (browser,)
    try:
        with yt_dlp.YoutubeDL(options) as ydl:
            info = ydl.extract_info(normalize_url(url), download=True)
            video = Path(ydl.prepare_filename(info))
    except yt_dlp.utils.DownloadError as error:
        raise DownloadError(str(error)) from error
    if not video.is_file():
        raise DownloadError("No video file was saved.")
    return Reel(video=video, caption=info.get("description") or "")


def main() -> None:
    """Manual check: download, report, delete."""
    parser = argparse.ArgumentParser()
    parser.add_argument("url")
    parser.add_argument("--cookies-from-browser")
    args = parser.parse_args()
    try:
        with tempfile.TemporaryDirectory() as folder:
            reel = download(args.url, Path(folder), args.cookies_from_browser)
            print(f"OK: {reel.video.name}, {reel.video.stat().st_size} bytes")
            print(f"Caption: {reel.caption}")
    except ReelAnalyzerError as error:
        sys.exit(f"Failed: {error}")


if __name__ == "__main__":
    main()
