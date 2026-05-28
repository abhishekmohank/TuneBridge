# TuneBridge — YouTube to Apple Music Playlist Converter

Automatically convert YouTube playlists to Apple Music playlists with intelligent song matching.

## What It Does

TuneBridge fetches all videos from a YouTube playlist, intelligently cleans the titles, searches the Apple Music catalog, creates a playlist in your Apple Music library, and adds matched songs. It handles:

- **Playlists 100+ songs**: Full pagination support for large playlists  
- **Smart title cleaning**: Removes "Official Video", "Lyrics", brackets, etc.  
- **Fuzzy matching**: Uses `rapidfuzz` to find the best song match (>75% similarity)  
- **Concurrent searches**: Async `httpx` requests for fast performance  
- **Retry logic**: Exponential backoff for failed API calls  
- **Duplicate detection**: Skips duplicate songs already in the playlist  
- **Reporting**: CSV export with matched/skipped/duplicate songs  

## How It Works

```
YouTube Playlist
      ↓
Fetch videos (with pagination)
      ↓
Extract & clean titles (remove noise)
      ↓
Search Apple Music catalog (concurrent, async)
      ↓
Fuzzy match best result
      ↓
Create user library playlist
      ↓
Add matched songs via MusicKit API
      ↓
Generate report (matched/skipped/duplicates)
      ↓
Export CSV (optional)
```

### Architecture

| File | Purpose |
|------|---------|
| **app.py** | CLI entrypoint, orchestrates workflow, handles reporting |
| **youtube_service.py** | YouTube Data API v3 integration, playlist fetching with pagination |
| **apple_music_service.py** | MusicKit API async integration, search, playlist create/add tracks |
| **utils.py** | Title cleaning, text utilities |
| **requirements.txt** | Python dependencies |
| **.env.example** | Template for API credentials |

## Installation

### 1. Prerequisites
- Python 3.11+
- Virtual environment (recommended)

### 2. Clone or Download

```bash
cd C:\path\to\project
git clone https://github.com/abhishekmohank/TuneBridge.git
cd TuneBridge
```

### 3. Create Virtual Environment & Install Dependencies

**Windows (PowerShell):**
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install --upgrade pip
pip install -r requirements.txt
```

**macOS/Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

If PowerShell execution policy blocks activation:
```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.venv\Scripts\Activate.ps1
```

## Configuration

### 1. Create `.env` File

Copy the example:
```bash
copy .env.example .env
```

Open `.env` and fill in your credentials:
```env
YT_API_KEY=your_youtube_api_key
AM_DEVELOPER_TOKEN=your_musickit_jwt_token
AM_USER_TOKEN=your_musickit_user_token
AM_STOREFRONT=us
```

### 2. Get YouTube API Key

1. Go to [Google Cloud Console](https://console.cloud.google.com)
2. Create a new project
3. Enable **YouTube Data API v3**
4. Create an **API Key** (Credentials > Create Credentials > API Key)
5. Copy the key to `YT_API_KEY`

### 3. Get Apple Music Tokens

#### Developer Token (JWT)

1. Go to [App Store Connect](https://appstoreconnect.apple.com)
2. Create a MusicKit private key (Users & Access > Certificates, Identifiers & Profiles)
3. Download the `.p8` file
4. Generate a JWT using the key id, team id, and private key
5. Paste the JWT as `AM_DEVELOPER_TOKEN`

**Quick JWT generation (Python):**
```python
import jwt
import time
from pathlib import Path

key = Path("AuthKey_XXXXX.p8").read_text()
headers = {"kid": "XXXXX"}  # Key ID from App Store Connect
payload = {
    "iss": "TEAM_ID",  # Team ID from App Store Connect
    "iat": int(time.time()),
    "exp": int(time.time()) + 15777600,  # 6 months
}
token = jwt.encode(payload, key, algorithm="ES256", headers=headers)
print(token)
```

#### User Token

1. Open a MusicKit-enabled web app (or create one: [MusicKit Web Demo](https://github.com/apple/musickit-js))
2. User authorizes your app
3. Copy the user token from browser console or network request
4. Paste as `AM_USER_TOKEN`

Alternative: Use a token from an existing authorized session if you have one.

## Usage

### Basic Conversion

```bash
python app.py --playlist-url "https://www.youtube.com/playlist?list=PLxxxxxx" --name "My Apple Playlist"
```

### Advanced Options

```bash
python app.py \
  --playlist-url "https://www.youtube.com/playlist?list=PLxxxxxx" \
  --name "My Apple Playlist" \
  --csv report.csv \
  --concurrency 16 \
  --storefront us
