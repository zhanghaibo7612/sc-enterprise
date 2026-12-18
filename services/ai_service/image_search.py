# -*- coding: utf-8 -*-
"""汽车高清图外搜：关键词检索 + 后台配置的站点白名单过滤。

检索说明
--------
- 百度 / 必应的图片搜索均不识别 ``site:`` 限定（实测返回通用结果），所以采用
  「多查询并发检索 → 用结果来源页 / 来源主机匹配管理员配置的站点域名」的方案。
- 站点清单来自配置中心：SEARCH_SITES（每行一个域名，可带展示名）、SEARCH_STRICT
  （是否只保留清单内站点）、SEARCH_CACHE_MINUTES（结果缓存分钟数），后台保存后
  下一次搜索立即生效，无需重启。
- 清单内的中文汽车媒体会追加「关键词 + 中文站名」的检索词，覆盖更全。
"""
import re
import json
import time
import threading
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse
import httpx

IMG_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
          "(KHTML, like Gecko) Chrome/126.0 Safari/537.36")

# 站点别名：(域名后缀, 展示名)。命中清单时既作展示标签，也用于追加中文检索词。
SITE_ALIASES = [
    ("autohome.com.cn", "汽车之家"), ("che168.com", "汽车之家"),
    ("yiche.com", "易车"), ("bitauto.com", "易车"),
    ("dongchedi.com", "懂车帝"),
    ("pcauto.com.cn", "太平洋汽车"),
    ("xcar.com.cn", "爱卡汽车"),
    ("cheshi.com", "网上车市"),
    ("yoojia.com", "有驾"),
    ("360che.com", "卡车之家"),
    ("huaban.com", "花瓣"),
    ("sohu.com", "搜狐汽车"),
]

# 高清门槛：长边 ≥ 1280px 且 短边 ≥ 720px（≥720p）
HD_MAX_SIDE = 1280
HD_MIN_SIDE = 720

OTHER_ID = "__other__"
OTHER_NAME = "其他站点"


def _alias_name(host):
    h = (host or "").lower()
    for suf, nm in SITE_ALIASES:
        if h == suf or h.endswith("." + suf):
            return nm
    return ""


def _norm_site(line):
    """规范化一行站点配置。

    支持：``autohome.com.cn`` / ``*.autohome.com.cn`` / ``https://www.bmw.com.cn/zh`` /
    ``www.porsche.com/china/zh/`` / ``domain.com:8086`` / ``domain.com | 展示名``；
    ``#`` 开头为注释。返回 (域名, 展示名) 或 None。
    """
    s = (line or "").strip()
    if not s or s.startswith("#"):
        return None
    name = ""
    if "|" in s:
        s, name = s.split("|", 1)
        name = name.strip()
    s = s.strip().lower()
    s = re.sub(r"^[a-z][a-z0-9+.-]*://", "", s)
    s = s.split("/")[0].split(":")[0]
    s = s.strip("*. ")
    s = s.lstrip(".")
    if not s or " " in s or "." not in s:
        return None
    return s, name


def _display_name(dom):
    return dom[4:] if dom.startswith("www.") else dom


def _load_sites():
    """读管理员配置 → (sites: {domain: 展示名}, strict: bool, cache_min: float, sig: str)。"""
    raw, strict, cache_min = "", False, 10.0
    try:
        import shared.config_store as cfg
        raw = cfg.setting("SEARCH_SITES", "") or ""
        strict = bool(cfg.setting("SEARCH_STRICT", False))
        try:
            cache_min = float(cfg.setting("SEARCH_CACHE_MINUTES", 10) or 10)
        except (TypeError, ValueError):
            cache_min = 10.0
    except Exception:
        pass
    sites = {}
    for line in raw.splitlines():
        parsed = _norm_site(line)
        if not parsed:
            continue
        dom, name = parsed
        if dom in sites:
            if name and sites[dom] == _display_name(dom):
                sites[dom] = name
            continue
        if not name:
            name = _alias_name(dom) or _display_name(dom)
        sites[dom] = name
    # 子域名已被父域覆盖时去掉冗余项（如 chejiahao.autohome.com.cn 被 autohome.com.cn 覆盖）
    for dom in list(sites.keys()):
        parent = dom
        while "." in parent:
            parent = parent.split(".", 1)[1]
            if "." in parent and parent in sites:
                sites.pop(dom, None)
                break
    # 展示名冲突时，后者退回用域名展示，避免结果区出现两个同名筛选标签
    used_names = {}
    for dom in list(sites.keys()):
        nm = sites[dom]
        if nm in used_names:
            sites[dom] = _display_name(dom)
        else:
            used_names[nm] = dom
    sig = "%d|%s|%d" % (len(sites), "1" if strict else "0", hash(raw) & 0xFFFFFFFF)
    return sites, strict, max(0.0, cache_min), sig


