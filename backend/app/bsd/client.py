"""Reads the BSD football API within its limits: 7,500 requests a day per account and 25 a
second (https://sports.bzzoiro.com/docs/conventions/). The key never appears in a message.
"""

import json
import re
import time
from collections.abc import Callable, Iterator

import httpx

BASE_URL = "https://sports.bzzoiro.com/api/v2"
PAGE_SIZE = 200
PAUSE = 0.25  # seconds before each request
MAX_REQUESTS = 7_300  # in one run, in case the site stops saying how many are left
RESERVE = 100  # requests of the day left unused
ATTEMPTS = 4


class BsdStop(Exception):
    """The download cannot go on; the message is for the user."""


class DailyLimit(BsdStop):
    """Nothing wrong: the rest is for tomorrow."""


class BsdUnavailable(Exception):
    """One read failed; the others may work."""


def clean_key(raw: str) -> str:
    """The key as pasted by the user, without the bits that often come along."""
    key = raw.strip().strip("\"'").strip()
    key = re.sub(r"^(authorization:)?\s*token\s+", "", key, flags=re.IGNORECASE)
    if not re.fullmatch(r"[\x21-\x7e]+", key):
        raise BsdStop(
            "La chiave BSD in backend\\.env non e' scritta bene (vuota, con spazi o con "
            "caratteri strani). Copiala di nuovo dalla tua pagina BSD."
        )
    return key


class BsdClient:
    def __init__(
        self,
        key: str,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ):
        self._http = httpx.Client(
            headers={"Authorization": f"Token {clean_key(key)}", "Accept": "application/json"},
            timeout=30,
            transport=transport,
        )
        self._sleep = sleep
        self.requests = 0
        self.left_today: int | None = None  # as said by the site

    def get(self, path: str, **params: int) -> dict:
        problem = ""
        for attempt in range(ATTEMPTS):
            out_of_quota = self.left_today is not None and self.left_today <= RESERVE
            if out_of_quota or self.requests >= MAX_REQUESTS:
                raise DailyLimit()
            self._sleep(PAUSE)
            self.requests += 1
            try:
                response = self._http.get(f"{BASE_URL}{path}", params=params)
            except httpx.TransportError:
                problem = "nessuna risposta"
                self._sleep(2.0**attempt)
                continue
            self._read_quota(response)
            if response.status_code == 429:
                self._wait_for_limit(response)
                problem = "troppe richieste"
                continue
            if response.status_code < 500:
                return _content(response, path)
            problem = f"errore {response.status_code}"
            self._sleep(2.0**attempt)
        raise BsdUnavailable(f"{path}: {problem}")

    def pages(self, path: str, **params: int) -> Iterator[dict]:
        offset = 0
        while True:
            page = self.get(path, **params, limit=PAGE_SIZE, offset=offset)
            results = page.get("results") or []
            yield from results
            offset += len(results)
            if not results or offset >= (page.get("count") or 0):
                return

    def _read_quota(self, response: httpx.Response) -> None:
        # RateLimit: "football";r=7213;t=52800
        if match := re.search(r"\br=(\d+)", response.headers.get("RateLimit", "")):
            self.left_today = int(match[1])

    def _wait_for_limit(self, response: httpx.Response) -> None:
        wait = response.headers.get("Retry-After", "")
        seconds = int(wait) if wait.isdigit() else 1
        if "taster_exhausted" in response.text or seconds > 60:
            raise DailyLimit()
        self._sleep(seconds + 1)


def _content(response: httpx.Response, path: str) -> dict:
    status = response.status_code
    if status == 401:
        raise BsdStop(
            "BSD non riconosce la chiave. Controlla di averla copiata tutta in backend\\.env e "
            "di aver premuto il link di conferma arrivato per email."
        )
    if status in (402, 403):
        raise BsdStop(
            f"BSD ha rifiutato la richiesta (errore {status} su {path}). Non pagare nulla: "
            "incolla questo messaggio nella chat."
        )
    if status == 404:
        return {}  # BSD has nothing there
    if status != 200:
        raise BsdUnavailable(f"{path}: errore {status}")
    try:
        # PostgreSQL cannot store the character \u0000.
        content = json.loads(response.text.replace("\\u0000", ""))
    except ValueError:
        content = None
    if not isinstance(content, dict):
        raise BsdUnavailable(f"{path}: risposta illeggibile")
    return content
