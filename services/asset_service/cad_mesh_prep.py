# -*- coding: utf-8 -*-
"""网格预处理：STL 三角汤 -> 可直接给 three.js 用的「索引几何 + 平滑法线 + 硬边线」。

为什么需要
----------
1. STL 没有索引、没有共享顶点，前端渲染前必须自己 mergeVertices + computeVertexNormals。
   面数一旦上到几十万，这段 JS 会卡主线程 5-10 秒，而且几何精度越高卡得越久。
2. 全平滑法线会把硬边（台阶、开孔边缘）也抹圆，模型看着像塑料；全 flat 又满身三角块。
   正确做法是「按二面角分组」：曲面内相邻面共用平滑法线，超过阈值的硬边拆开顶点。

这里用 numpy 一次算好并缓存，前端下载即用，零解析开销。

输出格式 CVM1（小端）
--------------------
    char[4]  magic 'CVM1'
    u32      version = 1
    u32      nVerts / nIdx / nEdge / metaLen
    utf8     meta JSON（4 字节对齐）
    f4[3*V]  positions（原始 CAD 坐标，未做轴向转换）
    f4[3*V]  normals
    u32[I]   indices
    u32[E]   edges（成对的顶点索引，用于画「真正的硬边」线框）
    u32[T]   patch（v2 起，每个三角面属于哪个 CAD 曲面）
    u32[2Q]  quadEdges（v3 起，相邻共面三角配对后的四边形外框边，画方形/NURBS 近似线框）

用法
----
    python cad_mesh_prep.py <in.stl> [out.bin]
"""
import json
import os
import struct
import sys
import time

import numpy as np

from cad_parts import read_binary_stl, weld_faces, _find

MAGIC = b"CVM1"
FORMAT_VERSION = 10      # v10：有理 NURBS 权重与加密 Alias 等参线
QUAD_COS = 0.985         # ≈10°：三角对跨对角线二面角小于它才配成四边形
DEFAULT_ANGLE = 34.0     # 二面角超过该值视为硬边（度）
DEFAULT_STITCH = 0.25    # 相邻曲面片视觉缝合半径（mm）


def _read_face_groups(stl_path, ntri):
    """STL 旁边的曲面分组 sidecar（Alias 路径才有）；读不到就返回 None。"""
    try:
        from cad_mesh_bridge import read_face_groups
        return read_face_groups(stl_path, ntri)
    except Exception:
        return None


def _stitch_normals(normals, pos, groups, tol):
    """视觉缝合：Alias 的构造曲面是互相搭接的片，边界顶点不重合（各算各的法线），
    渲染时接缝处会出现一条黑影，看着像模型裂开。这里把相距 < tol 的边界顶点
    法线互相平均（只动法线、不动几何），光照连续后缝隙就看不出来了。

    normals: (n,3) float32，就地修改；groups: 可参与缝合的顶点索引集合。
    """
    if tol <= 0 or len(groups) < 2:
        return 0
    gp = pos[groups]
    cell = float(tol)
    ijk = np.floor(gp / cell).astype(np.int64)
    ijk -= ijk.min(axis=0)
    dims = ijk.max(axis=0) + 2
    base = (ijk[:, 0] * dims[1] + ijk[:, 1]) * dims[2] + ijk[:, 2]
    order = np.argsort(base, kind="stable")
    sb = base[order]

    left, right = [], []
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dz in (-1, 0, 1):
                key = base + (dx * dims[1] + dy) * dims[2] + dz
                idx = np.searchsorted(sb, key)
                idx = np.clip(idx, 0, len(sb) - 1)
                ok = sb[idx] == key
                if not ok.any():
                    continue
                i = np.nonzero(ok)[0]
                j = order[idx[ok]]
                d = np.linalg.norm(gp[i] - gp[j], axis=1)
                keep = (d < tol) & (i != j)
                left.append(i[keep])
                right.append(j[keep])
    if not left:
        return 0
    a = np.concatenate(left)
    b = np.concatenate(right)

    # 并查集合并近邻对
    parent = np.arange(len(groups), dtype=np.int64)
    for _ in range(64):
        ra = _find(parent, a)
        rb = _find(parent, b)
        m = ra != rb
        if not m.any():
            break
        parent[np.maximum(ra[m], rb[m])] = np.minimum(ra[m], rb[m])
    root = _find(parent, np.arange(len(groups), dtype=np.int64))
    # 每组的法线和（利用未归一化向量做加权）→ 平均后写回
    nsum = np.zeros((len(groups), 3), dtype=np.float64)
    np.add.at(nsum, root, normals[groups].astype(np.float64))
    ln = np.linalg.norm(nsum, axis=1)
    ln[ln == 0] = 1.0
    avg = nsum / ln[:, None]
    normals[groups] = avg[root].astype(np.float32)
    return int((root != np.arange(len(groups))).sum())



