# -*- coding: utf-8 -*-
"""VRED 原生渲染桥：直接用 Autodesk VRED 打开 Alias WIRE，渲染无缝车身 PNG。

为什么需要
----------
WIRE 走 AlToObj -> STL -> three.js 时，NURBS 被三角化，相邻曲面片不共边，
渲染出来是散开的薄片（开放壳）。VRED 直接读 WIRE 的原生 NURBS 曲面，渲染出的
是完整连续的车身——这才是「Alias 原生输出」的正确路径。

实测要点（Windows + VREDPro-15.0）
----------------------------------
1. VRED 的 Python API 是**全局函数**（newScene / loadGeometry / updateScene /
   vrMovieExport.createSnapshot），不是 vrService 模块；模块只在 VRED 进程内可用。
2. ``-postpython`` 传 base64 编码的**单行脚本**（分号连接）：多行脚本每行独立
   exec，跨行变量会 NameError。
3. VRED 进程渲染完**不退出**（GUI 常驻），必须靠「标记文件」判断完成，再 kill。
4. 启动前要清理残留 VRED 进程，否则多实例抢 GPU 会卡在 newScene。
5. 路径用正斜杠（Git Bash 会把反斜杠参数转成 //）。

用法
----
    python vred_bridge.py <src.wire> <out.png> [--timeout 240] [--zoom -0.55]
"""
import os
import sys
import time
import base64
import glob
import subprocess

IS_WIN = sys.platform.startswith("win")

VRED_SEARCH = [
    r"C:\Program Files\Autodesk\VREDPro-15.0\bin\WIN64\VREDPro.exe",
    r"C:\Program Files\Autodesk\VREDPro-15.0\bin\WIN64\VREDGo.exe",
]


class VredError(RuntimeError):
    pass


def find_exe():
    env = os.environ.get("VRED_EXE", "")
    if env and os.path.exists(env):
        return env
    for p in VRED_SEARCH:
        if os.path.exists(p):
            return p
    cands = glob.glob(r"C:\Program Files\Autodesk\VREDPro-*\bin\WIN64\VREDPro.exe")
    if cands:
        return sorted(cands)[-1]
    raise VredError("未找到 VREDPro.exe，请确认已安装 VRED Pro")


def _kill_stale():
    """清理残留 VRED 进程——多实例会互相抢 GPU 导致 newScene 卡死。"""
    if not IS_WIN:
        return
    try:
        subprocess.run(["taskkill", "/F", "/IM", "VREDPro.exe"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15)
    except Exception:
        pass
    time.sleep(2)


def _fwd(p):
    """Windows 路径转 VRED 脚本可用的正斜杠形式。"""
    return p.replace("\\", "/")


def render_wire(src, out_png, timeout=240, zoom=-0.55, rot_y=-0.35,
                width=1280, height=720, done_marker=None):
    """用 VRED 无头渲染 WIRE 到 PNG。同步阻塞，成功返回 out_png。

    timeout: 总超时（秒），大 WIRE（200MB+）首次导入约 2-3 分钟。
    zoom/rot_y: 相机缩放与水平旋转（负数 zoom = 放大）。
    """
    if not os.path.exists(src):
        raise VredError("源文件不存在: " + src)
    exe = find_exe()
    out_png = os.path.abspath(out_png)
    os.makedirs(os.path.dirname(out_png), exist_ok=True)
    marker = done_marker or (out_png + ".vred_done")

    for p in (marker,):
        if os.path.exists(p):
            try:
                os.remove(p)
            except Exception:
                pass

    _kill_stale()

    # VRED 的 API 是全局函数；-postpython 逐行 exec，必须写成单行分号连接。
    # 不能定义函数/跨行变量（作用域独立会 NameError）。
    parts = [
        "newScene()",
        'nodes=loadGeometry("%s")' % _fwd(src),
        "updateScene()",
    ]
    if zoom:
        parts.append("setCameraZoom(%s)" % zoom)
    if rot_y:
        parts.append("setCameraRotation(0.0,%s)" % rot_y)
    parts += [
        "updateScene()",
        'vrMovieExport.createSnapshot("%s",%d,%d)' % (_fwd(out_png), width, height),
        'open("%s","w").write("OK")' % _fwd(marker),
    ]
    script = ";".join(parts)
    b64 = base64.b64encode(script.encode("utf-8")).decode("ascii")

    proc = None
    try:
        proc = subprocess.Popen(
            [exe, "-nosplash", "-insecure_python", "-postpython", b64],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        t0 = time.time()
        while time.time() - t0 < timeout:
            if os.path.exists(marker):
                # 再等一小会让 PNG 落盘完成
                for _ in range(30):
                    if os.path.exists(out_png) and os.path.getsize(out_png) > 1024:
                        break
                    time.sleep(0.2)
                if os.path.exists(out_png) and os.path.getsize(out_png) > 1024:
                    return out_png
                raise VredError("VRED 报告完成但 PNG 未生成: " + out_png)
            if proc.poll() is not None and not os.path.exists(marker):
                raise VredError("VRED 进程提前退出(rc=%s)，未生成快照" % proc.returncode)
            time.sleep(1)
        raise VredError("VRED 渲染超时(%ss)，文件较大或 GPU 被占用" % timeout)
    finally:
        if proc is not None and proc.poll() is None:
            try:
                proc.terminate()
            except Exception:
                pass
        _kill_stale()


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(1)
    src, out = sys.argv[1], sys.argv[2]
    to = 240
    if "--timeout" in sys.argv:
        to = int(sys.argv[sys.argv.index("--timeout") + 1])
    zoom = -0.55
    if "--zoom" in sys.argv:
        zoom = float(sys.argv[sys.argv.index("--zoom") + 1])
    try:
        p = render_wire(src, out, timeout=to, zoom=zoom)
        print("OK", p, os.path.getsize(p))
    except VredError as e:
        print("FAIL", e, file=sys.stderr)
        sys.exit(2)