def _match_site(host, sites):
    """主机名匹配配置的站点（含子域名）；返回命中的站点域名或 None。"""
    h = (host or "").lower().strip()
    if not h:
        return None
    h = h.split("/")[0].split(":")[0].strip(".")
    parts = h.split(".")
    for i in range(len(parts) - 1):
        cand = ".".join(parts[i:])
        if cand in sites:
            return cand
    return None


def _parse_replace_url(raw):
    """replaceUrl 是字符串化的对象列表；解析出 (原图 URL, 来源页面 URL)。"""
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except Exception:
            try:
                raw = json.loads(raw.replace("'", '"'))
            except Exception:
                raw = None
    url = page = ""
    if isinstance(raw, list):
        for it in raw:
            if not isinstance(it, dict):
                continue
            u = it.get("ObjURL") or it.get("ObjUrl") or ""
            p = it.get("FromURL") or it.get("FromUrl") or ""
            if u.startswith("http") and not url:
                url = u
            if p.startswith("http") and not page:
                page = p
            if url and page:
                break
    return url, page


def _baidu_images(word, pn=0, rn=30):
    """按关键词检索图片（返回百度图片原始条目，带 width/height/来源站点）。"""
    try:
        r = httpx.get("https://image.baidu.com/search/acjson",
                      params={"tn": "resultjson_com", "ipn": "rj", "ct": "201326592", "is": "",
                              "fp": "result", "word": word, "queryWord": word, "cl": "2", "lm": "-1",
                              "ie": "utf-8", "oe": "utf-8", "pn": pn, "rn": rn, "gsm": "1e"},
                      headers={"User-Agent": IMG_UA, "Referer": "https://image.baidu.com/",
                               "Accept-Language": "zh-CN,zh;q=0.9"}, timeout=8)
        if r.status_code != 200:
            return []
        j = json.loads(r.text, strict=False)   # 百度返回偶含未转义控制字符
        return [x for x in j.get("data", []) if isinstance(x, dict) and x.get("thumbURL")]
    except Exception:
        return []


def _to_hd_item(it, sites):
    """筛出高清尺寸条目，并按来源页面/主机匹配后台配置的站点。"""
    try:
        w, h = int(it.get("width") or 0), int(it.get("height") or 0)
    except Exception:
        return None
    if max(w, h) < HD_MAX_SIDE or min(w, h) < HD_MIN_SIDE:
        return None
    url, page = _parse_replace_url(it.get("replaceUrl"))
    if not url:
        url = it.get("middleURL") or it.get("thumbURL") or ""
    host = it.get("fromURLHost") or ""
    phost = ""
    if page:
        try:
            phost = urlparse(page).hostname or ""
        except Exception:
            phost = ""
    sid = _match_site(phost, sites) or _match_site(host, sites)
    title = re.sub(r"\s+", " ", (it.get("fromPageTitleEnc") or it.get("fromPageTitle") or "")).strip()
    if sid:
        source, source_name = sid, sites.get(sid) or _display_name(sid)
    else:
        source, source_name = OTHER_ID, OTHER_NAME
    return {"source": source, "sourceName": source_name,
            "host": host, "pageHost": phost, "title": title[:80],
            "thumb": it.get("thumbURL") or "", "url": url,
            "mid": it.get("middleURL") or "", "page": page,
            "width": w, "height": h}


_IMG_CACHE = {}
_IMG_CACHE_LOCK = threading.Lock()