def _weld_unique(flat, decimals=3):
    """比 np.unique(axis=0) 更快：把 3 个 float 拼成单键做 unique。"""
    k = np.ascontiguousarray(np.round(flat.astype(np.float64), decimals) + 0.0)
    view = k.view([("x", "<f8"), ("y", "<f8"), ("z", "<f8")]).ravel()
    uniq, inv = np.unique(view, return_inverse=True)
    pos = np.stack([uniq["x"], uniq["y"], uniq["z"]], axis=1).astype(np.float32)
    return pos, inv.astype(np.int64)


def build_quad_edges(faces, ni, f1, f2, v1, v2, cos, grp, nvert, cos_thr=QUAD_COS):
    """把细分的三角网重新配成四边形，返回四边形网格的边（成对顶点索引）。

    Alias/CATIA 的 NURBS 曲面 tessellation 后都是三角面，但每块曲面内部其实是
    规则的四边形网格沿对角线切成两半。把共享对角线且几乎共面（二面角 <10°）、
    又属于同一平滑组的两个三角面重新配对，丢掉对角线只画外框，线框就恢复成
    "方形" 网格——这是从三角汤能还原出的最接近原始 NURBS 控制网的显示方式。

    每个三角面最多配一次：候选按共面程度排序后贪心挑选，几何运算全部向量化，
    Python 循环只做「这个面用没用过」的标记。
    """
    ntri = len(faces)
    if not ntri:
        return np.zeros(0, dtype=np.uint32)
    cand = (cos > cos_thr) & (grp[f1] == grp[f2])
    if not cand.any():
        return np.zeros(0, dtype=np.uint32)
    # 候选保持原始面序（不要按 cos 排序！）：Alias 是按行栅格化输出三角面的，
    # 面序近似空间行序，前端才能按 stride 抽出一个整齐的方形网而不是随机散点。
    a_f = f1[cand]; b_f = f2[cand]
    av = v1[cand]; bv = v2[cand]

    # 两个三角面各自不在共享边上的那个顶点（转成新顶点索引）
    def third_new(fs, u, w):
        mask = (faces[fs] != u[:, None]) & (faces[fs] != w[:, None])
        return ni[fs, np.argmax(mask, axis=1)]

    ta = third_new(a_f, av, bv)
    tb = third_new(b_f, av, bv)
    # 共享边两端在新顶点编号里的索引（同一平滑组里两面用的是同一个新顶点）
    va = ni[a_f, np.argmax(faces[a_f] == av[:, None], axis=1)]
    vb = ni[a_f, np.argmax(faces[a_f] == bv[:, None], axis=1)]

    used = np.zeros(ntri, dtype=bool)
    e0, e1 = [], []
    for k in range(len(a_f)):
        fa, fb = int(a_f[k]), int(b_f[k])
        if used[fa] or used[fb]:
            continue
        used[fa] = used[fb] = True
        x, y, z, w = int(ta[k]), int(va[k]), int(tb[k]), int(vb[k])
        # 四边形的四条外框边，共享对角线 (va,vb) 不画
        e0.extend((x, y, z, w)); e1.extend((y, z, w, x))
    if not e0:
        return np.zeros(0, dtype=np.uint32)
    # 按配对顺序输出，每 4 条边是一个完整四边形——前端可以按 stride 抽样出
    # 稀疏但整齐的方形网。去重会打乱顺序，细网格上比多画几条重复边更糟。
    return np.column_stack([e0, e1]).reshape(-1).astype(np.uint32)


