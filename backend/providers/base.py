"""
Base provider interface for GST data sources.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field, asdict
from typing import Optional
import requests
from requests.adapters import HTTPAdapter


_shared_session: Optional[requests.Session] = None


def get_http_session() -> requests.Session:
    """Return a shared pooled requests.Session for HTTP keep-alive across lookups."""
    global _shared_session
    if _shared_session is None:
        session = requests.Session()
        adapter = HTTPAdapter(pool_connections=16, pool_maxsize=32)
        session.mount("https://", adapter)
        session.mount("http://", adapter)
        _shared_session = session
    return _shared_session


@dataclass
class GSTResult:
    """Standardized GST lookup result across all providers."""
    gstin: str = ""
    legal_name: str = ""
    trade_name: str = ""
    status: str = ""          # Active / Cancelled / Suspended
    pan: str = ""
    state: str = ""
    pincode: str = ""
    address: str = ""
    constitution: str = ""    # Proprietorship, Pvt Ltd, etc.
    registration_date: str = ""
    taxpayer_type: str = ""   # Regular / Composition
    source: str = ""          # Which provider returned this
    error: str = ""           # Error message if lookup failed

    def is_valid(self) -> bool:
        return bool((self.legal_name or self.trade_name) and not self.error)

    def to_dict(self) -> dict:
        return asdict(self)


class BaseProvider(ABC):
    """Abstract base class for GST lookup providers."""

    name: str = "base"

    @abstractmethod
    def lookup(self, gstin: str) -> GSTResult:
        """Look up a single GSTIN and return standardized result."""
        ...

    def is_available(self) -> bool:
        """Check if this provider is currently usable."""
        return True
