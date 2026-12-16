"""eDrawings 桥接：调用本机 eDrawings 打开/渲染专有 CAD 文件（CATPart/WIRE 等）。

实现要点：
- eDrawings 是 ActiveX/桌面程序，无窗口宿主时 COM OpenDoc 会崩溃；这里用
  "启动 eDrawings 进程 + 抓窗口画面" 的方式生成真实渲染快照。
- 关键坑（Windows + 火绒环境实测）：
  1) subprocess.Popen 启动 eDrawings.exe 会 0xC0000005 崩溃；必须用 os.startfile
     （ShellExecute）走文件关联，进程才能常驻。
  2) win32gui 没有 PrintWindow，必须用 ctypes.windll.user32.PrintWindow。
  3) 抓完不要杀进程——保留窗口，下次刷新/再开直接复用同一窗口，秒出图。
- 快照缓存到 data/snapshots/<object_key>.png，避免重复渲染（CATPart 打开很慢）。
- 任何失败都以 EdwError 抛出，由接口层转成 503 + 可读原因。
"""
import os, sys, time, glob, threading

try:
    import win32gui, win32ui, win32process, win32con, win32api
    import ctypes
    from PIL import Image
    HAS_WIN = True
except Exception:  # 非 Windows / 缺依赖时优雅降级
    HAS_WIN = False


class EdwError(RuntimeError):
    pass


def find_exe():
    """返回可用的 eDrawings.exe 路径（优先高版本目录）。"""
    cands = []
    for base in (r"C:\Program Files\Common Files", r"C:\Program Files (x86)\Common Files"):
        cands += glob.glob(os.path.join(base, "eDrawings*", "eDrawings.exe"))
    if not cands:
        raise EdwError("未找到 eDrawings，请先安装 eDrawings Viewer")
    def ver(p):
        d = os.path.basename(os.path.dirname(p))
        digits = "".join(ch for ch in d if ch.isdigit())
        return int(digits or 0)
    return sorted(cands, key=ver)[-1]


def _windows_of(pid):
    out = []
    def cb(h, _):
        try:
            _, wp = win32process.GetWindowThreadProcessId(h)
            if wp == pid and win32gui.IsWindowVisible(h):
                r = win32gui.GetWindowRect(h)
                if r[2] - r[0] > 300 and r[3] - r[1] > 250:
                    out.append((h, win32gui.GetWindowText(h), r))
        except Exception:
            pass
    win32gui.EnumWindows(cb, None)
    return out


def find_edw_window(name_hint=None):
    """找已打开的 eDrawings 主窗口。优先标题匹配 name_hint（文件名）。"""
    exact, generic = [], []
    def cb(h, _):
        try:
            if not win32gui.IsWindowVisible(h):
                return
            t = win32gui.GetWindowText(h)
            c = win32gui.GetClassName(h)
            r = win32gui.GetWindowRect(h)
            if r[2] - r[0] <= 300 or r[3] - r[1] <= 250:
                return
            is_edw = 'HwndWrapper[eDrawings' in c or 'edrawing' in t.lower()
            if not is_edw:
                return
            if name_hint and name_hint.lower() in t.lower():
                exact.append((h, t, r))
            else:
                generic.append((h, t, r))
        except Exception:
            pass
    win32gui.EnumWindows(cb, None)
    return (exact or generic)


def grab_window(hwnd, out_png, width=1280, height=960):
    """用 ctypes 调 user32.PrintWindow 抓取窗口客户区，保存 PNG。"""
    if not HAS_WIN:
        raise EdwError("当前环境不支持窗口抓取（缺少 pywin32 / Pillow）")
    cw, ch = win32gui.GetClientRect(hwnd)[2:]
    if cw <= 0 or ch <= 0:
        raise EdwError("eDrawings 窗口尺寸异常")
    hdc = win32gui.GetWindowDC(hwnd)
    mfc = win32ui.CreateDCFromHandle(hdc)
    save = mfc.CreateCompatibleDC()
    bmp = win32ui.CreateBitmap()
    bmp.CreateCompatibleBitmap(mfc, cw, ch)
    save.SelectObject(bmp)
    try:
        ok = ctypes.windll.user32.PrintWindow(hwnd, save.GetSafeHdc(), 0)
        info = bmp.GetInfo()
        bits = bmp.GetBitmapBits(True)
        img = Image.frombuffer("RGB", (info["bmWidth"], info["bmHeight"]), bits, "raw", "BGRX", 0, 1)
        if width and img.width > width:
            img = img.resize((width, int(img.height * width / img.width)), Image.LANCZOS)
        os.makedirs(os.path.dirname(out_png), exist_ok=True)
        img.save(out_png, "PNG", optimize=True)
        return ok
    finally:
        try:
            win32gui.DeleteObject(bmp.GetHandle()); save.DeleteDC(); mfc.DeleteDC(); win32gui.ReleaseDC(hwnd, hdc)
        except Exception:
            pass


