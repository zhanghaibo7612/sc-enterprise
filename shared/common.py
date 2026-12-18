# -*- coding: utf-8 -*-
"""各微服务共享：JWT 工具、数据库工具、服务间鉴权。"""
import os
import sqlite3
import hashlib
import secrets
from datetime import datetime, timedelta

import jwt

def _secret():
    # 配置中心优先，环境变量兜底
    try:
        from shared import config_store as CFG
        return CFG.setting("JWT_SECRET", os.getenv("JWT_SECRET", "orange-enterprise-local-secret"))
    except Exception:
        return os.getenv("JWT_SECRET", "orange-enterprise-local-secret")

ALGO = "HS256"
DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")


def db_path(service: str) -> str:
    os.makedirs(DATA_DIR, exist_ok=True)
    return os.path.join(DATA_DIR, f"{service}.db")


def conn(service: str):
    c = sqlite3.connect(db_path(service))
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    return c


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def hash_pwd(pwd: str) -> str:
    salt = secrets.token_hex(16)
    return f"{salt}${hashlib.pbkdf2_hmac('sha256', pwd.encode(), salt.encode(), 120000).hex()}"


def verify_pwd(pwd: str, stored: str) -> bool:
    try:
        salt, digest = stored.split("$", 1)
        return secrets.compare_digest(hashlib.pbkdf2_hmac('sha256', pwd.encode(), salt.encode(), 120000).hex(), digest)
    except Exception:
        return False


def make_token(user_id: int, username: str, role: str, display_name: str = "") -> str:
    return jwt.encode({"uid": user_id, "uname": username, "role": role, "dname": display_name,
                       "exp": datetime.now() + timedelta(days=7)}, _secret(), algorithm=ALGO)


def decode_token(token: str) -> dict:
    return jwt.decode(token, _secret(), algorithms=[ALGO])


def log_action(conn_obj, user: dict, action: str, target: str = ""):
    uid = user.get("uid", user.get("id", 0))
    uname = user.get("dname") or user.get("uname") or user.get("username") or user.get("display_name") or ""
    conn_obj.execute("INSERT INTO action_logs(user_id,user_name,action,target,created_at) VALUES(?,?,?,?,?)",
                     (uid, uname, action, target, now()))
