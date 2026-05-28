"""
YouTube Data API integration using google-api-python-client.

Provides helpers to fetch all videos from a playlist with pagination.
"""
from typing import List, Dict
import logging

from googleapiclient.discovery import build

logger = logging.getLogger(__name__)


class YouTubeService:
    def __init__(self, api_key: str):
        # Initialize the YouTube Data API client with a developer key.
        self.api_key = api_key
        self.client = build("youtube", "v3", developerKey=self.api_key)

    def fetch_playlist_videos(self, playlist_id: str) -> List[Dict]:
        """
        Fetch all videos from a YouTube playlist, handling pagination (100+ songs supported).

        Returns a list of dicts with keys: videoId, title
        """
        results = []
        next_page_token = None
        while True:
            request = self.client.playlistItems().list(
                part="snippet",
                playlistId=playlist_id,
                maxResults=50,  # maximum allowed by API
                pageToken=next_page_token,
            )
            response = request.execute()
            items = response.get("items", [])
            for it in items:
                snippet = it.get("snippet", {})
                # Skip deleted/private entries gracefully
                title = snippet.get("title")
                resource = snippet.get("resourceId", {})
                video_id = resource.get("videoId")
                if title and video_id:
                    results.append({"videoId": video_id, "title": title})

            next_page_token = response.get("nextPageToken")
            if not next_page_token:
                break

        logger.info("Fetched %d videos from playlist %s", len(results), playlist_id)
        return results
