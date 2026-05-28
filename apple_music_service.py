"""
Async Apple Music (MusicKit) integration.

Requires:
 - developer token (JWT) in Authorization header
 - user token in Music-User-Token header for library operations

Implements searching the catalog, fuzzy matching, creating a library playlist, and
adding tracks to the playlist. Uses httpx AsyncClient for concurrent requests.
"""
import asyncio
import logging
from typing import Optional, List, Dict

import httpx
from rapidfuzz import fuzz
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

logger = logging.getLogger(__name__)


class AppleMusicService:
    def __init__(self, developer_token: str, user_token: str, storefront: str = "us"):
        self.developer_token = developer_token
        self.user_token = user_token
        self.storefront = storefront
        self.base_catalog = f"https://api.music.apple.com/v1/catalog/{self.storefront}"
        self.base_user = "https://api.music.apple.com/v1/me"
        self._client: Optional[httpx.AsyncClient] = None

    def _client_headers(self):
        return {
            "Authorization": f"Bearer {self.developer_token}",
            "Music-User-Token": self.user_token,
            "Accept": "application/json",
            "User-Agent": "ytmusicconv/1.0",
        }

    @property
    def client(self) -> httpx.AsyncClient:
        if not self._client:
            self._client = httpx.AsyncClient(headers=self._client_headers(), timeout=30.0)
        return self._client

    async def close(self):
        if self._client:
            await self._client.aclose()

    @retry(reraise=True, stop=stop_after_attempt(3), wait=wait_exponential(multiplier=0.5))
    async def search_catalog(self, term: str, limit: int = 5) -> List[Dict]:
        """Search the Apple Music catalog for songs matching `term`.

        Returns a list of song dicts (may be empty).
        """
        params = {"term": term, "types": "songs", "limit": limit}
        url = f"{self.base_catalog}/search"
        resp = await self.client.get(url, params=params)
        resp.raise_for_status()
        data = resp.json()
        songs = []
        try:
            songs = data.get("results", {}).get("songs", {}).get("data", [])
        except Exception:
            songs = []
        return songs

    async def search_best_match(self, term: str, threshold: int = 75) -> Optional[Dict]:
        """Search catalog and return the best matching song by fuzzy match score.

        Uses `rapidfuzz` to compare the cleaned query with candidate song `name` + `artist`.
        If best score < threshold, returns None.
        """
        candidates = await self.search_catalog(term)
        if not candidates:
            return None

        best = None
        best_score = 0
        for c in candidates:
            attr = c.get("attributes", {})
            name = attr.get("name", "")
            artist = attr.get("artistName", "")
            combined = f"{artist} - {name}" if artist else name
            score = fuzz.token_set_ratio(term, combined)
            if score > best_score:
                best_score = score
                best = {"id": c.get("id"), "name": name, "artist": artist, "score": score}

        logger.debug("Best match for '%s' => %s (score=%s)", term, best, best_score)
        if best and best_score >= threshold:
            return best
        return None

    @retry(reraise=True, stop=stop_after_attempt(3), wait=wait_exponential())
    async def create_playlist(self, name: str, description: Optional[str] = None) -> str:
        """Create a library playlist for the current user and return playlist id."""
        url = f"{self.base_user}/library/playlists"
        payload = {"attributes": {"name": name}}
        if description:
            payload["attributes"]["description"] = description
        # For library operations we must send the Music-User-Token header (in client)
        resp = await self.client.post(url, json=payload)
        resp.raise_for_status()
        data = resp.json()
        playlist_id = data.get("data", [{}])[0].get("id")
        if not playlist_id:
            raise RuntimeError("Failed to create playlist: no id returned")
        return playlist_id

    @retry(reraise=True, stop=stop_after_attempt(3), wait=wait_exponential())
    async def add_tracks_to_playlist(self, playlist_id: str, song_ids: List[str]):
        """Add catalog song ids to a library playlist.

        Accepts a list of song ids and posts them to the playlist tracks endpoint.
        """
        url = f"{self.base_user}/library/playlists/{playlist_id}/tracks"
        data = {"data": []}
        for sid in song_ids:
            data["data"].append({"id": sid, "type": "songs"})
        resp = await self.client.post(url, json=data)
        resp.raise_for_status()
        return True
