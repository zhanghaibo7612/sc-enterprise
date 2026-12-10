# -*- coding: utf-8 -*-
"""网格分件：把整件 STL 按「连通块」拆成多个零件，供前端做零件树 / 逐件着色 / 逐件隐藏。

为什么这么做
------------
eDrawings 只导出二进制 STL（无节点、无材质、无图层名），Alias 的 OBJ 分组在
trimesh 合并时也丢了。STL 里唯一还保留的结构信息就是**几何连通性**：同一个实体
的三角面彼此共享顶点，不同零件之间不共享。所以用「共享顶点 → 并查集」即可把
一整块三角汤还原成若干块，正好对应分件。

实现要点
--------
- STL 是无索引三角汤，同一顶点在不同面里重复存储，浮点值可能有微差
  → 先按坐标量化（默认 1e-3 mm）焊接顶点，否则「面数 = 块数」。
- 本机没有 scipy / networkx，并查集用 numpy 向量化实现（路径减半 + 小根合并），
  1.2M 面 / 3.5M 顶点量级约数秒。
- 输出自定义二进制 CVP1，前端一次下载即可切片建 Mesh，不必逐件请求：
      magic b"CVP1" | uint32 metaLen | meta JSON(utf8, 4 字节对齐) | float32 顶点
  顶点是「每个三角面 9 个 float」的顺序（与 STL 的顶点顺序一致），已按零件排序，
  所以第 k 个零件对应 [start*9, (start+count)*9) 这段。

用法
----
    python cad_parts.py <in.stl> [out.json] [out.bin]
    python cad_parts.py --all <mesh_dir>        # 批量给缓存预生成
"""
import json
import os
import struct
import sys
import time

import numpy as np

MAGIC = b"CVP1"
STL_DTYPE = np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])


# --------------------------------------------------------------------------
# 读 STL
# --------------------------------------------------------------------------
def read_binary_stl(path):
    """返回 (normals (n,3) float32, verts (n,3,3) float32)。仅支持二进制 STL。"""
    size = os.path.getsize(path)
    if size < 84:
        raise ValueError("文件太小，不是有效 STL：%s" % path)
    with open(path, "rb") as f:
        head = f.read(84)
        n = struct.unpack("<I", head[80:84])[0]
        if 84 + n * 50 != size:
            # 可能是 ASCII STL 或截断文件
            raise ValueError("非二进制 STL（或文件不完整）：%s 声明 %d 面 / 实际 %d 字节" % (path, n, size))
        body = f.read(n * 50)
    arr = np.frombuffer(body, dtype=STL_DTYPE)
    return arr["n"], arr["v"]


# --------------------------------------------------------------------------
# 顶点焊接 + 连通块
# --------------------------------------------------------------------------
def weld_faces(verts, decimals=3):
    """按坐标量化焊接顶点，返回每个三角面的 3 个顶点索引 (n,3) int32。

    量化到 1e-3 mm：CATIA/Alias 导出的同一顶点坐标通常完全一致，取 3 位足够
    消掉浮点微差，又不会把相距 0.001mm 的不同点误合并。
    """
    flat = verts.reshape(-1, 3).astype(np.float64)
    keys = np.round(flat, decimals)
    _, inv = np.unique(keys, axis=0, return_inverse=True)
    return inv.reshape(-1, 3).astype(np.int32)


def _find(parent, x):
    """向量化并查集查找（路径减半）。parent 为 int32 数组。"""
    while True:
        p = parent[x]
        if np.array_equal(p, x):
            return x
        parent[x] = parent[p]
        x = parent[x]


def face_components(faces, nverts):
    """按共享顶点把三角面并成连通块，返回每个面的块号 (n,) int32（已压成 0..k-1）。"""
    parent = np.arange(nverts, dtype=np.int32)
    # 每个面的三条边
    ea = np.concatenate([faces[:, 0], faces[:, 1], faces[:, 2]])
    eb = np.concatenate([faces[:, 1], faces[:, 2], faces[:, 0]])
    for _ in range(128):
        ra = _find(parent, ea)
        rb = _find(parent, eb)
        m = ra != rb
        if not m.any():
            break
        lo = np.minimum(ra[m], rb[m])
        hi = np.maximum(ra[m], rb[m])
        parent[hi] = lo
    roots = _find(parent, faces[:, 0])
    _, labels = np.unique(roots, return_inverse=True)
    return labels.astype(np.int32)


