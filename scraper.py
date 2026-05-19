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
            print(f"[TRY {i+1}] Connecting to {url}...")
            if ".onion" in url:
                res = requests.get(url, proxies=proxies, timeout=20)
            else:
                res = requests.get(url, timeout=15)  # direct for clearnet
            print("[DEBUG] Response received")
            return res.text
        except Exception as e:
            print(f"[ERROR] Attempt {i+1}: {e}")
    return None

def extract_text(html):
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style"]):
        tag.extract()
    return soup.get_text(separator=" ", strip=True)

def find_keywords(text, keywords):
    text_lower = text.lower()
    return [kw for kw in keywords if kw.lower() in text_lower]
