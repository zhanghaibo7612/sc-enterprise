# -*- coding: utf-8 -*-
"""CAD 网格桥：把 CAX 专有格式（CATPart / CATProduct / WIRE / SLDPRT 等）
通过本机 eDrawings（HOOPS 引擎）转换为 STL 三角网格，供前端 three.js 实时渲染。

原理（已实测验证）：
- eDrawings 的 ActiveX 控件 ``EModelView.EModelViewControl`` 通过 PyQt 的 ``QAxWidget``
  获得真实窗口宿主后可稳定 ``OpenDoc``（裸 COM 会 0xC0000005 崩溃）。
- ``Save(path, False, "")`` 走"另存为 STL"流程，二进制 STL 直出。
  导出时会同步弹出 **"STL 输出选项"** 模态框（确定/取消/格式/二进制/ASCII），
  必须在**独立线程**里检测并点"确定"，否则主线程阻塞、文件停在 0 字节。
- 大文件（数百 MB）加载慢，需轮询等待。

架构：Qt 的 QApplication 会阻塞主线程，因此**转换在独立子进程**中执行：
    python cad_mesh_bridge.py --worker <src> <out.stl>
上层（FastAPI）用 subprocess 调它，既避免阻塞 uvicorn，也隔离 eDrawings 崩溃风险。

依赖：PyQt5（QAxContainer）、pywin32。仅 Windows。
"""
import os
import sys
import time
import struct
import threading
import subprocess
import json as _json

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_CFG_PATH = os.path.join(_ROOT, "data", "system_config.json")

def _cfg(key, default):
    """读管理员配置中心的值（改完即时生效），环境变量/默认值兜底。"""
    try:
        with open(_CFG_PATH, "r", encoding="utf-8") as f:
            blob = _json.load(f)
        for group in blob.values():
            if isinstance(group, dict) and key in group:
                return group[key]
    except Exception:
        pass
    return os.environ.get(key, default)

IS_WIN = sys.platform.startswith("win")
CLSID_EDRAWINGS = "{0FEA599D-6369-4811-8D00-E52B8A59C901}"

# eDrawings 可直接打开并导出 STL 的专有格式
PROPRIETARY_EXTS = {
    ".catpart", ".catproduct", ".catshape", ".cgr",
    ".wire", ".sldprt", ".sldasm", ".prt", ".asm",
    ".x_t", ".x_b", ".igs", ".iges", ".stp", ".step",
}


class EdwMeshError(RuntimeError):
    pass


def is_proprietary(name):
    return os.path.splitext(name or "")[1].lower() in PROPRIETARY_EXTS


def stl_triangle_count(path):
    """二进制 STL 三角面数；非法返回 -1。"""
    try:
        size = os.path.getsize(path)
        if size < 84:
            return -1
        with open(path, "rb") as f:
            f.read(80)
            cnt = struct.unpack("<I", f.read(4))[0]
        if 84 + cnt * 50 == size:
            return cnt
        with open(path, "rb") as f:
            head = f.read(5)
        if head.lower() == b"solid":
            with open(path, "r", errors="ignore") as f:
                return f.read().lower().count("facet normal")
        return -1
    except Exception:
        return -1


# --------------------------------------------------------------------------
# 子进程 worker：真正执行 eDrawings -> STL 转换
# --------------------------------------------------------------------------
def _start_dialog_closer(stop_event):
    """后台线程：检测 eDrawings 导出模态框并点"确定"，让 Save 真正写盘。"""
    try:
        import win32gui
        import win32con
    except Exception:
        return None

    def worker():
        clicked = set()
        while not stop_event.is_set():
            try:
                dialogs = []

                def _cb(h, _):
                    try:
                        if win32gui.IsWindowVisible(h) and win32gui.GetClassName(h) == "#32770":
                            t = win32gui.GetWindowText(h)
                            if any(k in t for k in ("STL", "输出选项", "另存为", "Save")):
                                dialogs.append((h, t))
                    except Exception:
                        pass

                win32gui.EnumWindows(_cb, None)
                for h, _title in dialogs:
                    if h in clicked:
                        continue
                    buttons = []

                    def _cb2(bh, _):
                        try:
                            if win32gui.IsWindowVisible(bh) and win32gui.GetClassName(bh) == "Button":
                                buttons.append((bh, win32gui.GetWindowText(bh)))
                        except Exception:
                            pass

                    win32gui.EnumChildWindows(h, _cb2, None)
                    ok_ids = {"确定", "OK", "是(Y)", "是", "保存", "确定(O)"}
                    for bh, btxt in buttons:
                        if btxt.replace("&", "").strip() in ok_ids:
                            try:
                                win32gui.PostMessage(bh, win32con.BM_CLICK, 0, 0)
                                clicked.add(h)
                            except Exception:
                                pass
                            break
            except Exception:
                pass
            time.sleep(0.25)

    th = threading.Thread(target=worker, daemon=True)
    th.start()
    return th