# --------------------------------------------------------------------------
# 统计 + 输出
# --------------------------------------------------------------------------
def _part_stats(tris):
    """单块 (m,3,3) → 面积 / 有向体积 / 包围盒。"""
    a, b, c = tris[:, 0], tris[:, 1], tris[:, 2]
    cr = np.cross(b - a, c - a)
    area = float(np.linalg.norm(cr, axis=1).sum() * 0.5)
    vol = float(np.abs(np.einsum("ij,ij->i", a, cr).sum() / 6.0))
    mn = tris.reshape(-1, 3).min(axis=0)
    mx = tris.reshape(-1, 3).max(axis=0)
    return area, vol, [float(v) for v in mn], [float(v) for v in mx]


def split_parts(stl_path, json_out=None, bin_out=None, decimals=3, verbose=False):
    """拆分 STL 并写出 meta JSON + CVP1 二进制。返回 meta dict。"""
    t0 = time.time()
    normals, verts = read_binary_stl(stl_path)
    n = len(verts)
    if n == 0:
        raise ValueError("STL 没有三角面")
    faces = weld_faces(verts, decimals)
    labels = face_components(faces, int(faces.max()) + 1)

    # 按块号稳定排序 → 每块在文件里连续
    order = np.argsort(labels, kind="stable")
    srt = labels[order]
    uniq, starts, counts = np.unique(srt, return_index=True, return_counts=True)

    parts = []
    for i in range(len(uniq)):
        s, c = int(starts[i]), int(counts[i])
        tris = verts[order[s:s + c]]
        area, vol, mn, mx = _part_stats(tris)
        parts.append({
            "id": i, "start": s, "count": c,
            "name": "零件 %d" % (i + 1),
            "area": round(area, 3), "vol": round(vol, 3),
            "bbox": [round(v, 3) for v in mn + mx],
        })
    # 先按面数排一次（大件在前），只为给命名一个稳定的遍历顺序
    parts.sort(key=lambda p: -p["count"])
    cursor = 0
    for i, p in enumerate(parts):
        p["id"] = i
        p["name"] = "零件 %d" % (i + 1)
        p["start"] = cursor
        cursor += p["count"]

    # 自动识别命名：按几何特征给每个分件起名字（源文件里没有可读名称，见 cad_part_names.py）
    import cad_part_names as PN
    naming = PN.auto_names(parts)

    # 再按语义归组排一次：车身 → 四轮 → 覆盖件 → 灯 → 内饰 → 底盘 → 钣件/小件
    # 零件树因此天然是「总成在前、碎件在后」，不同组之间不会互相穿插
    rank = {}
    for i, r in enumerate((PN.ROLE_BODY, PN.ROLE_TIRE, PN.ROLE_RIM, PN.ROLE_BRAKE, PN.ROLE_HUB,
                           PN.ROLE_SKIN, PN.ROLE_GLASS, PN.ROLE_DOOR, PN.ROLE_SPOILER,
                           PN.ROLE_LAMP, PN.ROLE_CABIN, PN.ROLE_UNDER,
                           PN.ROLE_PANEL, PN.ROLE_BRACKET, PN.ROLE_SMALL)):
        rank[r] = i
    parts.sort(key=lambda p: (rank.get(p.get("role"), 99), p["name"], -p["area"]))
    PN.dedupe_names(parts)        # 排序之后再编号，括号序号才跟列表顺序一致
    cursor = 0
    for i, p in enumerate(parts):
        p["id"] = i
        p["start"] = cursor
        cursor += p["count"]

    meta = {
        "version": 5,
        "tris": n,
        "parts": parts,
        "naming": naming,
        "unit": "mm",
        "up": "Z",
        "weld": decimals,
        "cost": round(time.time() - t0, 2),
    }

    real_bin = None
    if bin_out:
        real_bin = _write_bin(bin_out, meta, verts[order], normals[order])
    if json_out:
        _write_json(json_out, meta)
    if verbose:
        print("split %s -> %d parts / %d tris in %.2fs (%s naming: %d semantic)"
              % (os.path.basename(stl_path), len(parts), n, time.time() - t0,
                 naming["mode"], naming["semantic"]))
    if real_bin and os.path.abspath(real_bin) != os.path.abspath(bin_out or ""):
        # 正式缓存被占用，退到了备名：只告诉调用方本次读哪个文件，不写进 meta 落盘
        meta["_bin_fallback"] = real_bin
    return meta


