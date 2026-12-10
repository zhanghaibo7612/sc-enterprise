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
FORMAT_VERSION = 2       # v2：追加 u32[nTri] 的 CAD 面编号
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


def build_mesh(stl_path, angle_deg=DEFAULT_ANGLE, decimals=3, stitch_tol=DEFAULT_STITCH, verbose=False):
    t0 = time.time()
    _, verts = read_binary_stl(stl_path)
    tris = verts.reshape(-1, 3, 3)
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
    fgrp = _read_face_groups(stl_path, ntri)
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
    new_idx = ninv.reshape(-1, 3).astype(np.uint32)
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

    # --- 硬边线：两侧各取自己那条副本，避免线穿曲面 ------------------------
    hidx = np.nonzero(hard)[0]
    if len(hidx):
        hf1 = f1[hidx]
        hf2 = f2[hidx]
        hv1 = v1[hidx]
        hv2 = v2[hidx]
        ni = ninv.reshape(-1, 3)
        i1a = ni[hf1, np.argmax(faces[hf1] == hv1[:, None], axis=1)]
        i1b = ni[hf1, np.argmax(faces[hf1] == hv2[:, None], axis=1)]
        i2a = ni[hf2, np.argmax(faces[hf2] == hv1[:, None], axis=1)]
        i2b = ni[hf2, np.argmax(faces[hf2] == hv2[:, None], axis=1)]
        edges = np.column_stack([i1a, i1b, i2a, i2b]).reshape(-1).astype(np.uint32)
    else:
        edges = np.zeros(0, dtype=np.uint32)

    meta = {
        "version": FORMAT_VERSION, "tris": int(ntri), "verts": int(nv2),
        "edges": int(len(edges) // 2), "angle": angle_deg, "faces": nface,
        "stitch": stitch_tol, "stitched": int(stitched),
        "weld": decimals, "unit": "mm", "up": "Z",
        "cost": round(time.time() - t0, 2),
    }
    if verbose:
        print("prep %s -> %d tris / %d verts / %d edge segs / %d faces in %.2fs"
              % (os.path.basename(stl_path), ntri, nv2, len(edges) // 2, nface, time.time() - t0))
    return meta, new_pos.astype(np.float32), new_nrm, new_idx, edges, patch


def write_cvm1(path, meta, pos, nrm, idx, edges, patch=None):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    raw = json.dumps(meta, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    raw += b" " * ((-len(raw)) % 4)
    hdr = struct.pack("<4sIIIII", MAGIC, FORMAT_VERSION, len(pos), len(idx.reshape(-1)),
                      len(edges), len(raw))
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(hdr)
        f.write(raw)
        f.write(np.ascontiguousarray(pos, dtype="<f4").tobytes())
        f.write(np.ascontiguousarray(nrm, dtype="<f4").tobytes())
        f.write(np.ascontiguousarray(idx, dtype="<u4").reshape(-1).tobytes())
        f.write(np.ascontiguousarray(edges, dtype="<u4").tobytes())
        if patch is not None:
            f.write(np.ascontiguousarray(patch, dtype="<u4").reshape(-1).tobytes())
    os.replace(tmp, path)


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
    meta, pos, nrm, idx, edges, patch = build_mesh(stl_path, angle_deg=angle_deg,
                                                   stitch_tol=stitch_tol, verbose=verbose)
    write_cvm1(out_bin, meta, pos, nrm, idx, edges, patch)
    return meta, out_bin


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    src = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else None
    prep_file(src, out, verbose=True)