```

**Arguments:**
- `--playlist-url` (required): Full YouTube playlist URL or ID
- `--name`: Custom playlist name (default: "YouTube: {playlist_id}")
- `--csv`: Export results to CSV file
- `--concurrency`: # of parallel Apple Music searches (default: 8)
- `--storefront`: Apple Music region (default: "us", try "gb", "au", "de", etc.)

### Example Output

```
2026-05-28 14:32:10 INFO Fetching playlist videos from YouTube (may paginate)...
2026-05-28 14:32:12 INFO Fetched 42 videos from playlist PLxxxxxx
2026-05-28 14:32:12 INFO Cleaning titles and preparing search terms...
2026-05-28 14:32:12 INFO Creating Apple Music playlist: My Apple Playlist
2026-05-28 14:32:14 INFO Searching Apple Music and adding matched songs...
2026-05-28 14:32:28 INFO Done. Matched: 38, Skipped: 3, Duplicates: 1

Report:

Matched:
 - Imagine Dragons - Radioactive -> Radioactive (id=1234567890)
 - The Weeknd - Blinding Lights -> Blinding Lights (id=0987654321)
 ...

Skipped:
 - Live Concert Footage -> (reason=no_match)
 - Instrumental Mix -> (reason=no_match)

Duplicates:
 - Another Version -> Radioactive
```

### CSV Report

Generated with `--csv report.csv`:

```
status,raw_title,clean_title,videoId,song_id,song_name,reason
matched,"Imagine Dragons - Radioactive","Imagine Dragons Radioactive",xxx,123,Radioactive,
matched,"The Weeknd - Blinding Lights","The Weeknd Blinding Lights",yyy,456,Blinding Lights,
skipped,"Live Concert Footage","Live Concert Footage",zzz,,, no_match
duplicate,"Radioactive (Remix)","Radioactive Remix",www,123,Radioactive,duplicate
```

## Features

✅ **Pagination**: Handles playlists with 100+ songs  
✅ **Async**: Concurrent Apple Music searches for speed  
✅ **Fuzzy matching**: Intelligent song matching with `rapidfuzz`  
✅ **Retries**: Exponential backoff on API failures  
✅ **Deduplication**: Skips duplicate songs  
✅ **CSV export**: Track all matched/skipped/duplicates  

## Troubleshooting

| Error | Solution |
|-------|----------|
| `YT_API_KEY not found` | Create `.env`, set `YT_API_KEY` from Google Cloud |
| `Invalid developer token` | Generate new JWT from App Store Connect |
| `Invalid user token` | Obtain fresh user token from MusicKit JS auth flow |
| `No videos found` | Check playlist URL is valid and public |
| `Module not found` | Run `pip install -r requirements.txt` in activated venv |
| Slow search | Increase `--concurrency` (try 16 or 32) |

## Security

⚠️ **Keep credentials private:**
- Do NOT commit `.env` to git (already in `.gitignore`)
- Keep `AM_DEVELOPER_TOKEN` and `AM_USER_TOKEN` secret
- Rotate tokens periodically

## Tech Stack

- **Python 3.11+**
- `google-api-python-client` — YouTube Data API
- `httpx` — Async HTTP client
- `rapidfuzz` — Fuzzy string matching
- `tenacity` — Retry logic
- `python-dotenv` — Environment config

## Limitations

- User token expires; you may need to re-authorize periodically
- Apple Music availability varies by region/storefront
- Some YouTube videos may have unavailable or region-restricted songs
- No rate-limiting UI; large playlists may hit API quotas

## Contributing

Found a bug or have ideas? Open an issue or PR!

## License

MIT License. See LICENSE file for details.
