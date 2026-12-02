"""
API route — Single & Batch GSTIN lookup
"""
from fastapi import APIRouter, Query
from pydantic import BaseModel
from services.gst_lookup import lookup_gstin, lookup_gstins_batch, validate_gstin

router = APIRouter(prefix="/api", tags=["GST"])


class BatchLookupRequest(BaseModel):
    gstins: list[str]
    fresh: bool = False
    quick: bool = True
    mode: str = "external"


@router.get("/lookup/{gstin}")
def api_lookup(
    gstin: str,
    fresh: bool = Query(False, description="Skip cache"),
    quick: bool = Query(False, description="Stop as soon as trade/legal name are available"),
    mode: str = Query("external", description="'external' uses GSTZen first (MastersIndia fallback); 'full' uses MastersIndia first"),
):
    """Look up a single GSTIN."""
    gstin = gstin.strip().upper()
    err = validate_gstin(gstin)
    if err:
        return {"success": False, "error": err}

    result = lookup_gstin(gstin, skip_cache=fresh, quick=quick, mode=mode)
    return {
        "success": result.is_valid(),
        "data": result.to_dict(),
    }


@router.post("/lookup/batch")
def api_lookup_batch(payload: BatchLookupRequest):
    """Look up multiple GSTINs concurrently."""
    results = lookup_gstins_batch(
        payload.gstins[:50],
        skip_cache=payload.fresh,
        quick=payload.quick,
        mode=payload.mode,
    )
    return {
        "success": True,
        "results": results,
    }
