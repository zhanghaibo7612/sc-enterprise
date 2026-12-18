# -*- coding: utf-8 -*-
"""API Gateway (8200)：统一入口，按前缀转发到各领域微服务。仿原站 /api 统一前缀设计。"""
import os, sys, httpx
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from fastapi import FastAPI, Request, HTTPException, Depends, Body
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from shared import config_store as CFG
from shared import rbac
from shared import common as C

app = FastAPI(title="Orange API Gateway", version="1.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

# 路由表：前缀 -> 微服务地址（仿原站按领域拆分）
ROUTES = [
    ("/api/auth",   "http://127.0.0.1:8102"),
    ("/api/users",  "http://127.0.0.1:8102"),
    ("/api/rights", "http://127.0.0.1:8102"),
    ("/api/action-logs", "http://127.0.0.1:8102"),
    ("/api/ldap",   "http://127.0.0.1:8102"),
    ("/api/departments", "http://127.0.0.1:8102"),
    ("/api/ad-groups",   "http://127.0.0.1:8102"),
    ("/api/asset-server", "http://127.0.0.1:8101"),
    ("/api/ai",     "http://127.0.0.1:8103"),
    ("/api/compliance", "http://127.0.0.1:8104"),
]
client = httpx.AsyncClient(timeout=30)

@app.get("/")
def root():
    return {"service":"orange-gateway","routes":[{"prefix":p,"target":b} for p,b in ROUTES]}

@app.get("/health")
def health(): return {"service":"gateway","status":"ok"}

# ==================== 管理员配置中心（仅 admin） ====================
@app.get("/api/admin/config/schema")
def admin_config_schema(u=Depends(rbac.require_admin)):
    return CFG.schema()

@app.get("/api/admin/config")
def admin_config_get(u=Depends(rbac.require_admin)):
    return {"values": CFG.all_values(mask=True), "groups": CFG.GROUPS}

@app.put("/api/admin/config")
def admin_config_put(data: dict = Body(...), u=Depends(rbac.require_admin)):
    group = data.get("group")
    values = data.get("values") or {}
    try:
        result = CFG.update(group, values)
    except KeyError as e:
        return JSONResponse({"detail": str(e)}, status_code=400)
    # 记一条操作日志到 user_service 库
    try:
        c = C.conn("user_service")
        C.log_action(c, u, "修改了系统配置", CFG.GROUPS.get(group, group))
        c.commit(); c.close()
    except Exception:
        pass
    return {"ok": True, "values": result}

@app.get("/api/admin/config/audit")
def admin_config_audit(limit: int = 100, u=Depends(rbac.require_admin)):
    c = C.conn("user_service")
    rows = c.execute("SELECT * FROM action_logs WHERE action LIKE '%配置%' OR action LIKE '%角色%' OR action LIKE '%成员%' ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
    c.close()
    return [dict(r) for r in rows]

@app.api_route("/{path:path}", methods=["GET","POST","PUT","DELETE","PATCH"])
async def proxy(path: str, request: Request):
    full = "/" + path
    target = None
    for prefix, base in ROUTES:
        if full.startswith(prefix):
            target = base + full
            break
    if target is None:
        return JSONResponse({"detail": f"Gateway: no route for {full}"}, status_code=404)
    try:
        body = await request.body()
        headers = {k: v for k, v in request.headers.items() if k.lower() not in ("host","content-length")}
        resp = await client.request(request.method, target, content=body, headers=headers,
                                    params=dict(request.query_params))
        return StreamingResponse(iter([resp.content]), status_code=resp.status_code,
                                 media_type=resp.headers.get("content-type","application/json"),
                                 headers=dict(resp.headers))
    except httpx.ConnectError:
        return JSONResponse({"detail":"上游服务不可用"}, status_code=503)