def _dismiss_crash_dialog():
    """关掉 eDrawings 的「应用程序错误」弹窗（0xC0000005），返回是否出现过。"""
    found = False
    def cb(h, _):
        nonlocal found
        try:
            if not win32gui.IsWindowVisible(h):
                return
            t = win32gui.GetWindowText(h)
            if 'eDrawing' in t and ('应用程序错误' in t or '错误' in t or 'error' in t.lower()):
                found = True
                win32gui.PostMessage(h, win32con.WM_CLOSE, 0, 0)
        except Exception:
            pass
    win32gui.EnumWindows(cb, None)
    return found


def _image_has_content(path):
    """抓到的图是否真有模型（不是纯背景/渐变）。

    关键看**空间梯度**：eDrawings 空白图只有平滑渐变背景 + 左下角坐标轴，
    相邻像素变化很小；有模型时边缘/高光会产生大量相邻像素突变。仅数颜色
    种类会被渐变背景骗过（渐变也有十几种颜色）。"""
    try:
        import numpy as np
        img = Image.open(path).convert("RGB")
        w, h = img.size
        # 只看中心区域（避开左下角坐标轴和图例）
        center = img.crop((int(w*0.2), int(h*0.12), int(w*0.85), int(h*0.85)))
        a = np.asarray(center, dtype=np.int16)
        # 相邻像素梯度：水平 + 垂直
        gx = np.abs(np.diff(a, axis=1)).mean()
        gy = np.abs(np.diff(a, axis=0)).mean()
        grad = (gx + gy) / 2
        # 空白渐变背景梯度通常 < 0.1；有模型时普遍 > 1（远景小车也 > 1）
        return grad > 0.5
    except Exception:
        return True   # 判断不了就放行，让后续人工看


def capture(src_path, out_png, timeout=240, width=1280, height=960):
    """确保 eDrawings 打开 src_path，抓取窗口画面保存到 out_png。
    复用已打开的窗口（含未知名回退），避免反复走会崩溃的 Popen 启动路径。"""
    if not HAS_WIN:
        raise EdwError("当前环境不支持窗口抓取（缺少 pywin32 / Pillow）")
    if not os.path.exists(src_path):
        raise EdwError("源文件不存在")
    # 先清掉可能残留的崩溃弹窗，否则它会挡住主窗口、抓到空白图
    _dismiss_crash_dialog()
    # 用文件关联启动（ShellExecute），Popen 在本机会 0xC0000005 崩溃
    name = os.path.basename(src_path)
    wins = find_edw_window(name)
    if not wins:
        try:
            os.startfile(src_path)
        except Exception as e:
            raise EdwError("启动 eDrawings 失败：%s" % e)
        t0 = time.time()
        while time.time() - t0 < timeout:
            time.sleep(2)
            # 崩溃弹窗一出现就立即报错，不要干等超时
            if _dismiss_crash_dialog():
                raise EdwError(
                    "eDrawings 打开该文件时崩溃（0xC0000005）。请在桌面手动打开一次该文件完成放行，"
                    "或改用「真实网格」查看；若持续崩溃，说明本机 eDrawings 与该 CATIA 版本不兼容。")
            wins = find_edw_window(name)
            if wins:
                break
    if not wins:
        raise EdwError(
            "等待 eDrawings 窗口超时。请确认 eDrawings 可正常启动并已加入杀毒软件信任区；"
            "本机 eDrawings 若启动即崩（0xC0000005），需先在桌面手动打开一次并放行。")

    hwnd = wins[0][0]
    # 等首帧渲染稳定（大装配体慢）
    time.sleep(6)
    try:
        win32gui.ShowWindow(hwnd, 9)  # SW_RESTORE
        win32gui.SetForegroundWindow(hwnd)
    except Exception:
        pass
    # 让模型适应窗口：eDrawings 的 Fit 快捷键是 F
    try:
        win32gui.SetForegroundWindow(hwnd)
        time.sleep(0.5)
        win32api.keybd_event(0x46, 0, 0, 0)   # F down
        win32api.keybd_event(0x46, 0, 2, 0)   # F up
        time.sleep(2)
    except Exception:
        pass
    ok = grab_window(hwnd, out_png, width, height)
    if not ok:
        raise EdwError("窗口抓取失败（PrintWindow 返回 0）")
    if not _image_has_content(out_png):
        raise EdwError("eDrawings 窗口画面为空白（模型可能未加载或视图未适应窗口），已丢弃该快照")
    return out_png


def open_native(src_path):
    """用本机 eDrawings 直接打开文件（桌面交互，供用户查看真实几何）。"""
    if not os.path.exists(src_path):
        raise EdwError("源文件不存在")
    exe = find_exe()
    os.startfile(src_path)
    return exe
