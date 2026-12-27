"""Pieklājīga lapu ielāde: atklāts User-Agent, robots.txt un pauzes."""
import os
import time
from urllib.parse import urlsplit

import requests
from protego import Protego

AGENT = "NikonCenuTrekeris"


class FetchError(Exception):
    pass


class Fetcher:
    def __init__(self, delay=3, session=None, sleep=time.sleep):
        self.delay, self.sleep = delay, sleep
        self.session = session or requests.Session()
        repo = os.environ.get("GITHUB_REPOSITORY")
        contact = f" (+https://github.com/{repo})" if repo else ""
        self.session.headers.update({"User-Agent": f"{AGENT}/1.0{contact}",
                                     "Accept-Language": "lv,en;q=0.8"})
        self.robots, self.last, self.refused, self.listings = {}, {}, {}, {}

    def _get(self, url):
        try:
            return self.session.get(url, timeout=30)
        except requests.RequestException as e:
            raise FetchError(f"nav savienojuma ({type(e).__name__})") from None

    def _rules(self, url):
        parts = urlsplit(url)
        host = f"{parts.scheme}://{parts.netloc}"
        if host in self.refused:      # ja veikals atteica, šajā reizē vairs netraucējam
            raise FetchError(self.refused[host])
        if host not in self.robots:
            r = self._get(host + "/robots.txt")
            self.last[host] = time.monotonic()
            if r.status_code in (401, 403, 429) or r.status_code >= 500:
                self.refused[host] = f"robots.txt nav pieejams (HTTP {r.status_code})"
                raise FetchError(self.refused[host])
            self.robots[host] = Protego.parse(r.text if r.ok else "")
        return host, self.robots[host]

    def get(self, url):
        host, rules = self._rules(url)
        if not rules.can_fetch(url, AGENT):
            raise FetchError("robots.txt aizliedz šo lapu")
        delay = max(self.delay, rules.crawl_delay(AGENT) or 0)
        self.sleep(max(0, self.last[host] + delay - time.monotonic()))
        r = self._get(url)
        self.last[host] = time.monotonic()
        if r.status_code in (403, 429, 503):
            self.refused[host] = f"veikals noraidīja pieprasījumu (HTTP {r.status_code})"
            raise FetchError(self.refused[host])
        if not r.ok:
            raise FetchError(f"lapa nav atrasta (HTTP {r.status_code})")
        if "charset" not in r.headers.get("Content-Type", "").lower():
            r.encoding = "utf-8"
        return r.text

    def listing(self, url):
        """Saraksta lapa, no kuras nolasa daudzas preces: to (arī kļūdu) atceras līdz savākšanas beigām."""
        if url not in self.listings:
            try:
                self.listings[url] = self.get(url)
            except FetchError as e:
                self.listings[url] = e
        if isinstance(self.listings[url], FetchError):
            raise self.listings[url]
        return self.listings[url]
