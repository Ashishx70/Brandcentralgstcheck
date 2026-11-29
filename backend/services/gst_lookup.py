"""
GST Lookup Orchestrator
Default Priority:
  1. Cache check
  2. GSTINapi.in (Default & Primary — FREE, rich data: legal name, trade name, status, address, pincode)
  3. Fallback: Bulkpe → TaxAdda → GSTINcheck (if GSTINapi is unavailable, fails, or missing data)
"""
import re
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from copy import copy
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
QUICK_ENRICH_FIELDS = ["trade_name", "legal_name"]

_inflight_lock = threading.Lock()
_inflight: dict[tuple[str, bool], tuple[threading.Event, list]] = {}
_executor = ThreadPoolExecutor(max_workers=8)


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


def _needs_enrichment(result: GSTResult, quick: bool = False) -> bool:
    """Check if any key fields are missing and could be enriched."""
    fields = QUICK_ENRICH_FIELDS if quick else ENRICH_FIELDS
    return any(not getattr(result, f, "") for f in fields)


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


def lookup_gstin(gstin: str, skip_cache: bool = False, quick: bool = False) -> GSTResult:
    """
    Look up a GSTIN using a fast cache + primary + parallel fallback merge strategy:
      1. Check in-memory/SQLite cache. If found and complete, return immediately.
      2. Deduplicate concurrent in-flight requests for the same GSTIN.
      3. Query primary provider first (with keep-alive session + cached token).
      4. If primary fails or misses fields, query remaining fallback providers in parallel.
      5. Save enriched result back to cache.
    """
    gstin = gstin.strip().upper()
    settings = load_settings()

    # 1. Check cache first
    cached = None
    if not skip_cache and settings.get("use_cache", True):
        cached = get_cached(gstin)
        if cached:
            if not _needs_enrichment(cached, quick=quick):
                cached.source = f"cache (original: {cached.source})"
                log_search(gstin, "cache", True)
                return cached

    # 2. In-flight request deduplication
    inflight_key = (gstin, quick)
    is_owner = False
    with _inflight_lock:
        if inflight_key in _inflight:
            evt, holder = _inflight[inflight_key]
        else:
            evt = threading.Event()
            holder = []
            _inflight[inflight_key] = (evt, holder)
            is_owner = True

    if not is_owner:
        evt.wait(timeout=20.0)
        if holder:
            return copy(holder[0])

    try:
        provider_order = settings.get("provider_order", ["gstinapi", "bulkpe", "taxadda", "gstincheck"])
        errors = []
        best_result = cached

        sources_used = []
        if cached and cached.source:
            sources_used = [s.strip() for s in cached.source.split("+") if s.strip()]

        remaining_providers = []
        for provider_name in provider_order:
            if provider_name in sources_used:
                continue
            provider = PROVIDERS.get(provider_name)
            if provider and provider.is_available():
                remaining_providers.append((provider_name, provider))

        # 3. Try primary provider first (fastest & richest data)
        if remaining_providers:
            first_name, first_provider = remaining_providers[0]
            first_res = first_provider.lookup(gstin)
            if first_res.is_valid():
                if best_result is None:
                    best_result = first_res
                else:
                    _merge_result(best_result, first_res)
                if first_name not in sources_used:
                    sources_used.append(first_name)
            else:
                errors.append(f"{first_name}: {first_res.error}")
            remaining_providers = remaining_providers[1:]

        # 4. If still missing or needs enrichment, run fallback providers concurrently
        if remaining_providers and (best_result is None or not best_result.is_valid() or _needs_enrichment(best_result, quick=quick)):
            futures = {
                _executor.submit(prov.lookup, gstin): (idx, pname)
                for idx, (pname, prov) in enumerate(remaining_providers)
            }
            ordered_results = {}
            for fut in as_completed(futures, timeout=12.0):
                idx, pname = futures[fut]
                try:
                    ordered_results[idx] = (pname, fut.result())
                except Exception as exc:
                    ordered_results[idx] = (pname, GSTResult(gstin=gstin, source=pname, error=str(exc)))

            for idx in sorted(ordered_results.keys()):
                pname, res = ordered_results[idx]
                if res.is_valid():
                    if best_result is None:
                        best_result = res
                    else:
                        _merge_result(best_result, res)
                    if pname not in sources_used:
                        sources_used.append(pname)
                    if not _needs_enrichment(best_result, quick=quick):
                        break
                else:
                    errors.append(f"{pname}: {res.error}")

        if best_result and best_result.is_valid():
            best_result.source = " + ".join(sources_used)
            if best_result.trade_name:
                save_to_cache(best_result)
            log_search(gstin, best_result.source, True)
            if is_owner:
                holder.append(best_result)
            return best_result

        # 5. All providers failed
        log_search(gstin, "none", False)
        fail_res = GSTResult(
            gstin=gstin,
            error="All providers failed: " + " | ".join(errors) if errors else "No providers available",
            source="none",
        )
        if is_owner:
            holder.append(fail_res)
        return fail_res
    finally:
        if is_owner:
            with _inflight_lock:
                _inflight.pop(inflight_key, None)
            evt.set()


def lookup_gstins_batch(gstins: list[str], skip_cache: bool = False, quick: bool = True) -> dict[str, dict]:
    """Look up multiple unique valid GSTINs concurrently."""
    unique_gstins = []
    seen = set()
    invalid = {}
    for raw in gstins:
        g = (raw or "").strip().upper()
        if not g or g in seen:
            continue
        seen.add(g)
        err = validate_gstin(g)
        if err:
            invalid[g] = {"success": False, "error": err}
        else:
            unique_gstins.append(g)

    out: dict[str, dict] = dict(invalid)
    if not unique_gstins:
        return out

    future_map = {_executor.submit(lookup_gstin, g, skip_cache, quick): g for g in unique_gstins}
    for fut, g in future_map.items():
        try:
            r = fut.result(timeout=20.0)
            out[g] = {"success": r.is_valid(), "data": r.to_dict()}
        except Exception as exc:
            out[g] = {"success": False, "error": str(exc)}
    return out
