"""
GSTZen Provider — FREE, no API key required.
Endpoint: GET https://my.gstzen.in/api/v1/publicutil/gstin-search/{GSTIN}
Returns: Legal Name, Trade Name, Status, Taxpayer Type, State, PAN, Registration Date.
"""
import time
from .base import BaseProvider, GSTResult, get_http_session
from config import extract_pan, extract_state


class GSTZenProvider(BaseProvider):
    name = "gstzen"
    BASE_URL = "https://my.gstzen.in/api/v1/publicutil/gstin-search/{gstin}"
    _rate_limited_until = 0.0

    def is_available(self) -> bool:
        return time.monotonic() >= self._rate_limited_until

    def lookup(self, gstin: str) -> GSTResult:
        result = GSTResult(gstin=gstin, source=self.name)
        if not self.is_available():
            result.error = "GSTZen: rate-limit cooldown"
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
                    "Referer": "https://my.gstzen.in/p/gstin-search/",
                    "Accept": "application/json",
                },
                timeout=10,
            )

            if resp.status_code == 429:
                self._rate_limited_until = time.monotonic() + 15.0
                result.error = "GSTZen returned 429"
                return result

            if resp.status_code != 200:
                result.error = f"GSTZen returned {resp.status_code}"
                return result

            d = resp.json()
            if not isinstance(d, dict) or not (d.get("legal_name") or d.get("trade_name")):
                result.error = "GSTZen: empty or invalid response"
                return result

            result.legal_name = (d.get("legal_name") or "").strip()
            result.trade_name = (d.get("trade_name") or "").strip()
            result.taxpayer_type = (d.get("taxpayer_type") or "").strip()
            result.registration_date = (d.get("registration_date") or "").strip()

            is_active = d.get("is_active")
            if is_active is True:
                result.status = "Active"
            elif is_active is False:
                result.status = "Inactive"

            result.pan = (d.get("pan") or "").strip() or extract_pan(gstin)
            result.state = (d.get("state") or "").strip() or extract_state(gstin)

        except Exception as e:
            result.error = f"GSTZen error: {str(e)}"

        return result
