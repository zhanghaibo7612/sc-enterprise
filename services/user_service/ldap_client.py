# -*- coding: utf-8 -*-
"""LDAP / Active Directory 域账号认证与目录同步。

设计原则
--------
1. 全部配置走环境变量（或项目根 .env），**不写死任何域名/账号/密码**。
2. LDAP_ENABLED 没开 / ldap3 没装 / 连不上域控时，所有函数安全降级，
   登录自动回落到本地 PBKDF2 校验，绝不让现有系统进不去。
3. 域账号是「账号优先」：先用服务账号搜到用户 DN，再用该 DN + 用户输入的
   密码做一次 bind —— bind 成功即密码正确。绝不接受空密码（否则匿名 bind 会过）。

配置项（.env，见 ldap.example.env）
----------------------------------
LDAP_ENABLED=1                      总开关，0/空 = 不用域认证
LDAP_SERVER=ldap://dc.example.com:389   也可 ldaps://host:636
LDAP_BASE_DN=DC=example,DC=com       目录根
LDAP_BIND_DN=CN=svc,DC=example,DC=com   服务账号 DN（只读搜索用）
LDAP_BIND_PASSWORD=xxx              服务账号密码
LDAP_USER_BASE=                     用户搜索起点，留空 = BASE_DN
LDAP_GROUP_BASE=                    组搜索起点，留空 = BASE_DN
LDAP_USER_FILTER=(sAMAccountName={username})   登录找人过滤，{username} 会替换
LDAP_USERS_FILTER=(objectCategory=person)      全量同步用户过滤
LDAP_GROUPS_FILTER=(objectClass=group)         全量同步组过滤
LDAP_ATTR_ACCOUNT=sAMAccountName    账号属性
LDAP_ATTR_DISPLAY=displayName       显示名属性
LDAP_ATTR_EMAIL=mail                邮箱属性
LDAP_ATTR_DEPARTMENT=department     部门属性
LDAP_ATTR_MEMBEROF=memberOf         用户所属组属性（AD 用 memberOf）
LDAP_ATTR_GROUP_NAME=cn             组名属性
LDAP_ATTR_GROUP_MEMBER=member       组成员属性（DN 列表）
LDAP_DEFAULT_ROLE=editor            域用户默认角色
LDAP_ROLE_ADMIN_GROUPS=             域组名 → admin，逗号分隔；命中即给管理员
LDAP_ROLE_EDITOR_GROUPS=            域组名 → editor
LDAP_ROLE_VIEWER_GROUPS=            域组名 → viewer
LDAP_SYNC_MINUTES=60                定时同步间隔（分钟），0 = 不定时自动同步
LDAP_TIMEOUT=5                      连接超时秒
LDAP_USE_TLS=0                      1 = 用 StartTLS（ldap:// 场景）
"""
import os
import re
import threading
import time

# ldap3 可能没装；导入失败时整个模块进入「不可用」状态，不影响服务启动
try:
    from ldap3 import Server, Connection, SUBTREE, Tls, ALL as LDAP_ALL
    _HAS_LDAP3 = True
