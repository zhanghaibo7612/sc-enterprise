# -*- coding: utf-8 -*-
"""asset-service (8101)：素材、文件夹、元数据、分享，使用对象存储抽象层。"""
import sys, os, json, uuid, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from typing import Optional
from fastapi import FastAPI, HTTPException, Depends, Header, Body, UploadFile, File, Query
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.middleware.cors import CORSMiddleware
from shared import common as C
from shared import config_store as CFG
from shared.storage import get_storage, LOCAL_ROOT

app = FastAPI(title="Orange asset-service", version="1.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"],
                   expose_headers=["X-Mesh-Format","X-Mesh-Tol","X-Mesh-Cache","X-Triangles"])
storage = get_storage()

SCHEMA = """
CREATE TABLE IF NOT EXISTS folders(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT,parent_id INTEGER DEFAULT 0,color TEXT,created_at TEXT);
CREATE TABLE IF NOT EXISTS assets(
 id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT,folder_id INTEGER DEFAULT 0,object_key TEXT NOT NULL,
 file_type TEXT,size INTEGER,tags TEXT DEFAULT '[]',uploader TEXT,description TEXT DEFAULT '',created_at TEXT);
CREATE TABLE IF NOT EXISTS metadata_schemas(
 id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT,field_key TEXT,field_type TEXT,required INTEGER DEFAULT 0,options TEXT DEFAULT '[]',enabled INTEGER DEFAULT 1,created_at TEXT);
CREATE TABLE IF NOT EXISTS shares(
 id INTEGER PRIMARY KEY AUTOINCREMENT,asset_id INTEGER,code TEXT,permission TEXT,expires_at TEXT,password TEXT,views INTEGER DEFAULT 0,status TEXT,created_by TEXT,created_at TEXT);
"""

def init():
    c=C.conn("asset_service"); c.executescript(SCHEMA)
    if c.execute("SELECT COUNT(*) FROM folders").fetchone()[0]==0:
        for n,col in [("概念设计","#6366F1"),("角色资产","#EC4899"),("场景渲染","#14B8A6"),("UI 素材","#F59E0B"),("视频片段","#8B5CF6"),("声音素材","#3B82F6")]:
            c.execute("INSERT INTO folders(name,parent_id,color,created_at) VALUES(?,0,?,?)",(n,col,C.now()))
    if c.execute("SELECT COUNT(*) FROM assets").fetchone()[0]==0:
        # 用存储抽象层生成演示缩略图对象
        for i,(name,ft,tags) in enumerate([
            ("霓虹都市_概念图","image",["概念","赛博朋克"]),("机械臂_设定稿","image",["角色","机械"]),
            ("废弃工厂_场景","image",["场景","写实"]),("HUD界面_组件","image",["UI","科技"]),
            ("角色三视图","image",["角色","三视图"]),("晨雾森林","image",["场景","自然"]),
            ("宣传片_粗剪","video",["视频","宣传"]),("环境音_城市","audio",["音频","环境音"])],1):
            key = ""
            if ft=="image":
                svg=f'<svg xmlns="http://www.w3.org/2000/svg" width="800" height="600"><defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#{["1b2a4a","3a1c71","232526","1d2b64","42275a","134e5e"][i-1]}"/><stop offset="1" stop-color="#5ac2f0"/></linearGradient></defs><rect width="800" height="600" fill="url(#g)"/><circle cx="520" cy="220" r="160" fill="#fff" opacity=".16"/><text x="40" y="550" font-size="32" fill="#fff" font-family="sans-serif">{name}</text></svg>'
                r=storage.put(svg.encode(),".svg"); key=r["key"]
            else:
                r=storage.put(b"demo-media-placeholder", ".mp4" if ft=="video" else ".wav"); key=r["key"]
            c.execute("INSERT INTO assets(name,folder_id,object_key,file_type,size,tags,uploader,description,created_at) VALUES(?,?,?,?,?,?,?,?,?)",
                      (name,(i-1)%6+1,key,ft,r["size"],json.dumps(tags,ensure_ascii=False),"沈知远","演示素材",C.now()))
    if c.execute("SELECT COUNT(*) FROM metadata_schemas").fetchone()[0]==0:
        for n,k,t,req,opt in [("项目名称","project_name","text",1,"[]"),("应用平台","platform","select",1,'["PC","移动端","主机"]'),("素材等级","asset_level","select",0,'["S","A","B"]'),("版权归属","copyright","text",0,"[]")]:
            c.execute("INSERT INTO metadata_schemas(name,field_key,field_type,required,options,enabled,created_at) VALUES(?,?,?,?,?,1,?)",(n,k,t,req,opt,C.now()))
    if c.execute("SELECT COUNT(*) FROM shares").fetchone()[0]==0:
        for aid,perm,views,by in [(1,"view",23,"沈知远"),(2,"download",8,"沈知远"),(3,"edit",15,"李娜")]:
            c.execute("INSERT INTO shares(asset_id,code,permission,expires_at,password,status,created_by,created_at) VALUES(?,?,?,?,?,?,?,?)",
                      (aid,f"SC-{uuid.uuid4().hex[:8].upper()}",perm,"2026-12-31 23:59:59","","active",by,C.now()))
    c.commit(); c.close()
init()

