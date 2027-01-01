import requests
from bs4 import BeautifulSoup
from config import TOR_PROXY

proxies = {
    "http": TOR_PROXY,
    "https": TOR_PROXY
}

def fetch_onion(url):
    for i in range(3):
        try:
            print(f"Attempt {i+1}/3")
            if ".onion" in url:
                res = requests.get(url, proxies=proxies, timeout=20)
            else:
                res = requests.get(url, timeout=15)  # direct for clearnet
            res.raise_for_status()
            return res.text
        except requests.RequestException as e:
            print(f"[ERROR] Attempt {i+1}: {type(e).__name__}")
    return None

def extract_text(html):
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style"]):
        tag.extract()
    return soup.get_text(separator=" ", strip=True)

def find_keywords(text, keywords):
    text_lower = text.lower()
    return [kw for kw in keywords if kw.strip() and kw.lower() in text_lower]
