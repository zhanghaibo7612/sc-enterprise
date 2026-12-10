# -*- coding: utf-8 -*-
"""按几何特征给分件自动命名。

为什么不是读 CAD 里的名字：这条链路拿不到。
- AlToObj 导出的 OBJ 只有 `g Obj_fromNurbs#N`（N 是序号），没有 Alias 的节点名、也没有图层名/材质名；
  usemtl 全是 UNKNOWN，`# fromNurbs#N` 注释也是同一份序号。
- AlToGr 导出的 PTC Neutral 里同样只有 `name MM`（单位），没有对象名。
- wire 本体是 compressed=1，名字即使存在也在压缩流里，且没有公开的稳定解析。
所以只能靠几何本身：体量、包围盒、位置、薄厚、对称性。识得准的给语义名（车身、轮胎、轮辋、
刹车盘、前后挡、门板、灯组、座舱、底盘），识不准的退化成「结构件 07（前右）」这类可定位的名字，
绝不硬编一个看着像真的假名字。

坐标系：STL 保留 CAD 原始坐标（多数汽车模型 Z 向上）。这里不假设哪个轴是长/宽/高，
而是按包围盒尺寸排序自动定轴，因此对任意摆放方向的模型都成立。
"""
from __future__ import annotations

# 车头方向 / 左右手性：不同来源的模型这两点会反，用常量集中控制，实测后改这里即可。
# 由 B-rep 坐标系推导：Z 向上、长轴 +端 为车尾 → 左 = -Y（右手系 前×左=上）。
FRONT_AT_NEG = True     # True: 长轴负方向是车头
W_PLUS_IS_LEFT = False  # False: 宽度轴正方向是车身右侧

# 语义角色（前端可据此做分组/图标，也可只用来排序）
ROLE_BODY = "body"
ROLE_TIRE = "tire"
ROLE_RIM = "rim"
ROLE_BRAKE = "brake"
ROLE_HUB = "hub"
ROLE_GLASS = "glass"
ROLE_SKIN = "skin"
ROLE_DOOR = "door"
ROLE_LAMP = "lamp"
ROLE_CABIN = "cabin"
ROLE_UNDER = "under"
ROLE_SPOILER = "spoiler"
ROLE_PANEL = "panel"
ROLE_BRACKET = "bracket"
ROLE_SMALL = "small"

TIER_AREA = ((0.12, ROLE_PANEL, "钣件"), (0.02, ROLE_BRACKET, "结构件"), (0.0, ROLE_SMALL, "小件"))


def _bbox_all(parts):
    mn = [min(p["bbox"][i] for p in parts) for i in range(3)]
    mx = [max(p["bbox"][i + 3] for p in parts) for i in range(3)]
    return mn, mx


def _prep(parts):
    """补上尺寸 / 中心归一化坐标 / 轴排序。返回 (parts, L, axes)。"""
    mn, mx = _bbox_all(parts)
    L = [max(1e-6, mx[i] - mn[i]) for i in range(3)]
    axes = sorted(range(3), key=lambda i: -L[i])      # 长、宽、高 对应的轴号
    il, iw, ih = axes[0], axes[1], axes[2]
    for p in parts:
        b = p["bbox"]
        s = [b[i + 3] - b[i] for i in range(3)]
        c = [(b[i] + b[i + 3]) / 2.0 for i in range(3)]
        p["_s"] = s
        p["_n"] = [(c[i] - mn[i]) / L[i] for i in range(3)]      # 0..1 归一中心
        p["_nmax"] = [(b[i + 3] - mn[i]) / L[i] for i in range(3)]
        p["_sl"] = s[il]          # 沿车长
        p["_sw"] = s[iw]          # 沿车宽
        p["_sh"] = s[ih]          # 沿车高
        p["_nl"] = p["_n"][il]
        p["_nw"] = p["_n"][iw]
        p["_nh"] = p["_n"][ih]
        p["_lw"] = L[il]
        p["_lh"] = L[ih]
        p["_plan"] = p["area"] / max(1e-6, max(s[0] * s[1], s[1] * s[2], s[0] * s[2]))
    return parts, L, (il, iw, ih)


def _side_label(nw):
    left = nw > 0.5
    if not W_PLUS_IS_LEFT:
        left = not left
    return "左" if left else "右"


def _end_label(nl):
    front = nl < 0.5
    if not FRONT_AT_NEG:
        front = not front
    return "前" if front else "后"


def _is_vehicle(parts, L, axes):
    """够不够“像车”：长宽比合理 + 有 3 个以上低位角上的圆盘件（车轮）。"""
    il, iw, ih = axes
    if L[iw] <= 0:
        return False
    ratio = L[il] / L[iw]
    if not (1.35 <= ratio <= 3.4):
        return False
    if L[ih] / L[il] > 0.62:
        return False
    discs = 0
    for p in parts:
        dia = max(p["_sl"], p["_sh"])
        if dia < 240 or dia > 1000:
            continue
        if dia / max(1e-6, min(p["_sl"], p["_sh"])) > 1.45:
            continue
        if p["_sw"] > 0.8 * dia or p["_nh"] > 0.46:
            continue
        if not (p["_nl"] < 0.38 or p["_nl"] > 0.62):
            continue
        if not (p["_nw"] < 0.26 or p["_nw"] > 0.74):
            continue
        discs += 1
    return discs >= 3