def auth(authorization=Header(None), token: str = None):
    # 图片 <img src> 无法带 Header，兼容 ?token= 传递（仿预签名 URL 思路）
    auth = authorization or (f"Bearer {token}" if token else None)
    if not auth or not auth.startswith("Bearer "): raise HTTPException(401,"未登录")
    try: return C.decode_token(auth.split(" ",1)[1])
    except Exception: raise HTTPException(401,"登录已失效")

def _log(user: dict, action: str, target: str = ""):
    """操作日志统一写入 user_service 库的 action_logs 表。"""
    try:
        lc = C.conn("user_service"); C.log_action(lc, user, action, target); lc.commit(); lc.close()
    except Exception:
        pass

@app.get("/api/asset-server/folders")
def folders(u=Depends(auth)):
    c=C.conn("asset_service"); rows=c.execute("SELECT * FROM folders ORDER BY id").fetchall(); c.close(); return [dict(r) for r in rows]

@app.post("/api/asset-server/folders")
def add_folder(data:dict=Body(...),u=Depends(auth)):
    c=C.conn("asset_service"); c.execute("INSERT INTO folders(name,parent_id,color,created_at) VALUES(?,?,?,?)",(data.get("name"),0,data.get("color","#6366F1"),C.now())); c.commit(); c.close(); return {"ok":True}

@app.get("/api/asset-server/asset/list")
def assets(folder_id:Optional[int]=None,search:str="",u=Depends(auth)):
    c=C.conn("asset_service")
    sql="SELECT * FROM assets WHERE 1=1"; p=[]
    if folder_id is not None: sql+=" AND folder_id=?"; p.append(folder_id)
    if search: sql+=" AND name LIKE ?"; p.append(f"%{search}%")
    rows=c.execute(sql+" ORDER BY created_at DESC",p).fetchall(); c.close()
    out=[]
    for r in rows:
        d=dict(r); d["tags"]=json.loads(d["tags"] or "[]"); out.append(d)
    return out

@app.post("/api/asset-server/asset/upload")
async def upload(files:list[UploadFile]=File(...),folder_id:int=0,u=Depends(auth)):
    c=C.conn("asset_service"); n=0
    for f in files:
        data=await f.read(); ext=os.path.splitext(f.filename or "")[1].lower()
        r=storage.put(data,ext)
        low=ext.lstrip(".")
        ft="image" if low in ("png","jpg","jpeg","gif","webp","svg") else ("video" if low in ("mp4","mov","webm") else ("audio" if low in ("mp3","wav") else ("document" if low in ("pdf","doc","docx","txt") else "other")))
        if low in ("stl","obj","gltf","glb","ply","fbx","wire"): ft="model"
        if low in ("catpart","catproduct","catshape","prt"): ft="catpart"
        c.execute("INSERT INTO assets(name,folder_id,object_key,file_type,size,tags,uploader,description,created_at) VALUES(?,?,?,?,?,?,?,?,?)",
                  (os.path.splitext(f.filename or "untitled")[0],folder_id,r["key"],ft,r["size"],"[]",u.get("dname") or u.get("uname",""),"",C.now())); n+=1
    c.commit(); c.close(); _log(u,"上传了素材",f.filename or "untitled"); return {"ok":True,"count":n,"backend":type(storage).__name__}

@app.get("/api/asset-server/asset/file")
def asset_file(key:str,u=Depends(auth)):
    try: path=storage.get_path(key)
    except RuntimeError: return JSONResponse({"error":"use presign_download for MinIO"},status_code=400)
    if not os.path.exists(path): raise HTTPException(404,"对象不存在")
    return FileResponse(path)

@app.post("/api/asset-server/asset/getPreSignUrl")
def presign(data:dict=Body(...),u=Depends(auth)):
    key=data.get("key","")
    return {"upload":storage.presign_upload(key),"download":storage.presign_download(key),"backend":type(storage).__name__}

# ---------- 素材卡片缩略图（快，只读缓存/本地转换，不触发 eDrawings 慢渲染） ----------
@app.post("/api/asset-server/asset/{aid}/thumbnail/render")
def save_render_thumbnail(aid:int, data:dict=Body(...), u=Depends(auth)):
    """接收前端 WebGL 渲染出的 PNG(dataURL)，作为该素材的真实模型缩略图存盘。

    参考站点的做法：上传时用 Alias 离线渲染一张 760x512 图存 OSS，列表直接读 URL。
    我们这里由浏览器 three.js 渲染 CVM1 网格后回传，效果一致。
    """
    c=C.conn("asset_service"); row=c.execute("SELECT * FROM assets WHERE id=?",(aid,)).fetchone(); c.close()
    if not row: raise HTTPException(404,"素材不存在")
    import base64
    url=data.get("png") or ""
    if not url.startswith("data:image/"):
        raise HTTPException(400,"不是有效的 PNG dataURL")
    try:
        raw=base64.b64decode(url.split(",",1)[1])
        if not raw.startswith(b"\x89PNG"):
            raise HTTPException(400,"图片数据不是 PNG")
        import thumbnail as TH
        os.makedirs(TH.THUMB_DIR, exist_ok=True)
        safe=(row["object_key"] or str(aid)).replace("/","_").replace("\\","_")
        out=os.path.abspath(os.path.join(TH.THUMB_DIR, safe+".render.png"))
        tmp=out+".tmp"
        with open(tmp,"wb") as f: f.write(raw)
        os.replace(tmp,out)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500,"保存缩略图失败：%s"%e)
    _log(u,"生成了模型渲染缩略图",row["name"])
    return {"ok":True,"size":len(raw)}


