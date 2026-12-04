import json, os
from fastapi import FastAPI, Depends, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import Optional, List
from . import db, security as sec, readiness as rd
from .security import need, current_user, audit, now

db.init()
import time as _t, collections as _c
_hits = _c.defaultdict(list)
_N = int(os.environ.get("ORCHESTRA_RATE_LIMIT", 20))
LIMITS = {"/api/login": (_N, 60), "/api/documents": (_N, 60)}
from fastapi import Request
from fastapi.responses import JSONResponse
app = FastAPI(title="ORCHESTRA AI", version="0.1.0",
  description="Operational & educational support platform. Not a medical device. Synthetic data only.")
BANNER = "Operational/educational support only. Not a medical device. All clinical decisions remain with qualified professionals. Synthetic data only."

class LoginIn(BaseModel): username: str; password: str
@app.post("/api/login")
def login(b: LoginIn):
    r = sec.login(b.username, b.password)
    if not r: raise HTTPException(401, "Invalid credentials")
    tok, u = r
    return {"token": tok, "user": {"id": u["id"], "username": u["username"], "role": u["role"], "full_name": u["full_name"]}, "banner": BANNER,
            "permissions": [p for p, rs in sec.PERMS.items() if u["role"] in rs]}
@app.get("/api/me")
def me(u=Depends(current_user)):
    return {"id": u["id"], "username": u["username"], "role": u["role"], "permissions": [p for p, rs in sec.PERMS.items() if u["role"] in rs]}
@app.get("/api/health")
def health(): return {"status": "ok", "audit_chain_ok": sec.verify_audit_chain()[0]}

class UserIn(BaseModel): username: str; full_name: str; role: str; password: str
@app.get("/api/users")
def users(u=Depends(need("users.manage"))):
    return db.q("SELECT id,username,full_name,role,active FROM users")
@app.post("/api/users")
def add_user(b: UserIn, u=Depends(need("users.manage"))):
    if b.role not in sec.ROLES: raise HTTPException(422, "Unknown role")
    if len(b.password) < 10: raise HTTPException(422, "Password must be at least 10 characters")
    try: uid = sec.create_user(b.username, b.full_name, b.role, b.password)
    except Exception: raise HTTPException(409, "Username exists")
    audit(u, "user.create", "user", uid, b.role); return {"id": uid}
@app.get("/api/staff")
def staff(u=Depends(current_user)):
    return db.q("SELECT id,full_name,role FROM users WHERE active=1")

class RoomIn(BaseModel): name: str; location: str = ""; supervisor_id: Optional[int] = None
@app.get("/api/rooms")
def rooms(u=Depends(need("read"))):
    out = db.q("SELECT * FROM rooms ORDER BY name")
    for r in out: r["readiness"] = rd.readiness_report(r["id"])["status"]
    return out
@app.post("/api/rooms")
def add_room(b: RoomIn, u=Depends(need("rooms.manage"))):
    try: rid = db.x("INSERT INTO rooms(name,location,supervisor_id) VALUES(?,?,?)", (b.name, b.location, b.supervisor_id))
    except Exception: raise HTTPException(409, "Room name exists")
    audit(u, "room.create", "room", rid, b.name); return {"id": rid}
@app.get("/api/rooms/{rid}/readiness")
def readiness(rid: int, u=Depends(need("read"))):
    r = rd.readiness_report(rid)
    if not r: raise HTTPException(404, "No such room")
    return r
@app.post("/api/rooms/{rid}/check-alerts")
def room_alert(rid: int, u=Depends(need("checklist.complete"))):
    return {"alert_id": rd.check_and_alert(rid, u)}

EQ_KINDS = ["anesthesia_workstation","ventilator","patient_monitor","suction","airway_equipment","emergency_equipment","other"]
EQ_STATUS = ["available","in_use","needs_inspection","maintenance","out_of_service"]
class EqIn(BaseModel): room_id: int; kind: str; name: str; serial: str = ""; next_maintenance: Optional[str] = None
class EqStatus(BaseModel): status: str; inspected: bool = False
@app.get("/api/equipment")
def equipment(room_id: Optional[int] = None, u=Depends(need("read"))):
    if room_id: return db.q("SELECT * FROM equipment WHERE room_id=?", (room_id,))
    return db.q("SELECT * FROM equipment")
@app.post("/api/equipment")
def add_eq(b: EqIn, u=Depends(need("equipment.manage"))):
    if b.kind not in EQ_KINDS: raise HTTPException(422, f"kind must be one of {EQ_KINDS}")
    eid = db.x("INSERT INTO equipment(room_id,kind,name,serial,next_maintenance) VALUES(?,?,?,?,?)", (b.room_id, b.kind, b.name, b.serial, b.next_maintenance))
    audit(u, "equipment.create", "equipment", eid, b.name); return {"id": eid}
@app.patch("/api/equipment/{eid}")
def eq_status(eid: int, b: EqStatus, u=Depends(need("equipment.manage"))):
    if b.status not in EQ_STATUS: raise HTTPException(422, f"status must be one of {EQ_STATUS}")
    db.x("UPDATE equipment SET status=?, last_inspected=COALESCE(?,last_inspected) WHERE id=?", (b.status, now() if b.inspected else None, eid))
    audit(u, "equipment.status", "equipment", eid, b.status + (" (inspection recorded)" if b.inspected else ""))
    return {"ok": True, "note": rd.DISCLAIMER}
class ConsIn(BaseModel): room_id: int; name: str; qty: int; min_qty: int = 1
@app.get("/api/consumables")
def cons(u=Depends(need("read"))): return db.q("SELECT * FROM consumables")
@app.post("/api/consumables")
def add_cons(b: ConsIn, u=Depends(need("equipment.manage"))):
    if b.qty < 0: raise HTTPException(422, "qty must be >= 0")
    cid = db.x("INSERT INTO consumables(room_id,name,qty,min_qty) VALUES(?,?,?,?)", (b.room_id, b.name, b.qty, b.min_qty))
    audit(u, "consumable.create", "consumable", cid, b.name); return {"id": cid}