def _roundish(p):
    """近似圆盘：两个方向尺寸接近、第三个（厚度）明显小。"""
    a, b = p["_sl"], p["_sh"]
    return min(a, b) / max(1e-6, max(a, b)) > 0.72


def _wheel_candidate(p):
    dia = max(p["_sl"], p["_sh"])
    if not (240 <= dia <= 1000):
        return False
    if not _roundish(p):
        return False
    if p["_sw"] > 0.85 * dia:
        return False
    if p["_nh"] > 0.46:
        return False
    if not (p["_nl"] < 0.38 or p["_nl"] > 0.62):
        return False
    return p["_nw"] < 0.26 or p["_nw"] > 0.74


def _name_vehicle(parts, L, axes):
    """整车：语义命名。返回 {id: (name, role)}。"""
    il, iw, ih = axes
    total_area = sum(p["area"] for p in parts) or 1.0
    out = {}
    used = set()

    def put(p, name, role):
        if p["id"] in used:
            return
        used.add(p["id"])
        out[p["id"]] = (name, role)

    # 1) 车身主体：面积最大且横向纵向都铺满
    main = max(parts, key=lambda p: p["area"])
    if main["_sl"] > 0.72 * L[il] and main["_sw"] > 0.55 * L[iw]:
        put(main, "车身主体", ROLE_BODY)

    # 2) 车轮总成：按前/后 × 左/右 分四组，组内按直径分轮胎 / 轮辋 / 刹车盘 / 轮毂
    groups = {}
    for p in parts:
        if p["id"] in used or not _wheel_candidate(p):
            continue
        key = (_end_label(p["_nl"]), _side_label(p["_nw"]))
        groups.setdefault(key, []).append(p)
    for (end, side), g in sorted(groups.items()):
        g.sort(key=lambda p: -max(p["_sl"], p["_sh"]))
        dia_max = max(max(q["_sl"], q["_sh"]) for q in g)
        for i, p in enumerate(g):
            dia = max(p["_sl"], p["_sh"])
            thick = p["_sw"]
            if thick <= 0.14 * dia and dia >= 0.5 * dia_max:
                put(p, end + side + "刹车盘", ROLE_BRAKE)
            elif i == 0 and dia >= 0.9 * dia_max:
                put(p, end + side + "轮胎", ROLE_TIRE)
            elif dia >= 0.55 * dia_max:
                put(p, end + side + "轮辋", ROLE_RIM)
            else:
                put(p, end + side + "轮毂附件", ROLE_HUB)

    # 3) 玻璃：顶部薄壳
    for p in sorted(parts, key=lambda p: -p["area"]):
        if p["id"] in used:
            continue
        thin = min(p["_s"]) < 0.03 * max(L)
        if not (p["_nmax"][ih] > 0.86 and p["_nh"] > 0.52 and p["area"] > 0.003 * total_area):
            continue
        if not (thin or p["_plan"] > 1.5):
            continue
        if p["_nl"] < 0.34:
            put(p, "前挡风玻璃" if p["_nh"] > 0.6 else "前风挡下沿饰板", ROLE_GLASS)
        elif p["_nl"] > 0.66:
            put(p, "后挡风玻璃", ROLE_GLASS)
        elif abs(p["_nw"] - 0.5) > 0.2:
            put(p, _side_label(p["_nw"]) + "侧窗玻璃", ROLE_GLASS)
        else:
            put(p, "车顶/顶棚", ROLE_GLASS)

    # 4) 侧围 / 门板
    for p in sorted(parts, key=lambda p: -p["area"]):
        if p["id"] in used:
            continue
        if p["_sl"] > 0.22 * L[il] and p["_sh"] > 0.35 * L[ih] and abs(p["_nw"] - 0.5) > 0.14:
            side = _side_label(p["_nw"])
            if p["_sl"] > 0.26 * L[il]:
                put(p, side + "侧围/车门总成", ROLE_SKIN)
            else:
                put(p, side + _end_label(p["_nl"]) + "门板", ROLE_DOOR)

    # 5) 灯组：两端的小件（尺寸上限避免把格栅/进气口一起吞了）
    for p in sorted(parts, key=lambda p: -p["area"]):
        if p["id"] in used:
            continue
        if max(p["_s"]) > 420 or not (0.16 < p["_nh"] < 0.72):
            continue
        big = p["area"] > 0.0015 * total_area      # 太小的话只是端部的饰条/传感器，别冒充灯组
        if p["_nl"] < 0.09:
            put(p, _side_label(p["_nw"]) + ("前灯组" if big else "前脸附件"), ROLE_LAMP)
        elif p["_nl"] > 0.91:
            put(p, _side_label(p["_nw"]) + ("尾灯组" if big else "尾部附件"), ROLE_LAMP)

    # 6) 座舱内饰：中部偏内、体量可观
    for p in sorted(parts, key=lambda p: -p["area"]):
        if p["id"] in used:
            continue
        if (0.2 < p["_nl"] < 0.8 and abs(p["_nw"] - 0.5) < 0.32
                and 0.18 < p["_nh"] < 0.8 and p["area"] > 0.006 * total_area):
            tag = ""
            if abs(p["_nw"] - 0.5) > 0.12:
                tag = "（" + _side_label(p["_nw"]) + "）"
            put(p, "座舱内饰" + tag, ROLE_CABIN)

    # 7) 底盘 / 护板
    for p in sorted(parts, key=lambda p: -p["area"]):
        if p["id"] in used:
            continue
        if p["_nmax"][ih] < 0.24 and p["area"] > 0.004 * total_area:
            put(p, "底盘护板", ROLE_UNDER)

    # 8) 尾翼 / 扰流
    for p in sorted(parts, key=lambda p: -p["area"]):
        if p["id"] in used:
            continue
        if p["_nh"] > 0.78 and p["_nl"] > 0.68 and p["_sl"] < 0.3 * L[il] and p["_sw"] > 0.25 * L[iw]:
            put(p, "尾翼/扰流板", ROLE_SPOILER)

    _name_rest(parts, used, out, L, axes)
    return out