def _worker_main(src_path, out_stl, timeout=300):
    """在独立进程里：OpenDoc -> Save(STL) -> 等写盘 -> 校验。返回退出码。"""
    from PyQt5.QtWidgets import QApplication, QWidget
    from PyQt5.QAxContainer import QAxWidget
    from PyQt5.QtCore import QTimer, QEventLoop

    if os.path.exists(out_stl):
        try:
            os.remove(out_stl)
        except Exception:
            pass

    app = QApplication.instance() or QApplication(sys.argv[:1] or ["edw"])
    stop_event = threading.Event()
    _start_dialog_closer(stop_event)

    state = {"done": False, "ok": False}
    host = QWidget()
    host.resize(900, 700)
    host.setWindowTitle("CAD 网格转换")
    ax = QAxWidget(host)
    if not ax.setControl(CLSID_EDRAWINGS):
        stop_event.set()
        return 3
    ax.resize(900, 700)
    host.show()

    def pump(ms):
        loop = QEventLoop()
        QTimer.singleShot(ms, loop.quit)
        loop.exec_()

    def _model_ready(ax_):
        """探测几何是否就绪：多个属性任一为正即认为就绪。"""
        for meth in ("ConfigurationCount()", "NumberOf3dViews()", "SheetCount()"):
            try:
                v = ax_.dynamicCall(meth)
                if isinstance(v, int) and v > 0:
                    return True
            except Exception:
                pass
        try:
            mp = ax_.dynamicCall("MassProperty()")
            if mp not in (None, "", ()):
                return True
        except Exception:
            pass
        return False

    def _try_save(ax_, out_):
        """执行一次导出尝试，返回是否得到有效 STL。"""
        try:
            if os.path.exists(out_):
                try:
                    os.remove(out_)
                except Exception:
                    pass
            ax_.dynamicCall("Save(QString,bool,QString)", out_, False, "")
        except Exception:
            return False
        for _ in range(8):
            pump(1000)
            if stl_triangle_count(out_) > 0:
                return True
        # 无效（如 0 面）则清掉，避免残留 84 字节空 STL
        try:
            if os.path.exists(out_) and stl_triangle_count(out_) <= 0:
                os.remove(out_)
        except Exception:
            pass
        return False

    def run():
        try:
            ax.dynamicCall("OpenDoc(QString,bool,bool,bool,QString)",
                           src_path, False, True, False, "")
            # 自适应：边加载边定期试存。小文件几秒出图，大装配体就绪后自动成功。
            deadline = time.time() + timeout
            last_try = 0.0
            while time.time() < deadline:
                pump(2000)
                ready = _model_ready(ax)
                now = time.time()
                # 就绪后立即试存；未就绪时每 40s 也试一次（加载完成后 Save 会成功）
                if ready or (now - last_try > 40):
                    last_try = now
                    if _try_save(ax, out_stl):
                        state["ok"] = True
                        break
        except Exception as e:
            print("worker error: %r" % e, file=sys.stderr, flush=True)
        finally:
            state["done"] = True
            try:
                host.close()
            except Exception:
                pass
            QTimer.singleShot(300, app.quit)

    QTimer.singleShot(500, run)
    app.exec_()
    stop_event.set()
    return 0 if state["ok"] else 1


# --------------------------------------------------------------------------
# Alias WIRE 通道：AlToObj(WIRE->OBJ 三角面) + trimesh 清理离群点 -> STL
# eDrawings 对 Alias WIRE（纯曲面/线框）导不出实体面，改用 Alias 原生转换器。
# --------------------------------------------------------------------------
ALIAS_EXE = None
ALIAS_SEARCH = [
    r"C:\Program Files\Autodesk",
    r"C:\Program Files (x86)\Autodesk",
]


