"""Conservative bounds for explicit Slovak sales signals, not probabilities."""
import re
import unicodedata


def bounds(notes):
    text = unicodedata.normalize("NFC", notes or "").casefold()
    if re.search(r"\b(nekontaktujte|nemáme záujem|nemám záujem|odmietame ponuku|neželám si ďalší kontakt)\b", text):
        return 0, 20, "Výslovné odmietnutie"
    if re.search(r"\b(nežiada\w*|nechce\w*|nepožiad\w*|bez záujmu)\b", text):
        return 0, 100, "Nejednoznačná poznámka"
    if re.search(r"\b(požiad\w*|žiada\w*|prosím\w*|pošlite|chceme)\b[^.!?\n]{0,55}\b(cenovú ponuku|cenovej ponuky|cenovú kalkuláciu)\b", text):
        return 70, 90, "Žiadosť o cenovú ponuku"
    if not text.strip():
        return 40, 50, "Bez záznamu o záujme"
    return 0, 100, "Bez jednoznačného signálu"


def calibrate(raw, notes):
    low, high, reason = bounds(notes)
    score = min(high, max(low, raw))
    return {"score": float(score), "raw_score": float(raw), "range": [low, high],
            "reason": f"{reason}. Rozsah {low}–{high}, pôvodné skóre {raw:g}. Overte ručne."}
