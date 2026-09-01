"""
Excel service — handles bulk upload of GSTINs and download of results.
"""
import os
import uuid
from datetime import datetime
import pandas as pd
from config import UPLOAD_DIR, OUTPUT_DIR
from services.gst_lookup import lookup_gstin, validate_gstin


def process_excel_upload(file_path: str) -> dict:
    """
    Read an uploaded Excel/CSV file containing GSTINs,
    look up each one, and save results to an output Excel file.
    Returns dict with output_filename, total, success, failed counts.
    """
    # Read file
    ext = os.path.splitext(file_path)[1].lower()
    if ext == ".csv":
        df = pd.read_csv(file_path, dtype=str)
    else:
        df = pd.read_excel(file_path, dtype=str)

    # Find the GSTIN column (flexible matching)
    gstin_col = None
    for col in df.columns:
        if col.strip().upper() in ("GSTIN", "GST", "GSTNO", "GST_NO", "GST NO", "GST NUMBER", "GSTIN NUMBER"):
            gstin_col = col
            break

    if gstin_col is None:
        # Try the first column
        gstin_col = df.columns[0]

    results = []
    total = 0
    success = 0
    failed = 0

    for _, row in df.iterrows():
        gstin_raw = str(row[gstin_col]).strip().upper()
        if not gstin_raw or gstin_raw == "NAN":
            continue

        total += 1

        err = validate_gstin(gstin_raw)
        if err:
            results.append({
                "GSTIN": gstin_raw,
                "Legal Name": "",
                "Trade Name": "",
                "Status": "",
                "PAN": "",
                "State": "",
                "Pincode": "",
                "Address": "",
                "Constitution": "",
                "Registration Date": "",
                "Source": "",
                "Error": err,
            })
            failed += 1
            continue

        r = lookup_gstin(gstin_raw)
        results.append({
            "GSTIN": r.gstin,
            "Legal Name": r.legal_name,
            "Trade Name": r.trade_name,
            "Status": r.status,
            "PAN": r.pan,
            "State": r.state,
            "Pincode": r.pincode,
            "Address": r.address,
            "Constitution": r.constitution,
            "Registration Date": r.registration_date,
            "Source": r.source,
            "Error": r.error,
        })
        if r.is_valid():
            success += 1
        else:
            failed += 1

    # Write output
    out_df = pd.DataFrame(results)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_filename = f"gst_results_{timestamp}.xlsx"
    out_path = os.path.join(OUTPUT_DIR, out_filename)
    out_df.to_excel(out_path, index=False, engine="openpyxl")

    return {
        "output_filename": out_filename,
        "total": total,
        "success": success,
        "failed": failed,
    }
