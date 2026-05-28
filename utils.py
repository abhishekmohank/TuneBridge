"""
Utility helpers: title cleaning and minor text utilities.

Implements intelligent title cleaning to remove bracketed text, common tokens like
"official video", "lyrics", "audio", featuring tags, and excessive punctuation.
"""
import re
import logging

logger = logging.getLogger(__name__)


COMMON_TOKENS = [
    r"official music video",
    r"official video",
    r"official",
    r"music video",
    r"lyrics",
    r"lyric video",
    r"audio",
    r"hd",
    r"hq",
    r"extended",
    r"remastered",
    r"video",
]


def clean_title(title: str) -> str:
    """Clean a YouTube title into a reasonable search query for Apple Music.

    Steps:
    - Remove bracketed expressions ([], (), {}).
    - Remove common tokens (official video, lyrics, audio, etc.).
    - Replace separators like "-" or "|" with a dash-based artist/title split if possible.
    - Trim and normalize whitespace and punctuation.
    """
    if not title:
        return ""

    s = title
    # Remove content in parentheses/brackets/braces
    s = re.sub(r"\([^)]*\)", "", s)
    s = re.sub(r"\[[^]]*\]", "", s)
    s = re.sub(r"\{[^}]*\}", "", s)

    # Remove common tokens
    for tok in COMMON_TOKENS:
        s = re.sub(rf"\b{tok}\b", "", s, flags=re.IGNORECASE)

    # Remove featuring tags like ft., feat., featuring
    s = re.sub(r"\b(ft\.?|feat\.?|featuring)\b[\s:.-]*[A-Za-z0-9,& ]+", "", s, flags=re.IGNORECASE)

    # Normalize separators -> prefer ' - ' to indicate artist/title if present
    s = re.sub(r"\s*[|–—:]\s*", " - ", s)

    # Remove extra punctuation except internal apostrophes
    s = re.sub(r"[^0-9A-Za-z\s'\-]+", " ", s)

    # Collapse spaces
    s = re.sub(r"\s+", " ", s).strip()

    # Heuristic: if there's a dash, assume "Artist - Title" order and prioritize Title
    if " - " in s:
        parts = [p.strip() for p in s.split(" - ") if p.strip()]
        if len(parts) >= 2:
            # return "artist title" for better search
            s = f"{parts[0]} {parts[1]}"

    logger.debug("Cleaned title: '%s' -> '%s'", title, s)
    return s
