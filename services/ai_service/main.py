# -*- coding: utf-8 -*-
"""ai-service (8103)：AIGC 任务、AI 搜索、模型管理、汽车高清图检索。"""
import sys, os, re, json, time, threading
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse, quote
import httpx
from fastapi import FastAPI, HTTPException, Depends, Header, Body
from fastapi.responses import Response
from fastapi.middleware.cors import CORSMiddleware
from shared import common as C

app = FastAPI(title="Orange ai-service", version="1.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
SCHEMA="""CREATE TABLE IF NOT EXISTS aigc_tasks(id INTEGER PRIMARY KEY AUTOINCREMENT,prompt TEXT,model TEXT,style TEXT,size TEXT,status TEXT,seed INTEGER,created_by TEXT,created_at TEXT);
CREATE TABLE IF NOT EXISTS ai_models(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT,provider TEXT,status TEXT,created_at TEXT);"""

def init():
    c=C.conn("ai_service"); c.executescript(SCHEMA)
    if c.execute("SELECT COUNT(*) FROM ai_models").fetchone()[0]==0:
        for n,p in [("SDXL","Stability AI"),("FLUX","Black Forest Labs"),("MJ v6","Midjourney"),("DALL·E 3","OpenAI")]:
            c.execute("INSERT INTO ai_models(name,provider,status,created_at) VALUES(?,?,?,?)",(n,p,"active",C.now()))
    if c.execute("SELECT COUNT(*) FROM aigc_tasks").fetchone()[0]==0:
        for i,(p,m,s) in enumerate([("赛博朋克城市夜景","SDXL","赛博朋克"),("二次元角色立绘","FLUX","动漫"),("科幻飞船概念设计","SDXL","写实")]):
            c.execute("INSERT INTO aigc_tasks(prompt,model,style,size,status,seed,created_by,created_at) VALUES(?,?,?,?,?,?,?,?)",
                      (p,m,s,"1024x1024","completed",1000+i*97,"admin",C.now()))
    c.commit(); c.close()
init()

def auth(authorization=Header(None), token: str = None):
    # <img src> 无法带 Header，兼容 ?token= 传递（与 asset-service 一致）
    if not authorization and token: authorization = "Bearer " + token
    if not authorization or not authorization.startswith("Bearer "): raise HTTPException(401,"未登录")
    try: return C.decode_token(authorization.split(" ",1)[1])
    except Exception: raise HTTPException(401,"登录已失效")

def _log(user: dict, action: str, target: str = ""):
    """操作日志统一写入 user_service 库的 action_logs 表。"""
    try:
        lc = C.conn("user_service"); C.log_action(lc, user, action, target); lc.commit(); lc.close()
    except Exception:
        pass

@app.get("/api/ai/tasks")
def tasks(u=Depends(auth)):
    c=C.conn("ai_service"); rows=c.execute("SELECT * FROM aigc_tasks ORDER BY created_at DESC").fetchall(); c.close(); return [dict(r) for r in rows]

@app.post("/api/ai/generate")
def generate(data:dict=Body(...),u=Depends(auth)):
    p=(data.get("prompt") or "").strip()
    if not p: raise HTTPException(400,"请输入提示词")
    c=C.conn("ai_service")
    cur=c.execute("INSERT INTO aigc_tasks(prompt,model,style,size,status,seed,created_by,created_at) VALUES(?,?,?,?,?,?,?,?)",
        (p,data.get("model","SDXL"),data.get("style","写实"),data.get("size","1024x1024"),"completed",int(C.now().replace("-","").replace(":","").replace(" ","")[:8]),u.get("uname",""),C.now()))
    c.commit(); row=c.execute("SELECT * FROM aigc_tasks WHERE id=?",(cur.lastrowid,)).fetchone(); c.close()
    _log(u,"提交了 AIGC 生成任务",p[:30]); return dict(row)

@app.delete("/api/ai/tasks/{tid}")
def delete(tid:int,u=Depends(auth)):
    c=C.conn("ai_service"); c.execute("DELETE FROM aigc_tasks WHERE id=?",(tid,)); c.commit(); c.close(); _log(u,"删除了 AIGC 任务",str(tid)); return {"ok":True}

@app.get("/api/ai/models")
def models(u=Depends(auth)):
    c=C.conn("ai_service"); rows=c.execute("SELECT * FROM ai_models").fetchall(); c.close(); return [dict(r) for r in rows]

@app.post("/api/ai/search")
def ai_search(data:dict=Body(...),u=Depends(auth)):
    q=(data.get("query") or "").strip()
    return {"query":q,"results":[{"id":1,"name":"霓虹都市_概念图","score":0.94},{"id":3,"name":"废弃工厂_场景","score":0.87}],"backend":"mock-embedding"}

# ============ 汽车高清图外搜（站点清单由管理员后台配置，见 image_search.py） ============
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from image_search import search_auto_hd_images, list_search_sites, IMG_UA as _IMG_UA
from agent_search import agent_hd_search


def _is_private_host(host):
    import ipaddress
    h = (host or "").lower()
    if h in ("localhost",) or h.endswith(".local"): return True
    try:
        ip = ipaddress.ip_address(h)
        return ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved
    except ValueError:
        return False


@app.get("/api/ai/image-search/sites")
def image_search_sites(u=Depends(auth)):
    """后台配置的搜索站点清单（搜索框「选择网站」下拉数据）。"""
    return list_search_sites()


@app.get("/api/ai/image-search")
def image_search(q: str = "", limit: int = 60, site: str = "", u=Depends(auth)):
    """手动输入关键词 → 在汽车常用网站检索高清图；site 指定时只搜该站点。"""
    kw = re.sub(r"\s+", " ", (q or "")).strip()
    if not kw: raise HTTPException(400, "请输入搜索关键词")
    if len(kw) > 60: kw = kw[:60]
    limit = max(8, min(int(limit or 60), 120))
    data = search_auto_hd_images(kw, limit, site=site or "")
    _log(u, "搜索了汽车高清图", (kw + (" @" + site if site else ""))[:60])
    return data


@app.post("/api/ai/image-agent")
def image_agent(data: dict = Body(...), u=Depends(auth)):
    """Agent 模式：一句自然语言需求 → 自动解析关键词/站点/数量 → 返回高清图与执行步骤。"""
    goal = re.sub(r"\s+", " ", (data.get("goal") or "")).strip()
    if not goal: raise HTTPException(400, "请输入需求描述")
    if len(goal) > 200: goal = goal[:200]
    site = (data.get("site") or "").strip()
    try:
        limit = max(8, min(int(data.get("limit") or 60), 120))
    except (TypeError, ValueError):
        limit = 60
    res = agent_hd_search(goal, limit=limit, site=site)
    _log(u, "使用 Agent 模式搜索汽车高清图", (res.get("agent", {}).get("keyword") or goal)[:60])
    return res


@app.get("/api/ai/image-proxy")
def image_proxy(url: str, ref: str = "", dl: str = "", name: str = "", u=Depends(auth)):
    """原图/缩略图代理：带 Referer 取图，绕开汽车站点防盗链，供预览与下载。"""
    url = (url or "").strip()
    pr = urlparse(url)
    if pr.scheme not in ("http", "https") or not pr.hostname or _is_private_host(pr.hostname):
        raise HTTPException(400, "不支持的图片地址")
    headers = {"User-Agent": _IMG_UA, "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8"}
    if ref:
        rp = urlparse(ref)
        if rp.scheme in ("http", "https") and rp.hostname: headers["Referer"] = ref
    try:
        r = httpx.get(url, headers=headers, timeout=12, follow_redirects=True)
    except Exception as e:
        raise HTTPException(502, "图片下载失败：%s" % type(e).__name__)
    if r.status_code != 200 or not r.content:
        raise HTTPException(502, "来源站点拒绝访问（HTTP %s）" % r.status_code)
    ct = (r.headers.get("content-type") or "image/jpeg").split(";")[0].strip().lower()
    if not (ct.startswith("image/") or ct in ("application/octet-stream", "binary/octet-stream")):
        raise HTTPException(502, "返回内容不是图片")
    out = {"Cache-Control": "public, max-age=86400"}
    if dl:
        fn = re.sub(r'[\\/:*?"<>|\r\n]+', "_", (name or "car_hd.jpg")).strip()[:80] or "car_hd.jpg"
        if "." not in fn: fn += ".jpg"
        out["Content-Disposition"] = "attachment; filename*=UTF-8''" + quote(fn)
    return Response(content=r.content, media_type=ct, headers=out)


@app.get("/health")
def health(): return {"service":"ai-service","status":"ok"}