def _zone(nl, nw, nh):
    pos = ("前" if nl < 0.34 else ("后" if nl > 0.66 else "中"))
    side = ""
    if nw > 0.64:
        side = "左"
    elif nw < 0.36:
        side = "右"
    if not W_PLUS_IS_LEFT and side:
        side = "右" if side == "左" else "左"
    v = "下" if nh < 0.3 else ("上" if nh > 0.7 else "")
    return pos + side + v


def _name_rest(parts, used, out, L, axes):
    """剩下的小块：按体量分三档 + 方位，名字能定位但不假装是语义名。"""
    rest = [p for p in parts if p["id"] not in used]
    rest.sort(key=lambda p: -p["area"])
    a0 = rest[0]["area"] if rest else 1.0
    cnt = {}
    for p in rest:
        ratio = p["area"] / max(1e-9, a0)
        role, label = ROLE_SMALL, "小件"
        for th, r, lb in TIER_AREA:
            if ratio > th:
                role, label = r, lb
                break
        cnt[label] = cnt.get(label, 0) + 1
        zone = _zone(p["_nl"], p["_nw"], p["_nh"])
        name = "%s %02d（%s）" % (label, cnt[label], zone) if zone else "%s %02d" % (label, cnt[label])
        out[p["id"]] = (name, role)


def _name_generic(parts, L, axes):
    """非整车（机箱、支架、装配体）：不套汽车名词，只按体量+方位给可定位的名字。"""
    il, iw, ih = axes
    out = {}
    used = set()
    total = sum(p["area"] for p in parts) or 1.0
    main = max(parts, key=lambda p: p["area"])
    if main["_sl"] > 0.6 * L[il] and main["_sw"] > 0.5 * L[iw]:
        used.add(main["id"])
        out[main["id"]] = ("主体", ROLE_BODY)
    # 薄长大块 → 外壳/面板
    for p in sorted(parts, key=lambda p: -p["area"]):
        if p["id"] in used:
            continue
        if p["_plan"] > 1.3 and p["area"] > 0.05 * total:
            used.add(p["id"])
            out[p["id"]] = ("外壳板（%s）" % _zone(p["_nl"], p["_nw"], p["_nh"]), ROLE_SKIN)
    _name_rest(parts, used, out, L, axes)
    return out


def dedupe_names(parts):
    """同名加序号——在最终排序之后调用，序号才跟列表顺序一致（(1) 在最上面）。"""
    groups = {}
    for p in parts:
        groups.setdefault(p["name"], []).append(p)
    for name, ps in groups.items():
        if len(ps) < 2:
            continue
        for i, p in enumerate(ps, 1):
            p["name"] = "%s(%d)" % (name, i)


def auto_names(parts):
    """给 parts 列表就地写 name / role，返回 meta 摘要。"""
    if not parts:
        return {"mode": "empty", "named": 0}
    parts, L, axes = _prep(parts)
    vehicle = _is_vehicle(parts, L, axes)
    table = _name_vehicle(parts, L, axes) if vehicle else _name_generic(parts, L, axes)
    for p in parts:
        name, role = table.get(p["id"], ("零件 %d" % (p["id"] + 1), ROLE_SMALL))
        p["name"] = name
        p["role"] = role
        p["auto"] = 1
    # 清掉临时字段，避免写进 meta 撑大缓存
    for p in parts:
        for k in [k for k in p if k.startswith("_")]:
            del p[k]
    semantic = sum(1 for r in (table[i][1] for i in table)
                   if r in (ROLE_BODY, ROLE_TIRE, ROLE_RIM, ROLE_BRAKE, ROLE_GLASS,
                            ROLE_DOOR, ROLE_LAMP, ROLE_CABIN, ROLE_UNDER, ROLE_SPOILER, ROLE_SKIN))
    return {"mode": "vehicle" if vehicle else "generic",
            "named": len(table), "semantic": semantic}
