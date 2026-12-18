# -*- coding: utf-8 -*-
"""基于 JWT role 声明的权限依赖，供各微服务复用。

JWT 载荷由 shared.common.make_token 签发，含 uid/uname/role/dname。
require_admin 在解码后校验 role=='admin'，普通用户调用返回 403。
"""
from fastapi import Header, HTTPException
from shared import common as C


def current_user(authorization: str = Header(None)) -> dict:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "未登录")
    try:
        return C.decode_token(authorization.split(" ", 1)[1])
    except Exception:
        raise HTTPException(401, "登录已失效")


def require_admin(authorization: str = Header(None)) -> dict:
    user = current_user(authorization)
    if user.get("role") != "admin":
        raise HTTPException(403, "需要管理员权限")
    return user
