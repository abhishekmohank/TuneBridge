"""
Main CLI entrypoint for converting a YouTube playlist into an Apple Music playlist.

Usage:
  python app.py --playlist-url <YOUTUBE_PLAYLIST_URL> [--name "My Playlist"] [--csv out.csv]

This script loads API keys from environment variables, fetches videos from YouTube,
cleans titles, searches Apple Music catalog, creates a user playlist and adds matched
songs to it. Generates a report of matched/skipped/duplicates and optionally writes CSV.
"""
import argparse
import asyncio
import csv
import logging
import os
import re
from typing import List

from dotenv import load_dotenv

from youtube_service import YouTubeService
from apple_music_service import AppleMusicService
from utils import clean_title


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)


def parse_args():
    parser = argparse.ArgumentParser(description="Convert YouTube playlist to Apple Music playlist")
    parser.add_argument("--playlist-url", required=True, help="YouTube playlist URL or ID")
    parser.add_argument("--name", required=False, help="Name of new Apple Music playlist")
    parser.add_argument("--csv", required=False, help="Export report CSV path")
    parser.add_argument("--storefront", default="us", help="Apple Music storefront (default: us)")
    parser.add_argument("--concurrency", type=int, default=8, help="Concurrent Apple Music searches")
    return parser.parse_args()


def extract_playlist_id(url_or_id: str) -> str:
    # Accept plain id or full url containing list=PLAYLIST_ID
    m = re.search(r"[?&]list=([a-zA-Z0-9_-]+)", url_or_id)
    if m:
        return m.group(1)
    # If user passed the id directly
    return url_or_id


async def main():
    args = parse_args()

    # Load environment
    load_dotenv()

    YT_API_KEY = os.getenv("YT_API_KEY")
    AM_DEVELOPER_TOKEN = os.getenv("AM_DEVELOPER_TOKEN")
    AM_USER_TOKEN = os.getenv("AM_USER_TOKEN")

    if not YT_API_KEY:
        logger.error("Missing YT_API_KEY in environment")
        return
    if not AM_DEVELOPER_TOKEN or not AM_USER_TOKEN:
        logger.error("Missing AM_DEVELOPER_TOKEN or AM_USER_TOKEN in environment")
        return

    playlist_id = extract_playlist_id(args.playlist_url)

    yt = YouTubeService(api_key=YT_API_KEY)
    logger.info("Fetching playlist videos from YouTube (may paginate)...")
    videos = yt.fetch_playlist_videos(playlist_id)
    if not videos:
        logger.error("No videos found in playlist")
        return

    # Derive playlist name if not provided
    playlist_name = args.name or f"YouTube: {playlist_id}"

    # Clean titles
    logger.info("Cleaning titles and preparing search terms...")
    tasks = []
    cleaned_list = []
    for v in videos:
        raw_title = v.get("title")
        cleaned = clean_title(raw_title)
        cleaned_list.append({"raw": raw_title, "clean": cleaned, "videoId": v.get("videoId")})

    # Apple Music service (async)
    am = AppleMusicService(developer_token=AM_DEVELOPER_TOKEN, user_token=AM_USER_TOKEN, storefront=args.storefront)

    # Create playlist on Apple Music
    logger.info("Creating Apple Music playlist: %s", playlist_name)
    try:
        playlist_id_am = await am.create_playlist(name=playlist_name, description=f"Imported from YouTube playlist {playlist_id}")
    except Exception as e:
        logger.exception("Failed to create Apple Music playlist: %s", e)
        return

    # Concurrent search + add
    semaphore = asyncio.Semaphore(args.concurrency)

    matched = []
    skipped = []
    duplicates = []
    seen_song_ids = set()

    async def handle_item(item):
        nonlocal matched, skipped, duplicates
        async with semaphore:
            query = item["clean"]
            if not query:
                skipped.append({"reason": "empty_clean_title", **item})
                return
            try:
                result = await am.search_best_match(query)
            except Exception as e:
                logger.exception("Search failed for %s: %s", query, e)
                skipped.append({"reason": "search_error", "error": str(e), **item})
                return

            if not result:
                skipped.append({"reason": "no_match", **item})
                return

            song_id = result.get("id")
            if song_id in seen_song_ids:
                duplicates.append({"matched": result, **item})
                return

            # Add to playlist
            try:
                await am.add_tracks_to_playlist(playlist_id_am, [song_id])
                matched.append({"matched": result, **item})
                seen_song_ids.add(song_id)
            except Exception as e:
                logger.exception("Failed to add song %s to playlist: %s", song_id, e)
                skipped.append({"reason": "add_failed", "error": str(e), **item})

    logger.info("Searching Apple Music and adding matched songs...")
    await asyncio.gather(*(handle_item(i) for i in cleaned_list))

    # Generate report
    report = {
        "matched": matched,
        "skipped": skipped,
        "duplicates": duplicates,
    }

    logger.info("Done. Matched: %d, Skipped: %d, Duplicates: %d", len(matched), len(skipped), len(duplicates))

    if args.csv:
        logger.info("Exporting CSV to %s", args.csv)
        with open(args.csv, "w", newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(["status", "raw_title", "clean_title", "videoId", "song_id", "song_name", "reason"])
            for m in matched:
                writer.writerow(["matched", m.get("raw"), m.get("clean"), m.get("videoId"), m.get("matched", {}).get("id"), m.get("matched", {}).get("name"), ""])
            for d in duplicates:
                writer.writerow(["duplicate", d.get("raw"), d.get("clean"), d.get("videoId"), d.get("matched", {}).get("id"), d.get("matched", {}).get("name"), "duplicate"])
            for s in skipped:
                writer.writerow(["skipped", s.get("raw"), s.get("clean"), s.get("videoId"), s.get("matched", {}).get("id") if s.get("matched") else "", "", s.get("reason")])

    # Print short report
    print("\nReport:\nMatched:")
    for m in matched:
        print(f" - {m.get('raw')} -> {m.get('matched', {}).get('name')} (id={m.get('matched', {}).get('id')})")
    print("\nSkipped:")
    for s in skipped:
        print(f" - {s.get('raw')} (reason={s.get('reason')})")
    print("\nDuplicates:")
    for d in duplicates:
        print(f" - {d.get('raw')} -> {d.get('matched', {}).get('name')}")


if __name__ == "__main__":
    asyncio.run(main())