@app.get("/api/asset-server/asset/{aid}/thumbnail")
def asset_thumbnail(aid:int,u=Depends(auth)):
    c=C.conn("asset_service"); row=c.execute("SELECT * FROM assets WHERE id=?",(aid,)).fetchone(); c.close()
    if not row: raise HTTPException(404,"素材不存在")
    try: src=storage.get_path(row["object_key"])
    except RuntimeError: src=None   # MinIO：没有本地路径，仍返回类型图标
    try:
        import thumbnail as TH
        p=TH.make_thumbnail(src,row["object_key"],row["file_type"] or "",row["name"] or "")
    except Exception:
        p=None
    if not p or not os.path.exists(p): return Response(status_code=204)
    return FileResponse(p,media_type="image/png",headers={
        "Cache-Control":"no-cache",
        "X-Render":"1" if p.endswith(".render.png") else "0"})

# ---------- eDrawings 本地渲染接入（CATPart / CATProduct / WIRE 等专有格式） ----------
SNAP_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "data", "snapshots")
_SNAP_LOCKS = {}

@app.get("/api/asset-server/asset/{aid}/snapshot")
def asset_snapshot(aid:int, refresh:int=0, engine:str="", u=Depends(auth)):
    """渲染真实几何快照（PNG，带磁盘缓存）。

    engine=vred：用本机 VRED 直接读 Alias WIRE 的原生 NURBS 曲面渲染——
      车身连续无缝，从根本上避免 AlToObj 三角化造成的开放壳/散架。
      默认（engine 空）：走 eDrawings（CATPart 等）。
    """
    c=C.conn("asset_service"); row=c.execute("SELECT * FROM assets WHERE id=?",(aid,)).fetchone(); c.close()
    if not row: raise HTTPException(404,"素材不存在")
    try: src=storage.get_path(row["object_key"])
    except RuntimeError: raise HTTPException(400,"仅本地存储支持真实几何渲染")
    if not os.path.exists(src): raise HTTPException(404,"源文件不存在")

    # 临时补扩展名（对象键可能已带扩展名）
    ext=os.path.splitext(row["name"] or "")[1]
    if ext and not src.lower().endswith(ext.lower()):
        link=os.path.join(os.path.dirname(src), os.path.splitext(os.path.basename(src))[0]+ext)
        if not os.path.exists(link):
            try: os.link(src, link)
            except Exception:
                import shutil; shutil.copyfile(src, link)
        src=link

    os.makedirs(SNAP_DIR, exist_ok=True)
    base=os.path.abspath(os.path.join(SNAP_DIR, row["object_key"].replace("/","_").replace("\\","_")))
    use_vred = engine.lower()=="vred"
    out = base + ".vred.png" if use_vred else base + ".png"
    if os.path.exists(out) and not refresh:
        return FileResponse(out, media_type="image/png", headers={"X-Cache":"hit"})

    import time as _t, threading as _th
    key=out
    _SNAP_LOCKS.setdefault(key, _th.Lock())
    with _SNAP_LOCKS[key]:
        if os.path.exists(out) and not refresh:
            return FileResponse(out, media_type="image/png", headers={"X-Cache":"hit"})
        try:
            if use_vred:
                import vred_bridge as VR
                VR.render_wire(src, out, timeout=300)
            else:
                import edrawings_bridge as EDW
                EDW.capture(src, out, timeout=240)
        except Exception as e:
            hint = "请确认本机 VRED Pro 可正常启动且已授权" if use_vred else "请确认本机 eDrawings 可正常启动，且已加入杀毒软件信任区"
            return JSONResponse({"error":str(e),"hint":hint},status_code=503)
    _log(u,"生成了真实渲染快照" + ("（VRED 原生）" if use_vred else ""),row["name"])
    return FileResponse(out, media_type="image/png", headers={"X-Cache":"miss"})

# ---------- CAD 真实网格（CATPart/WIRE 等 -> STL，供前端 three.js 实时渲染） ----------
MESH_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "data", "meshes")
_MESH_JOBS = {}          # aid -> {"status","tri","msg","ts"}
_MESH_LOCKS = {}         # out_path -> Lock

# Alias NURBS -> IGES (not STL) for the browser's OCCT WebAssembly importer.
IGES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "data", "iges")
_IGES_JOBS = {}
_IGES_LOCKS = {}


def _iges_out_path(row):
    key=(row["object_key"] or str(row["id"])).replace("/","_").replace("\\","_")
    return os.path.abspath(os.path.join(IGES_DIR,key+".igs"))


def _iges_convert_worker(aid, src, out):
    import alias_iges_bridge as AIG
    job=_IGES_JOBS.setdefault(aid,{})
    try:
        AIG.convert(src,out,timeout=900)
        job.update(status="ready",msg="曲面 IGES 已就绪",ts=time.time())
    except Exception as e:
        job.update(status="failed",msg=str(e),ts=time.time())


