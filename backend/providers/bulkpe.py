"""
Bulkpe GST Provider — FREE, no API key required.
Endpoint: POST https://api.bulkpe.in/api/checkGST
"""
import re
from .base import BaseProvider, GSTResult, get_http_session
from config import extract_pan, extract_state


class BulkpeProvider(BaseProvider):
    name = "bulkpe"
    API_URL = "https://api.bulkpe.in/api/checkGST"

    def lookup(self, gstin: str) -> GSTResult:
        result = GSTResult(gstin=gstin, source=self.name)
        try:
            session = get_http_session()
            resp = session.post(
                self.API_URL,
                json={"gstIn": gstin},
                headers={
                    "Content-Type": "application/json",
                    "User-Agent": "Mozilla/5.0",
                    "Origin": "https://bulkpe.in",
                    "Referer": "https://bulkpe.in/check-gst",
                },
                timeout=8,
            )
            data = resp.json()

            if not data.get("apiStatus"):
                result.error = data.get("message", "Bulkpe lookup failed")
                return result

            r = data.get("result", {})
            result.legal_name = (r.get("legal_name") or {}).get("value", "")
            result.trade_name = (r.get("trade_name") or {}).get("value", "")
            result.status = (r.get("status") or {}).get("value", "")
            result.constitution = (r.get("constitution") or {}).get("value", "")
            result.registration_date = (r.get("registration_date") or {}).get("value", "")
            result.taxpayer_type = (r.get("tax_payer_type") or {}).get("value", "")
            result.address = (r.get("primary_address") or {}).get("value", "")

            if result.address:
                pin_match = re.search(r"\b(\d{6})\b", result.address)
                if pin_match:
                    result.pincode = pin_match.group(1)

            # Derive PAN and State from GSTIN
            result.pan = extract_pan(gstin)
            result.state = extract_state(gstin)

            # Clean registration date (remove time component)
            if result.registration_date and "T" in result.registration_date:
                result.registration_date = result.registration_date.split("T")[0]

        except Exception as e:
            result.error = f"Bulkpe error: {str(e)}"

        return result