class TplIn(BaseModel): name: str; protocol_ref: str = ""; items: List[str]
class RunIn(BaseModel): template_id: int; room_id: int; due_at: Optional[str] = None; assign_to: Optional[int] = None
@app.get("/api/checklist-templates")
def tpls(u=Depends(need("read"))):
    t = db.q("SELECT * FROM checklist_templates")
    for t_ in t: t_["items"] = json.loads(t_["items"])
    return t
@app.post("/api/checklist-templates")
def add_tpl(b: TplIn, u=Depends(need("checklist.manage"))):
    if not b.items: raise HTTPException(422, "Template needs items")
    try: tid = db.x("INSERT INTO checklist_templates(name,protocol_ref,items) VALUES(?,?,?)", (b.name, b.protocol_ref, json.dumps(b.items)))
    except Exception: raise HTTPException(409, "Template name exists")
    audit(u, "template.create", "template", tid, b.name); return {"id": tid}
@app.post("/api/checklist-runs")
def new_run(b: RunIn, u=Depends(need("checklist.manage"))):
    t = db.q("SELECT * FROM checklist_templates WHERE id=?", (b.template_id,), one=True)
    if not t: raise HTTPException(404, "No such template")
    if not db.q("SELECT id FROM rooms WHERE id=?", (b.room_id,), one=True): raise HTTPException(404, "No such room")
    rid = db.x("INSERT INTO checklist_runs(template_id,room_id,created_at,due_at) VALUES(?,?,?,?)", (b.template_id, b.room_id, now(), b.due_at))
    for i, txt in enumerate(json.loads(t["items"])):
        db.x("INSERT INTO checklist_items(run_id,idx,text,assigned_to) VALUES(?,?,?,?)", (rid, i, txt, b.assign_to))
    audit(u, "checklist.assign", "run", rid, f"room {b.room_id}"); return {"id": rid}
@app.get("/api/checklist-runs")
def runs(room_id: Optional[int] = None, u=Depends(need("read"))):
    rs = db.q("SELECT * FROM checklist_runs" + (" WHERE room_id=?" if room_id else "") + " ORDER BY id DESC", (room_id,) if room_id else ())
    for r in rs: r["items"] = db.q("SELECT * FROM checklist_items WHERE run_id=? ORDER BY idx", (r["id"],))
    return rs
class Done(BaseModel): note: str = ""
@app.post("/api/checklist-items/{iid}/complete")
def complete(iid: int, b: Done, u=Depends(need("checklist.complete"))):
    it = db.q("SELECT * FROM checklist_items WHERE id=?", (iid,), one=True)
    if not it: raise HTTPException(404, "No such item")
    if it["done"]: raise HTTPException(409, "Already completed")
    if it["assigned_to"] and it["assigned_to"] != u["id"] and u["role"] != "administrator":
        raise HTTPException(403, "Item assigned to another staff member")
    db.x("UPDATE checklist_items SET done=1, done_by=?, done_at=?, note=? WHERE id=?", (u["id"], now(), b.note, iid))
    left = db.q("SELECT count(*) c FROM checklist_items WHERE run_id=? AND required=1 AND done=0", (it["run_id"],), one=True)["c"]
    if left == 0: db.x("UPDATE checklist_runs SET status='recorded_complete' WHERE id=?", (it["run_id"],))
    audit(u, "checklist.complete", "item", iid, it["text"])
    return {"ok": True, "remaining_required": left, "note": rd.DISCLAIMER}

@app.get("/api/alerts")
def alerts(u=Depends(need("read"))): return db.q("SELECT * FROM alerts ORDER BY id DESC LIMIT 100")
@app.post("/api/alerts/{aid}/ack")
def ack(aid: int, u=Depends(need("read"))):
    db.x("UPDATE alerts SET ack=1 WHERE id=?", (aid,)); audit(u, "alert.ack", "alert", aid); return {"ok": True}
@app.get("/api/audit")
def audit_log(limit: int = 200, u=Depends(need("audit.view"))):
    ok, bad = sec.verify_audit_chain()
    return {"chain_ok": ok, "first_bad_id": bad, "entries": db.q("SELECT id,ts,username,action,entity,entity_id,detail FROM audit ORDER BY id DESC LIMIT ?", (limit,))}

from . import cases as _cases
app.include_router(_cases.router)
from . import documents as _docs
app.include_router(_docs.router)
from . import auditor as _aud
app.include_router(_aud.router)
from . import handover as _ho
app.include_router(_ho.router)
from . import incidents as _inc, automation as _auto
app.include_router(_inc.router)
app.include_router(_auto.router)
from . import evallab as _ev
app.include_router(_ev.router)
app.mount("/static", StaticFiles(directory=os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")), name="static")
@app.get("/")
def index(): return FileResponse(os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "index.html"))

@app.middleware("http")
async def rate_limit(request: Request, call_next):
    lim = LIMITS.get(request.url.path)
    if lim and request.method == "POST":
        ip = request.headers.get("x-forwarded-for", request.client.host if request.client else "?").split(",")[0]
        now_ = _t.time(); h = [t for t in _hits[(ip, request.url.path)] if now_ - t < lim[1]]
        if len(h) >= lim[0]: return JSONResponse({"detail": "Too many requests"}, status_code=429)
        h.append(now_); _hits[(ip, request.url.path)] = h
    resp = await call_next(request)
    resp.headers["X-Content-Type-Options"] = "nosniff"; resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-src 'none'"
    return resp
