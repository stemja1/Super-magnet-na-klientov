"""TXT publication checks, not signature or inbox placement tests."""
import re
import dns.resolver
import dns.exception


class DeliverabilityChecker:
    def _txt(self, host):
        try:
            return [b"".join(row.strings).decode("ascii", "replace").strip()
                    for row in dns.resolver.resolve(host, "TXT", lifetime=4, search=False)]
        except (dns.resolver.NXDOMAIN, dns.resolver.NoAnswer):
            return []
        except (dns.exception.DNSException, OSError):
            return None

    def check(self, domain, selector="default"):
        targets = {
            "SPF": (domain, r"^v=spf1(?:\s|$)"),
            "DMARC": ("_dmarc." + domain, r"^v=DMARC1\s*;\s*p=(?:reject|quarantine|none)\s*(?:;|$)"),
            "DKIM": (selector + "._domainkey." + domain, r"(?:^|;)\s*p\s*=\s*[A-Za-z0-9+/]+={0,2}\s*(?:;|$)"),
        }
        issues, states = [], {}
        for label, (host, pattern) in targets.items():
            rows = self._txt(host)
            if rows is None:
                states[label] = None
                issues.append(label + " · DNS sa nepodarilo overiť")
                continue
            states[label] = sum(bool(re.search(pattern, row, re.I)) for row in rows) == 1
            if not states[label]:
                issues.append(label + " · chýbajúci, nejednoznačný alebo nerozpoznaný záznam")
        unknown = list(states.values()).count(None)
        return {"domain": domain, "selector": selector, "spf": states["SPF"], "dmarc": states["DMARC"],
                "dkim_found": states["DKIM"], "score": None if unknown else round(100 * sum(states.values()) / 3),
                "issues": issues, "mode": "unchecked" if unknown == 3 else "partial" if unknown else "checked"}
