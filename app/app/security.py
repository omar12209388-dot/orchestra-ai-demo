import hashlib, hmac, secrets, time, json
from datetime import datetime, timezone
from fastapi import Header, HTTPException, Depends
from . import db
ROLES = ["administrator","anesthesiologist","anesthesia_technician","or_nurse","qa_reviewer","viewer"]
PERMS = {
 "read": ROLES,
 "rooms.manage": ["administrator"],
 "equipment.manage": ["administrator","anesthesia_technician"],
 "checklist.manage": ["administrator"],
 "checklist.complete": ["administrator","anesthesia_technician","or_nurse","anesthesiologist"],
 "case.manage": ["administrator","anesthesiologist","or_nurse"],
 "doc.upload": ["administrator","anesthesiologist","or_nurse","qa_reviewer"],
 "doc.review": ["administrator","anesthesiologist","qa_reviewer"],
 "audit.run": ["administrator","qa_reviewer","anesthesiologist"],
 "audit.approve": ["administrator","qa_reviewer","anesthesiologist"],
 "handover.write": ["administrator","anesthesiologist","or_nurse"],
 "handover.approve": ["administrator","anesthesiologist"],
 "incident.write": ["administrator","anesthesiologist","anesthesia_technician","or_nurse","qa_reviewer"],
 "incident.review": ["administrator","qa_reviewer"],
 "automation.manage": ["administrator"],
 "users.manage": ["administrator"],
 "audit.view": ["administrator","qa_reviewer"],
 "settings": ["administrator"],
}
def hash_pw(pw, salt=None):
    salt = salt or secrets.token_hex(16)
    return hashlib.pbkdf2_hmac("sha256", pw.encode(), salt.encode(), 200_000).hex(), salt
def now(): return datetime.now(timezone.utc).isoformat(timespec="seconds")
def create_user(username, full_name, role, pw):
    assert role in ROLES
    h, s = hash_pw(pw)
    return db.x("INSERT INTO users(username,full_name,role,pw_hash,salt) VALUES(?,?,?,?,?)", (username, full_name, role, h, s))
def login(username, pw):
    u = db.q("SELECT * FROM users WHERE username=?", (username,), one=True)
    if not u or not u["active"]: return None
    if u["locked_until"] > time.time(): raise HTTPException(423, "Account temporarily locked")
    h, _ = hash_pw(pw, u["salt"])
    if not hmac.compare_digest(h, u["pw_hash"]):
        f = u["failed"] + 1
        db.x("UPDATE users SET failed=?, locked_until=? WHERE id=?", (f, time.time()+300 if f >= 5 else 0, u["id"]))
        audit(u, "login.failed", "user", u["id"], "")
        return None
    db.x("UPDATE users SET failed=0 WHERE id=?", (u["id"],))
    tok = secrets.token_urlsafe(32)
    db.x("INSERT INTO sessions VALUES(?,?,?)", (tok, u["id"], time.time()+8*3600))
    audit(u, "login", "user", u["id"], "")
    return tok, u
def _hash(ts, uid, un, action, entity, eid, detail, prev):
    return hashlib.sha256(json.dumps([ts, uid, un, action, entity, eid, detail, prev]).encode()).hexdigest()
def audit(user, action, entity, entity_id, detail=""):
    with db._lock:
        last = db.q("SELECT hash FROM audit ORDER BY id DESC LIMIT 1", one=True)
        prev = last["hash"] if last else ""
        ts = now(); uid = user["id"] if user else None; un = user["username"] if user else "system"
        h = _hash(ts, uid, un, action, entity, str(entity_id), detail, prev)
        db.x("INSERT INTO audit(ts,user_id,username,action,entity,entity_id,detail,prev_hash,hash) VALUES(?,?,?,?,?,?,?,?,?)", (ts, uid, un, action, entity, str(entity_id), detail, prev, h))
def verify_audit_chain():
    prev = ""
    for r in db.q("SELECT * FROM audit ORDER BY id"):
        if r["prev_hash"] != prev or _hash(r["ts"], r["user_id"], r["username"], r["action"], r["entity"], r["entity_id"], r["detail"], prev) != r["hash"]:
            return False, r["id"]
        prev = r["hash"]
    return True, None
def current_user(authorization: str = Header(default="")):
    tok = authorization.replace("Bearer ", "")
    s = db.q("SELECT * FROM sessions WHERE token=? AND expires>?", (tok, time.time()), one=True)
    if not s: raise HTTPException(401, "Not authenticated")
    u = db.q("SELECT * FROM users WHERE id=? AND active=1", (s["user_id"],), one=True)
    if not u: raise HTTPException(401, "Not authenticated")
    return u
def need(perm):
    def dep(u=Depends(current_user)):
        if u["role"] not in PERMS[perm]:
            audit(u, "permission.denied", "perm", perm, "")
            raise HTTPException(403, f"Role '{u['role']}' lacks permission '{perm}'")
        return u
    return dep
