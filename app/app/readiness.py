from . import db
from .security import now
DISCLAIMER = ("A completed checklist is a RECORDED inspection only. It is not verified clinical fitness of equipment; "
              "fitness must be confirmed by qualified staff under local institutional protocols.")
def readiness_report(room_id):
    room = db.q("SELECT * FROM rooms WHERE id=?", (room_id,), one=True)
    if not room: return None
    runs = db.q("SELECT * FROM checklist_runs WHERE room_id=? AND status!='closed' ORDER BY id DESC", (room_id,))
    outstanding, completed = [], 0
    for r in runs:
        for i in db.q("SELECT * FROM checklist_items WHERE run_id=? ORDER BY idx", (r["id"],)):
            if i["done"]: completed += 1
            elif i["required"]: outstanding.append({"run_id": r["id"], "item_id": i["id"], "text": i["text"]})
    equip = db.q("SELECT * FROM equipment WHERE room_id=?", (room_id,))
    eq_issues = [e["name"] + ": " + e["status"] for e in equip if e["status"] not in ("available", "in_use")]
    low = [c for c in db.q("SELECT * FROM consumables WHERE room_id=?", (room_id,)) if c["qty"] < c["min_qty"]]
    overdue = [e["name"] for e in equip if e["next_maintenance"] and e["next_maintenance"] < now()[:10]]
    if not runs: status = "no_checklist"
    elif outstanding or eq_issues or low or overdue: status = "incomplete"
    else: status = "recorded_complete"
    return {"room": room, "status": status, "outstanding": outstanding, "completed_items": completed,
            "equipment_issues": eq_issues, "low_consumables": [f"{c['name']} ({c['qty']}/{c['min_qty']})" for c in low],
            "maintenance_overdue": overdue, "generated_at": now(), "disclaimer": DISCLAIMER}
def check_and_alert(room_id, user=None):
    rep = readiness_report(room_id)
    if not rep or rep["status"] != "incomplete": return None
    msg = (f"Room {rep['room']['name']} not ready: {len(rep['outstanding'])} checklist items, "
           f"{len(rep['equipment_issues'])} equipment issues, {len(rep['low_consumables'])} low consumables")
    ex = db.q("SELECT id FROM alerts WHERE message=? AND ack=0", (msg,), one=True)
    if ex: return ex["id"]
    return db.x("INSERT INTO alerts(ts,level,message,target_user,source) VALUES(?,?,?,?,?)", (now(), "warning", msg, rep["room"]["supervisor_id"], "readiness"))
