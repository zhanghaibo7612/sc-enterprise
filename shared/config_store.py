# -*- coding: utf-8 -*-
"""系统配置中心（管理员界面可改，改完即时生效，无需重启）。

设计要点
--------
1. 单一 JSON 文件存 data/system_config.json；各微服务 + 子进程都能读同一份。
2. ``setting(group, key, default)`` 优先级：配置文件 > 环境变量 > 默认值，
   这样既兼容原来的 .env 部署方式，管理员界面改的值又能覆盖上去。
3. SCHEMA 是字段元数据（分组/标签/类型/敏感/选项/说明），管理界面通过
   GET /api/admin/config/schema 动态渲染表单，加参数只改这里、不用改前端。
4. 敏感字段（密码/密钥）读时脱敏、写时用占位符跳过，避免明文回显泄露。
"""
import os
import json
import threading
from .search_sites_default import DEFAULT_SEARCH_SITES

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_PATH = os.path.join(BASE, "data", "system_config.json")
_LOCK = threading.Lock()

# 敏感字段：GET 返回 MASK，PUT 收到 MASK 则忽略（不覆盖原值）
MASK = "******"
SENSITIVE = {"MINIO_KEY", "MINIO_SECRET", "LDAP_BIND_PASSWORD", "JWT_SECRET", "AI_API_KEY"}

# 字段元数据：group -> [ {key,label,type,default,options,hint,sensitive} ]
SCHEMA = {
    "cad": [
        {"key": "ALIAS_TOL", "label": "Alias 弦高容差 (mm)", "type": "number", "default": 0.01,
         "hint": "越小越精细、面数越多。0.01mm 整车约 328 万面；改大可加速但会丢精度。改完需刷新已缓存模型。"},
        {"key": "CAD_MAX_TRIS", "label": "面数上限", "type": "number", "default": 3600000,
         "hint": "超过后自动放宽容差重转一次。默认 360 万面。"},
        {"key": "CAD_TIMEOUT", "label": "转换超时 (秒)", "type": "number", "default": 300,
         "hint": "单个 CAD 转换任务的超时时间。"},
        {"key": "ALIAS_WEB_TOL", "label": "网页预览容差 (mm)", "type": "number", "default": 0.1,
         "hint": "CVM 网页曲面网格的弦高，影响线框/预览细腻度。"},
    ],
    "storage": [
        {"key": "STORAGE_BACKEND", "label": "对象存储后端", "type": "select", "default": "local",
         "options": ["local", "minio"], "hint": "local=本地文件系统；minio=S3 兼容对象存储。"},
        {"key": "MINIO_ENDPOINT", "label": "MinIO 端点", "type": "text", "default": "127.0.0.1:9000"},
        {"key": "MINIO_BUCKET", "label": "MinIO 桶名", "type": "text", "default": "prism-assets"},
        {"key": "MINIO_KEY", "label": "MinIO Access Key", "type": "text", "default": "", "sensitive": True},
        {"key": "MINIO_SECRET", "label": "MinIO Secret Key", "type": "text", "default": "", "sensitive": True},
        {"key": "MINIO_SECURE", "label": "MinIO 使用 HTTPS", "type": "bool", "default": False},
    ],
    "search": [
        {"key": "SEARCH_SITES", "label": "图片搜索站点", "type": "textarea", "default": DEFAULT_SEARCH_SITES,
         "hint": "每行一个站点地址/域名（可带 *. 或 http:// 前缀，会自动规范化），子域名自动匹配。"
                 "可用「域名 | 展示名」自定义标签；# 开头为注释。保存后下一次搜索立即按新清单过滤。"},
        {"key": "SEARCH_STRICT", "label": "仅保留清单内站点", "type": "bool", "default": False,
         "hint": "开启后只返回清单内站点的图片；关闭时清单内站点优先，结果不足时补入其他站点的高清图（标记为「其他站点」）。"},
        {"key": "SEARCH_CACHE_MINUTES", "label": "结果缓存时间 (分钟)", "type": "number", "default": 10,
         "hint": "同一关键词在缓存时间内的重复搜索直接返回上次结果。"},
    ],
    "integration": [
        {"key": "LDAP_ENABLED", "label": "启用域账号登录 (LDAP)", "type": "bool", "default": False,
         "hint": "开启后用 AD 域账号认证；连不上时自动回落到本地账号。"},
        {"key": "LDAP_SERVER", "label": "LDAP 服务器", "type": "text", "default": "",
         "hint": "如 ldap://dc.example.com:389 或 ldaps://host:636"},
        {"key": "LDAP_BASE_DN", "label": "目录根 DN", "type": "text", "default": ""},
        {"key": "LDAP_BIND_DN", "label": "服务账号 DN", "type": "text", "default": ""},
        {"key": "LDAP_BIND_PASSWORD", "label": "服务账号密码", "type": "text", "default": "", "sensitive": True},
        {"key": "LDAP_SYNC_MINUTES", "label": "目录同步间隔 (分钟)", "type": "number", "default": 60,
         "hint": "0 = 不定时自动同步"},
        {"key": "AI_API_BASE", "label": "AI 接口地址", "type": "text", "default": "",
         "hint": "当前 AIGC 为模拟实现，此配置预留。"},
        {"key": "AI_API_KEY", "label": "AI 接口密钥", "type": "text", "default": "", "sensitive": True},
        {"key": "JWT_SECRET", "label": "JWT 签名密钥", "type": "text", "default": "orange-enterprise-local-secret",
         "sensitive": True, "hint": "高危：修改后所有已登录用户需重新登录。"},
    ],
}

