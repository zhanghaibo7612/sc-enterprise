# -*- coding: utf-8 -*-
"""compliance-service (8104)：合规规则、检查引擎、敏感清单。"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from fastapi import FastAPI, HTTPException, Depends, Header, Body
from fastapi.middleware.cors import CORSMiddleware
from shared import common as C
from shared import rbac

app = FastAPI(title="Orange compliance-service", version="1.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
SCHEMA="""CREATE TABLE IF NOT EXISTS compliance_rules(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT,category TEXT,severity TEXT,keywords TEXT,enabled INTEGER,description TEXT,created_at TEXT);
CREATE TABLE IF NOT EXISTS compliance_checks(id INTEGER PRIMARY KEY AUTOINCREMENT,asset_id INTEGER,asset_name TEXT,rule_id INTEGER,rule_name TEXT,result TEXT,detail TEXT,checked_at TEXT);"""

def init():
    c=C.conn("compliance_service"); c.executescript(SCHEMA)
    if c.execute("SELECT COUNT(*) FROM compliance_rules").fetchone()[0]==0:
        for n,cat,sev,kw in [("暴力血腥检测","敏感内容","high","暴力,血腥"),("版权合规校验","版权合规","high","未授权,盗版"),
                             ("裸露隐私检测","敏感内容","high","裸露,隐私"),("分辨率规范","技术规范","medium","低分辨率"),
                            ("品牌标识一致性","品牌规范","low","旧LOGO")]:
            c.execute("INSERT INTO compliance_rules(name,category,severity,keywords,enabled,description,created_at) VALUES(?,?,?,?,1,?,?)",(n,cat,sev,kw,"",C.now()))
    c.commit(); c.close()
init()

def auth(authorization=Header(None)):
    if not authorization or not authorization.startswith("Bearer "): raise HTTPException(401,"未登录")
    try: return C.decode_token(authorization.split(" ",1)[1])
    except Exception: raise HTTPException(401,"登录已失效")

def _log(user: dict, action: str, target: str = ""):
    """操作日志统一写入 user_service 库的 action_logs 表。"""
    try:
        lc = C.conn("user_service"); C.log_action(lc, user, action, target); lc.commit(); lc.close()
    except Exception:
        pass

@app.get("/api/compliance/rules")
def rules(u=Depends(auth)):
    c=C.conn("compliance_service"); rows=c.execute("SELECT * FROM compliance_rules ORDER BY id").fetchall(); c.close(); return [dict(r) for r in rows]

@app.post("/api/compliance/rules")
def add_rule(data:dict=Body(...),u=Depends(rbac.require_admin)):
    c=C.conn("compliance_service")
    cur=c.execute("INSERT INTO compliance_rules(name,category,severity,keywords,enabled,description,created_at) VALUES(?,?,?,?,1,?,?)",
        (data.get("name"),data.get("category","敏感内容"),data.get("severity","high"),data.get("keywords",""),data.get("description",""),C.now()))
    c.commit(); row=c.execute("SELECT * FROM compliance_rules WHERE id=?",(cur.lastrowid,)).fetchone(); c.close()
    _log(u,"新增了合规规则",data.get("name","")); return dict(row)

@app.put("/api/compliance/rules/{rid}")
def toggle(rid:int,data:dict=Body(...),u=Depends(rbac.require_admin)):
    c=C.conn("compliance_service"); c.execute("UPDATE compliance_rules SET enabled=? WHERE id=?",(1 if data.get("enabled") else 0,rid)); c.commit(); c.close(); return {"ok":True}

@app.delete("/api/compliance/rules/{rid}")
def delete_rule(rid:int,u=Depends(rbac.require_admin)):
    c=C.conn("compliance_service"); c.execute("DELETE FROM compliance_rules WHERE id=?",(rid,)); c.commit(); c.close(); return {"ok":True}

@app.get("/api/compliance/checks")
def checks(u=Depends(auth)):
    c=C.conn("compliance_service"); rows=c.execute("SELECT * FROM compliance_checks ORDER BY checked_at DESC LIMIT 100").fetchall(); c.close(); return [dict(r) for r in rows]

@app.post("/api/compliance/check")
def run_check(data:dict=Body(...),u=Depends(auth)):
    # 跨服务调用 asset-service 获取素材（演示：直接读取共享数据目录里的 asset_service 库）
    import sqlite3, json
    ac=C.conn("asset_service"); assets=ac.execute("SELECT id,name,tags,file_type FROM assets").fetchall(); ac.close()
    c=C.conn("compliance_service"); rules=c.execute("SELECT * FROM compliance_rules WHERE enabled=1").fetchall()
    c.execute("DELETE FROM compliance_checks"); warns=0; total=0
    for a in assets:
        text=(a["name"]+" "+a["tags"]).lower()
        for r in rules:
            hit=any(k.strip() and k.strip().lower() in text for k in (r["keywords"] or "").split(","))
            demo=(r["category"]=="技术规范" and a["file_type"] in ("video","audio"))
            w=hit or demo; warns+=1 if w else 0; total+=1
            c.execute("INSERT INTO compliance_checks(asset_id,asset_name,rule_id,rule_name,result,detail,checked_at) VALUES(?,?,?,?,?,?,?)",
                      (a["id"],a["name"],r["id"],r["name"],"warn" if w else "pass","" if not w else "检测到风险",C.now()))
    c.commit(); c.close(); return {"ok":True,"count":total,"warnings":warns}

@app.get("/health")
def health(): return {"service":"compliance-service","status":"ok"}