@app.get("/api/asset-server/asset/{aid}/iges")
def asset_alias_iges(aid:int, refresh:int=0, u=Depends(auth)):
    """Return Alias trimmed NURBS surfaces as IGES for client-side OCCT tessellation."""
    c=C.conn("asset_service"); row=c.execute("SELECT * FROM assets WHERE id=?",(aid,)).fetchone(); c.close()
    if not row: raise HTTPException(404,"素材不存在")
    ext=os.path.splitext(row["name"] or "")[1].lower() or os.path.splitext(row["object_key"] or "")[1].lower()
    if ext not in (".wire",".als"):
        raise HTTPException(400,"仅 Alias WIRE 支持曲面转换")
    try: src=storage.get_path(row["object_key"])
    except RuntimeError: raise HTTPException(400,"Alias 曲面导出目前要求本地存储")
    if not os.path.isfile(src): raise HTTPException(404,"WIRE 源文件不存在")
    os.makedirs(IGES_DIR,exist_ok=True)
    out=_iges_out_path(row)
    if refresh:
        _IGES_JOBS.pop(aid,None)
        try: os.remove(out)
        except OSError: pass
    if os.path.isfile(out) and os.path.getmtime(out)>=os.path.getmtime(src):
        return FileResponse(out,media_type="application/octet-stream",filename=os.path.basename(out),headers={"X-CAD-Format":"iges","X-CAD-Source":"alias-nurbs"})
    job=_IGES_JOBS.get(aid)
    if job and job.get("status")=="ready" and not os.path.isfile(out): job=None
    if job and job.get("status")=="failed" and time.time()-job.get("ts",0)>30: job=None
    if not job:
        import threading
        lock=_IGES_LOCKS.setdefault(out,threading.Lock())
        _IGES_JOBS[aid]={"status":"converting","msg":"Alias 正在导出修剪 NURBS 曲面…","ts":time.time()}
        def run():
            with lock: _iges_convert_worker(aid,src,out)
        threading.Thread(target=run,daemon=True).start()
        _log(u,"启动 Alias NURBS → IGES",row["name"])
    elif job.get("status")=="failed":
        return JSONResponse({"status":"failed","msg":job.get("msg","曲面导出失败")},status_code=503)
    return JSONResponse({"status":"converting","msg":_IGES_JOBS.get(aid,{}).get("msg","Alias 曲面导出中…")},status_code=202)


# Alias's own tessellator + the existing mesh cleaner produce the browser CVM1
# directly. Unlike the legacy mesh route, this path never creates an STL file.
ALIAS_CVM_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "data", "alias_meshes")
_ALIAS_CVM_JOBS = {}
_ALIAS_CVM_LOCKS = {}


def _alias_cvm_convert_worker(aid, src, out, tol):
    import subprocess
    import sys
    bridge=os.path.join(os.path.dirname(os.path.abspath(__file__)), "cad_mesh_bridge.py")
    try:
        proc=subprocess.run([sys.executable,bridge,"--worker-alias-cvm",src,out],
            capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=1200,
            env=dict(os.environ,ALIAS_WEB_TOL=str(tol)))
        if proc.returncode!=0 or not os.path.isfile(out) or os.path.getsize(out)<32:
            detail=(proc.stderr or proc.stdout or "Alias 网格预处理失败")[-1600:]
            raise RuntimeError(detail)
        _ALIAS_CVM_JOBS.setdefault(aid,{}).update(status="ready",msg="Alias 网页曲面网格已就绪",ts=time.time())
    except Exception as e:
        _ALIAS_CVM_JOBS.setdefault(aid,{}).update(status="failed",msg=str(e),ts=time.time())


@app.get("/api/asset-server/asset/{aid}/alias-mesh")
def asset_alias_cvm(aid:int, refresh:int=0, u=Depends(auth)):
    """Return cleaned Alias-native tessellation in CVM1; this route never writes STL."""
    c=C.conn("asset_service"); row=c.execute("SELECT * FROM assets WHERE id=?",(aid,)).fetchone(); c.close()
    if not row: raise HTTPException(404,"素材不存在")
    ext=os.path.splitext(row["name"] or "")[1].lower() or os.path.splitext(row["object_key"] or "")[1].lower()
    if ext not in (".wire",".als"): raise HTTPException(400,"仅 Alias WIRE 支持原生曲面预览")
    try: src=storage.get_path(row["object_key"])
    except RuntimeError: raise HTTPException(400,"Alias 曲面预览目前要求本地存储")
    if not os.path.isfile(src): raise HTTPException(404,"WIRE 源文件不存在")
    try: tol=max(0.01,min(1.0,float(CFG.setting("ALIAS_WEB_TOL","0.1"))))
    except ValueError: tol=0.1
    os.makedirs(ALIAS_CVM_DIR,exist_ok=True)
    key=(row["object_key"] or str(aid)).replace("/","_").replace("\\","_")
    out=os.path.abspath(os.path.join(ALIAS_CVM_DIR,key+".tol%s.cvm"%str(tol).replace(".","_")))
    if refresh:
        _ALIAS_CVM_JOBS.pop(aid,None)
        try: os.remove(out)
        except OSError: pass
    headers={"X-CAD-Format":"cvm1","X-CAD-Source":"alias-native","X-Mesh-Tol":str(tol)}
    import cad_mesh_prep as MP
    if (os.path.isfile(out) and os.path.getmtime(out)>=os.path.getmtime(src)
            and MP.cvm1_version(out)==MP.FORMAT_VERSION):
        return FileResponse(out,media_type="application/octet-stream",filename=os.path.basename(out),headers=headers)
    job=_ALIAS_CVM_JOBS.get(aid)
    if job and job.get("status")=="ready" and not os.path.isfile(out): job=None
    # 失败后不再自动重试：前端每 2.5s 轮询，旧逻辑 30s 后清空 job 会再启动一个
    # 转换线程，反复失败留下上百个 .tmp 并把网关拖垮。只有显式 refresh=1 才重试。
    if job and job.get("status")=="failed":
        return JSONResponse({"status":"failed","msg":job.get("msg","Alias 网格预处理失败")},status_code=503)
    if not job:
        import threading, glob
        # 清理上次失败遗留的临时文件，避免堆积
        for stale in glob.glob(out + ".*.tmp"):
            try: os.remove(stale)
            except OSError: pass
        lock=_ALIAS_CVM_LOCKS.setdefault(out,threading.Lock())
        _ALIAS_CVM_JOBS[aid]={"status":"converting","msg":"Alias 正在以原生细分生成网页网格…","ts":time.time()}
        def run():
            with lock: _alias_cvm_convert_worker(aid,src,out,tol)
        threading.Thread(target=run,daemon=True).start()
        _log(u,"启动 Alias 原生曲面网页渲染",row["name"])
    return JSONResponse({"status":"converting","msg":_ALIAS_CVM_JOBS.get(aid,{}).get("msg","Alias 网页曲面网格生成中…")},status_code=202)


