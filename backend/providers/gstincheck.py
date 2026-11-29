"""
GSTINcheck.co.in API Provider — Premium (requires API key).
URL: https://sheet.gstincheck.co.in/check/{api_key}/{gstin}
Returns the most complete data including full address, pincode, etc.
"""
import re
from .base import BaseProvider, GSTResult, get_http_session
from config import extract_pan, extract_state, load_settings


class GSTINCheckProvider(BaseProvider):
    name = "gstincheck"
    BASE_URL = "https://sheet.gstincheck.co.in/check/{api_key}/{gstin}"

    def is_available(self) -> bool:
        settings = load_settings()
        return bool(settings.get("gstincheck_api_key"))

    def lookup(self, gstin: str) -> GSTResult:
        result = GSTResult(gstin=gstin, source=self.name)
        settings = load_settings()
        api_key = settings.get("gstincheck_api_key", "")

        if not api_key:
            result.error = "GSTINcheck API key not configured"
            return result

        try:
            url = self.BASE_URL.format(api_key=api_key, gstin=gstin)
            session = get_http_session()
            resp = session.get(
                url,
                headers={"User-Agent": "Mozilla/5.0"},
                timeout=8,
            )
            data = resp.json()

            if not data.get("flag"):
                result.error = data.get("message", "GSTINcheck lookup failed")
                return result

            d = data.get("data", {})
            result.legal_name = d.get("lgnm", "")
            result.trade_name = d.get("tradeNam", "")
            result.status = d.get("sts", "")
            result.constitution = d.get("ctb", "")
            result.registration_date = d.get("rgdt", "")
            result.taxpayer_type = d.get("dty", "")

            # Address
            pradr = d.get("pradr", {})
            result.address = pradr.get("adr", "")

            addr_obj = pradr.get("addr", {})
            result.pincode = addr_obj.get("pncd", "")
            result.state = addr_obj.get("stcd", "") or extract_state(gstin)

            # Derive PAN from GSTIN
            result.pan = extract_pan(gstin)

            # If pincode still missing, try regex from address
            if not result.pincode and result.address:
                pin_match = re.search(r"\b(\d{6})\b", result.address)
                if pin_match:
                    result.pincode = pin_match.group(1)

        except Exception as e:
            result.error = f"GSTINcheck error: {str(e)}"

        return result
