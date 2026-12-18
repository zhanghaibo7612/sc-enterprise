# -*- coding: utf-8 -*-
"""user-service (8102)：认证、用户、成员、权限、操作日志。"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from typing import Optional
from fastapi import FastAPI, HTTPException, Depends, Header, Body
from fastapi.middleware.cors import CORSMiddleware
from shared import common as C
from shared import rbac
import ldap_client as LDAP

app = FastAPI(title="Orange user-service", version="1.1")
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
CREATE TABLE IF NOT EXISTS departments(
 id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE NOT NULL, parent_id INTEGER DEFAULT 0,
 source TEXT DEFAULT 'ldap', created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS ad_groups(
 id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE NOT NULL, dn TEXT,
 source TEXT DEFAULT 'ldap', created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS user_groups(
 user_id INTEGER NOT NULL, group_id INTEGER NOT NULL, PRIMARY KEY(user_id,group_id));
"""

# LDAP 相关列：老库平滑升级（SQLite ADD COLUMN 幂等由 try 保证）
def _migrate(c):
    cols = {r[1] for r in c.execute("PRAGMA table_info(users)").fetchall()}
    for col, ddl in [
        ("source", "TEXT NOT NULL DEFAULT 'local'"),
        ("department", "TEXT DEFAULT ''"),
        ("dn", "TEXT DEFAULT ''"),
        ("last_sync", "TEXT"),
    ]:
        if col not in cols:
            try:
                c.execute("ALTER TABLE users ADD COLUMN %s %s" % (col, ddl))
            except Exception:
                pass

def init():
    c = C.conn("user_service")
    c.executescript(SCHEMA)
    _migrate(c)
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

def _token_for(c, u, via=""):
    C.log_action(c, {"uid": u["id"], "uname": u["username"], "dname": u["display_name"]},
                 "登录系统" + ("（域账号）" if via == "ldap" else ""))
    c.commit()
    row = dict(u)
    return {"token": C.make_token(row["id"], row["username"], row["role"], row["display_name"]),
            "user": {"id":row["id"],"username":row["username"],"displayName":row["display_name"],
                     "role":row["role"],"email":row.get("email") or "",
                     "department":row.get("department") or "", "source":row.get("source") or "local",
                     "via":via}}