def find_altobj():
    """定位 Autodesk Alias 的 AlToObj.exe（WiRe -> OBJ 三角网格转换器）。"""
    global ALIAS_EXE
    if ALIAS_EXE and os.path.exists(ALIAS_EXE):
        return ALIAS_EXE
    env = os.environ.get("ALIAS_ALTOBJ", "")
    if env and os.path.exists(env):
        ALIAS_EXE = env
        return ALIAS_EXE
    import glob
    for base in ALIAS_SEARCH:
        for exe in glob.glob(os.path.join(base, "AliasAutoStudio*", "bin", "AlToObj.exe")):
            ALIAS_EXE = exe
            return exe
    return None


def is_alias_wire(name):
    return os.path.splitext(name or "")[1].lower() in (".wire", ".als")


def alias_tol():
    """Alias 三角化容差（mm，弦高）。越小曲面越细腻、面数越多。

    0.01mm 对 4.3m 的车身约 67 万面，视觉上与 CATIA 高质量显示一致；
    可用环境变量 ALIAS_TOL 覆盖（如 0.05 换更快的加载）。
    """
    try:
        return float(_cfg("ALIAS_TOL", "0.01"))
    except (TypeError, ValueError):
        return 0.01


def _srcinfo_path(stl_path):
    return stl_path + ".srcinfo"


def cache_valid(stl_path, src_path):
    """缓存是否可用于当前源文件/当前精度设置。"""
    if not os.path.exists(stl_path) or stl_triangle_count(stl_path) <= 0:
        return False
    if is_alias_wire(src_path):
        # 旧缓存没有曲面分组 sidecar（那时按三角面拾取），必须重转一次
        if not os.path.exists(stl_path + ".fac.grp"):
            return False
        try:
            with open(_srcinfo_path(stl_path), "r", encoding="utf-8") as f:
                first = f.readline().strip()      # 第一行 = 本次请求的容差
                return abs(float(first) - alias_tol()) < 1e-9
        except Exception:
            return False
    return True


def _write_srcinfo(stl_path, tol_req, tol_used=None):
    """记录本次请求的容差（第一行）与实际使用的容差（第二行，超大模型会自动放宽）。"""
    try:
        with open(_srcinfo_path(stl_path), "w", encoding="utf-8") as f:
            f.write("%.6f\n%.6f\n" % (float(tol_req), float(tol_used if tol_used else tol_req)))
    except Exception:
        pass


FGRP_MAGIC = b"FGRP"


def parse_obj_with_groups(path):
    """自己解析 AlToObj 的 OBJ，保留每个三角面来自哪个 NURBS 曲面。

    AlToObj 会为每个 Alias 曲面写一个 `g Obj_fromNurbs#N` 分组——这正好是 CAD 的
    “面”（B-rep face）语义。用 trimesh 读会丢掉这层信息，只剩一锅三角面，
    前端只能选到单个三角形。这里返回 (verts, faces, face_group)。
    """
    import numpy as np

    vs, fs, gs = [], [], []
    name2id = {}
    cur = -1
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            head = line[:2]
            if head == "v ":
                p = line.split()
                vs.append((float(p[1]), float(p[2]), float(p[3])))
            elif head == "g ":
                nm = line[2:].strip()
                gid = name2id.get(nm)
                if gid is None:
                    gid = len(name2id)
                    name2id[nm] = gid
                cur = gid
            elif head == "f ":
                ids = [int(t.split("/")[0]) for t in line.split()[1:]]
                if len(ids) < 3:
                    continue
                nv = len(vs)
                ids = [i - 1 if i > 0 else nv + i for i in ids]
                for k in range(1, len(ids) - 1):
                    fs.append((ids[0], ids[k], ids[k + 1]))
                    gs.append(cur)
    if not fs:
        return None
    return (np.asarray(vs, dtype=np.float64),
            np.asarray(fs, dtype=np.int64),
            np.asarray(gs, dtype=np.int64))


