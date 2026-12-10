# -*- coding: utf-8 -*-
"""批量渲染 CAD 素材的真实模型缩略图。

原理：参考站点是上传时用 Alias/Acrobat 离线渲染一张 760x512 模型图存 OSS，
列表直接读 URL。我们没有桌面端批量接口，但已有 three.js 实时网格（CVM1），
所以用浏览器逐个打开素材的 3D 预览，等网格就绪后把 WebGL 画面导出成 PNG，
POST 回服务端存到 data/thumbnails/<object_key>.render.png，卡片即显示真实模型。

用法（先确保服务已起：python launch_services.py）：
    python tools/batch_render_thumbnails.py            # 渲染所有还没有缩略图的 CAD 素材
    python tools/batch_render_thumbnails.py --force    # 全部重渲染
    python tools/batch_render_thumbnails.py --ids 26,25,11  # 只渲染指定 id

依赖：agent-browser CLI（已在 PATH）、登录 token（从 .env/credentials 或手动导出 orange_token）。
"""
import os
import sys
import json
import time
import subprocess
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
API = "http://127.0.0.1:8101/api/asset-server"
FRONT = "http://localhost:8080"
# Python 的 subprocess 在 Windows 下不走 Git Bash 的 PATH，直接用绝对路径
AB = os.path.join(os.path.expanduser("~"), ".workbuddy", "binaries", "node",
                  "versions", "22.22.2", "agent-browser.cmd")
if not os.path.exists(AB):
    AB = os.path.join(os.path.expanduser("~"), ".workbuddy", "binaries", "node",
                      "versions", "22.22.2", "agent-browser")


def sh(*args, timeout=120):
    cmd = [AB, *args]
    if AB.lower().endswith(".cmd"):
        cmd = ["cmd", "/c", AB, *args]   # Windows 下 .cmd 必须经 cmd.exe
    r = subprocess.run(cmd, capture_output=True, text=True,
                       cwd=ROOT, timeout=timeout, encoding="utf-8", errors="ignore")
    return r.stdout.strip()


def ev(expr, timeout=120):
    """执行 JS 并解析 agent-browser eval 的返回值。"""
    out = sh("eval", expr, timeout=timeout)
    # agent-browser eval 把对象/标量打印成 JSON 或纯文本，取最后一段有效 JSON
    try:
        return json.loads(out)
    except Exception:
        return out


def api_get(path, token):
    req = urllib.request.Request(API + path, headers={"Authorization": "Bearer " + token})
    return json.load(urllib.request.urlopen(req, timeout=30))


def get_token():
    """优先环境变量，其次直接调登录接口取 admin token。"""
    t = os.getenv("ORANGE_TOKEN", "")
    if t:
        return t
    try:
        body = json.dumps({"username": "admin", "password": "admin123"}).encode()
        req = urllib.request.Request("http://127.0.0.1:8200/api/auth/login",
                                     data=body, headers={"Content-Type": "application/json"})
        return json.load(urllib.request.urlopen(req, timeout=15)).get("token", "")
    except Exception as e:
        print("login failed:", e, flush=True)
        return ""


def cad_assets(token):
    items = api_get("/asset/list", token)
    if isinstance(items, dict):
        items = items.get("items") or items.get("list") or []
    return [a for a in items if a.get("file_type") in ("model", "catpart")]


