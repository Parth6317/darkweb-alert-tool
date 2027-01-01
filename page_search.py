"""One-page literal search. The query never leaves the dashboard server."""
import os
import re
from urllib.parse import urlsplit

import requests
from bs4 import BeautifulSoup

try:
    from config import ONION_SITES, TOR_PROXY
except ModuleNotFoundError as exc:
    if exc.name != "config":
        raise
    # Dashboard-only images intentionally omit the private scanner config.
    ONION_SITES, TOR_PROXY = [], "socks5h://127.0.0.1:9050"


def sources():
    result = []
    for url in [*ONION_SITES, os.getenv("ONION_SEARCH_URL", "")]:
        try:
            parts = urlsplit(url)
            if (parts.scheme in ("http", "https") and parts.hostname
                    and parts.hostname.endswith(".onion") and not parts.username
                    and not parts.password and url not in result):
                result.append(url)
        except ValueError:
            continue
    # Manual search only. Do not add the demo page to scheduled checks.
    return result or ["http://2gzyxa5ihm7nsggfxnu52rck2vv4rvmdlkiu3zzui5du4xyclen53wid.onion/"]


def search_page(url, query, mode="partial"):
    proxy = os.getenv("TOR_PROXY") or TOR_PROXY
    if not proxy.startswith("socks5h://"):
        raise ValueError("Configure a socks5h Tor proxy before searching.")
    with requests.Session() as client:
        client.trust_env = False
        with client.get(url, proxies={"http": proxy, "https": proxy},
                        timeout=(10, 20), allow_redirects=False, stream=True) as response:
            if response.status_code != 200:
                raise ValueError(f"Source returned HTTP {response.status_code}. No search performed.")
            kind = response.headers.get("Content-Type", "").split(";")[0].strip().lower()
            if kind not in ("text/html", "text/plain", "application/xhtml+xml"):
                raise ValueError("This source did not return HTML or plain text.")
            data = bytearray()
            for chunk in response.iter_content(65536):
                if len(data) + len(chunk) > 2_000_000:
                    raise ValueError("Page exceeds the 2 MB search limit.")
                data.extend(chunk)
            if kind == "text/plain":
                text = data.decode(response.encoding or "utf-8", errors="replace")
            else:
                soup = BeautifulSoup(bytes(data), "html.parser")
                for tag in soup(["script", "style", "noscript", "head"]):
                    tag.decompose()
                text = soup.get_text(" ", strip=True)
    text = " ".join(text.split())
    if not text:
        raise ValueError("The page contained no searchable text.")
    count, excerpts = 0, []
    pattern = re.escape(query)
    if mode == "exact":
        pattern = r"(?<!\w)" + pattern + r"(?!\w)"
    for match in re.finditer(pattern, text, re.IGNORECASE):
        count += 1
        if count <= 3:
            excerpts.append(dict(before=text[max(0, match.start()-55):match.start()],
                                 hit=match.group(), after=text[match.end():match.end()+55]))
    return {"count": count, "excerpts": excerpts}