def write_binary_stl(path, verts, faces):
    """写二进制 STL（面法线由顶点算，单位 mm）。"""
    import numpy as np

    tri = verts[faces]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    ln = np.linalg.norm(n, axis=1)
    ln[ln == 0] = 1.0
    n = n / ln[:, None]

    rec = np.zeros((len(faces), 50), dtype=np.uint8)
    rec[:, 0:12] = n.astype("<f4").view(np.uint8).reshape(-1, 12)
    rec[:, 12:48] = tri.astype("<f4").view(np.uint8).reshape(-1, 36)
    hdr = b"binary STL from Alias WIRE (mm)".ljust(80, b" ")
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(hdr)
        f.write(np.uint32(len(faces)).tobytes())
        f.write(rec.tobytes())
    os.replace(tmp, path)


def write_face_groups(stl_path, gids):
    """把「每个三角面属于哪个曲面」写成 STL 旁边的 sidecar，供 cad_mesh_prep 使用。"""
    import numpy as np

    path = stl_path + ".fac.grp"
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(FGRP_MAGIC)
        f.write(np.uint32(len(gids)).tobytes())
        f.write(np.ascontiguousarray(gids, dtype="<u4").tobytes())
    os.replace(tmp, path)


def read_face_groups(stl_path, ntri):
    """读 sidecar；数量对不上就当作没有（例如 eDrawings 转的 STL）。"""
    import numpy as np

    path = stl_path + ".fac.grp"
    try:
        with open(path, "rb") as f:
            if f.read(4) != FGRP_MAGIC:
                return None
            n = int(np.frombuffer(f.read(4), dtype="<u4")[0])
            if n != ntri:
                return None
            arr = np.frombuffer(f.read(n * 4), dtype="<u4")
            return arr.astype(np.int64) if len(arr) == ntri else None
    except Exception:
        return None


