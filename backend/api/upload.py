"""
API route — Bulk Excel upload
"""
import os
import shutil
from fastapi import APIRouter, UploadFile, File
from config import UPLOAD_DIR
from services.excel import process_excel_upload

router = APIRouter(prefix="/api", tags=["Upload"])


@router.post("/upload")
async def api_upload(file: UploadFile = File(...)):
    """Upload an Excel/CSV file with GSTINs for bulk lookup."""
    # Validate extension
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in (".xlsx", ".xls", ".csv"):
        return {"success": False, "error": "Only .xlsx, .xls, .csv files are allowed"}

    # Save uploaded file
    save_path = os.path.join(UPLOAD_DIR, file.filename or "upload.xlsx")
    with open(save_path, "wb") as f:
        shutil.copyfileobj(file.file, f)

    try:
        result = process_excel_upload(save_path)
        return {"success": True, **result}
    except Exception as e:
        return {"success": False, "error": str(e)}