def _mesh_out_path(row):
    key = (row["object_key"] or "").replace("/", "_").replace("\\", "_")
    return os.path.abspath(os.path.join(MESH_DIR, key + ".stl"))


def _prep_out_path(row):
    """CVM1 预处理产物（索引几何 + 平滑法线 + 硬边）。"""
    key = (row["object_key"] or "").replace("/", "_").replace("\\", "_")
    return os.path.abspath(os.path.join(MESH_DIR, key + ".mesh.bin"))


_PREP_LOCKS = {}


def _ensure_prepared(row, stl_out):
    """确保 CVM1 预处理存在、比 STL 新、且是当前格式版本；同步执行（67 万面约 2 秒）。"""
    import threading
    import cad_mesh_prep as MP
    out = _prep_out_path(row)
    lock = _PREP_LOCKS.setdefault(out, threading.Lock())
    with lock:
        if (os.path.exists(out) and os.path.getmtime(out) >= os.path.getmtime(stl_out)
                and MP.cvm1_version(out) == MP.FORMAT_VERSION):
            return out
        MP.prep_file(stl_out, out)
        return out


def _purge_mesh_caches(row, stl_out):
    """精度设置变化或缓存损坏时，连同分件/预处理产物一起清掉。"""
    js, bn = _parts_paths(row)
    for p in (stl_out, stl_out + ".srcinfo", stl_out + ".fac.grp", bn, js, _prep_out_path(row)):
        try:
            if os.path.exists(p):
                os.remove(p)
        except Exception:
            pass
    _clean_parts_junk(row)


def _mesh_tol(stl_out):
    """读 srcinfo 第二行（实际使用的容差 mm）；没有则返回 0 表示不适用。"""
    try:
        with open(stl_out + ".srcinfo", "r", encoding="utf-8") as f:
            f.readline(); return float(f.readline().strip() or 0)
    except Exception:
        return 0.0


def _mesh_response(row, stl_out):
    """优先返回 CVM1（前端零解析、法线保硬边）；生成失败则退回 STL。"""
    tol = _mesh_tol(stl_out)
    hdr = {"X-Mesh-Tol": ("%.4f" % tol) if tol > 0 else ""}
    try:
        prep = _ensure_prepared(row, stl_out)
        return FileResponse(prep, media_type="application/octet-stream",
                            headers={"X-Mesh-Format": "cvm1", "X-Mesh-Cache": "hit", **hdr})
    except Exception as e:
        import cad_mesh_bridge as MB
        n = MB.stl_triangle_count(stl_out)
        # HTTP header 只能是 latin-1；中文异常（如「拒绝访问」）直接塞进去会让
        # Starlette 抛 UnicodeEncodeError，把本该退回 STL 的请求变成 500。
        err = str(e)[:120].encode("ascii", "replace").decode("ascii")
        return FileResponse(stl_out, media_type="model/stl",
                            headers={"X-Mesh-Format": "stl", "X-Mesh-Cache": "hit",
                                     "X-Triangles": str(n), "X-Prep-Error": err, **hdr})
def _mesh_convert_worker(aid, src, out):
    """后台线程：子进程执行 eDrawings -> STL，完成后更新任务状态。"""
    import cad_mesh_bridge as MB
    job = _MESH_JOBS.setdefault(aid, {})
    try:
        ok, msg, tri = MB.convert_to_stl(src, out, timeout=420)
        job.update(status="ready" if ok else "failed", tri=tri, msg=msg)
    except Exception as e:
        job.update(status="failed", tri=-1, msg="转换异常：%r" % e)
    job["ts"] = time.time()


