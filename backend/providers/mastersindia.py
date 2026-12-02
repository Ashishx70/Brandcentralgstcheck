"""
Masters India Provider — FREE, no API key required.
Fetches https://www.mastersindia.co/gst-search?gstin={GSTIN} and parses __NEXT_DATA__.
Returns: Legal Name, Trade Name, Status, Constitution, Taxpayer Type,
         Registration Date, Full Address, and Pincode.
"""
import json
import re
import time
from .base import BaseProvider, GSTResult, get_http_session
from config import extract_pan, extract_state

_NEXT_DATA_RE = re.compile(
    r'<script[^>]*id="__NEXT_DATA__"[^>]*>(.*?)</script>',
    re.DOTALL | re.IGNORECASE,
)


def _normalize_date(date_str: str) -> str:
    """Convert DD/MM/YYYY to YYYY-MM-DD when applicable."""
    val = (date_str or "").strip()
    m = re.match(r"^(\d{2})/(\d{2})/(\d{4})$", val)
    if m:
        return f"{m.group(3)}-{m.group(2)}-{m.group(1)}"
    return val


def _format_address(pradr: dict) -> tuple[str, str]:
    """Extract (address, pincode) from Masters India pradr payload."""
    if not isinstance(pradr, dict):
        return "", ""

    addr_obj = pradr.get("addr")
    if not isinstance(addr_obj, dict):
        addr_obj = {}

    pincode = str(addr_obj.get("pncd") or "").strip()
    raw_adr = (pradr.get("adr") or "").strip()
    if raw_adr:
        if not pincode:
            pin_match = re.search(r"\b(\d{6})\b", raw_adr)
            if pin_match:
                pincode = pin_match.group(1)
        return raw_adr, pincode

    raw_parts = [
        addr_obj.get("bno"),
        addr_obj.get("flno"),
        addr_obj.get("bnm"),
        addr_obj.get("st"),
        addr_obj.get("landMark"),
        addr_obj.get("locality"),
        addr_obj.get("loc"),
        addr_obj.get("dst"),
        addr_obj.get("stcd"),
    ]
    deduped = []
    seen_lower = set()
    for part in raw_parts:
        s = str(part).strip() if part else ""
        if not s:
            continue
        key = s.lower()
        if key not in seen_lower:
            seen_lower.add(key)
            deduped.append(s)

    return ", ".join(deduped), pincode


class MastersIndiaProvider(BaseProvider):
    name = "mastersindia"
    BASE_URL = "https://www.mastersindia.co/gst-search?gstin={gstin}"
    _rate_limited_until = 0.0

    def is_available(self) -> bool:
        return time.monotonic() >= self._rate_limited_until

    def lookup(self, gstin: str) -> GSTResult:
        result = GSTResult(gstin=gstin, source=self.name)
        if not self.is_available():
            result.error = "MastersIndia: rate-limit cooldown"
            return result

        try:
            session = get_http_session()
            resp = session.get(
                self.BASE_URL.format(gstin=gstin),
                headers={
                    "User-Agent": (
                        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) "
                        "Chrome/131.0.0.0 Safari/537.36"
                    ),
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                    "Accept-Language": "en-IN,en;q=0.9",
                },
                timeout=12,
            )

            if resp.status_code == 429:
                self._rate_limited_until = time.monotonic() + 15.0
                result.error = "MastersIndia returned 429"
                return result

            if resp.status_code != 200:
                result.error = f"MastersIndia returned {resp.status_code}"
                return result

            m = _NEXT_DATA_RE.search(resp.text)
            if not m:
                result.error = "MastersIndia: __NEXT_DATA__ not found"
                return result

            payload = json.loads(m.group(1))
            d = (payload.get("props") or {}).get("pageProps", {}).get("data")
            if not isinstance(d, dict) or not (d.get("lgnm") or d.get("tradeNam")):
                result.error = "MastersIndia: GSTIN data missing"
                return result

            result.legal_name = (d.get("lgnm") or "").strip()
            result.trade_name = (d.get("tradeNam") or "").strip()
            result.status = (d.get("sts") or "").strip()
            result.constitution = (d.get("ctb") or "").strip()
            result.taxpayer_type = (d.get("dty") or "").strip()
            result.registration_date = _normalize_date(d.get("rgdt") or "")

            address, pincode = _format_address(d.get("pradr") or {})
            result.address = address
            result.pincode = pincode

            addr_state = ((d.get("pradr") or {}).get("addr") or {}).get("stcd") or ""
            result.pan = extract_pan(gstin)
            result.state = addr_state.strip() or extract_state(gstin)

        except Exception as e:
            result.error = f"MastersIndia error: {str(e)}"

        return result
