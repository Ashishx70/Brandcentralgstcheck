"""
API route — Download result files
"""
import os
from fastapi import APIRouter
from fastapi.responses import FileResponse
from config import OUTPUT_DIR

router = APIRouter(prefix="/api", tags=["Download"])


@router.get("/download/{filename}")
def api_download(filename: str):
    """Download a generated result Excel file."""
    filepath = os.path.join(OUTPUT_DIR, filename)
    if not os.path.exists(filepath):
        return {"success": False, "error": "File not found"}
    return FileResponse(
        filepath,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename=filename,
    )


@router.get("/files")
def list_output_files():
    """List all available output files."""
    files = []
    if os.path.exists(OUTPUT_DIR):
        for f in sorted(os.listdir(OUTPUT_DIR), reverse=True):
            if f.endswith(".xlsx"):
                stat = os.stat(os.path.join(OUTPUT_DIR, f))
                files.append({
                    "filename": f,
                    "size_kb": round(stat.st_size / 1024, 1),
                    "created": stat.st_ctime,
                })
    return {"files": files}
