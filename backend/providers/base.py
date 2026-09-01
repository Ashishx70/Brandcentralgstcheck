"""
Base provider interface for GST data sources.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field, asdict
from typing import Optional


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
        return bool(self.legal_name and not self.error)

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
