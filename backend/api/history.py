"""
API route — Search history & settings
"""
from fastapi import APIRouter
from pydantic import BaseModel
from typing import Optional
from database.database import get_history, get_cache_stats, get_all_cached
from config import load_settings, save_settings

router = APIRouter(prefix="/api", tags=["History & Settings"])


@router.get("/history")
def api_history(limit: int = 100):
    """Get recent search history."""
    return {"history": get_history(limit)}


@router.get("/stats")
def api_stats():
    """Get cache statistics."""
    return get_cache_stats()


@router.get("/cached")
def api_cached():
    """Get all cached results."""
    return {"results": get_all_cached()}


# ─── Settings ────────────────────────────────────────────

class SettingsUpdate(BaseModel):
    gstincheck_api_key: Optional[str] = None
    provider_order: Optional[list[str]] = None
    use_cache: Optional[bool] = None


@router.get("/settings")
def api_get_settings():
    """Get current settings (masks API key)."""
    s = load_settings()
    key = s.get("gstincheck_api_key", "")
    if key:
        s["gstincheck_api_key_masked"] = key[:6] + "****" + key[-4:] if len(key) > 10 else "****"
        s["gstincheck_api_key_set"] = True
    else:
        s["gstincheck_api_key_masked"] = ""
        s["gstincheck_api_key_set"] = False
    # Don't expose raw key in GET
    s.pop("gstincheck_api_key", None)
    return s


@router.post("/settings")
def api_update_settings(update: SettingsUpdate):
    """Update settings."""
    current = load_settings()
    if update.gstincheck_api_key is not None:
        current["gstincheck_api_key"] = update.gstincheck_api_key
    if update.provider_order is not None:
        current["provider_order"] = update.provider_order
    if update.use_cache is not None:
        current["use_cache"] = update.use_cache
    save_settings(current)
    return {"success": True, "message": "Settings updated"}