def open_preview(asset_id, name):
    """在素材库里按文件名定位卡片并打开 3D 预览。"""
    # 回到素材库根，清掉可能的文件夹筛选
    ev("location.href='/assets'")
    time.sleep(2.5)
    # 逐个文件夹展开找到卡片：用文件名的前 12 个字符匹配（卡片 title 属性）
    key = (name or "")[:12].replace("'", "\\'")
    found = ev("""(()=>{const e=[...document.querySelectorAll('.name')].find(x=>(x.title||x.textContent||'').includes('%s')); if(e){e.closest('.cell').querySelector('.name').click(); return 'sel'} return 'no'})()""" % key)
    if found != "sel":
        # 遍历左侧文件夹，逐个点开找
        folders = ev("[...document.querySelectorAll('*')].filter(x=>x.children.length===0&&x.className&&String(x.className).includes('folder')).map(x=>x.textContent.trim()).slice(0,20)") or []
        for f in folders:
            if not f:
                continue
            ev("(()=>{const e=[...document.querySelectorAll('*')].find(x=>x.children.length===0&&x.textContent.trim()==='%s'); if(e)e.click(); return 1})()" % f.replace("'", "\\'"))
            time.sleep(1.2)
            found = ev("""(()=>{const e=[...document.querySelectorAll('.name')].find(x=>(x.title||x.textContent||'').includes('%s')); if(e){e.closest('.cell').querySelector('.name').click(); return 'sel'} return 'no'})()""" % key)
            if found == "sel":
                break
    if found != "sel":
        return False
    time.sleep(0.5)
    ev("(()=>{const b=[...document.querySelectorAll('button')].find(x=>/3D 预览/.test(x.textContent)); if(b)b.click(); return 1})()")
    return True


def wait_mesh(timeout=120):
    """等 3D 查看器网格就绪。"""
    t0 = time.time()
    while time.time() - t0 < timeout:
        st = ev("(()=>{const vm=document.querySelector('.cad-viewer')&&document.querySelector('.cad-viewer').__vue__; return vm?{m:vm.meshState,n:vm.meshTri}:null})()")
        if isinstance(st, dict):
            if st.get("m") == "ready":
                return True
            if st.get("m") == "failed":
                return False
        time.sleep(2)
    return False


def main():
    args = sys.argv[1:]
    force = "--force" in args
    only = None
    if "--ids" in args:
        only = set(int(x) for x in args[args.index("--ids") + 1].split(","))

    token = get_token()
    if not token:
        print("ERROR: 未找到 token，请先在浏览器登录一次，或设置环境变量 ORANGE_TOKEN")
        return 1
    sh("open", FRONT)
    time.sleep(3)
    sh("wait", "2500")
    # 注入登录态并进入素材库
    ev("localStorage.setItem('orange_token','%s'); location.href='/assets'" % token)
    sh("wait", "3000")
    # 展开所有文件夹（素材可能藏在子文件夹里）
    ev("""[...document.querySelectorAll('*')].filter(x=>x.children.length===0&&x.textContent.trim()==='展开子目录 ▾').forEach(x=>x.click())""")
    sh("wait", "1500")

    assets = cad_assets(token)
    if only:
        assets = [a for a in assets if a["id"] in only]
    print("CAD assets:", len(assets), flush=True)

    ok, fail = 0, 0
    for a in assets:
        aid, name = a["id"], a.get("name") or ""
        if not force:
            # 后端用 X-Render:1 标识已存在真实渲染图
            try:
                req = urllib.request.Request(API + "/asset/%d/thumbnail?token=%s" % (aid, token))
                resp = urllib.request.urlopen(req, timeout=30)
                if resp.headers.get("X-Render") == "1":
                    print("  skip #%d %s (already rendered)" % (aid, name[:24]), flush=True)
                    continue
            except Exception:
                pass
        print("  render #%d %s ..." % (aid, name[:30]), end=" ", flush=True)
        if not open_preview(aid, name):
            print("FIND-FAIL", flush=True); fail += 1; continue
        if not wait_mesh():
            print("MESH-FAIL", flush=True); fail += 1; continue
        res = ev("(async()=>{const vm=document.querySelector('.cad-viewer').__vue__; try{return await vm.exportThumbnail()}catch(e){return {error:e.message}}})()", timeout=90)
        if isinstance(res, dict) and res.get("ok"):
            print("OK (%s KB)" % (res.get("size", 0) // 1024), flush=True); ok += 1
        else:
            print("EXPORT-FAIL", res, flush=True); fail += 1
        # 关掉预览回到素材库
        ev("(()=>{const b=[...document.querySelectorAll('.cv-close,.cv-top .el-icon-close')][0]; if(b)b.click(); return 1})()")
        time.sleep(0.5)

    sh("close")
    print("DONE ok=%d fail=%d" % (ok, fail), flush=True)
    return 0 if fail == 0 else 2


if __name__ == "__main__":
    sys.exit(main())
