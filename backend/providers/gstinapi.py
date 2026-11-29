"""
GSTINapi.in Provider — FREE, no API key required.
Uses a two-step demo endpoint:
  1. GET /api/check/token  → returns { t: "..." }
  2. GET /api/check/{GSTIN} with header x-web-token → returns full details
Returns: Trade Name, Legal Name, Status, Address, Pincode, Block Status
"""
import threading
import time
from .base import BaseProvider, GSTResult, get_http_session
from config import extract_pan, extract_state


class GSTINApiProvider(BaseProvider):
    name = "gstinapi"
    BASE = "https://gstinapi.in"
    _token_lock = threading.Lock()
    _cached_token = ""
    _token_expires_at = 0.0
    _rate_limited_until = 0.0

    def is_available(self) -> bool:
        return time.monotonic() >= self._rate_limited_until

    def _get_token(self, force_refresh: bool = False) -> str:
        """Get a web demo token, reusing cached token briefly to skip extra round-trips."""
        now = time.monotonic()
        with self._token_lock:
            if not force_refresh and self._cached_token and now < self._token_expires_at:
                return self._cached_token

        session = get_http_session()
        resp = session.get(
            f"{self.BASE}/api/check/token",
            headers={
                "User-Agent": "Mozilla/5.0",
                "Referer": "https://gstinapi.in/",
            },
            timeout=6,
        )
        if resp.status_code == 429:
            self._rate_limited_until = time.monotonic() + 15.0
            return ""
        token = resp.json().get("t", "")
        if token:
            with self._token_lock:
                self._cached_token = token
                self._token_expires_at = time.monotonic() + 120.0
        return token

    def lookup(self, gstin: str) -> GSTResult:
        result = GSTResult(gstin=gstin, source=self.name)
        if not self.is_available():
            result.error = "GSTINapi: rate-limit cooldown"
            return result
        try:
            session = get_http_session()
            token = self._get_token()
            if not token:
                result.error = "GSTINapi: could not get demo token"
                return result

            resp = session.get(
                f"{self.BASE}/api/check/{gstin}",
                headers={
                    "User-Agent": "Mozilla/5.0",
                    "Referer": "https://gstinapi.in/",
                    "x-web-token": token,
                },
                timeout=8,
            )

            # Retry once with a fresh token if cached token was rejected
            if resp.status_code in (401, 403):
                token = self._get_token(force_refresh=True)
                if token:
                    resp = session.get(
                        f"{self.BASE}/api/check/{gstin}",
                        headers={
                            "User-Agent": "Mozilla/5.0",
                            "Referer": "https://gstinapi.in/",
                            "x-web-token": token,
                        },
                        timeout=8,
                    )

            if resp.status_code == 429:
                self._rate_limited_until = time.monotonic() + 15.0
                result.error = "GSTINapi returned 429"
                return result

            if resp.status_code != 200:
                result.error = f"GSTINapi returned {resp.status_code}"
                return result

            d = resp.json()

            if d.get("error"):
                result.error = f"GSTINapi: {d['error']}"
                return result

            result.legal_name = (d.get("legal_name") or "").strip()
            result.trade_name = (d.get("trade_name") or "").strip()
            result.status = (d.get("status") or "").strip()
            result.taxpayer_type = (d.get("taxpayer_type") or "").strip()
            result.registration_date = (d.get("registration_date") or "").strip()
            result.address = (d.get("address") or "").strip()
            result.pincode = (d.get("pincode") or "").strip()
            result.constitution = (d.get("business_constitution") or "").strip()

            # Handle structured address details if address or pincode is missing
            addr_details = d.get("address_details")
            if isinstance(addr_details, dict):
                if not result.pincode:
                    result.pincode = (addr_details.get("pincode") or "").strip()
                if not result.address:
                    parts = [
                        addr_details.get("building_number"),
                        addr_details.get("building_name"),
                        addr_details.get("floor"),
                        addr_details.get("street"),
                        addr_details.get("locality"),
                        addr_details.get("city"),
                        addr_details.get("district"),
                        addr_details.get("state"),
                        addr_details.get("pincode"),
                    ]
                    result.address = ", ".join(p.strip() for p in parts if p and str(p).strip())

            # If trade_name is empty, default to legal_name
            if not result.trade_name and result.legal_name:
                result.trade_name = result.legal_name

            # Derive PAN and State from GSTIN
            result.pan = extract_pan(gstin)
            result.state = extract_state(gstin)

        except Exception as e:
            result.error = f"GSTINapi error: {str(e)}"

        return result

