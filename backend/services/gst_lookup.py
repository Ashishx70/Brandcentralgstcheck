"""
GST Lookup Orchestrator
Default Priority:
  1. Cache check
  2. GSTINapi.in (Default & Primary — FREE, rich data: legal name, trade name, status, address, pincode)
  3. Fallback: Bulkpe → TaxAdda → GSTINcheck (if GSTINapi is unavailable, fails, or missing data)
"""
import re
from providers import GSTINApiProvider, BulkpeProvider, TaxAddaProvider, GSTINCheckProvider, GSTResult
from database.database import get_cached, save_to_cache, log_search
from config import load_settings


# Provider registry
PROVIDERS = {
    "gstinapi": GSTINApiProvider(),
    "bulkpe": BulkpeProvider(),
    "taxadda": TaxAddaProvider(),
    "gstincheck": GSTINCheckProvider(),
}

# Key fields needed for a complete result
ENRICH_FIELDS = ["address", "pincode"]



def validate_gstin(gstin: str) -> str | None:
    """Validate GSTIN format. Returns error message or None if valid."""
    if not gstin:
        return "GSTIN is required"
    gstin = gstin.strip().upper()
    if len(gstin) != 15:
        return "GSTIN must be exactly 15 characters"
    pattern = r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[A-Z0-9]{1}Z[A-Z0-9]{1}$"
    if not re.match(pattern, gstin):
        return "Invalid GSTIN format"
    return None


def _needs_enrichment(result: GSTResult) -> bool:
    """Check if any key fields are missing and could be enriched."""
    return any(not getattr(result, f, "") for f in ENRICH_FIELDS)


def _merge_result(base: GSTResult, extra: GSTResult) -> GSTResult:
    """Fill empty fields in base from extra, keeping base values where present."""
    merge_fields = [
        "legal_name", "trade_name", "status", "pan", "state", 
        "pincode", "address", "constitution", "registration_date", "taxpayer_type"
    ]
    for field in merge_fields:
        base_val = getattr(base, field, "")
        extra_val = getattr(extra, field, "")
        if not base_val and extra_val:
            setattr(base, field, extra_val)
    return base


def lookup_gstin(gstin: str, skip_cache: bool = False) -> GSTResult:
    """
    Look up a GSTIN using a merge strategy:
      1. Check cache. If found and complete, return it.
      2. If cached but incomplete, use it as starting base.
      3. Try providers in configured order, skipping those already in cache's source.
      4. Save fully enriched results back to cache.
    """
    gstin = gstin.strip().upper()
    settings = load_settings()

    # 1. Check cache first
    cached = None
    if not skip_cache and settings.get("use_cache", True):
        cached = get_cached(gstin)
        if cached:
            if not _needs_enrichment(cached):
                cached.source = f"cache (original: {cached.source})"
                log_search(gstin, "cache", True)
                return cached
            # If cached needs enrichment, we use it as best_result to avoid repeating work

    # 2. Try providers in configured order
    provider_order = settings.get("provider_order", ["gstinapi", "bulkpe", "taxadda", "gstincheck"])
    errors = []
    best_result = cached
    
    # Parse existing sources from cached entry
    sources_used = []
    if cached and cached.source:
        sources_used = [s.strip() for s in cached.source.split("+")]

    for provider_name in provider_order:
        # If this provider contributed to the cached result, skip it
        if provider_name in sources_used:
            continue

        provider = PROVIDERS.get(provider_name)
        if not provider:
            continue
        if not provider.is_available():
            continue

        result = provider.lookup(gstin)

        if result.is_valid():
            if best_result is None:
                # First successful result becomes the base
                best_result = result
                sources_used.append(provider_name)

                # If all fields are filled, no need to try more providers
                if not _needs_enrichment(best_result):
                    break
            else:
                # Merge missing fields from this provider into best_result
                _merge_result(best_result, result)
                if provider_name not in sources_used:
                    sources_used.append(provider_name)

                # If now complete, stop
                if not _needs_enrichment(best_result):
                    break
        else:
            errors.append(f"{provider_name}: {result.error}")

    if best_result and best_result.is_valid():
        best_result.source = " + ".join(sources_used)
        save_to_cache(best_result)
        log_search(gstin, best_result.source, True)
        return best_result

    # 3. All providers failed
    log_search(gstin, "none", False)
    return GSTResult(
        gstin=gstin,
        error="All providers failed: " + " | ".join(errors) if errors else "No providers available",
        source="none",
    )
