"""One place that talks to the network: robots, delay, retry with backoff, honest errors."""
from __future__ import annotations

import time
import urllib.robotparser
from urllib.parse import urljoin, urlparse

import requests

RETRY_STATUS = {429, 500, 502, 503, 504}


class BlockedByRobots(RuntimeError):
    pass


class PoliteFetcher:
    def __init__(self, user_agent: str, delay_seconds: float = 1.0,
                 timeout: int = 20, retries: int = 3, respect_robots: bool = True):
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": user_agent,
                                     "Accept-Language": "en,ar;q=0.8"})
        self.delay = delay_seconds
        self.timeout = timeout
        self.retries = retries
        self.respect_robots = respect_robots
        self._last_request = 0.0
        self._robots: dict[str, urllib.robotparser.RobotFileParser] = {}
        self.user_agent = user_agent

    def _robots_for(self, url: str) -> urllib.robotparser.RobotFileParser:
        root = "{0.scheme}://{0.netloc}".format(urlparse(url))
        if root not in self._robots:
            parser = urllib.robotparser.RobotFileParser()
            parser.set_url(urljoin(root, "/robots.txt"))
            try:
                parser.read()
            except Exception:
                parser.allow_all = True  # unreachable robots.txt: treat as unlisted
            self._robots[root] = parser
        return self._robots[root]

    def allowed(self, url: str) -> bool:
        if not self.respect_robots:
            return True
        try:
            return self._robots_for(url).can_fetch(self.user_agent, url)
        except Exception:
            return True

    def _wait(self):
        elapsed = time.monotonic() - self._last_request
        if elapsed < self.delay:
            time.sleep(self.delay - elapsed)

    def get(self, url: str) -> tuple[int, str]:
        if not self.allowed(url):
            raise BlockedByRobots(f"robots.txt disallows {url}")
        last_error = None
        for attempt in range(1, self.retries + 1):
            self._wait()
            try:
                response = self.session.get(url, timeout=self.timeout)
                self._last_request = time.monotonic()
                if response.status_code in RETRY_STATUS and attempt < self.retries:
                    wait = float(response.headers.get("Retry-After", 2 ** attempt))
                    time.sleep(min(wait, 30))
                    continue
                response.raise_for_status()
                return response.status_code, response.text
            except requests.RequestException as error:
                last_error = error
                if attempt < self.retries:
                    time.sleep(2 ** attempt)
        raise RuntimeError(f"gave up on {url} after {self.retries} attempts: {last_error}")