except Exception:                                  # pragma: no cover
    _HAS_LDAP3 = False

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _load_dotenv():
    """轻量读取项目根 .env（不覆盖已有环境变量），避免额外依赖 python-dotenv。"""
    p = os.path.join(ROOT, ".env")
    if not os.path.exists(p):
        return
    try:
        with open(p, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k, v = k.strip(), v.strip().strip('"').strip("'")
                if k and k not in os.environ:
                    os.environ[k] = v
    except Exception:
        pass


_load_dotenv()


def _env(k, default=""):
    # 配置中心（管理员界面）优先，环境变量兜底
    val = None
    try:
        from shared import config_store as CFG
        val = CFG.setting(k, None)
    except Exception:
        pass
    if val is None:
        val = os.getenv(k, default)
    if isinstance(val, bool):
        val = "1" if val else "0"
    return str(val or "").strip()


def config():
    """返回当前 LDAP 配置（不含密码明文的便捷副本，密码单独取）。"""
    return {
        "enabled": bool(_env("LDAP_ENABLED", "0")) and _env("LDAP_ENABLED") not in ("0", "false", "False", "no"),
        "library": _HAS_LDAP3,
        "server": _env("LDAP_SERVER"),
        "base_dn": _env("LDAP_BASE_DN"),
        "bind_dn": _env("LDAP_BIND_DN"),
        "user_base": _env("LDAP_USER_BASE") or _env("LDAP_BASE_DN"),
        "group_base": _env("LDAP_GROUP_BASE") or _env("LDAP_BASE_DN"),
        "user_filter": _env("LDAP_USER_FILTER", "(sAMAccountName={username})"),
        "users_filter": _env("LDAP_USERS_FILTER", "(objectCategory=person)"),
        "groups_filter": _env("LDAP_GROUPS_FILTER", "(objectClass=group)"),
        "attrs": {
            "account": _env("LDAP_ATTR_ACCOUNT", "sAMAccountName"),
            "display": _env("LDAP_ATTR_DISPLAY", "displayName"),
            "email": _env("LDAP_ATTR_EMAIL", "mail"),
            "department": _env("LDAP_ATTR_DEPARTMENT", "department"),
            "memberof": _env("LDAP_ATTR_MEMBEROF", "memberOf"),
            "group_name": _env("LDAP_ATTR_GROUP_NAME", "cn"),
            "group_member": _env("LDAP_ATTR_GROUP_MEMBER", "member"),
        },
        "default_role": _env("LDAP_DEFAULT_ROLE", "editor"),
        "role_groups": {
            "admin": [x.strip() for x in _env("LDAP_ROLE_ADMIN_GROUPS").split(",") if x.strip()],
            "editor": [x.strip() for x in _env("LDAP_ROLE_EDITOR_GROUPS").split(",") if x.strip()],
            "viewer": [x.strip() for x in _env("LDAP_ROLE_VIEWER_GROUPS").split(",") if x.strip()],
        },
        "sync_minutes": int(_env("LDAP_SYNC_MINUTES", "60") or 0),
        "timeout": int(_env("LDAP_TIMEOUT", "5") or 5),
        "use_tls": _env("LDAP_USE_TLS", "0") in ("1", "true", "True", "yes"),
    }


def enabled():
    c = config()
    return c["enabled"] and c["library"] and bool(c["server"]) and bool(c["base_dn"])


def _connect(cfg=None, bind=True):
    """建立 LDAP 连接。bind=True 时用服务账号绑定；返回 (conn, err)。"""
    cfg = cfg or config()
    if not cfg["library"]:
        return None, "ldap3 未安装"
    if not cfg["server"]:
        return None, "LDAP_SERVER 未配置"
    try:
        tls = Tls(validate=0) if cfg["use_tls"] else None
        server = Server(cfg["server"], port=None, use_ssl=cfg["server"].lower().startswith("ldaps://"),
                        tls=tls, get_info=LDAP_ALL, connect_timeout=cfg["timeout"])
        if bind:
            dn = cfg["bind_dn"]
            pw = _env("LDAP_BIND_PASSWORD", "")
            if not dn or not pw:
                return None, "LDAP_BIND_DN / LDAP_BIND_PASSWORD 未配置"
            conn = Connection(server, user=dn, password=pw, auto_bind=True,
                              receive_timeout=cfg["timeout"])
        else:
            conn = Connection(server, auto_bind=True, receive_timeout=cfg["timeout"])
        return conn, None
    except Exception as e:
        return None, "%s: %s" % (type(e).__name__, e)


def _esc(value):
    """过滤值里的 LDAP 特殊字符，避免注入。"""
    return re.sub(r'([\\*()\x00/])', lambda m: "\\%02x" % ord(m.group(1)), str(value))


def _one_attr(entry, name, default=""):
    """ldap3 entry 属性取值（可能是 list / 单个）统一成字符串。"""
    try:
        v = entry[name].value
    except Exception:
        return default
    if isinstance(v, (list, tuple)):
        return str(v[0]) if v else default
    return str(v) if v is not None else default


def _memberof_names(entry, cfg):
    """从 memberOf（DN 列表）取出第一段的 CN，便于和角色组名匹配。"""
    a = cfg["attrs"]["memberof"]
    try:
        vals = entry[a].values
    except Exception:
        vals = []
    names = []
    for dn in vals or []:
        m = re.match(r"\s*CN=([^,]+)", str(dn), re.I)
        if m:
            names.append(m.group(1).strip())
    return names


def test_connection():
    """管理页「测试连接」用：返回 (ok, msg)。"""
    if not enabled():
        return False, "LDAP 未启用或未配置完整"
    conn, err = _connect()
    if err:
        return False, err
    try:
        n = len(conn.entries) if conn.search(config()["base_dn"], "(objectClass=*)",
                                              search_scope=SUBTREE, attributes=["cn"], size_limit=1) else 0
        return True, "连接成功（根目录可读，样本 %d 条）" % n
    except Exception as e:
        return False, "%s: %s" % (type(e).__name__, e)
    finally:
        try:
            conn.unbind()
        except Exception:
            pass


def authenticate(username, password):
    """域账号密码校验。成功返回属性 dict，失败返回 (None, reason)。

    reason 仅用于区分「域里没这个人」和「密码错」，方便登录回落逻辑判断。
    """
    if not enabled():
        return None, "disabled"
    if not username or not password:
        return None, "empty"
    cfg = config()
    conn, err = _connect(cfg)
    if err:
        return None, "connect:" + err
    try:
        flt = cfg["user_filter"].replace("{username}", _esc(username))
        attrs = [cfg["attrs"][k] for k in ("account", "display", "email", "department", "memberof")]
        ok = conn.search(cfg["user_base"], flt, search_scope=SUBTREE, attributes=attrs, size_limit=2)
        if not ok or not conn.entries:
            return None, "no_user"
        entry = conn.entries[0]
        user_dn = entry.entry_dn
        # 用「找到的 DN + 用户输入的密码」重新 bind —— 这是真正的密码校验
        try:
            check = Connection(conn.server, user=user_dn, password=password,
                               receive_timeout=cfg["timeout"])
            bound = check.bind()
        except Exception as e:
            return None, "bind_error:" + str(e)[:80]
        if not bound:
            try:
                reason = str(check.result.get("description") or "")
            except Exception:
                reason = ""
            return None, "bad_password:" + reason
        try:
            check.unbind()
        except Exception:
            pass
        account = _one_attr(entry, cfg["attrs"]["account"], username)
        return {
            "username": account,
            "display_name": _one_attr(entry, cfg["attrs"]["display"], account),
            "email": _one_attr(entry, cfg["attrs"]["email"], ""),
            "department": _one_attr(entry, cfg["attrs"]["department"], ""),
            "dn": user_dn,
            "groups": _memberof_names(entry, cfg),
        }, None
    except Exception as e:
        return None, "error:" + str(e)[:120]
    finally:
        try:
            conn.unbind()
        except Exception:
            pass


def role_from_groups(groups, cfg=None):
    """按 LDAP_ROLE_*_GROUPS 映射角色；优先级 admin > editor > viewer，都不命中用默认角色。"""
    cfg = cfg or config()
    names = {str(g).lower() for g in (groups or [])}
    for role in ("admin", "editor", "viewer"):
        for g in cfg["role_groups"][role]:
            if g.lower() in names:
                return role
    return cfg["default_role"]


def fetch_directory():
    """拉取目录：返回 (users, departments, groups)。失败抛异常由调用方兜底。"""
    if not enabled():
        return [], [], []
    cfg = config()
    conn, err = _connect(cfg)
    if err:
        raise RuntimeError(err)
    users, departments, groups = [], [], []
    try:
        a = cfg["attrs"]
        # 用户
        attrs = [a["account"], a["display"], a["email"], a["department"], a["memberof"]]
        if conn.search(cfg["user_base"], cfg["users_filter"], search_scope=SUBTREE, attributes=attrs):
            for e in conn.entries:
                account = _one_attr(e, a["account"])
                if not account or account.lower() in (" Administrator", "Guest"):
                    continue
                users.append({
                    "username": account,
                    "display_name": _one_attr(e, a["display"], account),
                    "email": _one_attr(e, a["email"], ""),
                    "department": _one_attr(e, a["department"], ""),
                    "dn": e.entry_dn,
                    "groups": _memberof_names(e, cfg),
                    "role": role_from_groups(_memberof_names(e, cfg), cfg),
                })
        # 组
        gattrs = [a["group_name"], a["group_member"]]
        if conn.search(cfg["group_base"], cfg["groups_filter"], search_scope=SUBTREE, attributes=gattrs):
            for e in conn.entries:
                name = _one_attr(e, a["group_name"])
                if not name:
                    continue
                members = []
                try:
                    members = [str(x).lower() for x in (e[a["group_member"]].values or [])]
                except Exception:
                    pass
                groups.append({"name": name, "dn": e.entry_dn, "members": members})
                if not any(x.lower() == name.lower() for x in departments):
                    departments.append(name)
        # 部门去重（来自用户的 department 属性）
        for u in users:
            d = u.get("department", "")
            if d and not any(x.lower() == d.lower() for x in departments):
                departments.append(d)
        return users, departments, groups
    finally:
        try:
            conn.unbind()
        except Exception:
            pass


def start_scheduler(sync_fn):
    """启动后台定时同步线程。LDAP_SYNC_MINUTES<=0 或未启用时直接返回 None。"""
    cfg = config()
    if not enabled() or cfg["sync_minutes"] <= 0:
        return None

    def loop():
        # 启动后先等一个周期，启动时的全量同步由调用方显式触发
        while True:
            time.sleep(cfg["sync_minutes"] * 60)
            try:
                sync_fn()
            except Exception as e:
                print("[ldap] scheduled sync failed: %s" % e, flush=True)

    t = threading.Thread(target=loop, name="ldap-sync", daemon=True)
    t.start()
    return t
