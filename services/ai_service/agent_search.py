# -*- coding: utf-8 -*-
"""Agent 模式：把一句自然语言需求解析成「关键词 + 目标站点 + 数量」，再复用高清图检索。

不依赖外部大模型：用规则做意图抽槽（站点名/域名、数量、高频需求词），
离线可用、无额外延迟；解析过程与每一步动作会以 plan 形式回传给前端展示。
"""
import re

from image_search import list_search_sites, search_auto_hd_images

# 数量：阿拉伯数字 + 常见中文数字
_CN_NUM = {"一": 1, "两": 2, "二": 2, "三": 3, "四": 4, "五": 5,
           "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}
_COUNT_RE = re.compile(r"(\d{1,3}|[一两二三四五六七八九十])\s*(?:张|幅|个|份|款|p|P)")

# 需求里的口语填充词，从长到短匹配剔除
_FILLERS = [
    "帮我找一些", "帮我搜一些", "帮我找", "帮我搜", "帮我", "帮我下载", "请帮我", "麻烦",
    "搜索一下", "搜索", "搜一下", "搜", "查找", "找一下", "找一些", "找几张", "找一张", "找",
    "来几张", "来一张", "来点", "给我", "我想要", "想要", "我要", "想看", "需要", "下载",
    "高清参考图", "高清参考图片", "高清图片", "高清图", "高清壁纸", "高清",
    "参考图片", "参考图", "外观图", "内饰图", "侧面图", "正面图", "背面图", "细节图", "实拍图", "渲染图", "官图", "实拍",
    "图片", "照片", "壁纸", "素材", "设计灵感", "灵感图", "灵感", "图标", "资料",
    "最好", "尽量", "优先", "只要", "仅限", "仅", "只搜", "只", "关于", "有关", "相关的", "相关",
    "里面", "里的", "中的", "上的", "官网", "网站", "站内", "里", "中",
    "请", "把", "的",
]

# 触发「指定站点」的上下文：在/从/来自…或…官网/网/上
_SITE_PREFIX = ("在", "从", "来自", "去", "用")
_SITE_SUFFIX = ("官网", "网站", "网", "上", "里", "中")


def _find_site(goal, sites):
    """从需求文本里识别站点；返回 (domain, 去掉站点词后的文本) 或 (None, 原文)。"""
    best = None   # (site, token, start, end)
    for s in sites:
        for token in (s["id"], s["name"]):
            if not token or len(token) < 2:
                continue
            if re.search(r"[A-Za-z]", token):
                for m in re.finditer(re.escape(token), goal, re.I):
                    a, b = m.span()
                    if a > 0 and (goal[a - 1].isalnum() or goal[a - 1] in ".-"):
                        continue
                    if b < len(goal) and (goal[b].isalnum() or goal[b] == "-"):
                        continue
                    if best is None or (b - a) > (best[3] - best[2]):
                        best = (s, token, a, b)
            else:
                start = 0
                while True:
                    idx = goal.find(token, start)
                    if idx < 0:
                        break
                    before = goal[max(0, idx - 2):idx]
                    after = goal[idx + len(token):idx + len(token) + 2]
                    ok = (any(before.endswith(p) for p in _SITE_PREFIX)
                          or any(after.startswith(x) for x in _SITE_SUFFIX))
                    if ok and (best is None or len(token) > (best[3] - best[2])):
                        best = (s, token, idx, idx + len(token))
                    start = idx + 1
    if not best:
        return None, goal
    site, _tok, a, b = best
    rest = (goal[:a] + " " + goal[b:]).strip()
    # 去掉残留的方位词/助词（如 "在 花瓣网 上找..." 去掉站点后剩下 "在 上找"）
    rest = re.sub(r"^(在|从|来自|去|用)\s*", "", rest)
    rest = re.sub(r"^\s*(上|里|中|官网|网站|网)", "", rest)
    return site["id"], rest


def _parse_count(goal):
    m = _COUNT_RE.search(goal)
    if not m:
        return None, goal
    raw = m.group(1)
    n = int(raw) if raw.isdigit() else _CN_NUM.get(raw, 0)
    return (n if n > 0 else None), (goal[:m.start()] + " " + goal[m.end():])


def _extract_keyword(text):
    s = re.sub(r"[，。,.!！?？;；、:：\"'“”‘’()（）\[\]【】]+", " ", text)
    for w in sorted(_FILLERS, key=len, reverse=True):
        s = s.replace(w, " ")
    s = re.sub(r"\s+", " ", s).strip()
    return s


def parse_agent_goal(goal):
    """规则抽槽：返回 {keyword, site, siteName, count}。"""
    g = re.sub(r"\s+", " ", (goal or "")).strip()
    sites = list_search_sites().get("sites", [])
    site, rest = _find_site(g, sites)
    count, rest2 = _parse_count(rest)
    kw = _extract_keyword(rest2)
    if not kw:
        # 全部被当成填充词时退回原句，避免空关键词
        kw = g[:60]
    site_name = ""
    if site:
        site_name = next((x["name"] for x in sites if x["id"] == site), site)
    return {"keyword": kw[:60], "site": site or "", "siteName": site_name,
            "count": count or 0}


def agent_hd_search(goal, limit=60, site=""):
    """Agent 模式入口：解析需求 → 调用高清图检索 → 附带执行计划。"""
    parsed = parse_agent_goal(goal)
    kw = parsed["keyword"]
    use_site = (site or parsed["site"] or "").strip()
    ask = parsed["count"] or int(limit or 60)
    ask = max(8, min(ask, 120))
    data = search_auto_hd_images(kw, ask, site=use_site)

    sname = ""
    if use_site:
        sname = next((x["name"] for x in list_search_sites().get("sites", []) if x["id"] == use_site), use_site)
    total_sites = data.get("sites") or 0
    got = data.get("total") or 0
    sources = data.get("sources") or []
    top = "、".join(x["name"] for x in sources[:3] if x["id"] != "__other__")
    steps = [
        {"label": "理解需求", "detail": "从「%s」提取关键词「%s」" % ((goal or "")[:40], kw)},
        {"label": "选择站点", "detail": ("指定搜「%s」" % sname) if use_site
         else ("未指定，在已配置的 %d 个站点中检索" % total_sites)},
        {"label": "检索筛选", "detail": "并发多查询检索，只保留长边 ≥ 1280px 且短边 ≥ 720px 的高清图，按站点去重混排"},
        {"label": "汇总结果", "detail": (("共返回 %d 张%s" % (got, ("，来源：" + top) if top else "")) if got
                                    else "没有找到满足条件的高清图，建议换个更聚焦的车型/部位词")},
    ]
    data["agent"] = {
        "goal": (goal or "")[:200],
        "keyword": kw,
        "requested": parsed["count"] or 0,
        "limit": ask,
        "site": use_site,
        "siteName": sname,
        "steps": steps,
        "summary": "关键词「%s」%s → 返回 %d 张高清图" % (
            kw, (" · 站点「%s」" % sname) if use_site else " · 全部站点", got),
        "engine": "rule",
    }
    if use_site:
        data["site"] = use_site
        data["siteName"] = sname
    return data
