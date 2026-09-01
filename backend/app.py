"""
GST Lookup Engine — Main FastAPI Application
Serves both the API and the frontend SPA.
"""
import os
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware

from database.database import init_db
from api.gst import router as gst_router
from api.upload import router as upload_router
from api.download import router as download_router
from api.history import router as history_router
from config import STATIC_DIR, load_settings

# ─── Initialize ──────────────────────────────────────────
init_db()

# Tip: Add your GSTINcheck API key via the Settings tab in the UI
# or create a settings.json file with: {"gstincheck_api_key": "YOUR_KEY"}
settings = load_settings()

app = FastAPI(
    title="GST Lookup Engine",
    description="Free hybrid GST number lookup tool with Bulkpe, TaxAdda & GSTINcheck",
    version="1.0.0",
)

# ─── CORS ─────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── API Routes ──────────────────────────────────────────
app.include_router(gst_router)
app.include_router(upload_router)
app.include_router(download_router)
app.include_router(history_router)

# ─── Serve Frontend ──────────────────────────────────────
os.makedirs(STATIC_DIR, exist_ok=True)

# Mount static assets (CSS, JS)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/")
def serve_index():
    """Serve the SPA index page."""
    index_path = os.path.join(STATIC_DIR, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return {"message": "GST Lookup Engine API is running. Frontend not found at " + STATIC_DIR}


@app.get("/favicon.ico", include_in_schema=False)
@app.get("/icon.png", include_in_schema=False)
def serve_favicon():
    icon_path = os.path.join(STATIC_DIR, "icon.png")
    if os.path.exists(icon_path):
        return FileResponse(icon_path)
    return FileResponse(os.path.join(STATIC_DIR, "index.html"))


@app.get("/health")
def health():
    return {"status": "ok", "version": "1.0.0"}