@app.get("/api/asset-server/asset/{aid}/mesh")
def asset_mesh(aid:int, refresh:int=0, u=Depends(auth)):
    """返回专有 CAD 格式转换后的真实 STL 网格（供 three.js 实时渲染）。
    命中缓存直接返回 STL；否则触发后台转换并返回 202 让前端轮询。"""
    c=C.conn("asset_service"); row=c.execute("SELECT * FROM assets WHERE id=?",(aid,)).fetchone(); c.close()
    if not row: raise HTTPException(404,"素材不存在")
    try: src=storage.get_path(row["object_key"])
    except RuntimeError: raise HTTPException(400,"仅本地存储支持网格转换")
    if not os.path.exists(src): raise HTTPException(404,"源文件不存在")

    # 补齐扩展名（对象键可能已带）
    ext=os.path.splitext(row["name"] or "")[1]
    if ext and not src.lower().endswith(ext.lower()):
        link=os.path.join(os.path.dirname(src), os.path.splitext(os.path.basename(src))[0]+ext)
        if not os.path.exists(link):
            try: os.link(src, link)
            except Exception:
                import shutil; shutil.copyfile(src, link)
        src=link

    os.makedirs(MESH_DIR, exist_ok=True)
    out=_mesh_out_path(row)
    import cad_mesh_bridge as MB

    if refresh:
        _purge_mesh_caches(row, out)
        _MESH_JOBS.pop(aid, None)

    # 已有有效 STL 且精度匹配 -> 直接返回（优先 CVM1 预处理格式）
    if os.path.exists(out):
        if MB.cache_valid(out, src):
            job=_MESH_JOBS.get(aid)
            if job: job.update(status="ready", tri=MB.stl_triangle_count(out))
            return _mesh_response(row, out)
        _purge_mesh_caches(row, out)   # 旧精度/残留下次重转

    # 触发/查询后台转换
    # 注意：任务状态是纯内存的，服务重启后 _MESH_JOBS 会丢，进程被杀时线程也会一起死，
    # 于是可能残留一个永不推进的 "converting"。这里给 converting 加 8 分钟超时（转换
    # 自身的子进程超时是 7 分钟），超时后视同僵尸任务重新排队，否则前端会一直转圈。
    job=_MESH_JOBS.get(aid)
    stale = bool(job) and (time.time()-job.get("ts",0))>480
    need_start = (not job) or stale or (job.get("status")=="failed" and (time.time()-job.get("ts",0))>30)
    if need_start and (not job or job.get("status")!="converting" or stale):
        _MESH_JOBS[aid]={"status":"converting","tri":-1,"msg":"已开始转换","ts":time.time()}
        lock=_MESH_LOCKS.setdefault(out,__import__("threading").Lock())
        def _go():
            with lock:
                _mesh_convert_worker(aid, src, out)
        __import__("threading").Thread(target=_go, daemon=True).start()
        _log(u,"触发真实网格转换",row["name"])
    job=_MESH_JOBS.get(aid) or {"status":"converting"}
    if job.get("status")=="ready" and os.path.exists(out):
        return _mesh_response(row, out)
    if job.get("status")=="failed":
        return JSONResponse({"status":"failed","msg":job.get("msg","转换失败")},status_code=503)
    return JSONResponse({"status":"converting","msg":job.get("msg","正在转换真实几何…")},status_code=202)


# ---------- 分件（连通块拆分）：零件树 / 逐件着色 / 逐件隐藏 ----------
_PARTS_LOCKS = {}


def _parts_paths(row):
    key = (row["object_key"] or "").replace("/", "_").replace("\\", "_")
    base = os.path.abspath(os.path.join(MESH_DIR, key))
    return base + ".parts.json", base + ".parts.bin"


def _names_path(row):
    """零件自定义名称的 sidecar：与分件缓存同目录，不随分件缓存重建而丢失。"""
    key = (row["object_key"] or "").replace("/", "_").replace("\\", "_")
    base = os.path.abspath(os.path.join(MESH_DIR, key))
    return base + ".partnames.json"


def _parts_centers(row):
    """当前分件每一块的中心（按 50mm 量化），用作「这个 id 还是不是原来那块」的指纹。"""
    js, _bn = _parts_paths(row)
    try:
        with open(js, "r", encoding="utf-8") as f:
            meta = json.load(f)
        out = {}
        for p in meta.get("parts", []):
            b = p.get("bbox")
            if not b:
                continue
            out[str(p["id"])] = [int(round((b[i] + b[i + 3]) / 100.0)) for i in range(3)]
        return out
    except Exception:
        return None