def _alias_worker(src_path, out_stl, tol=None, output_format="stl"):
    """子进程：Alias AlToObj 细分 WIRE，清理伪面；可直接生成 CVM1，不必经过 STL。"""
    import math
    import shutil
    import tempfile
    import numpy as np

    tol_req = alias_tol() if tol is None else float(tol)
    tol_used = tol_req

    altobj = find_altobj()
    if not altobj:
        print("Alias AlToObj.exe not found; set ALIAS_ALTOBJ env", file=sys.stderr)
        return 2

    # 面数上限：0.01mm 弦高下整车约 300~330 万面（Blazer 实测 328 万），
    # 上限卡在 1.6M 会被迫放宽到 0.024mm，等于白丢精度。默认放到 360 万，
    # 真遇到超大装配仍可用 CAD_MAX_TRIS 往下调。
    # 超出后按 sqrt(面数比) 放宽容差重转一次（弦高与面数近似成平方反比）。
    max_tris = int(_cfg("CAD_MAX_TRIS", "3600000"))

    work = tempfile.mkdtemp(prefix="alias_wire_")
    obj_path = os.path.join(work, "mesh.obj")

    def _tessellate(t):
        """跑一次 AlToObj，解析 OBJ；失败返回 None。"""
        if os.path.exists(obj_path):
            try:
                os.remove(obj_path)
            except Exception:
                pass
        cmd = [altobj, "-i", os.path.abspath(src_path),
               "-o", obj_path, "-u", "2", "-t", str(t)]
        proc = subprocess.run(cmd, cwd=work, capture_output=True, text=True,
                              encoding="utf-8", errors="ignore", timeout=900)
        if proc.returncode != 0 or not os.path.exists(obj_path) or os.path.getsize(obj_path) < 100:
            print("AlToObj failed rc=%s %s" % (proc.returncode, (proc.stderr or "")[-300:]), file=sys.stderr)
            return None
        got = parse_obj_with_groups(obj_path)
        if got is None or len(got[1]) == 0:
            print("AlToObj produced no triangles (NURBS-only OBJ?)", file=sys.stderr)
            return None
        return got

    try:
        got = _tessellate(tol_used)
        if got is None:
            return 3
        if len(got[1]) > max_tris:
            new_tol = round(tol_used * math.sqrt(len(got[1]) / float(max_tris)) * 1.05, 4)
            print("too dense: %d tris > %d, retessellate with tol=%.4f"
                  % (len(got[1]), max_tris, new_tol), file=sys.stderr)
            got2 = _tessellate(new_tol)
            if got2 is not None:
                got, tol_used = got2, new_tol

        v, f, g = got

        # Alias OBJ 常混入 NaN / ±3e38 等脏顶点，必须清掉，否则包围盒被撑到天文数字、
        # 模型在视口里缩成一个点。清法分两级，都不能用 IQR：
        #   教训（280M - ChevroletBlazerEV）：整车顶点在门槛/轮罩高度最密，z 的 q1=225、
        #   q3=323、iqr=98，q3+5*iqr 只有 809mm —— 车顶/风挡（z≈1434）被当离群点整块
        #   丢掉，网页里就成了「没顶没玻璃的敞篷车」。CAD 曲面到处是细长三角形，顶点
        #   分布又稀疏又偏斜，统计式离群点检测天生不可靠。
        finite = np.isfinite(v).all(axis=1)
        # 1) 绝对量级门槛 10km：任何零件都不会这么大，而 AlToObj 脏点动辄 1e24~1e38。
        #    注意必须先过这道门槛再算百分位，否则百分位自己被脏点污染成 1e12
        #    （Urus 实测 p99=3.8e12，等于没过滤）。
        safe = np.nan_to_num(v, nan=0.0, posinf=0.0, neginf=0.0)
        gate = finite & (np.abs(safe) < 1e7).all(axis=1)
        a = v[gate]
        if len(a) == 0:
            print("no vertices survive magnitude gate", file=sys.stderr)
            return 5
        # 2) 0.5~99.5 百分位包围盒 + 半个模型尺寸的余量，收掉亚米级越界点
        #    （Blazer 里有 x=21851mm、y=15440mm 的零星顶点，会把包围盒撑到 21m）。
        #    余量取半个模型尺寸：车顶在 z 上是合法几何（Blazer p99.5≈1400，车顶 1434），
        #    必须留在盒内；越界脏点超出盒子数倍，稳稳被剔除。
        p_lo = np.percentile(a, 0.5, axis=0)
        p_hi = np.percentile(a, 99.5, axis=0)
        margin = np.maximum((p_hi - p_lo) * 0.5, 50.0)
        vgood = gate & (v >= p_lo - margin).all(axis=1) & (v <= p_hi + margin).all(axis=1)
        if not vgood.any():
            print("all vertices outside percentile box", file=sys.stderr)
            return 5
        # 3) AlToObj 会在世界原点挂一个「星芒」：单个顶点 (0,0,0) 被上万个三角面共用
        #    （Urus 实测 16,424 个 = 2.8%，且横跨 72 个曲面），渲染出来就是从车身射出
        #    的放射长刺。真实 CAD 曲面不可能让上万个面共用一个精确落在原点的顶点，这是
        #    转换器的退化输出，按「含原点顶点」整片剔除。Blazer 实测 0 个，不受影响。
        at_origin = np.linalg.norm(safe, axis=1) < 1e-3
        if at_origin.any():
            vgood &= ~at_origin
        if not vgood.any():
            print("all vertices filtered out", file=sys.stderr)
            return 5
        # 用补齐过 NaN/inf 的坐标算面积与输出，避免 numpy 的 invalid value 警告和被拒
        # 三角形带着 NaN 写进 STL（下游 trimesh / 包围盒会被整体污染）。
        tri = safe[f]
        area2 = np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1)
        keep = vgood[f].all(axis=1) & (area2 > 1e-12)
        # 4) 还有一类垃圾面：三个顶点共同落在某个坐标平面上（该轴分量全为精确 0），
        #    而且是超长三角形 —— 转换器给退化曲面补的「盖板」，渲染出来是横穿车身的
        #    长刺（Urus 降噪后仍剩 770 个，占面积 2.2%）。真实 CAD 几何不会精确落在
        #    x=0/y=0/z=0 上（Blazer 实测 0 个），所以这条判据对正常模型零影响。
        e = np.stack([np.linalg.norm(tri[:, 1] - tri[:, 0], axis=1),
                      np.linalg.norm(tri[:, 2] - tri[:, 1], axis=1),
                      np.linalg.norm(tri[:, 0] - tri[:, 2], axis=1)], axis=1)
        emax = e.max(axis=1)
        med = float(np.median(emax)) if len(emax) else 0.0
        on_plane = np.zeros(len(f), bool)
        for ax in range(3):
            on_plane |= (tri[:, :, ax] == 0).all(axis=1)
        if med > 0:
            keep &= ~(on_plane & (emax > med * 20))
        # 5) 巨型假面片（Urus 的主要残影）：tessellation 失败的曲面会被 AlToObj 换成
        #    世界原点附近的一团占位几何（坐标是 0/±5/±10/±17.6 这类整数格点），再把这团
        #    占位和真实车身缝成一群「扇形大三角面」——只有一个顶点在原点附近，另外两个
        #    甩到车头和车尾。Urus 实测只占约两成面数，却占几乎全部面积，渲染出来就是从
        #    车身横向射出、铺满整个视口的大薄片，模型被衬托成一个小点。
        #    判据分两层，都要求「至少一个顶点在原点占位簇附近，且最长边远大于正常网格」：
        #      a. 单面：最长边 > 5% 包围盒对角线
        #      b. 整片曲面：中位边长 > 1.8% 对角线、且九成以上三角形都挂着原点簇 → 整组剔除
        #    第 4 条只能清「三顶点严格落坐标平面」的盖板，挡不住这种斜着甩出去的扇形。
        gp = safe[vgood]
        diag = float(np.linalg.norm(gp.max(axis=0) - gp.min(axis=0))) or 1.0
        near = np.linalg.norm(tri, axis=2).min(axis=1) < diag * 0.08
        if diag > 0:
            # 门槛必须按「模型对角线」定，不能按「全局中位边长 × 常数」：0.01mm 弦高下
            # 整车中位边长只有 0.24，8 倍才 2mm，会把正常粗网格曲面一起删掉（实测删掉
            # 93% 面积、车头车尾整块消失）。占位假面片的边长是 25~270，正常曲面的粗面
            # 最多到 1.3% 对角线，取 5% 一刀切得干净。
            far = emax > diag * 0.05
            hole = near & far
            if len(g):
                gid, inv = np.unique(g, return_inverse=True)
                cnt = np.bincount(inv).astype(np.float64)
                near_frac = np.bincount(inv, weights=near.astype(np.float64)) / cnt
                order = np.argsort(inv, kind="stable")
                bnd = np.concatenate(([0], np.cumsum(cnt.astype(np.int64))))
                med_g = np.array([float(np.median(emax[order[bnd[k]:bnd[k + 1]]]))
                                  if bnd[k + 1] > bnd[k] else 0.0 for k in range(len(gid))])
                # 整片曲面都是占位：中位边长 > 1.8% 对角线（正常粗面 ≤1.3%）
                # 且九成以上三角形都挂着原点簇
                bad = (cnt >= 3) & (med_g > diag * 0.018) & (near_frac > 0.8)
                if bad.any():
                    hole |= bad[inv]
            n_hole = int(hole.sum())
            if n_hole:
                print("drop %d 巨型假面片 / %d 曲面（%.1f%% 面积）"
                      % (n_hole, int(np.unique(g[hole]).size),
                         100.0 * area2[hole].sum() / max(area2.sum(), 1e-9)), file=sys.stderr)
            keep &= ~hole
        f = f[keep]
        g = g[keep]
        if len(f) == 0:
            print("all faces degenerate after clean", file=sys.stderr)
            return 6

        if output_format == "cvm":
            # Preserve Alias's NURBS-face groups and build the browser mesh directly
            # from the cleaned triangles. No STL file is created in this web path.
            import cad_mesh_prep as MP
            # The default OBJ tessellation has already discarded the NURBS parameter
            # domains. Export the source B-spline control nets as a second OBJ and sample
            # their true U/V isoparms for the viewer's Alias wireframe mode.
            nurbs_path = os.path.join(work, "nurbs.obj")
            nurbs_lines = None
            try:
                proc = subprocess.run(
                    [altobj, "-c", "-i", os.path.abspath(src_path), "-o", nurbs_path, "-u", "2"],
                    cwd=work, capture_output=True, text=True, encoding="utf-8", errors="ignore", timeout=900)
                if proc.returncode == 0 and os.path.isfile(nurbs_path) and os.path.getsize(nurbs_path) > 100:
                    nurbs_lines = MP.read_alias_nurbs_isolines(nurbs_path)
                    print("Alias native isoparms: %d line segments" % (len(nurbs_lines) // 2), file=sys.stderr)
                else:
                    print("AlToObj -c surface export unavailable; using mesh fallback: %s"
                          % (proc.stderr or "")[-250:], file=sys.stderr)
            except Exception as e:
                print("AlToObj -c isoparm export failed: %r" % e, file=sys.stderr)
            built = MP.build_mesh_from_triangles(safe[f], face_groups=g,
                                                  stitch_tol=MP.DEFAULT_STITCH,
                                                  verbose=True, label="Alias WIRE",
                                                  nurbs_lines=nurbs_lines)
            MP.write_cvm1(out_stl, *built)
            n = int(built[0].get("tris", 0))
        else:
            write_binary_stl(out_stl, safe, f)
            # 曲面分组与 STL 面序严格一致：cad_mesh_prep 直接按序号对齐
            write_face_groups(out_stl, g)
            n = stl_triangle_count(out_stl)
            _write_srcinfo(out_stl, tol_req, tol_used)
        print("alias wire -> %d triangles / %d surfaces (tol %.4f)"
              % (n, len(np.unique(g)), tol_used))
        return 0 if n > 0 else 7
    except subprocess.TimeoutExpired:
        print("AlToObj timeout", file=sys.stderr)
        return 8
    except Exception as e:
        print("alias convert error: %r" % e, file=sys.stderr)
        return 9
    finally:
        shutil.rmtree(work, ignore_errors=True)


# --------------------------------------------------------------------------
# 上层接口：子进程调用封装
# --------------------------------------------------------------------------
def convert_to_stl(src_path, out_stl, timeout=300):
    """把 src_path 转 STL 到 out_stl（子进程执行）。返回 (ok, msg, triangles)。"""
    if not IS_WIN:
        return False, "仅 Windows 支持", -1
    if not os.path.exists(src_path):
        return False, "源文件不存在", -1
    if os.path.exists(out_stl):
        n = stl_triangle_count(out_stl)
        if n > 0 and cache_valid(out_stl, src_path):
            return True, "cached", n

    os.makedirs(os.path.dirname(os.path.abspath(out_stl)), exist_ok=True)
    # Alias WIRE 走原生 AlToObj（eDrawings 对纯曲面导不出实体面）
    worker_flag = "--worker-alias" if is_alias_wire(src_path) else "--worker"
    try:
        proc = subprocess.run(
            [sys.executable, os.path.abspath(__file__), worker_flag, src_path, out_stl],
            capture_output=True, text=True, encoding="utf-8", errors="ignore",
            timeout=timeout + 90,
        )
        err = (proc.stderr or "").strip()
    except subprocess.TimeoutExpired:
        return False, "转换超时", -1
    except Exception as e:
        return False, "启动转换进程失败: %r" % e, -1

    n = stl_triangle_count(out_stl)
    if n > 0:
        return True, "ok", n
    return False, ("转换失败 rc=%s %s" % (proc.returncode, err[-300:])).strip(), -1


if __name__ == "__main__":
    if len(sys.argv) >= 4 and sys.argv[1] == "--worker":
        sys.exit(_worker_main(sys.argv[2], sys.argv[3],
                              timeout=int(_cfg("CAD_TIMEOUT", "300"))))
    if len(sys.argv) >= 4 and sys.argv[1] == "--worker-alias":
        sys.exit(_alias_worker(sys.argv[2], sys.argv[3], tol=alias_tol()))
    if len(sys.argv) >= 4 and sys.argv[1] == "--worker-alias-cvm":
        tol = float(_cfg("ALIAS_WEB_TOL", "0.1"))
        sys.exit(_alias_worker(sys.argv[2], sys.argv[3], tol=tol, output_format="cvm"))
    if len(sys.argv) == 3 and sys.argv[1] == "--probe":
        ok, msg, n = convert_to_stl(sys.argv[2],
                                    os.path.splitext(sys.argv[2])[0] + "__mesh.stl")
        print("ok=%s msg=%s triangles=%s" % (ok, msg, n))
        sys.exit(0 if ok else 1)
    print("usage: python cad_mesh_bridge.py --worker <src> <out.stl>")