@app.post("/api/auth/login")
def login(data: dict = Body(...)):
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""
    c = C.conn("user_service")

    # 1) 域账号优先：去 AD 校验，成功就按账号自动建/更新本地用户并签发 JWT
    if LDAP.enabled() and username and password:
        info, err = LDAP.authenticate(username, password)
        if info:
            account = info["username"]
            u = c.execute("SELECT * FROM users WHERE username=?", (account,)).fetchone()
            if u and (u["source"] or "local") == "local":
                # 本地同名账号（如 admin）：不覆盖其角色/密码，但允许用域密码登录
                pass
            elif not u:
                role = LDAP.role_from_groups(info.get("groups"))
                c.execute("""INSERT INTO users(username,display_name,email,password_hash,role,status,
                             created_at,source,department,dn,last_sync)
                             VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                          (account, info["display_name"], info["email"], C.hash_pwd(os.urandom(16).hex()),
                           role, "active", C.now(), "ldap", info.get("department",""), info["dn"], C.now()))
                u = c.execute("SELECT * FROM users WHERE username=?", (account,)).fetchone()
            else:
                # 域用户已存在：刷新资料与角色/部门，保留本地 role 手工覆盖的余地由 sync 策略决定
                c.execute("""UPDATE users SET display_name=?,email=?,department=?,dn=?,last_sync=?,source='ldap'
                             WHERE id=?""",
                          (info["display_name"], info["email"], info.get("department",""),
                           info["dn"], C.now(), u["id"]))
                u = c.execute("SELECT * FROM users WHERE username=?", (account,)).fetchone()
            if u and u["status"] != "active":
                c.close(); raise HTTPException(403, "账号已禁用")
            return _token_for(c, u, "ldap")

    # 2) 本地兜底：域控未启用 / 域认证失败 / 本地同名账号，都走原来的本地校验
    u = c.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
    if not u or not C.verify_pwd(password, u["password_hash"]):
        c.close(); raise HTTPException(400, "账号或密码错误")
    if u["status"] != "active":
        c.close(); raise HTTPException(403, "账号已禁用")
    return _token_for(c, u, "local")

@app.get("/api/auth/me")
def me(u=Depends(user_from_token)): return u

@app.get("/api/users")
def list_users(u=Depends(user_from_token)):
    c=C.conn("user_service"); rows=c.execute("SELECT id,username,display_name,email,role,status,source,department,created_at FROM users ORDER BY id").fetchall(); c.close()
    return [dict(r) for r in rows]

@app.post("/api/users")
def add_user(data:dict=Body(...), u=Depends(rbac.require_admin)):
    name=(data.get("username") or "").strip()
    if not name: raise HTTPException(400,"用户名不能为空")
    c=C.conn("user_service")
    if c.execute("SELECT 1 FROM users WHERE username=?",(name,)).fetchone(): c.close(); raise HTTPException(400,"用户名已存在")
    c.execute("INSERT INTO users(username,display_name,email,password_hash,role,status,created_at) VALUES(?,?,?,?,?,?,?)",
              (name,data.get("displayName") or name,data.get("email",""),C.hash_pwd(data.get("password") or "123456"),
               data.get("role","editor"),"active",C.now()))
    C.log_action(c,u,"添加了成员",name); c.commit(); c.close(); return {"ok":True}

@app.put("/api/users/{uid}")
def update_user(uid:int, data:dict=Body(...), u=Depends(rbac.require_admin)):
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

@app.put("/api/users/{uid}/password")
def reset_password(uid:int, data:dict=Body(...), u=Depends(rbac.require_admin)):
    """管理员重置本地账户密码。域账号密码由域控管理，禁止在本地修改。"""
    pwd = data.get("password") or ""
    if len(pwd) < 6:
        raise HTTPException(400, "密码长度至少 6 位")
    c=C.conn("user_service")
    row=c.execute("SELECT * FROM users WHERE id=?",(uid,)).fetchone()
    if not row: c.close(); raise HTTPException(404,"成员不存在")
    if (row["source"] or "local") != "local":
        c.close(); raise HTTPException(400,"域账号密码由域控管理，不能在本地修改")
    c.execute("UPDATE users SET password_hash=? WHERE id=?",(C.hash_pwd(pwd),uid))
    C.log_action(c,u,"重置了成员密码",row["display_name"])
    c.commit(); c.close(); return {"ok":True}

@app.delete("/api/users/{uid}")
def delete_user(uid:int, u=Depends(rbac.require_admin)):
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

# ==================== LDAP 目录同步 ====================
def sync_directory():
    """从 AD 拉取用户/部门/组写回本地库。返回统计 dict。"""
    users, departments, groups = LDAP.fetch_directory()
    c = C.conn("user_service")
    stat = {"users_new":0,"users_updated":0,"departments":len(departments),"groups":len(groups),"skipped_local":0}
    try:
        # 部门
        for name in departments:
            c.execute("INSERT OR IGNORE INTO departments(name,source,created_at) VALUES(?, 'ldap', ?)",(name,C.now()))
        # 组
        for g in groups:
            c.execute("INSERT OR IGNORE INTO ad_groups(name,dn,source,created_at) VALUES(?,?, 'ldap', ?)",
                      (g["name"], g.get("dn",""), C.now()))
        # 用户（本地来源的同名账号跳过，不让域目录覆盖 admin 等）
        for uinfo in users:
            account = uinfo["username"]
            row = c.execute("SELECT id,source FROM users WHERE username=?",(account,)).fetchone()
            if row and (row["source"] or "local") == "local":
                stat["skipped_local"] += 1
                continue
            if not row:
                c.execute("""INSERT INTO users(username,display_name,email,password_hash,role,status,created_at,
                             source,department,dn,last_sync) VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                          (account, uinfo["display_name"], uinfo["email"],
                           C.hash_pwd(os.urandom(16).hex()), uinfo["role"], "active", C.now(),
                           "ldap", uinfo.get("department",""), uinfo.get("dn",""), C.now()))
                stat["users_new"] += 1
            else:
                c.execute("""UPDATE users SET display_name=?,email=?,department=?,dn=?,last_sync=?,
                             role=CASE WHEN source='ldap' THEN ? ELSE role END WHERE id=?""",
                          (uinfo["display_name"], uinfo["email"], uinfo.get("department",""),
                           uinfo.get("dn",""), C.now(), uinfo["role"], row["id"]))
                stat["users_updated"] += 1
            # 维护 用户↔组 关联（通过 member 属性里的 DN 匹配）
            uid = c.execute("SELECT id FROM users WHERE username=?",(account,)).fetchone()["id"]
            c.execute("DELETE FROM user_groups WHERE user_id=?",(uid,))
            for g in groups:
                if any(account.lower() in m or (uinfo.get("dn","").lower() in m) for m in g.get("members",[])):
                    gid = c.execute("SELECT id FROM ad_groups WHERE name=?",(g["name"],)).fetchone()
                    if gid:
                        c.execute("INSERT OR IGNORE INTO user_groups(user_id,group_id) VALUES(?,?)",(uid,gid["id"]))
        c.commit()
        return stat
    finally:
        c.close()


