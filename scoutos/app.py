from __future__ import annotations
import csv, io, os, re, sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

ROOT=Path(__file__).resolve().parent
DB_PATH=Path(os.getenv("SCOUTOS_DB", ROOT/"scoutos.db"))
app=FastAPI(title="ScoutOS CRM",version="1.0.0",description="Local-first lead research CRM")
app.add_middleware(CORSMiddleware,allow_origins=["*"],allow_credentials=False,allow_methods=["*"],allow_headers=["*"])
STATUSES={"New","Qualified","Contacted","Replied","Meeting","Customer","Disqualified"}
def now(): return datetime.now(timezone.utc).isoformat(timespec="seconds")
def connect():
    db=sqlite3.connect(DB_PATH); db.row_factory=sqlite3.Row; return db
def init_db():
    DB_PATH.parent.mkdir(parents=True,exist_ok=True)
    with closing(connect()) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS leads(
        id INTEGER PRIMARY KEY AUTOINCREMENT, company TEXT NOT NULL, website TEXT DEFAULT '',
        contact_name TEXT DEFAULT '', title TEXT DEFAULT '', email TEXT DEFAULT '', phone TEXT DEFAULT '',
        industry TEXT DEFAULT '', location TEXT DEFAULT '', status TEXT NOT NULL DEFAULT 'New',
        score INTEGER NOT NULL DEFAULT 0, source_url TEXT DEFAULT '', evidence TEXT DEFAULT '',
        notes TEXT DEFAULT '', created_at TEXT NOT NULL, updated_at TEXT NOT NULL)""")
        db.execute("CREATE INDEX IF NOT EXISTS idx_leads_company ON leads(company)")
        db.execute("CREATE INDEX IF NOT EXISTS idx_leads_status ON leads(status)")
        db.commit()
@app.on_event("startup")
def startup(): init_db()
class LeadIn(BaseModel):
    company:str=Field(min_length=1,max_length=200)
    website:str=""; contact_name:str=""; title:str=""; email:str=""; phone:str=""
    industry:str=""; location:str=""; status:str="New"; score:int=Field(default=0,ge=0,le=100)
    source_url:str=""; evidence:str=""; notes:str=""
class PageCapture(BaseModel):
    url:str; title:str=""; text:str=""
def clean_url(value):
    value=value.strip()
    if not value:return ""
    if not re.match(r"^https?://",value,re.I):value="https://"+value
    if not urlparse(value).netloc:raise HTTPException(400,"Invalid website URL")
    return value
def as_dict(row):return dict(row)
@app.get("/api/health")
def health():return {"ok":True,"service":"ScoutOS CRM","version":"1.0.0"}
@app.get("/api/leads")
def list_leads(q:str=Query(default="",max_length=200),status:str="",sort:str="updated_at"):
    sort=sort if sort in {"updated_at","created_at","company","score"} else "updated_at"
    sql="SELECT * FROM leads WHERE 1=1";args=[]
    if q.strip():
        term="%"+q.strip()+"%";sql+=" AND (company LIKE ? OR contact_name LIKE ? OR email LIKE ? OR website LIKE ? OR industry LIKE ? OR location LIKE ?)";args.extend([term]*6)
    if status in STATUSES:sql+=" AND status=?";args.append(status)
    sql+=f" ORDER BY {sort} DESC"
    with closing(connect()) as db:rows=db.execute(sql,args).fetchall()
    return [as_dict(r) for r in rows]
@app.post("/api/leads",status_code=201)
def create_lead(lead:LeadIn):
    data=lead.model_dump()
    if data["status"] not in STATUSES:raise HTTPException(400,"Invalid status")
    data["website"]=clean_url(data["website"]);stamp=now();fields=list(data)
    with closing(connect()) as db:
        cur=db.execute(f"INSERT INTO leads ({','.join(fields)},created_at,updated_at) VALUES ({','.join('?' for _ in fields)},?,?)",[data[k] for k in fields]+[stamp,stamp]);db.commit()
        row=db.execute("SELECT * FROM leads WHERE id=?",(cur.lastrowid,)).fetchone()
    return as_dict(row)
@app.get("/api/leads/{lead_id}")
def get_lead(lead_id:int):
    with closing(connect()) as db:row=db.execute("SELECT * FROM leads WHERE id=?",(lead_id,)).fetchone()
    if not row:raise HTTPException(404,"Lead not found")
    return as_dict(row)
@app.patch("/api/leads/{lead_id}")
def update_lead(lead_id:int,lead:LeadIn):
    data=lead.model_dump()
    if data["status"] not in STATUSES:raise HTTPException(400,"Invalid status")
    data["website"]=clean_url(data["website"]);data["updated_at"]=now();fields=list(data)
    with closing(connect()) as db:
        cur=db.execute(f"UPDATE leads SET {','.join(k+'=?' for k in fields)} WHERE id=?",[data[k] for k in fields]+[lead_id])
        if not cur.rowcount:raise HTTPException(404,"Lead not found")
        db.commit();row=db.execute("SELECT * FROM leads WHERE id=?",(lead_id,)).fetchone()
    return as_dict(row)
@app.delete("/api/leads/{lead_id}")
def delete_lead(lead_id:int):
    with closing(connect()) as db:cur=db.execute("DELETE FROM leads WHERE id=?",(lead_id,));db.commit()
    if not cur.rowcount:raise HTTPException(404,"Lead not found")
    return {"deleted":True,"id":lead_id}
@app.post("/api/capture")
def capture_page(page:PageCapture):
    parsed=urlparse(page.url)
    if parsed.scheme not in {"http","https"} or not parsed.netloc:raise HTTPException(400,"Only HTTP/HTTPS pages can be captured")
    company=parsed.netloc.removeprefix("www.");stamp=now();evidence=page.text[:12000].strip()
    notes="Captured from browser extension. Page title: "+page.title[:300]
    with closing(connect()) as db:
        old=db.execute("SELECT * FROM leads WHERE source_url=?",(page.url,)).fetchone()
        if old:
            lead_id=old["id"];db.execute("UPDATE leads SET evidence=?,notes=?,updated_at=? WHERE id=?",(evidence,notes,stamp,lead_id))
        else:
            cur=db.execute("""INSERT INTO leads(company,website,status,source_url,evidence,notes,created_at,updated_at)
            VALUES(?,?,'New',?,?,?,?,?)""",(company,f"{parsed.scheme}://{parsed.netloc}",page.url,evidence,notes,stamp,stamp));lead_id=cur.lastrowid
        db.commit();row=db.execute("SELECT * FROM leads WHERE id=?",(lead_id,)).fetchone()
    return as_dict(row)
@app.get("/api/metrics")
def metrics():
    with closing(connect()) as db:
        return {"total":db.execute("SELECT COUNT(*) FROM leads").fetchone()[0],
        "qualified":db.execute("SELECT COUNT(*) FROM leads WHERE status='Qualified'").fetchone()[0],
        "meetings":db.execute("SELECT COUNT(*) FROM leads WHERE status='Meeting'").fetchone()[0],
        "customers":db.execute("SELECT COUNT(*) FROM leads WHERE status='Customer'").fetchone()[0]}
@app.get("/api/export.csv")
def export_csv():
    with closing(connect()) as db:rows=db.execute("SELECT * FROM leads ORDER BY updated_at DESC").fetchall()
    out=io.StringIO()
    if rows:
        writer=csv.DictWriter(out,fieldnames=list(dict(rows[0]).keys()));writer.writeheader();writer.writerows([dict(r) for r in rows])
    return StreamingResponse(iter([out.getvalue()]),media_type="text/csv",headers={"Content-Disposition":"attachment; filename=scoutos-leads.csv"})
app.mount("/",StaticFiles(directory=ROOT/"web",html=True),name="web")
