"""Account-free Wikipedia search, with a bounded, user-selected set of results."""
import re
from urllib.parse import urlencode

from . import http


def wikipedia_articles(query: str, lang: str) -> list[tuple[str, str]]:
    lang = lang if lang in {"en", "hi", "mr"} else "en"
    origin = f"https://{lang}.wikipedia.org"
    params = urlencode({
        "action": "query", "format": "json", "formatversion": 2,
        "generator": "search", "gsrsearch": query, "gsrnamespace": 0, "gsrlimit": 4,
    })
    result = http.request_json(f"{origin}/w/api.php?{params}")
    pages = result.get("query", {}).get("pages", [])
    matches = []
    for page in pages:
        if not isinstance(page, dict):
            continue
        title, index, pageid = page.get("title"), page.get("index"), page.get("pageid")
        if not isinstance(title, str) or type(index) is not int or type(pageid) is not int or pageid < 1:
            continue
        # As in Browser Use's accessibility text, collapse HTML whitespace while preserving NBSP.
        title = re.sub(r"[ \t\n\r\f\ufeff]+", " ", title).strip()[:250]
        if title:
            matches.append((index, title, f"{origin}/?curid={pageid}"))
    return [(title, url) for _, title, url in sorted(matches)[:4]]
