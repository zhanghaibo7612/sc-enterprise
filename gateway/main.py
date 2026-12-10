# -*- coding: utf-8 -*-
"""API Gateway (8200)：统一入口，按前缀转发到各领域微服务。仿原站 /api 统一前缀设计。"""
import os, sys, httpx
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.middleware.cors import CORSMiddleware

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
