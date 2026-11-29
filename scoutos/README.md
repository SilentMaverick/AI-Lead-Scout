# ScoutOS CRM

A local-first lead CRM with a FastAPI backend, SQLite storage, CSV export, and a Chrome Manifest V3 page-capture extension.

## Included in this MVP
- Create, edit, search, filter, and delete leads
- Track New, Qualified, Contacted, Replied, Meeting, Customer, and Disqualified stages
- Store company, contact, role, email, phone, industry, location, score, source URL, evidence, and notes
- Dashboard metrics and CSV export
- Capture the active browser page into the CRM using the extension
- SQLite database is created automatically

This is a CRM foundation, not yet a Hunter.io/ContactOut data-provider replacement. It does not discover private emails or verify mailbox existence. Add licensed enrichment and verification providers as adapters for those capabilities.

## Run on Windows PowerShell
From the repository root:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install -r scoutos\requirements.txt
py -m uvicorn app:app --app-dir scoutos --reload
```

Open http://127.0.0.1:8000. API docs: http://127.0.0.1:8000/docs.

## Install Chrome extension
1. Start the CRM server.
2. Open chrome://extensions.
3. Enable Developer mode and click Load unpacked.
4. Select the repository's scoutos/extension folder.
5. Open a company page, click the extension icon, then Capture this page.

The extension reads the active tab only after the user clicks capture. It sends visible page text and URL to the local CRM. Avoid capturing sensitive or personal information unless authorized.

## Data
- SQLite database: scoutos/scoutos.db
- Override path with SCOUTOS_DB environment variable
- CSV export: dashboard button or GET /api/export.csv

The original root-level lead_scout.py crawler and exports remain untouched.

## Security
This is for local development. It has no authentication and permissive CORS for local extension use. Do not expose it publicly. Add authentication, strict origins, HTTPS, rate limits, and authorization before deployment.