def build_coarse_grid(pos, faces, patch, cells=22, min_faces=16, max_patches=420):
    """给每个较大的 CAD 曲面拟合一张稀疏四边形网（NURBS 等参线近似）。

    0.01mm 弦高下真实三角只有零点几毫米，把每片四边形都画出来是一团绿雾，按面序
    抽样也只是散点。这里对每张曲面做 PCA 取主方向，把顶点投影到 UV 平面后栅格化，
    相邻栅格连横线/竖线——正好像 CATIA 里 NURBS 曲面的等参线网，一眼能看出曲面
    分块和走向。返回线段端点坐标（CAD 毫米），不依赖顶点索引，分件模式也能画。
    """
    nface = int(patch.max()) + 1 if len(patch) else 0
    if not nface:
        return np.zeros(0, dtype=np.float32)
    sizes = np.bincount(patch, minlength=nface)
    order = np.argsort(-sizes)[:max_patches]
    segs = []
    for pid in order:
        if sizes[pid] < min_faces:
            continue
        vid = np.unique(faces[patch == pid].reshape(-1))
        pts = pos[vid].astype(np.float64)
        if len(pts) < 12:
            continue
        ctr = pts.mean(axis=0)
        x = pts - ctr
        eigval, eigvec = np.linalg.eigh(x.T @ x / len(x))
        ax = eigvec[:, np.argsort(eigval)[::-1][:2]]
        u, v = x @ ax[:, 0], x @ ax[:, 1]
        du, dv = u.max() - u.min(), v.max() - v.min()
        if du < 1e-6 or dv < 1e-6:
            continue
        iu = np.clip(np.round((u - u.min()) / du * (cells - 1)).astype(int), 0, cells - 1)
        iv = np.clip(np.round((v - v.min()) / dv * (cells - 1)).astype(int), 0, cells - 1)
        acc = np.zeros((cells, cells, 3), dtype=np.float64)
        cnt = np.zeros((cells, cells), dtype=np.int32)
        np.add.at(acc, (iu, iv), x)
        np.add.at(cnt, (iu, iv), 1)
        occ = cnt > 0
        for axis in (0, 1):
            a, b = (occ[:-1, :], occ[1:, :]) if axis == 0 else (occ[:, :-1], occ[:, 1:])
            ii, jj = np.nonzero(a & b)
            for i, j in zip(ii, jj):
                p0 = ctr + acc[i, j] / cnt[i, j]
                p1 = ctr + (acc[i + 1, j] if axis == 0 else acc[i, j + 1]) / (
                    cnt[i + 1, j] if axis == 0 else cnt[i, j + 1])
                segs.append((p0, p1))
        if len(segs) > 120000:
            break
    return np.asarray(segs, dtype=np.float32).reshape(-1, 3) if segs else np.zeros(0, dtype=np.float32)


def build_mesh(stl_path, angle_deg=DEFAULT_ANGLE, decimals=3, stitch_tol=DEFAULT_STITCH, verbose=False):
    t0 = time.time()
    _, verts = read_binary_stl(stl_path)
    tris = verts.reshape(-1, 3, 3)
    fgrp = _read_face_groups(stl_path, len(tris))
    return build_mesh_from_triangles(tris, face_groups=fgrp, angle_deg=angle_deg,
                                     decimals=decimals, stitch_tol=stitch_tol,
                                     verbose=verbose, label=os.path.basename(stl_path), t0=t0)