def list_search_sites():
    """返回后台配置的站点清单（供搜索框左侧「选择网站」下拉使用）。"""
    sites, strict, cache_min, sig = _load_sites()

    def _is_alias(dom, name):
        return name not in (dom, _display_name(dom))

    # 有中文别名的汽车媒体排在前面，其余按域名排序，方便在下拉里快速找到
    ordered = sorted(sites.items(), key=lambda kv: (0 if _is_alias(kv[0], kv[1]) else 1, kv[1]))
    return {"sites": [{"id": d, "name": n} for d, n in ordered],
            "total": len(sites),
            "hd": {"maxSide": HD_MAX_SIDE, "minSide": HD_MIN_SIDE}}


def search_auto_hd_images(kw, limit=60, site=""):
    """并发检索 + 按后台配置的站点清单过滤、各站轮流混排；结果按配置缓存。

    ``site`` 非空时只返回该站点（需在后台清单内）的结果。
    """
    now = time.time()
    sites, strict, cache_min, sig = _load_sites()
    pick = ""
    if site:
        s = site.strip().lower()
        s = re.sub(r"^[a-z][a-z0-9+.-]*://", "", s).split("/")[0].split(":")[0].strip("*. ")
        pick = s if s in sites else (_match_site(s, sites) or "")
        if not pick:
            # 指定了不在清单里的站点：直接返回空结果
            return {"query": kw, "total": 0, "items": [], "sources": [],
                    "hd": {"maxSide": HD_MAX_SIDE, "minSide": HD_MIN_SIDE},
                    "sites": len(sites), "strict": strict, "site": s, "siteUnknown": True}
    cache_key = kw + "\n" + sig + "\n" + pick
    with _IMG_CACHE_LOCK:
        hit = _IMG_CACHE.get(cache_key)
        if hit and cache_min > 0 and now - hit[0] < cache_min * 60:
            return hit[1]

    domains = set(sites.keys())
    queries = [kw, kw + " 汽车", kw + " 高清"]
    seen_alias = set()
    for suf, nm in SITE_ALIASES:
        if nm in seen_alias:
            continue
        if any(d == suf or d.endswith("." + suf) for d in domains):
            queries.append(kw + " " + nm)
            seen_alias.add(nm)
    queries = queries[:12]
    with ThreadPoolExecutor(max_workers=min(12, len(queries))) as ex:
        chunks = list(ex.map(_baidu_images, queries))

    buckets, seen, others = {}, set(), []
    for chunk in chunks:
        for it in chunk:
            p = _to_hd_item(it, sites)
            if not p:
                continue
            if pick and p["source"] != pick:
                continue
            key = p["url"] or p["thumb"]
            if key in seen:
                continue
            seen.add(key)
            if p["source"] == OTHER_ID:
                if not strict and not pick:
                    others.append(p)
            else:
                buckets.setdefault(p["source"], []).append(p)

    ordered = sorted(buckets.keys(), key=lambda s: -len(buckets[s]))
    if others:
        buckets[OTHER_ID] = others
        ordered.append(OTHER_ID)

    items = []
    while len(items) < limit:
        added = False
        for s in ordered:
            if buckets[s]:
                items.append(buckets[s].pop(0))
                added = True
                if len(items) >= limit:
                    break
        if not added:
            break

    total_by_src = {}
    for it in items:
        total_by_src[it["source"]] = total_by_src.get(it["source"], 0) + 1
    for i, it in enumerate(items):
        it["id"] = i + 1

    def _name(s):
        return OTHER_NAME if s == OTHER_ID else (sites.get(s) or _display_name(s))

    payload = {"query": kw, "total": len(items), "items": items,
               "sources": [{"id": s, "name": _name(s), "count": total_by_src.get(s, 0)}
                           for s in ordered if total_by_src.get(s, 0) > 0],
               "hd": {"maxSide": HD_MAX_SIDE, "minSide": HD_MIN_SIDE},
               "sites": len(sites), "strict": strict,
               "site": pick, "siteName": sites.get(pick, "") if pick else ""}
    with _IMG_CACHE_LOCK:
        if len(_IMG_CACHE) > 80:
            _IMG_CACHE.clear()
        _IMG_CACHE[cache_key] = (now, payload)
    return payload
