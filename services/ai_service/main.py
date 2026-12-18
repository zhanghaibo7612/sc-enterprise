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

# ============ 汽车高清图外搜（汽车之家/易车/懂车帝/太平洋汽车/爱卡汽车/网上车市/有驾…） ============
_IMG_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"

# 汽车常用网站目录：(id, 展示名, 检索限定词)
AUTO_SITES = [
    ("autohome", "汽车之家", "汽车之家"),
    ("yiche", "易车", "易车"),
    ("dongchedi", "懂车帝", "懂车帝"),
    ("pcauto", "太平洋汽车", "太平洋汽车"),
    ("xcar", "爱卡汽车", "爱卡汽车"),
    ("cheshi", "网上车市", "网上车市"),
    ("yoojia", "有驾", "有驾"),
    ("sina", "新浪汽车", "新浪汽车"),
    ("sohu", "搜狐汽车", "搜狐汽车"),
    ("163", "网易汽车", "网易汽车"),
    ("qq", "腾讯汽车", "腾讯汽车"),
]
_KNOWN_SOURCES = {s[0]: s[1] for s in AUTO_SITES}
_SEARCH_SITES = ["汽车之家", "易车", "懂车帝", "太平洋汽车", "爱卡汽车", "网上车市"]

# 高清门槛：长边 ≥ 1280px 且 短边 ≥ 720px（≥720p）
HD_MAX_SIDE = 1280
HD_MIN_SIDE = 720


def _classify_host(host: str):
    """把来源站主机名归类到已知汽车网站。"""
    h = (host or "").lower()
    if "autohome" in h or "che168" in h: return "autohome"
    if "yiche" in h or "bitauto" in h: return "yiche"
    if "dongchedi" in h: return "dongchedi"
    if "pcauto" in h: return "pcauto"
    if "xcar" in h: return "xcar"
    if "cheshi" in h: return "cheshi"
    if "yoojia" in h: return "yoojia"
    for suf, sid in (("auto.sina.com.cn", "sina"), ("auto.sohu.com", "sohu"),
                     ("auto.163.com", "163"), ("auto.qq.com", "qq")):
        if h.endswith(suf): return sid
    return None


def _parse_replace_url(raw):
    """replaceUrl 是字符串化的对象列表；解析出 (原图 URL, 来源页面 URL)。"""
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except Exception:
            try: raw = json.loads(raw.replace("'", '"'))
            except Exception: raw = None
    url = page = ""
    if isinstance(raw, list):
        for it in raw:
            if not isinstance(it, dict): continue
            u = it.get("ObjURL") or it.get("ObjUrl") or ""
            p = it.get("FromURL") or it.get("FromUrl") or ""
            if u.startswith("http") and not url: url = u
            if p.startswith("http") and not page: page = p
            if url and page: break
    return url, page


def _baidu_images(word, pn=0, rn=30):
    """按关键词检索图片（返回百度图片原始条目，带 width/height/来源站点）。"""
    try:
        r = httpx.get("https://image.baidu.com/search/acjson",
                      params={"tn": "resultjson_com", "ipn": "rj", "ct": "201326592", "is": "",
                              "fp": "result", "word": word, "queryWord": word, "cl": "2", "lm": "-1",
                              "ie": "utf-8", "oe": "utf-8", "pn": pn, "rn": rn, "gsm": "1e"},
                      headers={"User-Agent": _IMG_UA, "Referer": "https://image.baidu.com/",
                               "Accept-Language": "zh-CN,zh;q=0.9"}, timeout=8)
        if r.status_code != 200: return []
        j = json.loads(r.text, strict=False)   # 百度返回偶含未转义控制字符
        return [x for x in j.get("data", []) if isinstance(x, dict) and x.get("thumbURL")]
    except Exception:
        return []


def _to_hd_item(it):
    """筛出汽车站点来源 + 高清尺寸的图片条目。"""
    sid = _classify_host(it.get("fromURLHost") or "")
    if not sid: return None
    try:
        w, h = int(it.get("width") or 0), int(it.get("height") or 0)
    except Exception:
        return None
    if max(w, h) < HD_MAX_SIDE or min(w, h) < HD_MIN_SIDE: return None
    url, page = _parse_replace_url(it.get("replaceUrl"))
    if not url: url = it.get("middleURL") or it.get("thumbURL") or ""
    title = re.sub(r"\s+", " ", (it.get("fromPageTitleEnc") or it.get("fromPageTitle") or "")).strip()
    return {"source": sid, "sourceName": _KNOWN_SOURCES.get(sid, sid),
            "host": it.get("fromURLHost") or "", "title": title[:80],
            "thumb": it.get("thumbURL") or "", "url": url,
            "mid": it.get("middleURL") or "", "page": page,
            "width": w, "height": h}


_IMG_CACHE = {}
_IMG_CACHE_LOCK = threading.Lock()
_IMG_CACHE_TTL = 600


def search_auto_hd_images(kw, limit=60):
    """并发检索多个汽车网站的高清图并按来源轮流混排；结果缓存 10 分钟。"""
    now = time.time()
    with _IMG_CACHE_LOCK:
        hit = _IMG_CACHE.get(kw)
        if hit and now - hit[0] < _IMG_CACHE_TTL:
            return hit[1]
    queries = [kw + " 汽车"] + [kw + " " + s for s in _SEARCH_SITES]
    with ThreadPoolExecutor(max_workers=len(queries)) as ex:
        chunks = list(ex.map(_baidu_images, queries))
    buckets, seen = {}, set()
    for chunk in chunks:
        for it in chunk:
            p = _to_hd_item(it)
            if not p: continue
            key = p["url"] or p["thumb"]
            if key in seen: continue
            seen.add(key)
            buckets.setdefault(p["source"], []).append(p)
    order = sorted(buckets.keys(), key=lambda s: -len(buckets[s]))
    items = []
    while len(items) < limit:
        added = False
        for s in order:
            if buckets[s]:
                items.append(buckets[s].pop(0)); added = True
                if len(items) >= limit: break
        if not added: break
    total_by_src = {}
    for it in items:
        total_by_src[it["source"]] = total_by_src.get(it["source"], 0) + 1
    for i, it in enumerate(items):
        it["id"] = i + 1
    payload = {"query": kw, "total": len(items), "items": items,
               "sources": [{"id": s, "name": _KNOWN_SOURCES.get(s, s), "count": total_by_src.get(s, 0)}
                           for s in order if total_by_src.get(s, 0) > 0],
               "hd": {"maxSide": HD_MAX_SIDE, "minSide": HD_MIN_SIDE}}
    with _IMG_CACHE_LOCK:
        if len(_IMG_CACHE) > 80: _IMG_CACHE.clear()
        _IMG_CACHE[kw] = (now, payload)
    return payload


def _is_private_host(host):
    import ipaddress
    h = (host or "").lower()
    if h in ("localhost",) or h.endswith(".local"): return True
    try:
        ip = ipaddress.ip_address(h)
        return ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved
    except ValueError:
        return False


@app.get("/api/ai/image-search")
def image_search(q: str = "", limit: int = 60, u=Depends(auth)):
    """手动输入关键词 → 在汽车常用网站检索高清图。"""
    kw = re.sub(r"\s+", " ", (q or "")).strip()
    if not kw: raise HTTPException(400, "请输入搜索关键词")
    if len(kw) > 60: kw = kw[:60]
    limit = max(8, min(int(limit or 60), 120))
    data = search_auto_hd_images(kw, limit)
    _log(u, "搜索了汽车高清图", kw)
    return data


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
