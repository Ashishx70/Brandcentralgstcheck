"""
API route — Single GSTIN lookup
"""
from fastapi import APIRouter, Query
from services.gst_lookup import lookup_gstin, validate_gstin

router = APIRouter(prefix="/api", tags=["GST"])


@router.get("/lookup/{gstin}")
def api_lookup(gstin: str, fresh: bool = Query(False, description="Skip cache")):
    """Look up a single GSTIN."""
    gstin = gstin.strip().upper()
    err = validate_gstin(gstin)
    if err:
        return {"success": False, "error": err}

    result = lookup_gstin(gstin, skip_cache=fresh)
    return {
        "success": result.is_valid(),
        "data": result.to_dict(),
    }