def _read_part_names(row):
    """读 {零件id(str): 自定义名}。文件缺失/损坏一律当空表，不影响看图。

    名字是按 id 存的，而 id 只是「同名组内按面积排的名次」。一旦重新细分/换容差重建分件，
    id 会挪位，旧名字就会挂到别的块上。所以每条名字都带上中心指纹，对不上就丢掉。
    """
    p = _names_path(row)
    try:
        with open(p, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        return {}
    if not isinstance(data, dict):
        return {}
    centers = _parts_centers(row)
    out = {}
    for k, v in data.items():
        if isinstance(v, dict):
            nm = str(v.get("n") or "").strip()
            c = v.get("c")
        else:
            nm, c = str(v).strip(), None     # 旧格式（纯字符串）没有指纹，宁可不用
        if not nm:
            continue
        if centers is None:
            continue
        if not c or centers.get(str(k)) != c:
            continue
        out[str(k)] = nm
    return out


def _write_part_names(row, names):
    """names: {id: 名字}。落盘时补上中心指纹；当前分件里不存在的 id 直接丢弃。"""
    centers = _parts_centers(row) or {}
    store = {}
    for pid, nm in names.items():
        c = centers.get(str(pid))
        if c:
            store[str(pid)] = {"n": nm, "c": c}
    p = _names_path(row)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(store, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, p)


def _clean_parts_junk(row):
    """清掉 _commit 降级时留下的 *.parts.bin.*.new（正式缓存可用后即可删）。"""
    js, bn = _parts_paths(row)
    d = os.path.dirname(bn)
    base = os.path.basename(bn) + "."
    try:
        for f in os.listdir(d):
            if f.startswith(base) and f.endswith(".new"):
                try:
                    os.remove(os.path.join(d, f))
                except Exception:
                    pass
    except Exception:
        pass


def _ensure_parts(row, stl_out):
    """确保分件产物存在且比 STL 新；同步执行（1.2M 面约 3 秒）。返回 (meta, binpath)。"""
    js, bn = _parts_paths(row)
    import threading
    import cad_parts as CP
    lock = _PARTS_LOCKS.setdefault(bn, threading.Lock())
    with lock:
        fresh = (os.path.exists(bn) and os.path.exists(js)
                 and os.path.getmtime(bn) >= os.path.getmtime(stl_out))
        if fresh:
            try:
                with open(js, "r", encoding="utf-8") as f:
                    meta = json.load(f)
                # version 5 起带自动识别命名 + 语义归组排序；旧缓存直接重算
                if (int(meta.get("version") or 1) >= 5
                        and CP.bin_matches_json(bn, meta)):
                    _clean_parts_junk(row)
                    return meta, bn
            except Exception:
                pass
        meta = CP.split_parts(stl_out, js, bn)
        alt = meta.pop("_bin_fallback", None)
        if alt:
            # 正式缓存被占用，本次先用备名顶上（下次请求会重建正式缓存）
            print("[parts] cache busy, fallback -> %s" % os.path.basename(alt))
            return meta, alt
        _clean_parts_junk(row)
        return meta, bn


@app.get("/api/asset-server/asset/{aid}/parts")
def asset_parts(aid:int, u=Depends(auth)):
    """返回分件结果（CVP1 二进制：meta + 按零件排好序的顶点）。

    前端一次下载即可切片构件，便于做零件树、逐件上色、逐件隐藏。
    STL 还没转换好时返回 409，让前端稍后重试。
    """
    c=C.conn("asset_service"); row=c.execute("SELECT * FROM assets WHERE id=?",(aid,)).fetchone(); c.close()
    if not row: raise HTTPException(404,"素材不存在")
    stl_out=_mesh_out_path(row)
    if not os.path.exists(stl_out) or os.path.getsize(stl_out) < 84:
        return JSONResponse({"status":"converting","msg":"真实网格尚未就绪"},status_code=409)
    try:
        meta, bn = _ensure_parts(row, stl_out)
    except Exception as e:
        return JSONResponse({"status":"failed","msg":"分件失败：%s"%e},status_code=500)
    return FileResponse(bn, media_type="application/octet-stream",
                        headers={"X-Parts":str(len(meta.get("parts",[]))),
                                 "X-Triangles":str(meta.get("tris",0))})


@app.get("/api/asset-server/asset/{aid}/parts/meta")
def asset_parts_meta(aid:int, u=Depends(auth)):
    """只返回分件元数据（JSON），供列表/调试，不带顶点。"""
    c=C.conn("asset_service"); row=c.execute("SELECT * FROM assets WHERE id=?",(aid,)).fetchone(); c.close()
    if not row: raise HTTPException(404,"素材不存在")
    stl_out=_mesh_out_path(row)
    if not os.path.exists(stl_out):
        return JSONResponse({"status":"converting"},status_code=409)
    try:
        meta,_bn=_ensure_parts(row, stl_out)   # 走同一套缓存/版本校验，避免旧命名残留
    except Exception as e:
        return JSONResponse({"status":"failed","msg":"分件失败：%s"%e},status_code=500)
    names=_read_part_names(row)
    if names:
        for p in meta.get("parts",[]):
            ov=names.get(str(p.get("id")))
            if ov: p["name"]=ov
    return meta


@app.get("/api/asset-server/asset/{aid}/parts/names")
def asset_part_names(aid:int, u=Depends(auth)):
    """零件自定义名称映射 {零件id: 名字}。

    分件 meta 里只有「零件 N」这类自动编号，用户在零件树里改的名字单独存 sidecar，
    不写回 parts 缓存（缓存会被重新拆分红掉）。
    """
    c=C.conn("asset_service"); row=c.execute("SELECT * FROM assets WHERE id=?",(aid,)).fetchone(); c.close()
    if not row: raise HTTPException(404,"素材不存在")
    return _read_part_names(row)


@app.put("/api/asset-server/asset/{aid}/parts/names")
def asset_set_part_names(aid:int, data:dict=Body(...), u=Depends(auth)):
    """整体覆盖保存零件名称映射（前端持有全量，改名/重置都走这一个口）。"""
    c=C.conn("asset_service"); row=c.execute("SELECT * FROM assets WHERE id=?",(aid,)).fetchone()
    if not row: c.close(); raise HTTPException(404,"素材不存在")
    raw=data.get("names")
    if not isinstance(raw, dict): c.close(); raise HTTPException(400,"names 必须是对象")
    clean={}
    for k,v in raw.items():
        try: pid=str(int(k))
        except Exception: continue
        name=str(v or "").strip()[:60]
        if name and pid != "": clean[pid]=name
    try:
        _write_part_names(row, clean)
    except Exception as e:
        c.close(); raise HTTPException(500,"名称保存失败：%s"%e)
    c.close(); _log(u,"重命名零件",row["name"])
    return {"ok":True,"count":len(clean)}


@app.get("/api/asset-server/asset/{aid}/mesh/status")
def asset_mesh_status(aid:int, u=Depends(auth)):
    job=_MESH_JOBS.get(aid)
    if not job: return {"status":"idle"}
    return {"status":job.get("status"),"triangles":job.get("tri"),"msg":job.get("msg")}


@app.post("/api/asset-server/asset/{aid}/open-native")
def asset_open_native(aid:int, u=Depends(auth)):
    """在服务器所在机器用 eDrawings 桌面程序打开文件（真实几何）。"""
    c=C.conn("asset_service"); row=c.execute("SELECT * FROM assets WHERE id=?",(aid,)).fetchone(); c.close()
    if not row: raise HTTPException(404,"素材不存在")
    try: src=storage.get_path(row["object_key"])
    except RuntimeError: raise HTTPException(400,"仅本地存储支持本机打开")
    if not os.path.exists(src): raise HTTPException(404,"源文件不存在")
    import edrawings_bridge as EDW
    try:
        exe=EDW.open_native(src)
    except EDW.EdwError as e:
        return JSONResponse({"error":str(e)},status_code=503)
    _log(u,"用 eDrawings 打开了",row["name"])
    return {"ok":True,"exe":exe}


@app.put("/api/asset-server/asset/{aid}")
def update_asset(aid:int,data:dict=Body(...),u=Depends(auth)):
    c=C.conn("asset_service"); row=c.execute("SELECT * FROM assets WHERE id=?",(aid,)).fetchone()
    if not row: c.close(); raise HTTPException(404,"素材不存在")
    c.execute("UPDATE assets SET name=?,folder_id=?,tags=?,description=? WHERE id=?",
              (data.get("name",row["name"]),data.get("folder_id",row["folder_id"]),
               json.dumps(data.get("tags",json.loads(row["tags"] or "[]")),ensure_ascii=False),data.get("description",row["description"]),aid))
    _log(u,"编辑了素材",data.get("name",row["name"])); c.commit(); c.close(); return {"ok":True}

@app.delete("/api/asset-server/asset/{aid}")
def delete_asset(aid:int,u=Depends(auth)):
    c=C.conn("asset_service"); row=c.execute("SELECT * FROM assets WHERE id=?",(aid,)).fetchone()
    if row: storage.delete(row["object_key"]); c.execute("DELETE FROM assets WHERE id=?",(aid,)); _log(u,"删除了素材",row["name"])
    c.commit(); c.close(); return {"ok":True}

@app.get("/api/asset-server/metadata/schemas")
def schemas(u=Depends(auth)):
    c=C.conn("asset_service"); rows=c.execute("SELECT * FROM metadata_schemas ORDER BY id").fetchall(); c.close(); return [dict(r) for r in rows]

@app.post("/api/asset-server/metadata/schemas")
def add_schema(data:dict=Body(...),u=Depends(auth)):
    c=C.conn("asset_service"); c.execute("INSERT INTO metadata_schemas(name,field_key,field_type,required,options,enabled,created_at) VALUES(?,?,?,?,?,1,?)",
        (data.get("name"),data.get("field_key"),data.get("field_type","text"),1 if data.get("required") else 0,json.dumps(data.get("options",[]),ensure_ascii=False),C.now())); c.commit(); c.close(); return {"ok":True}

@app.get("/api/asset-server/shares")
def shares(u=Depends(auth)):
    c=C.conn("asset_service"); rows=c.execute("SELECT s.*,a.name AS asset_name FROM shares s LEFT JOIN assets a ON s.asset_id=a.id ORDER BY s.created_at DESC").fetchall(); c.close(); return [dict(r) for r in rows]

@app.post("/api/asset-server/shares")
def add_share(data:dict=Body(...),u=Depends(auth)):
    code="SC-"+uuid.uuid4().hex[:8].upper(); c=C.conn("asset_service")
    c.execute("INSERT INTO shares(asset_id,code,permission,expires_at,password,status,created_by,created_at) VALUES(?,?,?,?,?,?,?,?)",
              (data.get("asset_id"),code,data.get("permission","view"),data.get("expires_at"),data.get("password",""),"active",u.get("dname") or u.get("uname",""),C.now()))
    c.commit(); c.close(); _log(u,"创建了分享链接",code); return {"ok":True,"code":code}

@app.delete("/api/asset-server/shares/{sid}")
def del_share(sid:int,u=Depends(auth)):
    c=C.conn("asset_service"); c.execute("DELETE FROM shares WHERE id=?",(sid,)); c.commit(); c.close(); return {"ok":True}

@app.get("/health")
@app.get("/api/asset-server/health")
def health(): return {"service":"asset-service","status":"ok","storage":type(storage).__name__}