def _commit(tmp, dst, tries=12, delay=0.25):
    """把 tmp 提交成 dst，返回**实际可用的路径**。

    Windows 上 os.replace 会因为目标文件「正在被别的句柄读」而抛
    PermissionError(5)：/parts 用 FileResponse 流式发送 40MB 分件包，传输期间
    文件是打开的；用户连点「重新拆分」、或前端并发重试时，新算出来的 tmp 就替换
    不进去，一路冒到接口变成 500。另外刚写完的大文件常被 Defender 实时扫描短暂
    锁定，同样会返回 5。

    所以这里先重试（最多 ~3s，足够等一次扫描/传输结束）；还不行就把 tmp 落成
    带进程号+时间戳的备名，让**本次请求照样能拿到正确数据**，正式缓存留待下次重建。
    """
    for _ in range(tries):
        try:
            os.replace(tmp, dst)
            return dst
        except OSError:
            time.sleep(delay)
    alt = "%s.%d.%d.new" % (dst, os.getpid(), int(time.time() * 1000))
    os.replace(tmp, alt)
    return alt


def _write_json(path, meta):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, separators=(",", ":"))
    return _commit(tmp, path)


def _write_bin(path, meta, verts, normals):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    raw = json.dumps(meta, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    pad = (-len(raw)) % 4
    raw += b" " * pad
    pos = np.ascontiguousarray(verts.reshape(-1), dtype="<f4")
    nrm = np.ascontiguousarray(normals.reshape(-1), dtype="<f4")
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(MAGIC)
        f.write(struct.pack("<I", len(raw)))
        f.write(raw)
        f.write(pos.tobytes())
        f.write(nrm.tobytes())
    return _commit(tmp, path)


def read_bin_header(path):
    """读 CVP1 头部（供服务端校验/调试），返回 meta。"""
    with open(path, "rb") as f:
        magic = f.read(4)
        if magic != MAGIC:
            raise ValueError("不是 CVP1 文件：%s" % path)
        n = struct.unpack("<I", f.read(4))[0]
        raw = f.read(n)
    return json.loads(raw.decode("utf-8"))


def bin_size_ok(path, tris):
    """bin 长度是否与三角面数自洽（每面 9 float 位置 + 9 float 法线 = 72 字节）。

    用来挡住「bin 已换成新版、json 还是旧版」这种半截状态——两者 parts/start
    对不上时前端会把零件切错位，比直接报错更难查。
    """
    try:
        with open(path, "rb") as f:
            if f.read(4) != MAGIC:
                return False
            n = struct.unpack("<I", f.read(4))[0]
        return os.path.getsize(path) == 8 + n + 72 * int(tris)
    except Exception:
        return False


def bin_matches_json(bin_path, meta):
    """bin 内嵌的 meta 是否与 sidecar json 完全一致（长度 + 面数 + 每块 id/start/count/name）。

    长度自洽不够：同一个 STL 重算两次长度一样但零件顺序变了，前端照样切错位。
    """
    if not bin_size_ok(bin_path, meta.get("tris", 0)):
        return False
    try:
        head = read_bin_header(bin_path)
    except Exception:
        return False
    if int(head.get("tris") or 0) != int(meta.get("tris") or 0):
        return False
    a, b = head.get("parts") or [], meta.get("parts") or []
    if len(a) != len(b):
        return False
    for x, y in zip(a, b):
        if (x.get("id") != y.get("id") or x.get("start") != y.get("start")
                or x.get("count") != y.get("count") or x.get("name") != y.get("name")):
            return False
    return True


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def _paths_for(stl_path):
    base = os.path.splitext(stl_path)[0]
    return base + ".parts.json", base + ".parts.bin"


if __name__ == "__main__":
    args = [a for a in sys.argv[1:]]
    if not args:
        print(__doc__)
        sys.exit(1)
    if args[0] == "--all":
        root = args[1] if len(args) > 1 else "data/meshes"
        files = sorted(f for f in os.listdir(root) if f.lower().endswith(".stl"))
        for name in files:
            p = os.path.join(root, name)
            js, bn = _paths_for(p)
            if os.path.exists(bn) and os.path.getmtime(bn) >= os.path.getmtime(p):
                print("skip %s（已缓存）" % name)
                continue
            try:
                split_parts(p, js, bn, verbose=True)
            except Exception as e:
                print("fail %s: %r" % (name, e))
        sys.exit(0)

    src = args[0]
    js = args[1] if len(args) > 1 else _paths_for(src)[0]
    bn = args[2] if len(args) > 2 else _paths_for(src)[1]
    split_parts(src, js, bn, verbose=True)