def build_mesh_from_triangles(tris, face_groups=None, angle_deg=DEFAULT_ANGLE, decimals=3,
                              stitch_tol=DEFAULT_STITCH, verbose=False, label="Alias OBJ", t0=None,
                              nurbs_lines=None):
    """Build the viewer CVM1 geometry directly from Alias OBJ triangles, without STL."""
    if t0 is None:
        t0 = time.time()
    tris = np.asarray(tris, dtype=np.float64).reshape(-1, 3, 3)
    ntri = len(tris)

    # --- 焊接顶点 ---------------------------------------------------------
    pos, inv = _weld_unique(tris.reshape(-1, 3), decimals)
    faces = inv.reshape(-1, 3)              # (T,3) 顶点索引
    nv = len(pos)

    # --- 面法线（保留长度=2*面积，天然按面积加权）-------------------------
    a = pos[faces[:, 0]]
    b = pos[faces[:, 1]]
    c = pos[faces[:, 2]]
    fn = np.cross(b - a, c - a)
    ln = np.linalg.norm(fn, axis=1)
    ln[ln == 0] = 1.0
    fnu = fn / ln[:, None]

    # --- 边表：每条无向边 -> 相邻面 ---------------------------------------
    e0 = np.concatenate([faces[:, 0], faces[:, 1], faces[:, 2]])
    e1 = np.concatenate([faces[:, 1], faces[:, 2], faces[:, 0]])
    fid = np.concatenate([np.arange(ntri)] * 3)
    lo = np.minimum(e0, e1)
    hi = np.maximum(e0, e1)
    ekey = lo.astype(np.int64) * nv + hi
    order = np.argsort(ekey, kind="stable")
    ekey_s = ekey[order]
    uniq_e, start, cnt = np.unique(ekey_s, return_index=True, return_counts=True)
    # 只处理恰好两个面共享的边（流形边）
    shared = cnt == 2
    si = start[shared]
    f1 = fid[order[si]]
    f2 = fid[order[si + 1]]
    v1 = lo[order[si]]
    v2 = hi[order[si]]

    # --- 二面角 -> 硬边 ---------------------------------------------------
    cos = np.einsum("ij,ij->i", fnu[f1], fnu[f2])
    hard = cos < np.cos(np.radians(angle_deg))

    # --- 面级并查集 -------------------------------------------------------
    # 两种「同属一个 CAD 面」的证据：
    #   a) 来自同一个 Alias NURBS 曲面（OBJ 的 g 分组，随 STL 一起用 sidecar 传过来）；
    #   b) 相邻且二面角小于阈值（同一块面板被拆成几个曲面，比如左右对称两半）。
    parent = np.arange(ntri, dtype=np.int32)
    ea = f1[~hard]
    eb = f2[~hard]
    fgrp = face_groups
    if fgrp is not None:
        # 同一曲面的所有三角面连起来：按 group 排序后相邻两两合并
        go = np.argsort(fgrp, kind="stable")
        gs = fgrp[go]
        same = gs[1:] == gs[:-1]
        ea = np.concatenate([ea, go[:-1][same]]).astype(np.int64)
        eb = np.concatenate([eb, go[1:][same]]).astype(np.int64)
    for _ in range(64):
        ra = _find(parent, ea)
        rb = _find(parent, eb)
        m = ra != rb
        if not m.any():
            break
        nod_lo = np.minimum(ra[m], rb[m])
        nod_hi = np.maximum(ra[m], rb[m])
        parent[nod_hi] = nod_lo
    grp = _find(parent, np.arange(ntri, dtype=np.int32))

    # 每个连通块 = 一个 CAD 面；压成 0..P-1 的连续编号供前端按面拾取
    _, patch = np.unique(grp, return_inverse=True)
    patch = patch.reshape(-1).astype(np.uint32)
    nface = int(patch.max()) + 1 if ntri else 0

    # --- 平滑组 × 顶点 -> 新顶点 -----------------------------------------
    key = grp[faces].astype(np.int64) * nv + faces          # (T,3)
    flatkey = key.reshape(-1)
    ukey, ninv = np.unique(flatkey, return_inverse=True)
    new_pos = pos[(ukey % nv)]
    ni = ninv.reshape(-1, 3)                    # 老面角 -> 新顶点索引
    new_idx = ni.astype(np.uint32)
    nv2 = len(ukey)

    # 法线：组内该顶点所有相邻面法线累加（面积加权）再归一化
    acc = np.zeros((nv2, 3), dtype=np.float64)
    np.add.at(acc, new_idx.reshape(-1), np.repeat(fn, 3, axis=0))
    nl = np.linalg.norm(acc, axis=1)
    nl[nl == 0] = 1.0
    new_nrm = (acc / nl[:, None]).astype(np.float32)

    # --- 视觉缝合：让相邻曲面片的边界法线连续，消除接缝黑影 ---------------
    stitched = 0
    if stitch_tol > 0:
        bnd = np.zeros(nv, dtype=bool)
        bk = uniq_e[cnt == 1]
        bnd[(bk // nv)] = True
        bnd[(bk % nv)] = True
        orig_of_copy = (ukey % nv).astype(np.int64)
        copies = np.bincount(orig_of_copy, minlength=nv)
        cand = bnd[orig_of_copy] & (copies[orig_of_copy] == 1)
        if cand.any():
            idxs = np.nonzero(cand)[0]
            stitched = _stitch_normals(new_nrm, new_pos, idxs, stitch_tol)

    # --- 边线：硬边 + 曲面片边界 ------------------------------------------
    # 参考 CATIA 的「着色 + 边线」：车身面板的分界（引擎盖/车门/翼子板）来自
    # Alias 的 NURBS 曲面分组，属于不同曲面的共享边就是面板缝，必须画出来。
    # 只看二面角会漏掉「相邻但共面」的曲面片，模型就成了没有分件线的塑料壳。
    seam = grp[f1] != grp[f2]
    hidx = np.nonzero(hard | seam)[0]
    if len(hidx):
        hf1 = f1[hidx]
        hf2 = f2[hidx]
        hv1 = v1[hidx]
        hv2 = v2[hidx]
        i1a = ni[hf1, np.argmax(faces[hf1] == hv1[:, None], axis=1)]
        i1b = ni[hf1, np.argmax(faces[hf1] == hv2[:, None], axis=1)]
        i2a = ni[hf2, np.argmax(faces[hf2] == hv1[:, None], axis=1)]
        i2b = ni[hf2, np.argmax(faces[hf2] == hv2[:, None], axis=1)]
        edges = np.column_stack([i1a, i1b, i2a, i2b]).reshape(-1).astype(np.uint32)
    else:
        edges = np.zeros(0, dtype=np.uint32)

    # --- 四边形网格线：三角两两配对还原 NURBS 的规则方形控制网 -------------
    qedges = build_quad_edges(faces, ni, f1, f2, v1, v2, cos, grp, nv2)
    # Alias WIRE 可直接导出原始 B-spline 曲面并采样其等参线；普通 STL 仍使用旧的
    # PCA 网格近似。Alias 有原生线时绝不混入 PCA 生成的断裂假线。
    coarse = (np.asarray(nurbs_lines, dtype=np.float32).reshape(-1, 3)
              if nurbs_lines is not None and len(nurbs_lines)
              else build_coarse_grid(pos, faces, patch))

    meta = {
        "version": FORMAT_VERSION, "tris": int(ntri), "verts": int(nv2),
        "edges": int(len(edges) // 2), "quadEdges": int(len(qedges) // 2),
        "coarseSegs": int(len(coarse) // 2),
        "angle": angle_deg, "faces": nface,
        "stitch": stitch_tol, "stitched": int(stitched),
        "weld": decimals, "unit": "mm", "up": "Z",
        "cost": round(time.time() - t0, 2),
    }
    if verbose:
        print("prep %s -> %d tris / %d verts / %d edge segs / %d quad segs / %d coarse segs / %d faces in %.2fs"
              % (label, ntri, nv2, len(edges) // 2,
                 len(qedges) // 2, len(coarse) // 2, nface, time.time() - t0))
    return meta, new_pos.astype(np.float32), new_nrm, new_idx, edges, patch, qedges, coarse


def read_alias_nurbs_isolines(obj_path, lines_per_direction=1, samples=32,
                              min_extent=0.25, max_segments=2000000):
    """Read AlToObj ``-c`` B-spline surfaces and sample real U/V isoparametric curves.

    AlToObj's default polygon export loses surface parameterization. Its ``-c`` mode
    writes OBJ ``cstype/deg/surf/parm`` records with the original control nets and knot
    vectors; these curves follow Alias surfaces instead of guessing a grid from triangles.
    """
    import re
    verts, surfaces = [], []
    current = None

    def record_surface(s):
        if not s or not s.get("control") or not s.get("ku") or not s.get("kv"):
            return
        p, q = s.get("degree", (0, 0))
        nu, nv = len(s["ku"]) - p - 1, len(s["kv"]) - q - 1
        if p < 1 or q < 1 or nu < p + 1 or nv < q + 1 or len(s["control"]) != nu * nv:
            return
        s["degree"] = (p, q); s["shape"] = (nu, nv)
        surfaces.append(s)

    def continuation(first, rows, index):
        parts = []
        raw = first
        while True:
            more = raw.rstrip().endswith("\\")
            parts.append(raw.rstrip().rstrip("\\").strip())
            if not more or index >= len(rows): break
            raw = rows[index]
            index += 1
        return " ".join(parts), index

    with open(obj_path, "r", encoding="utf-8", errors="ignore") as f:
        rows = f.readlines()
    i = 0
    while i < len(rows):
        line = rows[i].strip(); i += 1
        if line.startswith("v "):
            try:
                # OBJ 的可选第 4 个分量是齐次权重。Alias 圆弧、轮拱等曲面
                # 普遍使用非单位权重；丢掉它会让采样线偏离原 NURBS 曲面。
                values = [float(x) for x in line.split()[1:5]]
                if len(values) < 4: values.append(1.0)
                verts.append(values[:4])
            except (ValueError, IndexError): pass
        elif line.startswith("deg ") and current is not None:
            try: current["degree"] = tuple(map(int, line.split()[1:3]))
            except ValueError: pass
        elif line.startswith("surf ") and current is not None:
            raw, i = continuation(line, rows, i)
            tok = raw.split()
            try:
                current["domain"] = tuple(map(float, tok[1:5]))
                current["control"] = [int(x) - 1 for x in tok[5:]]
            except ValueError: current["control"] = []
        elif line.startswith("parm u ") and current is not None:
            raw, i = continuation(line, rows, i)
            try: current["ku"] = list(map(float, raw.split()[2:]))
            except ValueError: current["ku"] = []
        elif line.startswith("parm v ") and current is not None:
            raw, i = continuation(line, rows, i)
            try: current["kv"] = list(map(float, raw.split()[2:]))
            except ValueError: current["kv"] = []
        elif line == "cstype bspline":
            record_surface(current); current = {"degree": (0, 0)}
        elif line == "end":
            record_surface(current); current = None
    record_surface(current)
    if not surfaces or not verts:
        return np.zeros((0, 3), dtype=np.float32)

    v = np.asarray(verts, dtype=np.float64)
    out = []

    def basis(u, knots, degree, count):
        # Cox–de Boor recurrence, including the right endpoint of a clamped domain.
        n0 = len(knots) - 1
        b = np.zeros(n0, dtype=np.float64)
        if u >= knots[count]: b[count - 1] = 1.0
        else:
            for k in range(min(count, n0)):
                if knots[k] <= u < knots[k + 1]: b[k] = 1.0
        for d in range(1, degree + 1):
            nxt = np.zeros(n0 - d, dtype=np.float64)
            for k in range(len(nxt)):
                a = knots[k + d] - knots[k]
                c = knots[k + d + 1] - knots[k + 1]
                if a: nxt[k] += (u - knots[k]) / a * b[k]
                if c: nxt[k] += (knots[k + d + 1] - u) / c * b[k + 1]
            b = nxt
        return b[:count]

    # Adaptive samples: cap total segments by BUDGET, never hard-truncate mid-way.
    # Hard truncation (old behaviour) left later surfaces with no lines at all and
    # produced a broken wireframe on big assemblies (e.g. Urus). Each surface gets
    # 2 directions * lines_per_direction isoparms; divide the budget evenly.
    n_eff = max(1, len(surfaces))
    per_line = max(6, int(max_segments / (n_eff * 2 * lines_per_direction)) + 1)
    adaptive_samples = max(6, min(samples, per_line))

    for s in surfaces:
        p, q = s["degree"]; nu, nv = s["shape"]
        ctrl_idx = np.asarray(s["control"], dtype=np.int64)
        if ctrl_idx.min(initial=0) < 0 or ctrl_idx.max(initial=-1) >= len(v): continue
        ctrl_h = v[ctrl_idx].reshape((nu, nv, 4))
        weights = ctrl_h[:, :, 3]
        ctrl = ctrl_h[:, :, :3]
        if np.linalg.norm(np.ptp(ctrl.reshape(-1, 3), axis=0)) < min_extent: continue
        u0, u1, v0, v1 = s["domain"]
        if not (u1 > u0 and v1 > v0): continue
        tu, tv = np.asarray(s["ku"]), np.asarray(s["kv"])
        for axis in (0, 1):
            fixed_lo, fixed_hi = (u0, u1) if axis == 0 else (v0, v1)
            varying_lo, varying_hi = (v0, v1) if axis == 0 else (u0, u1)
            fixed_knots, varying_knots = (tu, tv) if axis == 0 else (tv, tu)
            fixed_deg, varying_deg = (p, q) if axis == 0 else (q, p)
            fixed_count, varying_count = (nu, nv) if axis == 0 else (nv, nu)
            # Sample isoparms at EVENLY SPACED parameter positions, not at the source
            # knot values. Alias knots cluster heavily near detail areas (wheel arches,
            # character lines); using them directly stacks short lines in those spots and
            # leaves the rest of the surface bare — the wireframe looks broken/fragmented.
            # Even fractions across the whole domain give complete, well-spaced curves
            # that read like the surface's U/V flow.
            fixed_vals = [fixed_lo + (fixed_hi - fixed_lo) * k / (lines_per_direction + 1)
                          for k in range(1, lines_per_direction + 1)]
            for fixed in fixed_vals:
                bf = basis(fixed, fixed_knots, fixed_deg, fixed_count)
                pts = []
                for t in np.linspace(varying_lo, varying_hi, adaptive_samples):
                    bv = basis(float(t), varying_knots, varying_deg, varying_count)
                    bu, bv2 = (bf, bv) if axis == 0 else (bv, bf)
                    basis_w = bu[:, None] * bv2[None, :] * weights
                    denom = basis_w.sum()
                    point = np.einsum("ij,ijc->c", basis_w, ctrl) / denom if abs(denom) > 1e-14 else np.zeros(3)
                    pts.append(point)
                pts = np.asarray(pts)
                # Three.js LineSegments consumes pairs; split each sampled iso into segments.
                out.extend(np.stack((pts[:-1], pts[1:]), axis=1).reshape(-1, 3))
                if len(out) // 2 >= max_segments: break
            if len(out) // 2 >= max_segments: break
        if len(out) // 2 >= max_segments: break
    return np.asarray(out, dtype=np.float32).reshape(-1, 3) if out else np.zeros((0, 3), dtype=np.float32)


def write_cvm1(path, meta, pos, nrm, idx, edges, patch=None, qedges=None, coarse=None):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    raw = json.dumps(meta, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    raw += b" " * ((-len(raw)) % 4)
    hdr = struct.pack("<4sIIIII", MAGIC, FORMAT_VERSION, len(pos), len(idx.reshape(-1)),
                      len(edges), len(raw))
    # 唯一临时名：并发转换同一素材时固定 .tmp 会互相踩踏；Windows 上目标文件
    # 若正被 eDrawings/旧 worker 占用，os.replace 会 WinError 5，需重试。
    tmp = "%s.%d.tmp" % (path, os.getpid())
    with open(tmp, "wb") as f:
        f.write(hdr)
        f.write(raw)
        f.write(np.ascontiguousarray(pos, dtype="<f4").tobytes())
        f.write(np.ascontiguousarray(nrm, dtype="<f4").tobytes())
        f.write(np.ascontiguousarray(idx, dtype="<u4").reshape(-1).tobytes())
        f.write(np.ascontiguousarray(edges, dtype="<u4").tobytes())
        if patch is not None:
            f.write(np.ascontiguousarray(patch, dtype="<u4").reshape(-1).tobytes())
        if qedges is not None:
            f.write(np.ascontiguousarray(qedges, dtype="<u4").tobytes())
        if coarse is not None:
            f.write(np.ascontiguousarray(coarse, dtype="<f4").tobytes())
    # 目标若被占用，短暂重试；仍失败则清掉目标再试一次（缓存损坏可直接重建）。
    last = None
    for attempt in range(6):
        try:
            os.replace(tmp, path)
            break
        except PermissionError as e:
            last = e
            if attempt == 2:
                try: os.remove(path)
                except OSError: pass
            time.sleep(0.4 * (attempt + 1))
    else:
        raise last


def cvm1_version(path):
    """读 CVM1 头里的版本号；不是 CVM1 或读不到返回 0。"""
    try:
        with open(path, "rb") as f:
            h = f.read(8)
        if len(h) < 8 or h[:4] != MAGIC:
            return 0
        return int(struct.unpack("<I", h[4:8])[0])
    except Exception:
        return 0


def prep_file(stl_path, out_bin=None, angle_deg=DEFAULT_ANGLE, stitch_tol=DEFAULT_STITCH, verbose=False):
    if out_bin is None:
        out_bin = os.path.splitext(stl_path)[0] + ".mesh.bin"
    meta, pos, nrm, idx, edges, patch, qedges, coarse = build_mesh(stl_path, angle_deg=angle_deg,
                                                                  stitch_tol=stitch_tol, verbose=verbose)
    write_cvm1(out_bin, meta, pos, nrm, idx, edges, patch, qedges, coarse)
    return meta, out_bin


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    src = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else None
    prep_file(src, out, verbose=True)