GROUPS = {
    "search": "图片搜索站点",
    "cad": "CAD 转换参数",
    "storage": "对象存储配置",
    "integration": "系统 / 集成配置",
}


def _read() -> dict:
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _write(data: dict):
    os.makedirs(os.path.dirname(CONFIG_PATH), exist_ok=True)
    tmp = CONFIG_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, CONFIG_PATH)


def all_values(mask: bool = True) -> dict:
    """返回所有配置值。敏感字段脱敏。"""
    stored = _read()
    out = {}
    for group, fields in SCHEMA.items():
        out[group] = {}
        for f in fields:
            k = f["key"]
            val = stored.get(group, {}).get(k, os.environ.get(k, f.get("default", "")))
            if mask and k in SENSITIVE and val not in ("", None):
                val = MASK
            out[group][k] = val
    return out


def get_config(group: str, key: str, default=None):
    """读单个配置：配置文件 > 环境变量 > 传入默认值。"""
    try:
        val = _read().get(group, {}).get(key, "__MISSING__")
        if val != "__MISSING__":
            return val
    except Exception:
        pass
    return os.environ.get(key, default)


def setting(key: str, default=None):
    """跨分组按 key 查找（key 全局唯一），供各服务/子进程改造读取。"""
    for group, fields in SCHEMA.items():
        for f in fields:
            if f["key"] == key:
                # 未在配置文件/环境变量里设置时，回落到 SCHEMA 里的默认值
                return get_config(group, key, f.get("default", default))
    return os.environ.get(key, default)


def update(group: str, values: dict) -> dict:
    """批量更新某分组配置。敏感字段收到 MASK 则跳过。返回更新后的脱敏值。"""
    if group not in SCHEMA:
        raise KeyError("未知配置分组: %s" % group)
    with _LOCK:
        stored = _read()
        bucket = stored.setdefault(group, {})
        for f in SCHEMA[group]:
            k = f["key"]
            if k not in values:
                continue
            v = values[k]
            if k in SENSITIVE and v == MASK:
                continue
            # 类型矫正
            if f["type"] == "number":
                try:
                    v = float(v)
                    if v == int(v):
                        v = int(v)
                except (TypeError, ValueError):
                    continue
            elif f["type"] == "bool":
                v = v if isinstance(v, bool) else str(v).lower() in ("1", "true", "yes", "on")
            elif f["type"] == "textarea":
                v = "" if v is None else str(v)
            bucket[k] = v
        _write(stored)
    return all_values(mask=True)[group]


def schema() -> dict:
    """给管理界面渲染表单用。"""
    return {"groups": [{"id": g, "name": GROUPS[g], "fields": SCHEMA[g]} for g in SCHEMA]}
