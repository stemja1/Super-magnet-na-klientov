"""Read-only public RÚZ lookup. Never substitute demo data on failure."""
import re

import httpx

API = "https://www.registeruz.sk/cruz-public/api"


def lookup(ico: str) -> dict:
    if not re.fullmatch("[0-9]{8}", ico):
        raise ValueError("Invalid IČO")
    with httpx.Client(base_url=API + "/", timeout=10) as client:
        listing = client.get("uctovne-jednotky", params={
            "ico": ico, "zmenene-od": "2000-01-01"
        }).raise_for_status().json()
        if not isinstance(listing, dict) or not isinstance(listing.get("id"), list):
            raise ValueError("Invalid RÚZ response")
        ids = listing["id"]
        if listing.get("existujeDalsieId") or len(ids) > 1:
            raise LookupError("Viac účtovných jednotiek pre rovnaké IČO")
        if not ids:
            raise KeyError(ico)
        if type(ids[0]) is not int:
            raise ValueError("Invalid RÚZ identifier")
        row = client.get("uctovna-jednotka", params={"id": ids[0]}).raise_for_status().json()
        if (not isinstance(row, dict) or row.get("ico") != ico or row.get("id") != ids[0]
                or not isinstance(row.get("nazovUJ"), str) or not row["nazovUJ"].strip()):
            raise ValueError("Invalid RÚZ record")
        return {"ico": ico, "company_name": row["nazovUJ"], "city": row.get("mesto"),
                "sk_nace": row.get("skNace"), "updated": row.get("datumPoslednejUpravy"),
                "source": f"{API}/uctovna-jednotka?id={ids[0]}"}
