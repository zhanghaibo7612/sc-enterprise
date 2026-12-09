# -*- coding: utf-8 -*-
"""user-service (8102)：认证、用户、成员、权限、操作日志。"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from typing import Optional
from fastapi import FastAPI, HTTPException, Depends, Header, Body
from fastapi.middleware.cors import CORSMiddleware
from shared import common as C

app = FastAPI(title="Orange user-service", version="1.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
 id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE NOT NULL, display_name TEXT NOT NULL,
 email TEXT, password_hash TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'editor',
 status TEXT NOT NULL DEFAULT 'active', created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS action_logs(
 id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, user_name TEXT, action TEXT, target TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS role_permissions(
 id INTEGER PRIMARY KEY AUTOINCREMENT, role TEXT, permission TEXT, enabled INTEGER DEFAULT 1);
"""

def init():
    c = C.conn("user_service")
    c.executescript(SCHEMA)
    if c.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        for u, n, e, p, r in [
            ("admin","沈知远","admin@sharecreators.cn","admin123","admin"),
            ("lina","李娜","lina@sharecreators.cn","123456","editor"),
            ("chenyu","陈宇","chenyu@sharecreators.cn","123456","editor"),
            ("wangfang","王芳","wangfang@sharecreators.cn","123456","viewer"),
        ]:
            c.execute("INSERT INTO users(username,display_name,email,password_hash,role,status,created_at) VALUES(?,?,?,?,?,?,?)",
                      (u,n,e,C.hash_pwd(p),r,"active",C.now()))
    if c.execute("SELECT COUNT(*) FROM role_permissions").fetchone()[0] == 0:
        for role, perm in [("admin","all"),("editor","upload"),("editor","edit"),("editor","view"),("editor","download"),
                           ("viewer","view"),("viewer","download")]:
            c.execute("INSERT INTO role_permissions(role,permission,enabled) VALUES(?,?,1)",(role,perm))
    c.commit(); c.close()
init()

def user_from_token(authorization=Header(None)) -> dict:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "未登录")
    try:
        return C.decode_token(authorization.split(" ",1)[1])
    except Exception:
        raise HTTPException(401, "登录已失效")

@app.post("/api/auth/login")
def login(data: dict = Body(...)):
    c = C.conn("user_service")
    u = c.execute("SELECT * FROM users WHERE username=?", ((data.get("username") or "").strip(),)).fetchone()
    if not u or not C.verify_pwd(data.get("password") or "", u["password_hash"]):
        c.close(); raise HTTPException(400, "账号或密码错误")
    if u["status"] != "active":
        c.close(); raise HTTPException(403, "账号已禁用")
    C.log_action(c, {"uid": u["id"], "uname": u["username"], "dname": u["display_name"]}, "登录系统")
    c.commit(); c.close()
    return {"token": C.make_token(u["id"], u["username"], u["role"], u["display_name"]),
            "user": {"id":u["id"],"username":u["username"],"displayName":u["display_name"],
                     "role":u["role"],"email":u["email"]}}

@app.get("/api/auth/me")
def me(u=Depends(user_from_token)): return u

@app.get("/api/users")
def list_users(u=Depends(user_from_token)):
    c=C.conn("user_service"); rows=c.execute("SELECT id,username,display_name,email,role,status,created_at FROM users ORDER BY id").fetchall(); c.close()
    return [dict(r) for r in rows]

@app.post("/api/users")
def add_user(data:dict=Body(...), u=Depends(user_from_token)):
    name=(data.get("username") or "").strip()
    if not name: raise HTTPException(400,"用户名不能为空")
    c=C.conn("user_service")
    if c.execute("SELECT 1 FROM users WHERE username=?",(name,)).fetchone(): c.close(); raise HTTPException(400,"用户名已存在")
    c.execute("INSERT INTO users(username,display_name,email,password_hash,role,status,created_at) VALUES(?,?,?,?,?,?,?)",
              (name,data.get("displayName") or name,data.get("email",""),C.hash_pwd(data.get("password") or "123456"),
               data.get("role","editor"),"active",C.now()))
    C.log_action(c,u,"添加了成员",name); c.commit(); c.close(); return {"ok":True}

@app.put("/api/users/{uid}")
def update_user(uid:int, data:dict=Body(...), u=Depends(user_from_token)):
    c=C.conn("user_service")
    row=c.execute("SELECT * FROM users WHERE id=?",(uid,)).fetchone()
    if not row: c.close(); raise HTTPException(404,"成员不存在")
    c.execute("UPDATE users SET display_name=?,email=?,role=?,status=? WHERE id=?",
              (data.get("displayName",row["display_name"]),data.get("email",row["email"]),
               data.get("role",row["role"]),data.get("status",row["status"]),uid))
    if data.get("role") and data.get("role") != row["role"]:
        C.log_action(c,u,"调整了角色",f'{row["display_name"]} → {data["role"]}')
    elif data.get("status") and data.get("status") != row["status"]:
        C.log_action(c,u,"启用了成员" if data["status"]=="active" else "禁用了成员",row["display_name"])
    else:
        C.log_action(c,u,"更新了成员资料",data.get("displayName",row["display_name"]))
    c.commit(); c.close(); return {"ok":True}

@app.delete("/api/users/{uid}")
def delete_user(uid:int, u=Depends(user_from_token)):
    c=C.conn("user_service")
    row=c.execute("SELECT * FROM users WHERE id=?",(uid,)).fetchone()
    if not row: c.close(); raise HTTPException(404,"成员不存在")
    c.execute("DELETE FROM users WHERE id=?",(uid,))
    C.log_action(c,u,"删除了成员",row["display_name"])
    c.commit(); c.close(); return {"ok":True}

@app.get("/api/rights/permissions")
def permissions(u=Depends(user_from_token)):
    c=C.conn("user_service"); rows=c.execute("SELECT * FROM role_permissions").fetchall(); c.close()
    return [dict(r) for r in rows]

@app.get("/api/action-logs")
def action_logs(limit:int=200, u=Depends(user_from_token)):
    c=C.conn("user_service"); rows=c.execute("SELECT * FROM action_logs ORDER BY created_at DESC LIMIT ?",(limit,)).fetchall(); c.close()
    return [dict(r) for r in rows]

@app.post("/api/action-logs")
def add_log(data:dict=Body(...), u=Depends(user_from_token)):
    c=C.conn("user_service")
    C.log_action(c,u,data.get("action",""),data.get("target","")); c.commit(); c.close(); return {"ok":True}

@app.get("/health")
def health(): return {"service":"user-service","status":"ok"}
