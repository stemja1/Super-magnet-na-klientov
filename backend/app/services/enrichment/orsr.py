"""ORSR connector — Slovak business registry (or.sr / orsr.sk).

Design (spec §10): use only official/public interfaces; never scrape behind
login walls. This connector is **graceful**: when ``ORSR_MOCK=1`` (default in
tests/offline) it returns deterministic demo profiles so the pipeline is fully
runnable without network. The real path does a best-effort HTTP lookup via
urllib (no extra dependency) and falls back on any error.
"""
from __future__ import annotations

from html import unescape
import logging
import os
import re
import urllib.parse
import urllib.request
from dataclasses import dataclass

logger = logging.getLogger("orsr")


@dataclass
class CompanyProfile:
    name: str
    ico: str
    address: str = ""
    legal_form: str = ""
    status: str = ""


class OrsrConnector:
    def __init__(self, mock: bool | None = None) -> None:
        self.mock = mock if mock is not None else os.getenv("ORSR_MOCK", "0") == "1"

    def get_by_ico(self, ico: str) -> CompanyProfile:
        ico = (ico or "").strip()
        if self.mock:
            return CompanyProfile(
                name=f"Demo firma ({ico}) s.r.o.",
                ico=ico,
                address="Bratislava, Slovensko",
                legal_form="s.r.o.",
                status="Platný",
            )
        try:
            return self._fetch(ico)
        except Exception as exc:  # pragma: no cover - network dependent
            logger.warning("ORSR fetch failed for %s: %s", ico, exc)
            return CompanyProfile(name=f"Firma {ico}", ico=ico, status="ORSR nedostupné")

    def _fetch(self, ico: str) -> CompanyProfile:
        if not re.fullmatch(r"[0-9]{8}", ico):
            raise ValueError("Invalid IČO")
        url = "https://www.orsr.sk/hladaj_ico.asp?" + urllib.parse.urlencode({"ICO": ico})
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            html = resp.read(2_000_000).decode("cp1250", "replace")
        links = set(re.findall(r'href="(vypis\.asp\?ID=\d+&SID=\d+&P=0)"', unescape(html), re.I))
        if len(links) != 1:
            raise ValueError("Ambiguous ORSR results")
        path = links.pop()
        request = urllib.request.Request("https://www.orsr.sk/" + path,
                                         headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(request, timeout=10) as resp:
            detail = resp.read(2_000_000).decode("cp1250", "replace")
        name = self._parse_name(html)
        text = " ".join(unescape(re.sub("<[^>]+>", " ", detail)).split())
        match = re.search(r"\bIČO:\s*((?:[0-9]\s*){8})(?![0-9])", text)
        if not name or not match or match[1].replace(" ", "") != ico or name not in text:
            raise ValueError("Unverified ORSR identity")
        return CompanyProfile(name=name, ico=ico, status="Načítané z ORSR")

    @staticmethod
    def _parse_name(html: str) -> str | None:
        match = re.search(r'<a\s+href="vypis\.asp\?[^"]*P=0"[^>]*>([^<]+)</a>', html, re.I)
        if match:
            name = unescape(match.group(1)).strip()
            if name not in ("Aktuálny", "Úplný"):
                return name
        return None


orsr = OrsrConnector()
