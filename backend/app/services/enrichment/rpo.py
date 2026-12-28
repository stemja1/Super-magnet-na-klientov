"""Public RPO lookup by exact current identifier. Return company fields only."""
import re

import httpx

API = "https://api.statistics.sk/rpo/v1/search"


def _current(row, key):
    entries = row.get(key)
    if not isinstance(entries, list) or not all(isinstance(item, dict) for item in entries):
        raise ValueError("Invalid RPO fields")
    values = [item.get("value") for item in entries if not item.get("validTo")]
    if len(values) != 1 or not isinstance(values[0], str) or not values[0].strip():
        raise ValueError("Ambiguous RPO field")
    return values[0]


def lookup(ico: str) -> dict:
    if not re.fullmatch("[0-9]{8}", ico):
        raise ValueError("Invalid IČO")
    response = httpx.get(API, params={"identifier": ico}, timeout=10).raise_for_status()
    data = response.json()
    if not isinstance(data, dict) or not isinstance(data.get("results"), list):
        raise ValueError("Invalid RPO response")
    rows = data["results"]
    if not rows:
        raise KeyError(ico)
    if len(rows) > 1:
        raise LookupError("Viac subjektov s rovnakým IČO")
    row = rows[0]
    if not isinstance(row, dict) or _current(row, "identifiers") != ico:
        raise ValueError("Mismatched RPO identifier")
    return {"ico": ico, "company_name": _current(row, "fullNames"),
            "termination_date": row.get("terminationDate"), "source": str(response.url),
            "license": data.get("license")}