@app.get("/api/ldap/status")
def ldap_status(u=Depends(user_from_token)):
    """返回 LDAP 配置状态（不含密码）与最近同步统计。"""
    cfg = LDAP.config()
    c = C.conn("user_service")
    counts = {
        "ldap_users": c.execute("SELECT COUNT(*) FROM users WHERE source='ldap'").fetchone()[0],
        "departments": c.execute("SELECT COUNT(*) FROM departments").fetchone()[0],
        "ad_groups": c.execute("SELECT COUNT(*) FROM ad_groups").fetchone()[0],
        "last_sync": c.execute("SELECT MAX(last_sync) FROM users WHERE source='ldap'").fetchone()[0],
    }
    c.close()
    return {"enabled": LDAP.enabled(), "library": cfg["library"],
            "server": ("***" if cfg["bind_dn"] else "") + (cfg["server"].split("://")[-1] if cfg["server"] else "未配置"),
            "base_dn": cfg["base_dn"], "sync_minutes": cfg["sync_minutes"],
            "role_groups": {k:len(v) for k,v in cfg["role_groups"].items()}, "counts": counts}


@app.post("/api/ldap/test")
def ldap_test(u=Depends(user_from_token)):
    ok, msg = LDAP.test_connection()
    return {"ok":ok, "msg":msg}


@app.post("/api/ldap/sync")
def ldap_sync(u=Depends(rbac.require_admin)):
    if not LDAP.enabled():
        raise HTTPException(400, "LDAP 未启用或未配置完整，请检查 .env")
    try:
        stat = sync_directory()
        C.log_action(C.conn("user_service"), u, "同步了 LDAP 目录", str(stat))
        return {"ok":True, **stat}
    except Exception as e:
        raise HTTPException(500, "同步失败：%s" % e)


@app.get("/api/departments")
def departments(u=Depends(user_from_token)):
    c=C.conn("user_service")
    rows=c.execute("SELECT id,name,parent_id,source FROM departments ORDER BY name").fetchall(); c.close()
    return [dict(r) for r in rows]


@app.get("/api/ad-groups")
def ad_groups(u=Depends(user_from_token)):
    c=C.conn("user_service")
    rows=c.execute("SELECT id,name,dn FROM ad_groups ORDER BY name").fetchall(); c.close()
    return [dict(r) for r in rows]


# 启动后若有 LDAP 配置，做一次全量同步并挂上定时线程
try:
    if LDAP.enabled():
        import threading as _th
        def _boot_sync():
            try:
                s = sync_directory()
                print("[ldap] boot sync done:", s, flush=True)
            except Exception as e:
                print("[ldap] boot sync failed:", e, flush=True)
        _th.Thread(target=_boot_sync, name="ldap-boot", daemon=True).start()
        LDAP.start_scheduler(sync_directory)
except Exception as _e:
    print("[ldap] init skipped:", _e, flush=True)


@app.get("/health")
def health(): return {"service":"user-service","status":"ok"}
