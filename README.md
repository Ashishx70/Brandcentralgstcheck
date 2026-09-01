# 🔍 BrandCentral GSTIN Check — Free GSTIN Verification Tool

A powerful, **free** GST Number lookup engine that instantly fetches business details for any Indian GSTIN — trade name, legal name, PAN, address, pincode, status and more.

![Python](https://img.shields.io/badge/Python-3.10+-blue?logo=python)
![FastAPI](https://img.shields.io/badge/FastAPI-0.100+-green?logo=fastapi)
![License](https://img.shields.io/badge/License-MIT-yellow)

## ✨ Features

- **🔍 Instant GSTIN Lookup** — Enter any 15-digit GST number, get complete details
- **📁 Bulk Excel Upload** — Upload Excel/CSV with hundreds of GSTINs, download results
- **💾 Smart Cache** — SQLite caching avoids repeated API calls
- **🔗 4 Free Data Sources** — Auto-fallback chain for maximum reliability
- **🎨 Premium Light UI** — Stunning, responsive executive dashboard interface
- **⚙️ Configurable** — Set API keys, change provider priority

## 🏗️ Provider Chain

| Priority | Provider | API Key? | Trade Name | Address | Limit |
|----------|----------|----------|------------|---------|-------|
| 1️⃣ | **GSTINapi.in** | ❌ Free | ✅ Yes | ✅ Yes | Demo |
| 2️⃣ | **Bulkpe** | ❌ Free | ❌ No | ❌ No | Unlimited |
| 3️⃣ | **TaxAdda** | ❌ Free | ✅ Yes | ✅ Yes | Cached only |
| 4️⃣ | **GSTINcheck** | ✅ Key | ✅ Yes | ✅ Yes | ~20 free |

Uses a **merge strategy** — gets basic data from the first available provider, then fills missing fields (trade name, address, pincode) from the next one.

## 🚀 Quick Start

### 1. Install Dependencies
```bash
cd backend
pip install -r requirements.txt
```

### 2. Run the Server
```bash
python -m uvicorn app:app --host 127.0.0.1 --port 8877
```

### 3. Open Browser
```
http://127.0.0.1:8877
```

## 📁 Project Structure

```
gstchecker/
├── backend/
│   ├── app.py                  # FastAPI main app
│   ├── config.py               # Settings, state codes, PAN extraction
│   ├── requirements.txt        # Python dependencies
│   ├── api/
│   │   ├── gst.py              # GET /api/lookup/{gstin}
│   │   ├── upload.py           # POST /api/upload (bulk Excel)
│   │   ├── download.py         # GET /api/download/{filename}
│   │   └── history.py          # History, stats, settings routes
│   ├── providers/
│   │   ├── base.py             # GSTResult dataclass + BaseProvider
│   │   ├── gstinapi.py         # GSTINapi.in (free, best data)
│   │   ├── bulkpe.py           # Bulkpe (free, unlimited)
│   │   ├── taxadda.py          # TaxAdda HTML scraper
│   │   └── gstincheck.py       # GSTINcheck.co.in (API key)
│   ├── services/
│   │   ├── gst_lookup.py       # Orchestrator (merge strategy)
│   │   └── excel.py            # Bulk Excel processing
│   └── database/
│       └── database.py         # SQLite cache + search history
├── frontend/
│   └── dist/
│       └── index.html          # Premium dark-mode SPA
├── sample/
│   └── sample_gstin.xlsx       # Sample Excel for bulk upload
└── README.md
```

## 📊 API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/lookup/{gstin}` | Single GSTIN lookup |
| `GET` | `/api/lookup/{gstin}?fresh=true` | Skip cache, fresh lookup |
| `POST` | `/api/upload` | Bulk Excel/CSV upload |
| `GET` | `/api/download/{filename}` | Download result Excel |
| `GET` | `/api/history` | Search history |
| `GET` | `/api/stats` | Cache statistics |
| `GET` | `/api/settings` | Get current settings |
| `POST` | `/api/settings` | Update settings |

## ⚙️ Settings

You can configure the app via the **Settings** tab in the UI or via API:

```json
{
  "gstincheck_api_key": "your_key_here",
  "provider_order": ["gstinapi", "bulkpe", "taxadda", "gstincheck"],
  "use_cache": true
}
```

## 📋 Bulk Upload Format

Excel/CSV file with a column named `GSTIN` (or `GST`, `GST NO`, etc.):

| GSTIN |
|-------|
| 24BCQPB9600N2ZB |
| 24AAECE9149B1ZU |
| 27AABCU9603R1ZM |

## 🛡️ Data Fields Returned

| Field | Description |
|-------|-------------|
| `legal_name` | Registered legal name |
| `trade_name` | Business trade name |
| `status` | Active / Cancelled / Suspended |
| `pan` | PAN number (extracted from GSTIN) |
| `state` | State name |
| `pincode` | 6-digit pincode |
| `address` | Registered address |
| `constitution` | Proprietorship, Pvt Ltd, etc. |
| `registration_date` | GST registration date |
| `taxpayer_type` | Regular / Composition |

## 📄 License

MIT License — free for personal and commercial use.
