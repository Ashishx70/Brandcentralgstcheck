"""
TaxAdda GST Provider — FREE, scrapes cached GSTIN pages.
URL pattern: https://calculator.taxadda.com/gstin-details/dummy-{GSTIN}
Only works for GSTINs that have been previously searched on TaxAdda.
"""
import re
try:
    from bs4 import BeautifulSoup
except ImportError:
    BeautifulSoup = None

from .base import BaseProvider, GSTResult, get_http_session
from config import extract_pan, extract_state


class TaxAddaProvider(BaseProvider):
    name = "taxadda"
    BASE_URL = "https://calculator.taxadda.com/gstin-details/dummy-{gstin}"

    def lookup(self, gstin: str) -> GSTResult:
        result = GSTResult(gstin=gstin, source=self.name)
        try:
            url = self.BASE_URL.format(gstin=gstin)
            session = get_http_session()
            resp = session.get(
                url,
                headers={"User-Agent": "Mozilla/5.0"},
                timeout=8,
            )

            if resp.status_code != 200:
                result.error = f"TaxAdda returned status {resp.status_code}"
                return result

            details = {}
            if BeautifulSoup is not None:
                soup = BeautifulSoup(resp.text, "html.parser")
                for row in soup.select("table tr"):
                    cells = row.find_all("td")
                    if len(cells) >= 2:
                        key = cells[0].get_text(strip=True).lower()
                        val = cells[1].get_text(strip=True)
                        details[key] = val
            else:
                # Regex fallback if bs4 is not installed
                rows = re.findall(r"<tr[^>]*>(.*?)</tr>", resp.text, re.DOTALL | re.IGNORECASE)
                for r in rows:
                    cells = re.findall(r"<td[^>]*>(.*?)</td>", r, re.DOTALL | re.IGNORECASE)
                    if len(cells) >= 2:
                        key = re.sub(r"<[^>]+>", "", cells[0]).strip().lower()
                        val = re.sub(r"<[^>]+>", "", cells[1]).strip()
                        details[key] = val

            if not details:
                result.error = "TaxAdda: No data found (GSTIN not cached)"
                return result


            result.legal_name = details.get("legal name", "")
            result.trade_name = details.get("trade name", "")
            result.status = details.get("registration status", "") or details.get("status", "")
            result.constitution = details.get("constitution of business", "")
            result.registration_date = details.get("registration date", "")
            result.taxpayer_type = details.get("taxpayer type", "")

            # Address
            addr = details.get("address", "") or details.get("principal place address", "")
            result.address = addr

            # Extract pincode from address
            pin_match = re.search(r"\b(\d{6})\b", addr)
            if pin_match:
                result.pincode = pin_match.group(1)

            # Derive PAN and State from GSTIN
            result.pan = extract_pan(gstin)
            result.state = extract_state(gstin)

        except Exception as e:
            result.error = f"TaxAdda error: {str(e)}"

        return result
