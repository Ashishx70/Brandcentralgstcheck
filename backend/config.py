"""
GST Lookup Engine — Configuration
"""
import os, json

# ─── Paths ───────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "database", "gst_cache.db")
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
OUTPUT_DIR = os.path.join(BASE_DIR, "outputs")
SETTINGS_FILE = os.path.join(BASE_DIR, "settings.json")
STATIC_DIR = os.path.join(BASE_DIR, "..", "frontend", "dist")

# Ensure directories exist
for d in [UPLOAD_DIR, OUTPUT_DIR, os.path.dirname(DB_PATH)]:
    os.makedirs(d, exist_ok=True)

# ─── Default Settings ────────────────────────────────────
DEFAULT_SETTINGS = {
    "gstincheck_api_key": "",
    "provider_order": ["mastersindia", "gstzen", "gstinapi", "bulkpe", "taxadda", "gstincheck"],
    "use_cache": True,
}

_settings_cache = None
_settings_mtime = None


def _normalize_provider_order(order: list) -> list[str]:
    """Ensure all default providers are present in provider_order."""
    default_order = list(DEFAULT_SETTINGS["provider_order"])
    if not order:
        return default_order
    # Migrate legacy configs that lacked mastersindia/gstzen
    if "mastersindia" not in order and "gstzen" not in order:
        merged = ["mastersindia", "gstzen"] + [p for p in order if p not in ("mastersindia", "gstzen")]
    else:
        merged = list(order)
    for p in default_order:
        if p not in merged:
            merged.append(p)
    return merged


def load_settings() -> dict:
    """Load settings from JSON file (cached by file mtime), creating defaults if missing."""
    global _settings_cache, _settings_mtime
    if os.path.exists(SETTINGS_FILE):
        try:
            mtime = os.path.getmtime(SETTINGS_FILE)
            if _settings_cache is not None and _settings_mtime == mtime:
                res = dict(_settings_cache)
                if not res.get("gstincheck_api_key") and os.environ.get("GSTINCHECK_API_KEY"):
                    res["gstincheck_api_key"] = os.environ["GSTINCHECK_API_KEY"].strip()
                return res
            with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                loaded = json.load(f)
                settings = {**DEFAULT_SETTINGS, **loaded}
                settings["provider_order"] = _normalize_provider_order(settings.get("provider_order", []))
                if not settings.get("gstincheck_api_key") and os.environ.get("GSTINCHECK_API_KEY"):
                    settings["gstincheck_api_key"] = os.environ["GSTINCHECK_API_KEY"].strip()
                _settings_cache = dict(settings)
                _settings_mtime = mtime
                return settings
        except (json.JSONDecodeError, OSError):
            pass
    save_settings(DEFAULT_SETTINGS)
    res = dict(DEFAULT_SETTINGS)
    if not res.get("gstincheck_api_key") and os.environ.get("GSTINCHECK_API_KEY"):
        res["gstincheck_api_key"] = os.environ["GSTINCHECK_API_KEY"].strip()
    return res


def save_settings(settings: dict):
    """Persist settings to JSON file and refresh mtime cache."""
    global _settings_cache, _settings_mtime
    with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
        json.dump(settings, f, indent=2, ensure_ascii=False)
    try:
        _settings_cache = dict(settings)
        _settings_mtime = os.path.getmtime(SETTINGS_FILE)
    except OSError:
        _settings_cache = None
        _settings_mtime = None

# ─── Indian State Code → Name Mapping (first 2 digits of GSTIN) ──
STATE_CODES = {
    "01": "Jammu & Kashmir", "02": "Himachal Pradesh", "03": "Punjab",
    "04": "Chandigarh", "05": "Uttarakhand", "06": "Haryana",
    "07": "Delhi", "08": "Rajasthan", "09": "Uttar Pradesh",
    "10": "Bihar", "11": "Sikkim", "12": "Arunachal Pradesh",
    "13": "Nagaland", "14": "Manipur", "15": "Mizoram",
    "16": "Tripura", "17": "Meghalaya", "18": "Assam",
    "19": "West Bengal", "20": "Jharkhand", "21": "Odisha",
    "22": "Chhattisgarh", "23": "Madhya Pradesh", "24": "Gujarat",
    "25": "Daman & Diu", "26": "Dadra & Nagar Haveli",
    "27": "Maharashtra", "28": "Andhra Pradesh (Old)",
    "29": "Karnataka", "30": "Goa", "31": "Lakshadweep",
    "32": "Kerala", "33": "Tamil Nadu", "34": "Puducherry",
    "35": "Andaman & Nicobar Islands", "36": "Telangana",
    "37": "Andhra Pradesh", "38": "Ladakh",
    "97": "Other Territory", "99": "Centre Jurisdiction",
}

def extract_pan(gstin: str) -> str:
    """Extract PAN from GSTIN (characters 3-12)."""
    if gstin and len(gstin) == 15:
        return gstin[2:12]
    return ""

def extract_state(gstin: str) -> str:
    """Extract state name from GSTIN state code (first 2 digits)."""
    if gstin and len(gstin) >= 2:
        return STATE_CODES.get(gstin[:2], "Unknown")
    return "Unknown"
