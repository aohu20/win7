#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Windows 7 Desktop Simulator (standalone edition, pure tkinter, standard library only)."""
import base64
import gzip
import io
import json
import locale
import math
import os
import queue
import random
import re
import shutil
import struct
import subprocess
import sys
import threading
import time
import tkinter as tk
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from tkinter import font as tkfont

VERSION = "2.49"
TASKBAR_H = 30

# ---------------------------------------------------------------- real XP assets
# Assets live in the "assets" folder next to this file (override with $WINXP_ASSETS).
# --classic forces the original hand-drawn vector style; anything missing also falls back to it.
FORCE_DRAWN = False
_ASSET_ROOT = [None]


def _asset_dir():
    env = os.environ.get("WINXP_ASSETS")
    if env and os.path.isdir(env):
        return env
    base = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, "assets")


def assets_root():
    if _ASSET_ROOT[0] is None:
        _ASSET_ROOT[0] = _asset_dir()
    return _ASSET_ROOT[0]


_ASSET = {"tk": None, "icons": {}, "icons7": {}, "walls": {}, "imgs": {}, "index": None, "index7": None}
WIN7_ICON_MODE = [False]


def _asset_reset(c):
    tkx = c.tk
    if _ASSET["tk"] is not tkx:
        _ASSET["tk"] = tkx
        _ASSET["icons"].clear()
        _ASSET["icons7"].clear()
        _ASSET["walls"].clear()
        _ASSET["imgs"].clear()


def _icon_index():
    if _ASSET["index"] is None:
        idx = {}
        try:
            root = assets_root()
            for fn in os.listdir(os.path.join(root, "icons")):
                if fn.endswith(".png") and "_" in fn:
                    k, s = fn[:-4].rsplit("_", 1)
                    if s.isdigit():
                        idx.setdefault(k, {})[int(s)] = os.path.join(root, "icons", fn)
        except Exception:
            pass
        _ASSET["index"] = idx
    return _ASSET["index"]


def _icon_index7():
    if _ASSET["index7"] is None:
        idx = {}
        try:
            root = assets_root()
            for fn in os.listdir(os.path.join(root, "icons7")):
                if fn.endswith(".png") and "_" in fn:
                    k, sz = fn[:-4].rsplit("_", 1)
                    if sz.isdigit():
                        idx.setdefault(k, {})[int(sz)] = os.path.join(root, "icons7", fn)
        except Exception:
            pass
        _ASSET["index7"] = idx
    return _ASSET["index7"]


def has_assets():
    return (not FORCE_DRAWN) and bool(_icon_index())


def draw_asset_icon(c, x, y, s, kind, tags=()):
    if FORCE_DRAWN:
        return False
    cache = _ASSET["icons"]
    key = (kind, 0)
    sizes = None
    if WIN7_ICON_MODE[0]:
        sizes = _icon_index7().get(kind)
        if sizes:
            cache = _ASSET["icons7"]
            key = (kind, 0)
    if not sizes:
        sizes = _icon_index().get(kind)
        cache = _ASSET["icons"]
    if not sizes:
        return False
    _asset_reset(c)
    if cache is _ASSET["icons7"] and _ASSET["tk"] is not None:
        pass
    asz = min(sizes, key=lambda v: abs(v - s))
    key = (kind, asz)
    img = cache.get(key)
    if img is None:
        try:
            img = tk.PhotoImage(master=c, file=sizes[asz])
        except Exception:
            return False
        cache[key] = img
    c.create_image(x + s / 2.0, y + s / 2.0, image=img, tags=tags)
    return True


def asset_photo(c, rel, w=None, h=None):
    """Load assets/<rel>; scaled to w x h with Pillow when available, otherwise native size."""
    if FORCE_DRAWN:
        return None
    _asset_reset(c)
    key = (rel, w, h)
    img = _ASSET["imgs"].get(key)
    if img is not None:
        return img
    p = os.path.join(assets_root(), rel)
    if not os.path.isfile(p):
        return None
    try:
        if w and h:
            from PIL import Image, ImageTk
            im = Image.open(p)
            if im.mode not in ("RGB", "RGBA"):
                im = im.convert("RGBA")
            im = im.resize((int(w), int(h)), Image.LANCZOS)
            img = ImageTk.PhotoImage(im, master=c)
        else:
            img = tk.PhotoImage(master=c, file=p)
    except Exception:
        try:
            img = tk.PhotoImage(master=c, file=p)
        except Exception:
            return None
    if len(_ASSET["imgs"]) > 80:
        _ASSET["imgs"].clear()
    _ASSET["imgs"][key] = img
    return img


_SND = {"ok": None, "mgr": None}


def play_sound(name):
    """Play assets/sounds/<name>.wav asynchronously on Windows (no-op elsewhere)."""
    if FORCE_DRAWN or not sys.platform.startswith("win"):
        return
    try:
        import winsound
        p = os.path.join(assets_root(), "sounds", name + ".wav")
        if os.path.isfile(p):
            winsound.PlaySound(p, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
    except Exception:
        pass

UI_FONT = "TkDefaultFont"
MONO_FONT = "DejaVu Sans Mono"
_FONTS = {}


def init_fonts(root):
    global UI_FONT, MONO_FONT
    fams = set(tkfont.families(root))
    for f in ("AR PL UMing CN", "SimSun", "NSimSun", "Microsoft YaHei", "WenQuanYi Micro Hei",
              "Noto Sans CJK SC", "Droid Sans Fallback", "DejaVu Sans"):
        if f in fams:
            UI_FONT = f
            break
    for f in ("DejaVu Sans Mono", "Liberation Mono", "Consolas", "Courier New", "Courier"):
        if f in fams:
            MONO_FONT = f
            break


def F(size=9, bold=False):
    return (UI_FONT, size, "bold") if bold else (UI_FONT, size)


def Fm(size=10, bold=False):
    return (MONO_FONT, size, "bold") if bold else (MONO_FONT, size)


def _font_obj(font):
    key = font if isinstance(font, tuple) else (font,)
    if key not in _FONTS:
        _FONTS[key] = tkfont.Font(font=font)
    return _FONTS[key]


def top_widget(w):
    w.tk.call("raise", w._w)


def win32_u32():
    import ctypes
    from ctypes import wintypes
    u = ctypes.windll.user32
    try:
        u.SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.LONG]
        u.SetWindowLongW.restype = wintypes.LONG
        u.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
        u.GetWindowLongW.restype = wintypes.LONG
        u.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                                   ctypes.c_int, ctypes.c_int, ctypes.c_uint]
        u.SetWindowPos.restype = wintypes.BOOL
        u.SetParent.argtypes = [wintypes.HWND, wintypes.HWND]
        u.SetParent.restype = wintypes.HWND
        u.GetClientRect.argtypes = [wintypes.HWND, ctypes.c_void_p]
        u.GetClientRect.restype = wintypes.BOOL
        u.IsWindow.argtypes = [wintypes.HWND]
        u.IsWindow.restype = wintypes.BOOL
        u.GetParent.argtypes = [wintypes.HWND]
        u.GetParent.restype = wintypes.HWND
        u.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
        u.BringWindowToTop.argtypes = [wintypes.HWND]
        u.SetForegroundWindow.argtypes = [wintypes.HWND]
    except Exception:
        pass
    return u


def win32_force_foreground(hwnd):
    if not sys.platform.startswith("win"):
        return
    try:
        import ctypes
        u = win32_u32()
        try:
            parent = u.GetParent(hwnd)
            if parent:
                hwnd = parent
        except Exception:
            pass
        for fn in (lambda: u.ShowWindow(hwnd, 9), lambda: u.SetForegroundWindow(hwnd),
                   lambda: u.BringWindowToTop(hwnd),
                   lambda: u.SetWindowPos(hwnd, -1, 0, 0, 0, 0, 3),
                   lambda: u.SetWindowPos(hwnd, -2, 0, 0, 0, 0, 3)):
            try:
                fn()
            except Exception:
                pass
    except Exception:
        pass


def force_foreground(w, hold_ms=220):
    try:
        w.lift()
    except Exception:
        pass
    try:
        w.attributes("-topmost", True)
    except Exception:
        pass
    try:
        w.focus_force()
    except Exception:
        pass
    try:
        win32_force_foreground(w.winfo_id())
    except Exception:
        pass
    def _release():
        try:
            w.attributes("-topmost", False)
        except Exception:
            pass
        try:
            w.lift()
        except Exception:
            pass
    try:
        w.after(hold_ms, _release)
    except Exception:
        pass


def truncate(text, font, maxw):
    f = _font_obj(font)
    if f.measure(text) <= maxw:
        return text
    t = text
    while t and f.measure(t + "…") > maxw:
        t = t[:-1]
    return t + "…"


def wrap_label(text, font, maxw, maxlines=3):
    f = _font_obj(font)
    toks = []
    buf = ""
    for ch in text:
        if ord(ch) > 0x2E80:
            if buf:
                toks.append(buf)
                buf = ""
            toks.append(ch)
        elif ch == " ":
            if buf:
                toks.append(buf)
                buf = ""
            toks.append(" ")
        else:
            buf += ch
    if buf:
        toks.append(buf)
    lines = []
    cur = ""
    for t in toks:
        if not cur.strip() or f.measure((cur + t).strip()) <= maxw:
            cur += t
        else:
            lines.append(cur.strip())
            cur = "" if t == " " else t
    if cur.strip():
        lines.append(cur.strip())
    if len(lines) > maxlines:
        lines = lines[:maxlines]
        lines[-1] = truncate(lines[-1], font, maxw)
    return "\n".join(lines)


# ---------------------------------------------------------------- color helpers
def _rgb(h):
    return int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16)


def lerp(c1, c2, t):
    r1, g1, b1 = _rgb(c1)
    r2, g2, b2 = _rgb(c2)
    r = int(round(r1 + (r2 - r1) * t))
    g = int(round(g1 + (g2 - g1) * t))
    b = int(round(b1 + (b2 - b1) * t))
    return "#%02x%02x%02x" % (r, g, b)


def grad_color(stops, t):
    if t <= stops[0][0]:
        return stops[0][1]
    for i in range(len(stops) - 1):
        a, ca = stops[i]
        b, cb = stops[i + 1]
        if t <= b:
            k = (t - a) / max(1e-6, b - a)
            return lerp(ca, cb, k)
    return stops[-1][1]


def rr_points(x0, y0, x1, y1, r, steps=5):
    pts = []
    corners = ((x0 + r, y0 + r, math.pi, 1.5 * math.pi),
               (x1 - r, y0 + r, 1.5 * math.pi, 2.0 * math.pi),
               (x1 - r, y1 - r, 0.0, 0.5 * math.pi),
               (x0 + r, y1 - r, 0.5 * math.pi, math.pi))
    for cx, cy, a0, a1 in corners:
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            pts.append(cx + r * math.cos(a))
            pts.append(cy + r * math.sin(a))
    return pts


def grad_round(c, x0, y0, x1, y1, r, stops, tags=(), outline=None, ow=1):
    w = x1 - x0
    h = int(round(y1 - y0))
    for i in range(h + 1):
        yy = y0 + i
        if i < r:
            dx = r - math.sqrt(max(0.0, r * r - (r - i - 0.5) ** 2))
        elif i > h - r:
            j = h - i
            dx = r - math.sqrt(max(0.0, r * r - (r - j - 0.5) ** 2))
        else:
            dx = 0.0
        col = grad_color(stops, i / float(max(1, h)))
        c.create_line(x0 + dx, yy, x1 - dx, yy, fill=col, width=1, tags=tags)
    if outline:
        c.create_polygon(rr_points(x0 + 0.5, y0 + 0.5, x1 - 0.5, y1 - 0.5, r),
                         fill="", outline=outline, width=ow, tags=tags)


def hgrad(c, x0, y0, x1, y1, stops, tags=(), steps=40):
    col = []
    for i in range(steps):
        t = i / float(max(1, steps - 1))
        xa = x0 + (x1 - x0) * i / steps
        xb = x0 + (x1 - x0) * (i + 1) / steps
        c.create_rectangle(xa, y0, xb, y1, fill=grad_color(stops, t), outline="", tags=tags)


TITLE_ACT = [(0.0, "#4E9BFB"), (0.06, "#2E84F7"), (0.2, "#0E64EE"), (0.45, "#0659E4"), (1.0, "#0352DC")]
TITLE_INACT = [(0.0, "#C6DAFB"), (0.2, "#ABC6F4"), (1.0, "#8FB1EC")]
BTN_STOPS = [(0.0, "#FFFFFF"), (0.12, "#F8F7F2"), (0.85, "#ECE9D8"), (1.0, "#DDD9C8")]
BTN_HOVER = [(0.0, "#FFFDF3"), (0.5, "#FBF6E6"), (1.0, "#F1E8CD")]
BTN_PRESS = [(0.0, "#DCD9CC"), (1.0, "#EFEDE4")]
MENU_HL = "#316AC5"


# ---------------------------------------------------------------- icon painting
def draw_flag(c, x, y, s, tags=()):
    """Windows flag: four waving panes."""
    w = s / 2.0
    panes = [(0, 0, "#F25022"), (1, 0, "#7FBA00"), (0, 1, "#00A4EF"), (1, 1, "#FFB900")]
    for px, py, col in panes:
        bx = x + px * (w + s * 0.07)
        by = y + py * (w + s * 0.07)
        pts = []
        n = 5
        for i in range(n + 1):
            t = i / float(n)
            pts.append((bx + t * w, by + math.sin(t * math.pi * 1.6 + px * 0.6 + py * 0.4) * w * 0.16))
        for i in range(n, -1, -1):
            t = i / float(n)
            pts.append((bx + t * w, by + w * 0.86 + math.sin(t * math.pi * 1.6 + px * 0.6 + py * 0.4) * w * 0.16))
        flat = []
        for a, b in pts:
            flat += [a, b]
        c.create_polygon(flat, fill=col, outline="", tags=tags)


def draw_user(c, x, y, s, tags=()):
    if draw_asset_icon(c, x, y, s, "user", tags):
        return
    u = s / 48.0
    c.create_rectangle(x, y, x + s, y + s, fill="#5B8FE8", outline="#2E63C2", tags=tags)
    c.create_oval(x + 10 * u, y + 6 * u, x + 38 * u, y + 34 * u, fill="#FFD9A8", outline="#B98A5A", tags=tags)
    c.create_arc(x + 8 * u, y + 2 * u, x + 40 * u, y + 28 * u, start=0, extent=180, style="chord",
                 fill="#7A4A1E", outline="#5A3410", tags=tags)
    c.create_oval(x + 18 * u, y + 18 * u, x + 21 * u, y + 21 * u, fill="#333333", outline="", tags=tags)
    c.create_oval(x + 27 * u, y + 18 * u, x + 30 * u, y + 21 * u, fill="#333333", outline="", tags=tags)
    c.create_arc(x + 18 * u, y + 20 * u, x + 30 * u, y + 30 * u, start=200, extent=140, style="arc",
                 outline="#8A4A2A", width=max(1, int(2 * u)), tags=tags)
    c.create_arc(x + 2 * u, y + 34 * u, x + 46 * u, y + 64 * u, start=0, extent=180, style="chord",
                 fill="#3C6FD0", outline="#2A55A8", tags=tags)


def win7_uac(app, action, target, on_ok):
    try:
        if not app.save.get("uac_enabled", True):
            on_ok()
            return
    except Exception:
        pass
    try:
        app.log_event("安全", "用户账户控制：允许 %s：%s" % (action, target))
    except Exception:
        pass
    msgbox(app, "用户账户控制", "你要允许此程序对你的计算机进行更改吗？\n\n程序：%s\n操作：%s\n\n发布者：Microsoft Windows / aohu20\n文件来源：本机模拟系统" % (str(target)[:60], action),
           "question", buttons=[("是", True, True), ("否", False, False)], on_result=lambda r: on_ok() if r else None)


def draw_msg_icon(c, x, y, s, kind, tags=()):
    ak = {"error": "msg_error", "warn": "msg_warn", "question": "msg_question"}.get(kind, "msg_info")
    if draw_asset_icon(c, x, y, s, ak, tags):
        return
    u = s / 32.0
    if kind == "error":
        c.create_oval(x + 2 * u, y + 2 * u, x + 30 * u, y + 30 * u, fill="#E33B2E", outline="#A61B10", width=2, tags=tags)
        c.create_line(x + 10 * u, y + 10 * u, x + 22 * u, y + 22 * u, fill="white", width=3, tags=tags)
        c.create_line(x + 22 * u, y + 10 * u, x + 10 * u, y + 22 * u, fill="white", width=3, tags=tags)
    elif kind == "warn":
        c.create_polygon(x + 16 * u, y + 2 * u, x + 31 * u, y + 29 * u, x + 1 * u, y + 29 * u,
                         fill="#FFD23C", outline="#B88A00", width=2, tags=tags)
        c.create_text(x + 16 * u, y + 19 * u, text="!", fill="black", font=("DejaVu Sans", int(15 * u), "bold"), tags=tags)
    elif kind == "question":
        c.create_oval(x + 2 * u, y + 2 * u, x + 30 * u, y + 30 * u, fill="#2F7BE0", outline="#154A9E", width=2, tags=tags)
        c.create_text(x + 16 * u, y + 15 * u, text="?", fill="white", font=("DejaVu Sans", int(16 * u), "bold"), tags=tags)
    else:
        c.create_oval(x + 2 * u, y + 2 * u, x + 30 * u, y + 30 * u, fill="#2F7BE0", outline="#154A9E", width=2, tags=tags)
        c.create_text(x + 16 * u, y + 15 * u, text="i", fill="white", font=("DejaVu Serif", int(16 * u), "bold"), tags=tags)


WIN7_DEFAULT_ICONS = {
    "photoviewer": (1, "#1E6FB8", "#FFFFFF", "PV"),
    "mediacenter": (0, "#2B6CB0", "#FFFFFF", "MC"),
    "dvdmaker": (2, "#8B4513", "#FFFFFF", "DVD"),
    "fax": (0, "#3F6F8F", "#FFFFFF", "FAX"),
    "xps": (3, "#2F6B4F", "#FFFFFF", "XPS"),
    "snipping": (0, "#D9534F", "#FFFFFF", "SC"),
    "sticky": (0, "#F2C12E", "#5A4200", "NOTE"),
    "mathinput": (2, "#5B4B8A", "#FFFFFF", "MATH"),
    "charmap": (0, "#4F6D8A", "#FFFFFF", "Aα"),
    "journal": (3, "#7A4E2D", "#FFFFFF", "JN"),
    "contacts": (1, "#2D7D9A", "#FFFFFF", "AB"),
    "devmgmt": (2, "#4A6572", "#FFFFFF", "DEV"),
    "diskcleanup": (0, "#607D8B", "#FFFFFF", "CLN"),
    "defrag": (3, "#3D5A80", "#FFFFFF", "DFG"),
    "tasksched": (0, "#5C6BC0", "#FFFFFF", "TS"),
    "eventviewer": (2, "#B71C1C", "#FFFFFF", "EVT"),
    "resmon": (1, "#00838F", "#FFFFFF", "RM"),
    "perfmon": (0, "#2E7D32", "#FFFFFF", "PM"),
    "services": (2, "#455A64", "#FFFFFF", "SVC"),
    "msconfig": (0, "#6A1B9A", "#FFFFFF", "CFG"),
    "regedit": (3, "#1565C0", "#FFFFFF", "REG"),
    "sysrestore": (1, "#00695C", "#FFFFFF", "SR"),
    "defender": (4, "#1B5E20", "#FFFFFF", "DEF"),
    "firewall": (4, "#C62828", "#FFFFFF", "FW"),
    "bitlocker": (4, "#37474F", "#FFFFFF", "BL"),
    "credmgr": (1, "#4527A0", "#FFFFFF", "KEY"),
    "easytransfer": (0, "#0277BD", "#FFFFFF", "ET"),
    "anytimeupgrade": (2, "#AD1457", "#FFFFFF", "UPG"),
    "wsearch": (1, "#1976D2", "#FFFFFF", "SRCH"),
    "rdp": (0, "#263238", "#FFFFFF", "RDP"),
    "powershell": (0, "#012456", "#FFFFFF", "PS"),
    "magnifier": (1, "#4E342E", "#FFFFFF", "MAG"),
    "osk": (0, "#37474F", "#FFFFFF", "KEYB"),
    "narrator": (1, "#6D4C41", "#FFFFFF", "NAR"),
    "speechrec": (2, "#7B1FA2", "#FFFFFF", "MIC"),
    "synccenter": (3, "#00695C", "#FFFFFF", "SYNC"),
    "mobility": (0, "#546E7A", "#FFFFFF", "MOB"),
    "projection": (2, "#3949AB", "#FFFFFF", "PRJ"),
    "freecell": (0, "#1B7A3D", "#FFFFFF", "FC"),
    "spider": (0, "#6A1B9A", "#FFFFFF", "SPD"),
    "hearts": (1, "#C62828", "#FFFFFF", "♥"),
    "chess": (0, "#4E342E", "#FFFFFF", "♞"),
    "mahjong": (2, "#B8860B", "#FFFFFF", "麻"),
    "purble": (1, "#D81B60", "#FFFFFF", "PP"),
    "useraccounts": (1, "#1976D2", "#FFFFFF", "USR"),
    "networkcenter": (2, "#00838F", "#FFFFFF", "NET"),
    "devicesprinters": (0, "#455A64", "#FFFFFF", "PRN"),
    "fonts": (0, "#5D4037", "#FFFFFF", "Aa"),
    "photogallery": (1, "#00897B", "#FFFFFF", "PG"),
    "moviemaker": (0, "#AD1457", "#FFFFFF", "MM"),
    "messenger": (1, "#1E88E5", "#FFFFFF", "IM"),
}


def draw_icon(c, x, y, s, kind, tags=()):
    if draw_asset_icon(c, x, y, s, kind, tags):
        return
    u = s / 48.0
    tc = tags

    def rect(x0, y0, x1, y1, fill, outline="", w=1):
        return c.create_rectangle(x + x0 * u, y + y0 * u, x + x1 * u, y + y1 * u, fill=fill, outline=outline,
                                  width=w if s > 24 else 1, tags=tc)

    def oval(x0, y0, x1, y1, fill, outline="", w=1):
        return c.create_oval(x + x0 * u, y + y0 * u, x + x1 * u, y + y1 * u, fill=fill, outline=outline,
                             width=w if s > 24 else 1, tags=tc)

    def poly(pts, fill, outline="", w=1):
        flat = []
        for px, py in pts:
            flat += [x + px * u, y + py * u]
        return c.create_polygon(flat, fill=fill, outline=outline, width=w if s > 24 else 1, tags=tc)

    def line(x0, y0, x1, y1, fill, w=1):
        return c.create_line(x + x0 * u, y + y0 * u, x + x1 * u, y + y1 * u, fill=fill, width=max(1, w * u) if s > 24 else 1, tags=tc)

    def txt(cx, cy, text, size, fill, bold=False, fam=None, anchor="center"):
        return c.create_text(x + cx * u, y + cy * u, text=text, fill=fill, anchor=anchor,
                             font=(fam or UI_FONT, max(5, int(round(size * u))), "bold" if bold else "normal"), tags=tc)

    def arc(x0, y0, x1, y1, start, extent, fill, w=2, style="arc"):
        return c.create_arc(x + x0 * u, y + y0 * u, x + x1 * u, y + y1 * u, start=start, extent=extent,
                            style=style, outline=fill, width=max(1, int(round(w * u))) if s > 24 else 1, tags=tc)

    if kind == "win7":
        rect(4, 8, 44, 40, "#1E5FAE", "#0C3E82", 2)
        for i, (qx, qy) in enumerate(((10, 14), (27, 14), (10, 27), (27, 27))):
            rect(qx, qy, qx + 13, qy + 11, WIN7_COLORS[i])
        rect(2, 3, 46, 7, "#3E8BE8")
    elif kind == "computer":
        rect(2, 4, 40, 31, "#2B6FD6", "#1B4F9C", 2)
        rect(5, 7, 37, 27, "#4A9BF5")
        rect(5, 7, 37, 12, "#8CC4FF")
        rect(5, 22, 37, 27, "#2F77DA")
        rect(18, 31, 24, 35, "#9AA3AB")
        rect(12, 35, 30, 38, "#C2C9D0", "#6F777E")
        rect(38, 18, 47, 42, "#DDD8CB", "#8A8578")
        rect(40, 22, 45, 24, "#8FA0B4")
        rect(40, 28, 45, 29, "#8FA0B4")
        oval(42, 36, 45, 39, "#37C837")
        rect(8, 41, 32, 45, "#B9C0C7", "#8A9098")

    elif kind == "folder":
        poly([(3, 10), (17, 10), (21, 15), (45, 15), (45, 41), (3, 41)], "#E0A100", "#A67600")
        rect(14, 5, 35, 23, "#FFFFFF", "#8A8A8A")
        line(17, 10, 31, 10, "#9BB4D4")
        line(17, 14, 31, 14, "#9BB4D4")
        rect(3, 20, 45, 41, "#FFD45E", "#C08A00")
        rect(5, 22, 43, 24, "#FFE99E")

    elif kind == "docs":
        poly([(3, 10), (17, 10), (21, 15), (45, 15), (45, 41), (3, 41)], "#E0A100", "#A67600")
        rect(12, 4, 36, 25, "#FFFFFF", "#8A8A8A")
        line(15, 9, 33, 9, "#9BB4D4")
        line(15, 13, 33, 13, "#9BB4D4")
        line(15, 17, 28, 17, "#9BB4D4")
        rect(3, 22, 45, 41, "#FFD45E", "#C08A00")

    elif kind == "pics":
        rect(5, 10, 43, 40, "#FFFFFF", "#3C6FB8", 2)
        rect(8, 13, 40, 37, "#7CC4F2")
        oval(28, 16, 36, 24, "#FFE25A", "#D9A600")
        poly([(8, 37), (20, 22), (29, 33), (34, 27), (40, 37)], "#4BA83A")

    elif kind == "recycle":
        poly([(11, 14), (37, 14), (34, 43), (14, 43)], "#C3CDD6", "#6F7A85", 2)
        poly([(31, 15), (37, 15), (34, 42), (29, 42)], "#9FACB8")
        rect(8, 10, 40, 15, "#DCE3E8", "#6F7A85")
        rect(19, 7, 29, 10, "#B8C2CB", "#6F7A85")
        txt(24, 29, "♻", 17, "#2F86D8", True, "DejaVu Sans")

    elif kind == "ie":
        oval(4, 3, 43, 42, "#EAF4FF", "#4A8FE0")
        txt(22, 23, "e", 34, "#1E73D8", True, "DejaVu Serif")
        arc(2, 14, 46, 34, 200, 300, "#FFC400", 3)

    elif kind == "notepad":
        rect(9, 4, 39, 44, "#FFFFFF", "#6C8FBF", 2)
        rect(9, 4, 39, 11, "#3C7FE0", "#2F63B0")
        rect(7, 4, 41, 7, "#7AA7E8", "#2F63B0")
        for yy in (16, 21, 26, 31, 36):
            line(14, yy, 34, yy, "#9DB8D9")
        line(14, 41, 28, 41, "#9DB8D9")

    elif kind == "calc":
        rect(8, 3, 40, 45, "#DCDCDC", "#6B6B6B", 2)
        rect(12, 7, 36, 17, "#B7D8A6", "#4F7A3C")
        txt(34, 12, "0", 7, "#1E3A12", False, MONO_FONT, "e")
        for r in range(3):
            for cc in range(3):
                rect(13 + cc * 8, 22 + r * 7, 19 + cc * 8, 27 + r * 7, "#7C8FA3", "#3F4C59")
        rect(13, 38, 27, 43, "#7C8FA3", "#3F4C59")

    elif kind == "mine":
        rect(3, 3, 45, 45, "#C0C0C0", "#7A7A7A", 2)
        rect(6, 6, 42, 42, "#D4D4D4", "")
        oval(15, 15, 35, 35, "#1A1A1A")
        for a in range(8):
            ang = a * math.pi / 4
            line(25 + 6 * math.cos(ang), 25 + 6 * math.sin(ang), 25 + 13 * math.cos(ang), 25 + 13 * math.sin(ang), "#1A1A1A", 2)
        oval(19, 19, 23, 23, "#FFFFFF")
        line(31, 12, 31, 27, "#222222", 2)
        poly([(31, 12), (40, 15), (31, 19)], "#E33B2E")

    elif kind == "paint":
        oval(4, 10, 44, 40, "#E8B36A", "#9C6B2A", 2)
        oval(10, 20, 17, 27, "#E33B2E")
        oval(17, 27, 24, 34, "#2F86D8")
        oval(27, 27, 34, 34, "#39A845")
        oval(31, 17, 38, 24, "#F5D400")
        oval(14, 15, 21, 22, "#8A4FC4")
        line(28, 29, 44, 9, "#7A4A1E", 3)
        line(41, 6, 46, 11, "#E33B2E", 4)

    elif kind == "cmd":
        rect(3, 7, 45, 41, "#000000", "#555555", 2)
        rect(6, 10, 42, 14, "#1F3F8F")
        txt(9, 25, "C:\\_", 13, "#E8E8E8", False, MONO_FONT, "w")

    elif kind == "wmp":
        oval(3, 3, 45, 45, "#F28C1E", "#B85E00", 2)
        oval(8, 8, 40, 40, "#FFB347")
        poly([(19, 14), (35, 24), (19, 34)], "#FFFFFF", "#FFFFFF")

    elif kind == "sysprops":
        rect(4, 8, 44, 40, "#2F6FD6", "#1B4F9C", 2)
        rect(7, 11, 41, 16, "#6FA9F5")
        rect(10, 20, 26, 22, "#FFFFFF")
        rect(10, 25, 22, 27, "#FFFFFF")
        oval(26, 20, 42, 36, "#FFD23C", "#B88A00")
        txt(34, 27, "?", 10, "#333333", True, "DejaVu Sans")

    elif kind == "display":
        rect(3, 6, 45, 34, "#2B6FD6", "#1B4F9C", 2)
        rect(6, 9, 42, 31, "#5CA6F7")
        rect(6, 9, 42, 14, "#A5D2FF")
        poly([(10, 31), (20, 18), (28, 27), (33, 21), (39, 31)], "#3F9A3A")
        oval(30, 12, 36, 18, "#FFE25A")
        rect(20, 34, 28, 38, "#9AA3AB")
        rect(13, 38, 35, 42, "#C2C9D0", "#6F777E")

    elif kind == "media":
        rect(4, 12, 44, 36, "#3B3F46", "#1E2126", 2)
        rect(8, 16, 25, 32, "#7CC4F2")
        oval(28, 14, 40, 26, "#222222", "#666666")
        oval(32, 18, 36, 22, "#AAAAAA")
        rect(8, 38, 40, 40, "#C2C9D0")

    elif kind == "txt":
        poly([(9, 4), (33, 4), (40, 11), (40, 44), (9, 44)], "#FFFFFF", "#6C8FBF", 2)
        poly([(33, 4), (40, 11), (33, 11)], "#C6D8EE", "#6C8FBF")
        for yy in (18, 23, 28, 33, 38):
            line(14, yy, 34, yy, "#9DB8D9")

    elif kind == "dl":
        poly([(7, 6), (34, 6), (41, 13), (41, 42), (7, 42)], "#FFFFFF", "#6C8FBF", 2)
        poly([(34, 6), (41, 13), (34, 13)], "#C6D8EE", "#6C8FBF")
        rect(13, 9, 31, 16, "#2F7BE0", "")
        line(24, 21, 24, 33, "#1A5FBF")
        poly([(19, 30), (24, 36), (29, 30)], "#1A5FBF", "#1A5FBF")

    elif kind == "solitaire":
        rect(6, 8, 28, 38, "#FFFFFF", "#556677", 2)
        txt(17, 16, "A", 9, "#D03030", True, "DejaVu Sans", "center")
        txt(17, 28, "♥", 14, "#D03030", False, "DejaVu Sans", "center")
        rect(18, 14, 42, 44, "#FFFFFF", "#556677", 2)
        txt(30, 22, "K", 9, "#111111", True, "DejaVu Sans", "center")
        txt(30, 34, "♠", 14, "#111111", False, "DejaVu Sans", "center")

    elif kind == "help":
        oval(3, 3, 45, 45, "#2F7BE0", "#154A9E", 2)
        txt(24, 23, "?", 27, "#FFFFFF", True, "DejaVu Sans")

    elif kind == "search":
        oval(5, 5, 31, 31, "#BFE0FF", "#1E5FC0", 3)
        line(28, 28, 43, 43, "#7A4A1E", 5)
        arc(10, 10, 26, 26, 100, 90, "#FFFFFF", 2)

    elif kind == "run":
        rect(4, 10, 44, 38, "#FFFFFF", "#3C6FB8", 2)
        rect(4, 10, 44, 16, "#3C7FE0", "#2F63B0")
        poly([(14, 24), (24, 24), (24, 19), (34, 27), (24, 35), (24, 30), (14, 30)], "#2FA83A", "#1C6E24")

    elif kind == "logoff":
        oval(3, 3, 45, 45, "#E8A31E", "#9C6400", 2)
        poly([(13, 22), (24, 22), (24, 15), (36, 24), (24, 33), (24, 26), (13, 26)], "#FFFFFF", "#FFFFFF")

    elif kind == "shutdown":
        oval(3, 3, 45, 45, "#E33B2E", "#9C1A10", 2)
        arc(11, 10, 37, 36, -60, 300, "#FFFFFF", 4)
        line(24, 8, 24, 24, "#FFFFFF", 4)

    elif kind == "restart":
        oval(3, 3, 45, 45, "#3FA83A", "#1C6E24", 2)
        arc(10, 10, 38, 38, 30, 300, "#FFFFFF", 4)
        poly([(34, 10), (42, 20), (31, 20)], "#FFFFFF", "#FFFFFF")

    elif kind == "standby":
        oval(3, 3, 45, 45, "#E8A31E", "#9C6400", 2)
        arc(11, 11, 37, 37, 60, 250, "#FFFFFF", 4)

    elif kind == "volume":
        poly([(5, 18), (14, 18), (24, 9), (24, 39), (14, 30), (5, 30)], "#C8D4DE", "#3F4F5F")
        arc(20, 12, 40, 36, -55, 110, "#3F4F5F", 2)
        arc(24, 8, 46, 40, -50, 100, "#3F4F5F", 2)

    elif kind == "hd":
        rect(4, 12, 44, 38, "#C8CCD2", "#6F777E", 2)
        rect(4, 12, 44, 22, "#E4E7EB", "#6F777E")
        rect(10, 26, 30, 29, "#7C8FA3")
        oval(34, 29, 40, 35, "#37C837")
        rect(8, 16, 20, 19, "#A8B2BE")

    elif kind == "cd":
        oval(3, 6, 45, 44, "#D8DCE2", "#6F777E", 2)
        oval(13, 16, 35, 36, "#F4F6F8", "#8A929C")
        oval(21, 23, 27, 29, "#9AA3AD")
        arc(5, 8, 43, 42, 30, 80, "#E86AB0", 3)
        arc(5, 8, 43, 42, 150, 70, "#5CA6F7", 3)

    elif kind == "floppy":
        rect(6, 6, 42, 42, "#3F6FB5", "#23477F", 2)
        rect(16, 6, 32, 20, "#D8DCE2", "#23477F")
        rect(21, 9, 28, 18, "#7C8FA3")
        rect(10, 28, 38, 42, "#FFFFFF", "#23477F")
        line(14, 32, 34, 32, "#9DB8D9")
        line(14, 36, 34, 36, "#9DB8D9")

    elif kind == "msg":
        poly([(5, 8), (43, 8), (43, 32), (22, 32), (12, 42), (12, 32), (5, 32)], "#FFFFFF", "#3C6FB8", 2)
        line(12, 16, 36, 16, "#6F8FB8")
        line(12, 22, 36, 22, "#6F8FB8")

    elif kind == "net":
        oval(3, 12, 30, 39, "#2F86D8", "#154A9E")
        arc(8, 12, 24, 39, 0, 360, "#BFE0FF", 1)
        arc(3, 19, 30, 30, 0, 360, "#BFE0FF", 1)
        rect(22, 22, 46, 42, "#E4E7EB", "#6F777E")
        rect(26, 26, 42, 34, "#5CA6F7")

    elif kind == "searchfile":
        rect(8, 4, 40, 44, "#FFFFFF", "#6C8FBF", 2)
        line(14, 12, 34, 12, "#9DB8D9")
        line(14, 18, 34, 18, "#9DB8D9")
        line(14, 24, 26, 24, "#9DB8D9")

    elif kind == "clock":
        oval(4, 4, 44, 44, "#FFFFFF", "#3C6FB8", 3)
        line(24, 24, 24, 12, "#333333", 3)
        line(24, 24, 34, 28, "#333333", 3)

    elif kind == "gear":
        oval(10, 10, 38, 38, "#C8CCD2", "#4F5F6F", 2)
        oval(18, 18, 30, 30, "#ECE9D8", "#4F5F6F", 2)
        for a in range(8):
            ang = a * math.pi / 4
            line(24 + 12 * math.cos(ang), 24 + 12 * math.sin(ang), 24 + 17 * math.cos(ang), 24 + 17 * math.sin(ang), "#4F5F6F", 3)

    elif kind == "luckywheel":
        oval(3, 3, 45, 45, "#FFE9A8", "#B8860B", 2)
        for i, col in enumerate(("#E74C3C", "#F39C12", "#F1C40F", "#2ECC71", "#3498DB", "#9B59B6")):
            c.create_arc(x + 5 * u, y + 5 * u, x + 43 * u, y + 43 * u, start=90 - i * 60, extent=-60,
                         style="pieslice", fill=col, outline="#FFFFFF",
                         width=max(1, int(round(1.2 * u))) if s > 24 else 1, tags=tc)
        oval(18, 18, 30, 30, "#FFFFFF", "#B8860B", 2)
        poly([(24, 1), (18, 10), (30, 10)], "#D6362B", "#7A140E", 2)

    elif kind == "passwordkey":
        rect(4, 4, 44, 44, "#263B5E", "#0F1F3A", 2)
        oval(12, 8, 32, 28, "#FFD34D", "#B8860B", 3)
        oval(18, 14, 26, 22, "#263B5E", "#B8860B", 1)
        line(22, 27, 22, 41, "#FFD34D", 3)
        line(22, 35, 31, 35, "#FFD34D", 3)
        line(22, 40, 35, 40, "#FFD34D", 3)

    elif kind == "currency":
        oval(4, 4, 44, 44, "#2F7D4E", "#174A2A", 2)
        oval(8, 8, 40, 40, "#3FA866", "#1D6B3B", 1)
        txt(24, 25, "¥$", 14, "#FFFFFF", True, "DejaVu Sans")

    elif kind in WIN7_DEFAULT_ICONS:
        shape, bg, fg, glyph = WIN7_DEFAULT_ICONS[kind]
        if shape == 0:
            rect(4, 5, 44, 43, bg, "#FFFFFF", 2)
        elif shape == 1:
            oval(4, 4, 44, 44, bg, "#FFFFFF", 2)
        elif shape == 2:
            poly([(6, 13), (24, 4), (42, 13), (42, 35), (24, 44), (6, 35)], bg, "#FFFFFF", 2)
        elif shape == 3:
            poly([(24, 3), (45, 24), (24, 45), (3, 24)], bg, "#FFFFFF", 2)
        else:
            poly([(8, 5), (40, 5), (44, 16), (38, 43), (10, 43), (4, 16)], bg, "#FFFFFF", 2)
        fsz = 12 if len(glyph) <= 2 else (9 if len(glyph) == 3 else 7)
        txt(24, 25, glyph, fsz, fg, True, "DejaVu Sans")

    elif kind.startswith("app_"):
        aid = kind[4:]
        code = "".join(ch for ch in aid.upper() if ch.isalnum())[:2] or "AP"
        h = sum(ord(ch) * (i + 3) for i, ch in enumerate(aid))
        pal = ("#2563EB", "#B45309", "#0F766E", "#7C3AED", "#BE123C", "#0369A1", "#4D7C0F", "#9D174D",
               "#4338CA", "#A16207", "#047857", "#B91C1C", "#1D4ED8", "#6D28D9", "#C2410C", "#15803D",
               "#0E7490", "#A21CAF", "#374151", "#92400E")
        col = pal[h % len(pal)]
        sh = (h // 7) % 4
        if sh == 0:
            rect(4, 4, 44, 44, col, "#FFFFFF", 2)
        elif sh == 1:
            oval(4, 4, 44, 44, col, "#FFFFFF", 2)
        elif sh == 2:
            poly([(6, 13), (24, 4), (42, 13), (42, 35), (24, 44), (6, 35)], col, "#FFFFFF", 2)
        else:
            poly([(24, 3), (45, 24), (24, 45), (3, 24)], col, "#FFFFFF", 2)
        rect(15, 4, 33, 9, "#FFFFFF", "", 0)
        txt(24, 26, code, 13, "#FFFFFF", True, "DejaVu Sans")

    elif kind == "weather":
        oval(25, 5, 43, 23, "#FFD34D", "#D99A00", 2)
        for a in range(8):
            ang = a * math.pi / 4
            line(34 + 10 * math.cos(ang), 14 + 10 * math.sin(ang), 34 + 13 * math.cos(ang), 14 + 13 * math.sin(ang), "#E0A100", 2)
        oval(6, 18, 27, 39, "#FFFFFF", "#8CA6C4", 2)
        oval(16, 12, 36, 32, "#FFFFFF", "#8CA6C4", 2)
        oval(25, 21, 43, 39, "#FFFFFF", "#8CA6C4", 2)
        rect(10, 25, 40, 38, "#FFFFFF", "", 0)
        line(10, 38, 40, 38, "#8CA6C4", 2)
        line(16, 42, 13, 47, "#3C8FE0", 2)
        line(25, 42, 22, 47, "#3C8FE0", 2)
        line(34, 42, 31, 47, "#3C8FE0", 2)

    elif kind == "ip":
        oval(3, 5, 39, 41, "#2E86DE", "#154A9E", 2)
        arc(10, 5, 32, 41, 0, 360, "#BFE0FF", 1)
        arc(3, 15, 39, 31, 0, 360, "#BFE0FF", 1)
        line(21, 5, 21, 41, "#BFE0FF", 1)
        line(3, 23, 39, 23, "#BFE0FF", 1)
        rect(28, 28, 46, 43, "#FFFFFF", "#1E5FAE", 2)
        txt(37, 35, "IP", 9, "#1E5FAE", True, "DejaVu Sans")

    elif kind == "qrcode":
        rect(4, 4, 44, 44, "#FFFFFF", "#222222", 2)
        for qx, qy in ((8, 8), (31, 8), (8, 31)):
            rect(qx, qy, qx + 9, qy + 9, "#111111")
            rect(qx + 2, qy + 2, qx + 7, qy + 7, "#FFFFFF")
            rect(qx + 4, qy + 4, qx + 5, qy + 5, "#111111")
        for qx, qy in ((22, 8), (26, 14), (22, 22), (30, 22), (34, 28), (38, 34), (24, 30), (30, 38), (40, 17), (18, 38), (12, 22)):
            rect(qx, qy, qx + 4, qy + 4, "#111111")

    elif kind == "shooter":
        poly([(5, 22), (18, 18), (24, 6), (30, 18), (43, 22), (30, 26), (24, 39), (18, 26)], "#E2533C", "#8F1810", 2)
        poly([(24, 10), (27, 20), (24, 24), (21, 20)], "#FFE9A8")
        line(8, 36, 16, 44, "#3A7BD5", 3)
        line(40, 36, 32, 44, "#3A7BD5", 3)
    elif kind == "link":
        rect(8, 6, 40, 44, "#FFFFFF", "#5A7BA8", 2)
        line(12, 14, 36, 14, "#B8CCE4", 2)
        line(12, 20, 30, 20, "#B8CCE4", 2)
        poly([(15, 27), (27, 27), (27, 21), (38, 31), (27, 41), (27, 35), (15, 35)], "#2F6FD8", "#1B4F9E", 1)

    else:
        rect(6, 6, 42, 42, "#ECE9D8", "#888888", 2)


# ---------------------------------------------------------------- small widgets
WIN7_COLORS = ("#F25022", "#7FBA00", "#00A4EF", "#FFB900")


def draw_win7_logo(c, cx, cy, s, tags=(), glow=False):
    gap = max(2, s * 0.06)
    pw = (s - gap) / 2.0
    xs = (cx - s / 2.0, cx + gap / 2.0)
    ys = (cy - s / 2.0, cy + gap / 2.0)
    if glow:
        for k in range(3):
            d = s * 0.55 + k * s * 0.10
            c.create_oval(cx - d, cy - d * 0.7, cx + d, cy + d * 0.7, outline="", fill="#123A6B", stipple="gray25", tags=tags)
    for i, (x, y) in enumerate(((xs[0], ys[0]), (xs[1], ys[0]), (xs[0], ys[1]), (xs[1], ys[1]))):
        c.create_rectangle(x, y, x + pw, y + pw, fill=WIN7_COLORS[i], outline="", tags=tags)
    c.create_rectangle(cx - s / 2.0, cy - s / 2.0, cx + s / 2.0, cy + s / 2.0, outline="#FFFFFF", width=max(1, int(s * 0.045)), tags=tags)


def draw_win7_flag(c, cx, cy, s, tags=(), glow=False):
    u = s / 100.0
    def pp(seq):
        out = []
        for x, y in seq:
            out += [cx + x * u, cy + y * u]
        return out
    if glow:
        for rx, ry in ((64, 46), (52, 37), (40, 29)):
            c.create_oval(cx - rx * u, cy - ry * u, cx + rx * u, cy + ry * u,
                          fill="#19528F", outline="", tags=tags)
    panes = [
        ("#F25022", [(-47, -34), (-27, -31), (-5, -27), (-6, -14), (-7, -1), (-27, -2), (-47, -4)]),
        ("#7FBA00", [(4, -28), (26, -33), (47, -38), (47, -23), (47, -7), (27, -4), (6, -1)]),
        ("#00A4EF", [(-47, 4), (-27, 4), (-6, 5), (-6, 22), (-6, 38), (-27, 36), (-47, 32)]),
        ("#FFB900", [(6, 4), (27, 2), (47, -1), (47, 15), (47, 32), (27, 35), (6, 39)]),
    ]
    for col, seq in panes:
        c.create_polygon(pp(seq), fill=col, outline="#FFFFFF", width=max(1, int(1.2 * u)), tags=tags)
    c.create_line(cx - 48 * u, cy - 2.5 * u, cx + 48 * u, cy - 4.5 * u, fill="#FFFFFF", width=max(1, int(2.4 * u)), tags=tags)
    c.create_line(cx - 1.5 * u, cy - 29 * u, cx + 1 * u, cy + 37 * u, fill="#FFFFFF", width=max(1, int(2.4 * u)), tags=tags)


class XPButton(tk.Canvas):
    def __init__(self, parent, text="", command=None, width=None, height=23, bg="#ECE9D8",
                 default=False, disabled=False, font=None, pad=16, fg="#000000"):
        self.text = text
        self.command = command
        self.default = default
        self.disabled = disabled
        self._bg = bg
        self.fg = fg
        self._state = "normal"
        f = font or F(9)
        if width is None:
            width = max(66, _font_obj(f).measure(text) + pad * 2)
        self.cw = int(width)
        self.ch = int(height)
        super().__init__(parent, width=self.cw, height=self.ch, bg=bg, highlightthickness=0, bd=0)
        self._font = f
        self._redraw()
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<Button-1>", self._on_press)
        self.bind("<ButtonRelease-1>", self._on_release)

    def _redraw(self):
        c = self
        c.delete("all")
        W, H = self.cw, self.ch
        st = self._state
        if self.disabled:
            border = "#B5B3AA"
            stops = [(0.0, "#F6F4EF"), (1.0, "#ECE9DE")]
            tcol = "#9C9A94"
        elif st == "pressed":
            border = "#003C74"
            stops = BTN_PRESS
            tcol = "#000000"
        elif st == "hover" or self.default:
            border = "#003C74"
            stops = BTN_HOVER
            tcol = "#000000"
        else:
            border = "#7C9DBF"
            stops = BTN_STOPS
            tcol = "#000000"
        grad_round(c, 0, 0, W - 1, H - 1, 3, stops, tags=("bg",))
        c.create_polygon(rr_points(0.5, 0.5, W - 0.5, H - 0.5, 3), fill="", outline=border, width=1, tags=("bg",))
        if self.default and not self.disabled:
            c.create_polygon(rr_points(2.0, 2.0, W - 2.0, H - 2.0, 2), fill="", outline="#6E9CC4", width=1, tags=("bg",))
        if not self.disabled:
            tcol = self.fg
        c.create_text(W // 2, H // 2, text=self.text, fill=tcol, font=self._font)

    def set_disabled(self, v):
        self.disabled = v
        self._redraw()

    def _on_enter(self, e):
        if self.disabled:
            return
        self._state = "hover"
        self._redraw()

    def _on_leave(self, e):
        self._state = "normal"
        self._redraw()

    def _on_press(self, e):
        if self.disabled:
            return
        self._state = "pressed"
        self._redraw()

    def _on_release(self, e):
        if self.disabled:
            return
        was = self._state
        self._state = "hover"
        self._redraw()
        if was == "pressed" and 0 <= e.x < self.cw and 0 <= e.y < self.ch and self.command:
            self.command()


class XPMenu:
    ITEM_H = 23
    SEP_H = 7

    def __init__(self, app, items, x, y, owner=None):
        self.app = app
        self.owner = owner
        self.sub = None
        self.items = [it for it in items if it is not None]
        self.rows = []
        maxw = 120
        f = F(9)
        fs = F(8)
        for it in self.items:
            if it.get("sep"):
                continue
            w = _font_obj(f).measure(it.get("label", "")) + 46
            if it.get("sub"):
                w += 20
            if it.get("shortcut"):
                w += _font_obj(fs).measure(it["shortcut"]) + 24
            maxw = max(maxw, w)
        self.w = min(int(maxw), 360)
        h = 4
        for it in self.items:
            h += self.SEP_H if it.get("sep") else self.ITEM_H
        self.h = h + 4
        self.holder = tk.Frame(app.root, bg="#8E8E8E")
        self.holder._xpmenu = True
        self.c = tk.Canvas(self.holder, width=self.w, height=self.h, bg="#FFFFFF", highlightthickness=0, bd=0)
        self.c.pack(padx=1, pady=1)
        # position with screen clamping
        px, py = x, y
        if px + self.w + 2 > app.W:
            px = max(0, app.W - self.w - 2)
        if py + self.h + 2 > app.H:
            py = max(0, app.H - self.h - 2)
        self.x, self.y = px, py
        self.holder.place(x=px, y=py)
        self.holder.lift()
        self.hover = None
        self._after = None
        self._draw()
        self.c.bind("<Motion>", self._on_motion)
        self.c.bind("<Button-1>", self._on_click)
        self.c.bind("<ButtonRelease-1>", self._on_release)
        self.c.bind("<Leave>", self._on_leave)
        app.menus.append(self)

    def _draw(self):
        c = self.c
        c.delete("all")
        y = 2
        self.rows = []
        f = F(9)
        fs = F(8)
        for it in self.items:
            if it.get("sep"):
                c.create_line(26, y + 3, self.w - 8, y + 3, fill="#D6D3CE")
                self.rows.append((y, y + self.SEP_H, None))
                y += self.SEP_H
                continue
            y0, y1 = y, y + self.ITEM_H
            self.rows.append((y0, y1, it))
            y = y1
        for y0, y1, it in self.rows:
            if it is None:
                continue
            mid = (y0 + y1) // 2
            hov = self.hover is it and it.get("enabled", True)
            if hov:
                c.create_rectangle(2, y0, self.w - 2, y1, fill=MENU_HL, outline="")
            en = it.get("enabled", True)
            tcol = "#FFFFFF" if hov else ("#A0A0A0" if not en else "#000000")
            scol = "#E2EBFF" if hov else "#7A7A7A"
            if it.get("icon"):
                draw_icon(c, 6, y0 + 3, 17, it["icon"])
            elif it.get("checked"):
                c.create_line(8, mid, 12, mid + 4, 18, mid - 4, fill="#000000" if not hov else "#FFFFFF", width=2)
            c.create_text(28, mid, text=it.get("label", ""), anchor="w", fill=tcol, font=f)
            if it.get("shortcut"):
                c.create_text(self.w - 10 - (14 if it.get("sub") else 0), mid, text=it["shortcut"], anchor="e", fill=scol, font=fs)
            if it.get("sub"):
                ax = self.w - 15
                c.create_polygon(ax, mid - 4, ax + 7, mid, ax, mid + 4, fill=tcol, outline="")

    def _row_at(self, y):
        for y0, y1, it in self.rows:
            if y0 <= y < y1:
                return it
        return None

    def _on_motion(self, e):
        it = self._row_at(e.y)
        if it is not self.hover:
            self.hover = it
            self._draw()
            if self._after:
                try:
                    self.app.root.after_cancel(self._after)
                except Exception:
                    pass
                self._after = None
            if it and it.get("sub") and it.get("enabled", True):
                self._after = self.app.root.after(140, lambda: self._open_sub(it))

    def _on_leave(self, e):
        x, y = self.app.root.winfo_pointerxy()
        if self.sub and self.sub.contains_point(x, y):
            return

    def contains_point(self, rx, ry):
        return self.x <= rx <= self.x + self.w + 2 and self.y <= ry <= self.y + self.h + 2

    def _open_sub(self, it):
        if self.sub:
            return
        # right side of this menu
        items = it["sub"]() if callable(it["sub"]) else it["sub"]
        sub = XPMenu(self.app, items, self.x + self.w + 2, self.y + self._row_top(it), owner=self)
        if sub.x < self.x + self.w:
            sub.x = max(0, self.x - sub.w - 2)
            sub.holder.place(x=sub.x, y=sub.y)
        self.sub = sub

    def _row_top(self, it):
        for y0, y1, row in self.rows:
            if row is it:
                return y0 - 2
        return 0

    def close_sub(self):
        if self.sub:
            self.sub.close()
            self.sub = None

    def _on_click(self, e):
        it = self._row_at(e.y)
        if it is None or not it.get("enabled", True):
            return
        if it.get("sub"):
            if not self.sub:
                self._open_sub(it)
            return
        cmd = it.get("cmd")
        self.app.close_all_menus()
        if cmd:
            try:
                self.app.root.after(10, cmd)
            except Exception:
                pass

    def _on_release(self, e):
        pass

    def close(self):
        self.close_sub()
        try:
            self.holder.destroy()
        except Exception:
            pass
        if self in self.app.menus:
            self.app.menus.remove(self)
        if self.owner is not None and hasattr(self.owner, "_close"):
            try:
                self.owner._close()
            except Exception:
                pass


class MenuBar(tk.Frame):
    def __init__(self, parent, win, menus):
        super().__init__(parent, bg="#ECE9D8", height=22)
        self.win = win
        self.app = win.app
        self.menus = menus
        self.active_idx = None
        self.btns = []
        for i, (label, items) in enumerate(menus):
            lb = tk.Label(self, text=label, bg="#ECE9D8", fg="#000000", font=F(9), padx=7, pady=2)
            lb.pack(side="left")
            lb.bind("<Button-1>", lambda e, i=i: self._open(i))
            lb.bind("<Enter>", lambda e, i=i: self._hover(i))
            self.btns.append(lb)
        kids = [k for k in self.master.pack_slaves() if k is not self]
        if kids:
            self.pack(side="top", fill="x", before=kids[0])
        else:
            self.pack(side="top", fill="x")

    def _hover(self, i):
        if self.active_idx is not None and self.active_idx != i:
            self._open(i)

    def _open(self, i):
        if self.active_idx == i:
            self._close()
            return
        self._close()
        self.active_idx = i
        lb = self.btns[i]
        for j, b in enumerate(self.btns):
            b.configure(bg=MENU_HL if j == i else "#ECE9D8", fg="#FFFFFF" if j == i else "#000000")
        label, items = self.menus[i]
        if callable(items):
            items = items()
        x = self.winfo_rootx() + lb.winfo_x() - self.app.root.winfo_rootx()
        y = self.winfo_rooty() + lb.winfo_height() - self.app.root.winfo_rooty()
        m = XPMenu(self.app, items, x, y, owner=self)
        self._menu = m
        self.app.menu_owner_cb = self._close

    def _close(self):
        for b in self.btns:
            b.configure(bg="#ECE9D8", fg="#000000")
        self.active_idx = None
        self._menu = None

    def _close_if_owner(self):
        if self.active_idx is not None and not getattr(self, "_menu", None):
            self._close()

# ---------------------------------------------------------------- window
CURSORS = {"e": "sb_h_double_arrow", "w": "sb_h_double_arrow", "s": "sb_v_double_arrow",
           "n": "sb_v_double_arrow", "se": "size_nw_se", "nw": "size_nw_se",
           "sw": "size_ne_sw", "ne": "size_ne_sw"}


class XPWindow:
    TH = 30

    def __init__(self, app, mgr, app_id, title, w, h, icon="txt", resizable=True, x=None, y=None):
        self.app = app
        self.mgr = mgr
        self.app_id = app_id
        self.title = title
        self.w = int(w)
        self.h = int(h)
        self.icon = icon
        self.resizable = resizable
        self.state = "normal"
        self.active = False
        self.alive = True
        self.on_close = None
        self._hover_btn = None
        self._drag = None
        self._resize = None
        self._afters = set()
        self.min_w = 180
        self.min_h = 110
        if x is None or y is None:
            x, y = mgr.next_pos(self.w, self.h)
        x = max(0, min(int(x), app.W - 80))
        y = max(0, min(int(y), app.H - TASKBAR_H - 40))
        self.geo = [x, y, self.w, self.h]
        self.normal_geo = [x, y, self.w, self.h]
        self._pre_min = "normal"
        self.canvas = tk.Canvas(app.root, width=self.w, height=self.h, bg="#ECE9D8",
                                highlightthickness=0, bd=0)
        self.canvas._win = self
        self.content = tk.Frame(self.canvas, bg="#ECE9D8", bd=0, highlightthickness=0)
        self.content._win = self
        self._citem = self.canvas.create_window(3, self.TH, window=self.content, anchor="nw",
                                                width=self.w - 6, height=self.h - self.TH - 3,
                                                tags=("contentwin",))
        self._bind_events()
        self._draw_frame()
        self.canvas.place(x=x, y=y)

    # ---- drawing
    def _btn_boxes(self):
        bx = self.w - 5 - 21
        boxes = {"close": (bx, 4, bx + 21, 25)}
        if self.resizable:
            boxes["max"] = (bx - 25, 4, bx - 4, 25)
            boxes["min"] = (bx - 50, 4, bx - 29, 25)
        return boxes

    def _draw_frame_win7(self):
        c = self.canvas
        W, H = self.w, self.h
        TH = self.TH
        act = self.active
        edge = [(0.0, "#C6E0FB"), (0.35, "#9CC0E8"), (1.0, "#6F97C4")] if act else \
               [(0.0, "#E6EDF5"), (0.35, "#C8D4E2"), (1.0, "#A7B5C6")]
        for y in range(H):
            col = grad_color(edge, y / float(max(1, H - 1)))
            c.create_line(0, y, W, y, fill=col, tags=("frame",))
        for x in range(0, 4):
            c.create_line(x, 0, x, H, fill=grad_color(edge, x / 4.0), tags=("frame",))
            c.create_line(W - 1 - x, 0, W - 1 - x, H, fill=grad_color(edge, x / 4.0), tags=("frame",))
        tstops = [(0.0, "#F2F8FE"), (0.45, "#D4E5F8"), (1.0, "#B4CFEA")] if act else \
                 [(0.0, "#FBFDFF"), (0.45, "#E8EFF7"), (1.0, "#D3DEEA")]
        c.create_rectangle(4, 4, W - 4, TH, fill="#D4E5F8", outline="", tags=("frame",))
        for y in range(3, TH):
            col = grad_color(tstops, (y - 3) / float(max(1, TH - 4)))
            c.create_line(3, y, W - 3, y, fill=col, tags=("frame",))
        c.create_line(3, TH, W - 3, TH, fill="#7EA1C7", tags=("frame",))
        c.create_line(4, 4, W - 4, 4, fill="#FFFFFF", tags=("frame",))
        c.create_rectangle(4, TH + 1, W - 4, H - 4, fill="#F0F0F0", outline="", tags=("frame",))
        c.tag_lower("frame")
        draw_icon(c, 8, 6, 17, self.icon, tags=("frame",))
        tfont = F(9)
        maxw = W - 30 - (82 if self.resizable else 34)
        ttxt = truncate(self.title, tfont, max(20, maxw))
        c.create_text(30, 16, text=ttxt, anchor="w", fill="#14385F" if act else "#62758B", font=tfont, tags=("frame",))
        self._draw_title_buttons_win7()

    def _draw_title_buttons_win7(self):
        c = self.canvas
        boxes = self._btn_boxes()
        for kind in ("close", "max", "min"):
            if kind not in boxes:
                continue
            x0, y0, x1, y1 = boxes[kind]
            hov = self._hover_btn == kind
            if kind == "close":
                stops = [(0.0, "#F7B5AA"), (0.35, "#E85543"), (0.85, "#C9271B"), (1.0, "#A91B12")] if hov else \
                        [(0.0, "#E9A99F"), (0.35, "#D25243"), (0.85, "#AE2A1E"), (1.0, "#8D1B12")]
                outline = "#7A1A12"
            else:
                stops = [(0.0, "#F4FAFF"), (0.4, "#CFE2F7"), (0.85, "#9CBEE3"), (1.0, "#7EA5D0")] if hov else \
                        [(0.0, "#E6F0FB"), (0.4, "#BBD4EE"), (0.85, "#8BAFD7"), (1.0, "#7499C2")]
                outline = "#567AA3"
            grad_round(c, x0, y0, x1, y1, 3, stops, tags=("frame",), outline=outline)
            gl = "#FFFFFF" if kind != "close" else "#FFFFFF"
            if kind == "close":
                for ax, ay, bx, by in ((6, 6, 15, 15), (15, 6, 6, 15)):
                    c.create_line(x0 + ax, y0 + ay, x0 + bx, y0 + by, fill=gl, width=2, tags=("frame",))
            elif kind == "min":
                c.create_rectangle(x0 + 5, y0 + 13, x0 + 15, y0 + 15, fill="#173A60", outline="", tags=("frame",))
            elif kind == "max":
                if self.state == "max":
                    c.create_rectangle(x0 + 4, y0 + 7, x0 + 14, y0 + 16, outline="#173A60", width=2, tags=("frame",))
                    c.create_rectangle(x0 + 8, y0 + 4, x0 + 17, y0 + 13, outline="#173A60", width=2, tags=("frame",))
                else:
                    c.create_rectangle(x0 + 4, y0 + 4, x0 + 16, y0 + 16, outline="#173A60", width=2, tags=("frame",))
                    c.create_line(x0 + 5, y0 + 4, x0 + 15, y0 + 4, fill="#173A60", width=2, tags=("frame",))

    def _draw_frame(self):
        if self.app.win7:
            self._draw_frame_win7()
            return
        c = self.canvas
        W, H = self.w, self.h
        TH = self.TH
        act = self.active
        border = "#0050EE" if act else "#7BA2E7"
        stops = TITLE_ACT if act else TITLE_INACT
        rt = 7
        n = TH - 1
        for y in range(n):
            if y < rt:
                dx = rt - math.sqrt(max(0.0, rt * rt - (rt - y - 0.5) ** 2))
            else:
                dx = 0.0
            col = grad_color(stops, y / float(n - 1))
            c.create_line(dx, y, W - dx, y, fill=col, width=1, tags=("frame",))
        # body + borders
        c.create_rectangle(3, TH, W - 3, H - 3, fill="#ECE9D8", outline="", tags=("frame",))
        c.create_rectangle(0, TH - 1, W, TH, fill=border, outline="", tags=("frame",))
        c.create_rectangle(0, TH, 3, H - 2, fill=border, outline="", tags=("frame",))
        c.create_rectangle(W - 3, TH, W, H - 2, fill=border, outline="", tags=("frame",))
        c.create_rectangle(0, H - 3, W, H, fill=border, outline="", tags=("frame",))
        c.tag_lower("frame")
        # icon + title
        draw_icon(c, 7, 6, 17, self.icon, tags=("frame",))
        tfont = F(9, True)
        maxw = W - 28 - (82 if self.resizable else 34)
        ttxt = truncate(self.title, tfont, max(20, maxw))
        c.create_text(29, 15, text=ttxt, anchor="w", fill="#FFFFFF" if act else "#F2F7FF",
                      font=tfont, tags=("frame",))
        self._draw_title_buttons()

    def _draw_title_buttons(self):
        c = self.canvas
        boxes = self._btn_boxes()
        for kind in ("close", "max", "min"):
            if kind not in boxes:
                continue
            x0, y0, x1, y1 = boxes[kind]
            hov = self._hover_btn == kind
            if kind == "close":
                stops = [(0.0, "#FFC2B0"), (0.3, "#F47A5E"), (0.85, "#D74627"), (1.0, "#BF3414")] if hov else \
                        [(0.0, "#F4A48E"), (0.3, "#E65A40"), (0.85, "#CE3A1C"), (1.0, "#B22A10")]
                outline = "#6E1608"
            else:
                stops = [(0.0, "#B4D4FF"), (0.35, "#6BA6FA"), (0.85, "#2C6CE3"), (1.0, "#1F58CC")] if hov else \
                        [(0.0, "#8ABAFC"), (0.35, "#4A8CF3"), (0.85, "#205FD8"), (1.0, "#1A4EC2")]
                outline = "#10388F"
            grad_round(c, x0, y0, x1, y1, 3, stops, tags=("frame",), outline=outline)
            if kind == "close":
                for ax, ay, bx, by in ((6, 6, 15, 15), (15, 6, 6, 15)):
                    c.create_line(x0 + ax, y0 + ay, x0 + bx, y0 + by, fill="#7A1A0A", width=3, tags=("frame",))
                    c.create_line(x0 + ax, y0 + ay, x0 + bx, y0 + by, fill="#FFFFFF", width=2, tags=("frame",))
            elif kind == "min":
                c.create_rectangle(x0 + 5, y0 + 13, x0 + 15, y0 + 15, fill="#FFFFFF", outline="", tags=("frame",))
            elif kind == "max":
                if self.state == "max":
                    c.create_rectangle(x0 + 4, y0 + 7, x0 + 14, y0 + 16, outline="#FFFFFF", width=2, tags=("frame",))
                    c.create_rectangle(x0 + 8, y0 + 4, x0 + 17, y0 + 13, outline="#FFFFFF", width=2, tags=("frame",))
                else:
                    c.create_rectangle(x0 + 4, y0 + 4, x0 + 16, y0 + 16, outline="#FFFFFF", width=2, tags=("frame",))
                    c.create_line(x0 + 5, y0 + 4, x0 + 15, y0 + 4, fill="#FFFFFF", width=2, tags=("frame",))

    # ---- events
    def _bind_events(self):
        c = self.canvas
        c.bind("<Button-1>", self._on_press)
        c.bind("<B1-Motion>", self._on_motion)
        c.bind("<ButtonRelease-1>", self._on_release)
        c.bind("<Double-Button-1>", self._on_double)
        c.bind("<Motion>", self._on_hover)
        c.bind("<Leave>", self._on_leave)

    def _hit_edge(self, x, y):
        if not self.resizable or self.state != "normal":
            return None
        W, H = self.w, self.h
        left = x <= 4
        right = x >= W - 4
        top = y <= 3
        bot = y >= H - 4
        if bot and right:
            return "se"
        if bot and left:
            return "sw"
        if top and right:
            return "ne"
        if top and left:
            return "nw"
        if right:
            return "e"
        if left:
            return "w"
        if bot:
            return "s"
        if top:
            return "n"
        return None

    def _on_hover(self, e):
        k = None
        if e.y < self.TH - 1:
            for kind, (x0, y0, x1, y1) in self._btn_boxes().items():
                if x0 <= e.x <= x1 and y0 <= e.y <= y1:
                    k = kind
                    break
        if k != self._hover_btn:
            self._hover_btn = k
            self._draw_frame()
        if not self._drag and not self._resize:
            edge = self._hit_edge(e.x, e.y)
            cur = CURSORS.get(edge, "")
            if str(self.canvas["cursor"]) != cur:
                self.canvas.config(cursor=cur)

    def _on_leave(self, e):
        if self._hover_btn is not None:
            self._hover_btn = None
            self._draw_frame()

    def _on_press(self, e):
        x, y = e.x, e.y
        if y < self.TH - 1:
            for kind, (x0, y0, x1, y1) in self._btn_boxes().items():
                if x0 <= x <= x1 and y0 <= y <= y1:
                    if kind == "close":
                        self.close()
                    elif kind == "min":
                        self.minimize()
                    elif kind == "max":
                        self.toggle_max()
                    return
            if self.state == "normal":
                self._drag = (e.x_root - self.geo[0], e.y_root - self.geo[1])
            return
        edge = self._hit_edge(x, y)
        if edge:
            self._resize = [edge, e.x_root, e.y_root, list(self.geo)]

    def _on_motion(self, e):
        if self._drag is not None and self.state == "normal":
            nx = e.x_root - self._drag[0]
            ny = e.y_root - self._drag[1]
            nx = max(-self.w + 90, min(nx, self.app.W - 90))
            ny = max(0, min(ny, self.app.H - TASKBAR_H - 16))
            self.geo[0], self.geo[1] = nx, ny
            self.normal_geo[0], self.normal_geo[1] = nx, ny
            self.canvas.place_configure(x=nx, y=ny)
        elif self._resize:
            edge, sx, sy, g0 = self._resize
            dx = e.x_root - sx
            dy = e.y_root - sy
            x, y, w, h = g0
            if "e" in edge:
                w = max(self.min_w, w + dx)
            if "s" in edge:
                h = max(self.min_h, h + dy)
            if "w" in edge:
                nw = max(self.min_w, w - dx)
                x = x + (w - nw)
                w = nw
            if "n" in edge:
                nh = max(self.min_h, h - dy)
                y = y + (h - nh)
                h = nh
            if x < -w + 90:
                x = -w + 90
            if y < 0:
                y = 0
            self._set_geo(x, y, w, h)

    def _on_release(self, e):
        if self._drag is not None and self.state == "normal" and self.resizable:
            try:
                rx = self.app.root.winfo_rootx()
                ry = self.app.root.winfo_rooty()
                W = self.app.W
                H = self.app.H - TASKBAR_H
                px = e.x_root - rx
                py = e.y_root - ry
                if py <= 4:
                    self.normal_geo = list(self.geo)
                    self.state = "max"
                    self._apply_max()
                    self.mgr.on_state_change(self)
                    play_sound("maximize")
                elif px <= 4 and W > 200:
                    self.state = "normal"
                    self._set_geo(0, 0, W // 2, H)
                    self.mgr.on_state_change(self)
                    play_sound("maximize")
                elif px >= W - 4 and W > 200:
                    self.state = "normal"
                    self._set_geo(W // 2, 0, W - W // 2, H)
                    self.mgr.on_state_change(self)
                    play_sound("maximize")
            except Exception:
                pass
        self._drag = None
        self._resize = None

    def _on_double(self, e):
        if e.y < self.TH - 1 and self.resizable:
            hit_btn = self._hover_btn is not None
            if not hit_btn:
                self.toggle_max()

    # ---- geometry / state
    def _set_geo(self, x, y, w, h):
        w = max(self.min_w, int(w))
        h = max(self.min_h, int(h))
        self.w, self.h = w, h
        self.geo = [int(x), int(y), w, h]
        if self.state == "normal":
            self.normal_geo = [int(x), int(y), w, h]
        self.canvas.config(width=w, height=h)
        self.canvas.place(x=int(x), y=int(y), width=w, height=h)
        self.canvas.itemconfigure(self._citem, width=w - 6, height=h - self.TH - 3)
        self._hover_btn = None
        self._draw_frame()

    def _apply_max(self):
        self._set_geo(0, 0, self.app.W, self.app.H - TASKBAR_H)

    def on_app_resize(self):
        if not self.alive:
            return
        if self.state == "max":
            self._apply_max()
            return
        if self.state == "min":
            return
        x, y, w, h = self.geo
        nx = max(-w + 90, min(x, self.app.W - 90))
        ny = max(0, min(y, self.app.H - TASKBAR_H - 40))
        if nx != x or ny != y:
            self.geo[0], self.geo[1] = nx, ny
            self.normal_geo[0], self.normal_geo[1] = nx, ny
            self.canvas.place_configure(x=nx, y=ny)

    def toggle_max(self):
        if not self.resizable:
            return
        if self.state == "normal":
            self.normal_geo = list(self.geo)
            self.state = "max"
            self._apply_max()
        elif self.state == "max":
            self.state = "normal"
            x, y, w, h = self.normal_geo
            self._set_geo(x, y, w, h)
        self.mgr.on_state_change(self)

    def minimize(self):
        if self.state == "min":
            return
        self._pre_min = self.state
        self.state = "min"
        self.canvas.place_forget()
        self.mgr.on_state_change(self)

    def restore(self):
        if self.state != "min":
            return
        prev = self._pre_min
        self.state = prev
        if prev == "max":
            self._apply_max()
        else:
            x, y, w, h = self.normal_geo
            self._set_geo(x, y, w, h)
        self.mgr.on_state_change(self)

    def set_title(self, title):
        self.title = title
        if self.state != "min":
            self._draw_frame()
        self.app.taskbar.sync()

    def after(self, ms, fn):
        if not self.alive:
            return None
        holder = {}

        def run():
            self._afters.discard(holder.get("id"))
            if self.alive:
                fn()

        aid = self.app.root.after(ms, run)
        holder["id"] = aid
        self._afters.add(aid)
        return aid

    def close(self):
        if not self.alive:
            return
        bc = getattr(self, "before_close", None)
        if bc is not None:
            try:
                if bc() is False:
                    return
            except Exception:
                pass
        self.alive = False
        for aid in list(self._afters):
            try:
                self.app.root.after_cancel(aid)
            except Exception:
                pass
        self._afters.clear()
        if self.on_close:
            try:
                self.on_close()
            except Exception:
                pass
        self.canvas.destroy()
        self.mgr.remove(self)


class WinManager:
    def __init__(self, app):
        self.app = app
        self.wins = []

    def next_pos(self, w, h):
        n = len(self.wins)
        W, H = self.app.W, self.app.H
        x = 60 + (n * 28) % max(40, min(240, W - w - 80 if W - w - 80 > 40 else 40))
        y = 26 + (n * 28) % max(30, min(150, H - TASKBAR_H - h - 40 if H - TASKBAR_H - h - 40 > 30 else 30))
        return x, y

    def create(self, app_id, title, w, h, icon="txt", resizable=True, x=None, y=None, on_close=None):
        win = XPWindow(self.app, self, app_id, title, w, h, icon=icon, resizable=resizable, x=x, y=y)
        win.on_close = on_close
        self.wins.append(win)
        self.activate(win)
        return win

    def active_win(self):
        for w in reversed(self.wins):
            if w.active and w.alive:
                return w
        return None

    def activate(self, win):
        if not win.alive or win not in self.wins:
            return
        if win.state == "min":
            win.restore()
        old = self.active_win()
        if old is not win:
            if old is not None:
                old.active = False
                old._draw_frame()
            win.active = True
            win._draw_frame()
        self.wins.remove(win)
        self.wins.append(win)
        top_widget(win.canvas)
        self.app.raise_chrome()
        self.app.taskbar.sync()
        try:
            self.app.root.after_idle(lambda w=win: self._reassert_top(w))
            self.app.root.after(60, lambda w=win: self._reassert_top(w))
        except Exception:
            pass

    def _reassert_top(self, win):
        try:
            if win.alive and self.active_win() is win:
                top_widget(win.canvas)
                self.app.raise_chrome()
        except Exception:
            pass

    def remove(self, win):
        if win in self.wins:
            self.wins.remove(win)
        if self.app._sd_saved and win in self.app._sd_saved:
            self.app._sd_saved.remove(win)
        for w in reversed(self.wins):
            if w.state != "min" and w.alive:
                self.activate(w)
                break
        self.app.taskbar.sync()

    def on_state_change(self, win):
        self.app.taskbar.sync()

    def close_all(self):
        for w in list(self.wins):
            if w.alive:
                w.close()


# ---------------------------------------------------------------- taskbar
class Taskbar:
    def __init__(self, app):
        self.app = app
        self.c = tk.Canvas(app.root, height=TASKBAR_H, highlightthickness=0, bd=0, bg="#245EDC")
        self.c.place(x=0, y=app.H - TASKBAR_H, width=app.W, height=TASKBAR_H)
        self.btn_rects = []
        self.start_hover = False
        self._clock_txt = ""
        self.clock_id = None
        self._tick_id = None
        self.c.bind("<Button-1>", self._click)
        self.c.bind("<Button-3>", self._right)
        self.c.bind("<Motion>", self._motion)
        self.c.bind("<Leave>", self._leave)
        self.draw_static()
        self.sync()
        self._tick()

    def _draw_static_win7(self):
        c = self.c
        W, H = self.app.W, TASKBAR_H
        bg = [(0.0, "#3E8BDB"), (0.10, "#1E5FAE"), (0.32, "#164A8A"), (0.70, "#123A6E"), (1.0, "#0C294F")]
        for y in range(H):
            c.create_line(0, y, W, y, fill=grad_color(bg, y / float(H - 1)), tags=("stat",))
        c.create_line(0, 0, W, 0, fill="#BFE1FF", tags=("stat",))
        c.create_line(0, 1, W, 1, fill="#5FA5E8", tags=("stat",))
        c.create_line(0, H - 1, W, H - 1, fill="#071C36", tags=("stat",))
        for yy in range(2, 11):
            c.create_line(0, yy, W, yy, fill="#FFFFFF", stipple="gray12", tags=("stat",))
        cx, cy, r = 23, H // 2, 13
        orb = asset_photo(c, "win7/start_hover.png" if self.start_hover else "win7/start.png", 34, 34)
        if orb is not None:
            c.create_image(cx, cy, image=orb, tags=("stat", "start"))
        else:
            if self.start_hover:
                c.create_oval(cx - r - 3, cy - r - 3, cx + r + 3, cy + r + 3, fill="#55A7F2", outline="#CFE8FF", tags=("stat", "start"))
            else:
                c.create_oval(cx - r - 2, cy - r - 2, cx + r + 2, cy + r + 2, fill="#0B2E5C", outline="#6FB4F5", tags=("stat", "start"))
            for k, col in enumerate(("#D7ECFF", "#8CC6FF", "#3A8BE0", "#1D5DAE")):
                rr = r - k * 2.6
                c.create_oval(cx - rr, cy - rr, cx + rr, cy + rr, fill=col, outline="", tags=("stat", "start"))
            draw_win7_logo(c, cx, cy, 12, tags=("stat", "start"))
        c.create_line(47, 3, 47, H - 3, fill="#5A9BDD", tags=("stat",))
        c.create_line(48, 3, 48, H - 3, fill="#0B2C54", tags=("stat",))
        tx = W - 112
        c.create_polygon(tx + 8, 12, tx + 14, 17, tx + 2, 17, fill="#D6EAFF", outline="", tags=("stat",))
        c.create_oval(tx + 24, 11, tx + 30, 17, fill="#7FC4FF", outline="#E4F3FF", tags=("stat",))
        c.create_arc(tx + 20, 7, tx + 34, 21, start=200, extent=140, style="arc", outline="#BFE3FF", width=1, tags=("stat",))
        draw_icon(c, tx + 38, 5, 20, "volume", tags=("stat",))
        self.clock_id = c.create_text(W - 9, 15, text="", anchor="e", fill="#FFFFFF", font=F(9), tags=("stat", "clock"))
        c.tag_raise("clock")

    def draw_static(self):
        c = self.c
        c.delete("stat")
        if self.app.win7:
            self._draw_static_win7()
            return
        W, H = self.app.W, TASKBAR_H
        bg = [(0.0, "#4A9AF7"), (0.08, "#2F7FF0"), (0.25, "#245EDC"), (0.8, "#1F55CE"), (1.0, "#1943AE")]
        for y in range(H):
            c.create_line(0, y, W, y, fill=grad_color(bg, y / float(H - 1)), tags=("stat",))
        c.tag_lower("stat")
        # start button
        sbw = 104
        st_img = asset_photo(c, "img/start_hover.png" if self.start_hover else "img/start.png", 98, H)
        if st_img is not None:
            c.create_image(0, 0, image=st_img, anchor="nw", tags=("stat", "start"))
        else:
            if self.start_hover:
                stops = [(0.0, "#93DB84"), (0.12, "#6CC55C"), (0.32, "#4FAE3F"), (0.75, "#3E9930"), (1.0, "#2E8123")]
            else:
                stops = [(0.0, "#7CCB6C"), (0.12, "#57B548"), (0.3, "#3E9A2E"), (0.75, "#2F8522"), (1.0, "#226B18")]
            for y in range(H):
                if y < 9:
                    dx = 9 - math.sqrt(max(0.0, 81 - (9 - y - 0.5) ** 2))
                elif y > H - 10:
                    j = H - 1 - y
                    dx = 9 - math.sqrt(max(0.0, 81 - (9 - j - 0.5) ** 2))
                else:
                    dx = 0.0
                c.create_line(0, y, sbw - dx, y, fill=grad_color(stops, y / float(H - 1)), tags=("stat", "start"))
            c.create_line(sbw, 0, sbw, H, fill="#143E8E", tags=("stat", "start"))
            draw_flag(c, 10, 8, 21, tags=("stat", "start"))
            c.create_text(37, 16, text="开始", fill="#1C4F12", font=(UI_FONT, 12, "bold italic"), anchor="w", tags=("stat", "start"))
            c.create_text(36, 15, text="开始", fill="#FFFFFF", font=(UI_FONT, 12, "bold italic"), anchor="w", tags=("stat", "start"))
        # quick launch
        draw_icon(c, 110, 7, 17, "ie", tags=("stat",))
        draw_icon(c, 134, 7, 17, "wmp", tags=("stat",))
        draw_icon(c, 158, 7, 17, "display", tags=("stat",))
        c.create_line(184, 5, 184, H - 5, fill="#1941A5", tags=("stat",))
        c.create_line(185, 5, 185, H - 5, fill="#4A8EF0", tags=("stat",))
        # tray
        tx = W - 112
        tstops = [(0.0, "#30AEF8"), (0.15, "#1596EC"), (0.6, "#0D86E0"), (1.0, "#0A6FC6")]
        grad_round(c, tx - 3, 1, W + 14, H - 1, 10, tstops, tags=("stat",), outline="#0A4FA8")
        c.create_oval(tx + 6, 7, tx + 23, 24, fill="#1E90E8", outline="#0B5FB8")
        c.create_polygon(tx + 18, 11, tx + 11, 15.5, tx + 18, 20, fill="#FFFFFF", outline="")
        draw_icon(c, tx + 28, 6, 18, "volume", tags=("stat",))
        self.clock_id = c.create_text(W - 9, 15, text="", anchor="e", fill="#FFFFFF", font=F(9), tags=("stat", "clock"))
        c.tag_raise("clock")

    def _sync_win7(self):
        c = self.c
        c.delete("taskbtn")
        self.btn_rects = []
        wins = [w for w in self.app.mgr.wins if w.alive]
        tx = self.app.W - 112
        x0, x1 = 200, tx - 6
        n = len(wins)
        if n == 0:
            return
        bw = min(168, (x1 - x0 - (n - 1) * 3) // n)
        if bw < 44:
            bw = 44
        y0, y1 = 3, 27
        for i, w in enumerate(wins):
            bx = x0 + i * (bw + 3)
            if bx + bw > x1:
                break
            self.btn_rects.append((bx, bx + bw, w))
            is_act = w.active and w.state != "min"
            if is_act:
                stops = [(0.0, "#8FC9FF"), (0.18, "#4C9BF0"), (0.55, "#2B78D6"), (1.0, "#1C5DB4")]
                border = "#CFE8FF"
            else:
                stops = [(0.0, "#4B8ED6"), (0.2, "#2A6AB2"), (0.85, "#1B4F8C"), (1.0, "#15406F")]
                border = "#5E9CD8"
            grad_round(c, bx, y0, bx + bw, y1, 4, stops, tags=("taskbtn",), outline=border)
            draw_icon(c, bx + 7, y0 + 3, 17, w.icon, tags=("taskbtn",))
            tf = F(9, is_act)
            label = truncate(w.title, tf, bw - 34)
            c.create_text(bx + 29, (y0 + y1) // 2, text=label, anchor="w", fill="#FFFFFF", font=tf, tags=("taskbtn",))
            if is_act:
                c.create_line(bx + 6, y1 - 1, bx + bw - 6, y1 - 1, fill="#BFE3FF", tags=("taskbtn",))

    def sync(self):
        if self.app.win7:
            self._sync_win7()
            return
        c = self.c
        c.delete("taskbtn")
        self.btn_rects = []
        wins = [w for w in self.app.mgr.wins if w.alive]
        tx = self.app.W - 112
        x0, x1 = 190, tx - 6
        n = len(wins)
        if n == 0:
            return
        bw = min(160, (x1 - x0 - (n - 1) * 3) // n)
        if bw < 44:
            bw = 44
        y0, y1 = 3, 27
        for i, w in enumerate(wins):
            bx = x0 + i * (bw + 3)
            if bx + bw > x1:
                break
            self.btn_rects.append((bx, bx + bw, w))
            is_act = w.active and w.state != "min"
            if is_act:
                stops = [(0.0, "#2459D0"), (0.15, "#1B4BB8"), (0.85, "#1C4FC4"), (1.0, "#2A62D8")]
                border = "#123892"
            else:
                stops = [(0.0, "#5C9DF9"), (0.2, "#3E82F2"), (0.8, "#2F6EE6"), (1.0, "#2A62D6")]
                border = "#1B4FC0"
            grad_round(c, bx, y0, bx + bw, y1, 3, stops, tags=("taskbtn",), outline=border)
            draw_icon(c, bx + 6, y0 + 3, 17, w.icon, tags=("taskbtn",))
            tf = F(9, is_act)
            label = truncate(w.title, tf, bw - 32)
            c.create_text(bx + 27, (y0 + y1) // 2, text=label, anchor="w", fill="#FFFFFF", font=tf,
                          tags=("taskbtn",))

    def _right(self, e):
        app = self.app
        rx = e.x_root - app.root.winfo_rootx()
        ry = e.y_root - app.root.winfo_rooty()
        app.close_all_menus()
        app.hide_popup()
        app.show_menu([
            dict(label="层叠窗口", cmd=app.cascade_windows),
            dict(label="最小化所有窗口", cmd=app.minimize_all_windows),
            dict(label="显示桌面", cmd=app.show_desktop),
            dict(sep=True),
            dict(label="任务管理器", icon="taskmgr", cmd=lambda: app.open_app("taskmgr")),
            dict(label="操作中心（通知）", icon="msg", cmd=lambda: app.show_notification_center()),
            dict(label="锁定(L)", icon="logoff", cmd=lambda: app.lock_screen()),
            dict(label="插入 U 盘（模拟设备）", icon="computer", cmd=lambda: app.usb_insert()),
            dict(label="属性", icon="display", cmd=lambda: app.open_app("display")),
        ], rx, ry)

    def _click(self, e):
        x, y = e.x, e.y
        if x < 104:
            self.app.toggle_start()
            return
        if (not self.app.win7) and 106 <= x < 186:
            if x < 132:
                self.app.open_app("ie")
            elif x < 156:
                self.app.open_app("wmp")
            else:
                self.app.show_desktop()
            return
        for bx0, bx1, w in self.btn_rects:
            if bx0 <= x < bx1 and 2 <= y <= 28 and w.alive:
                if w.active and w.state != "min":
                    w.minimize()
                    play_sound("minimize")
                elif w.state == "min":
                    self.app.mgr.activate(w)
                    play_sound("restore")
                else:
                    self.app.mgr.activate(w)
                return
        tx = self.app.W - 112
        if x >= tx + 24:
            if x >= tx + 52:
                self.app.show_clock_popup()
            else:
                self.app.show_volume_popup()

    def _show_thumb(self, w, bx, bw):
        try:
            if getattr(self, "_thumb_win", None) is not None:
                try:
                    self._thumb_win.destroy()
                except Exception:
                    pass
            tw, th = 220, 132
            tx = self.app.root.winfo_rootx() + max(4, min(bx - 20, self.app.W - tw - 6))
            ty = self.app.root.winfo_rooty() + self.app.H - TASKBAR_H - th - 8
            top = tk.Toplevel(self.app.root)
            top.overrideredirect(True)
            try:
                top.attributes("-topmost", True)
            except Exception:
                pass
            top.geometry("%dx%d+%d+%d" % (tw, th, tx, ty))
            c = tk.Canvas(top, width=tw, height=th, bg="#F3F8FF", highlightthickness=1, highlightbackground="#7FA8D8", bd=0)
            c.pack()
            c.create_rectangle(6, 6, tw - 6, 24, fill="#2E74D6", outline="")
            draw_icon(c, 9, 8, 14, w.icon)
            c.create_text(27, 15, text=w.title[:24] or "窗口", anchor="w", fill="#FFFFFF", font=F(8, True))
            c.create_rectangle(8, 28, tw - 8, th - 24, fill="#FFFFFF", outline="#B8CCE0")
            draw_icon(c, tw // 2 - 16, 48, 32, w.icon)
            c.create_text(tw // 2, th - 36, text="%dx%d  %s" % (w.w, w.h, "已最大化" if w.state == "max" else ("已最小化" if w.state == "min" else "正在运行")), fill="#45678B", font=F(8))
            self._thumb_win = top
        except Exception:
            self._thumb_win = None

    def _hide_thumb(self):
        try:
            if getattr(self, "_thumb_win", None) is not None:
                self._thumb_win.destroy()
        except Exception:
            pass
        self._thumb_win = None

    def _motion(self, e):
        hov = e.x < 104
        if hov != self.start_hover:
            self.start_hover = hov
            self.draw_static()
            self.c.tag_raise("taskbtn")
        hit = None
        for bx0, bx1, w in getattr(self, "btn_rects", []):
            if bx0 <= e.x <= bx1 and 2 <= e.y <= 28 and getattr(w, "alive", False):
                hit = (w, bx0, bx1)
                break
        if hit:
            key = (id(hit[0]), hit[1])
            if getattr(self, "_thumb_key", None) != key:
                self._thumb_key = key
                self._show_thumb(*hit)
        else:
            self._thumb_key = None
            self._hide_thumb()

    def _leave(self, e):
        if self.start_hover:
            self.start_hover = False
            self.draw_static()
            self.c.tag_raise("taskbtn")
        self._thumb_key = None
        self._hide_thumb()

    def _tick(self):
        if not self.app.running:
            return
        t = time.strftime("%H:%M")
        if t != self._clock_txt:
            self._clock_txt = t
            if self.clock_id is not None:
                try:
                    self.c.itemconfigure(self.clock_id, text=t)
                except Exception:
                    pass
        self._tick_id = self.app.root.after(1000, self._tick)


# ---------------------------------------------------------------- start menu
class StartMenu:
    W = 384
    H = 488
    HEADER_H = 58
    FOOTER_H = 40
    LEFT_W = 204

    def __init__(self, app):
        self.app = app
        self.visible = False
        self.c = None
        self.hits = []
        self.hover = None
        self._sub = None
        self._sub_after = None
        self._build_items()

    def _all_programs(self):
        app = self.app
        return [
            dict(label="附件", icon="folder", sub=[
                dict(label="记事本", icon="notepad", cmd=lambda: app.open_app("notepad")),
                dict(label="写字板", icon="wordpad", cmd=lambda: app.open_app("wordpad")),
                dict(label="画图", icon="paint", cmd=lambda: app.open_app("paint")),
                dict(label="计算器", icon="calc", cmd=lambda: app.open_app("calc")),
                dict(label="Windows 照片查看器", icon="photoviewer", cmd=lambda: app.open_app("imageviewer")),
                dict(label="截图工具", icon="snipping", cmd=lambda: app.open_app("snipping")),
                dict(label="便笺", icon="sticky", cmd=lambda: app.open_app("stickynotes")),
                dict(label="数学输入面板", icon="mathinput", cmd=lambda: app.open_app("mathinput")),
                dict(label="字符映射表", icon="charmap", cmd=lambda: app.open_app("charmap")),
                dict(label="Windows Journal", icon="journal", cmd=lambda: app.open_app("journal")),
                dict(label="Windows 联系人", icon="contacts", cmd=lambda: app.open_app("contacts")),
                dict(label="XPS 查看器", icon="xps", cmd=lambda: app.open_app("xpsviewer")),
                dict(label="压缩管理器", icon="folder", cmd=lambda: app.open_app("zipmgr")),
                dict(label="日历", icon="desktop", cmd=lambda: app.open_app("calendar")),
                dict(label="命令提示符", icon="cmd", cmd=lambda: app.open_app("cmd")),
                dict(label="Win7-X86 真内核", icon="cmd", cmd=lambda: app.open_app("x86kernel")),
            ]),
            dict(label="影音娱乐", icon="folder", sub=[
                dict(label="Windows Media Center", icon="mediacenter", cmd=lambda: app.open_app("mediacenter")),
                dict(label="Windows Media Player", icon="wmp", cmd=lambda: app.open_app("wmp")),
                dict(label="Windows DVD Maker", icon="dvdmaker", cmd=lambda: app.open_app("dvdmaker")),
                dict(label="Windows 传真和扫描", icon="faxscan", cmd=lambda: app.open_app("faxscan")),
                dict(label="Windows Live 照片库", icon="photogallery", cmd=lambda: app.open_app("photogallery")),
                dict(label="Windows Live 影音制作", icon="moviemaker", cmd=lambda: app.open_app("moviemaker")),
                dict(label="Windows Live Messenger", icon="messenger", cmd=lambda: app.open_app("messenger")),
            ]),
            dict(label="办公", icon="folder", sub=[
                dict(label="写字板", icon="wordpad", cmd=lambda: app.open_app("wordpad")),
                dict(label="表格", icon="spreadsheet", cmd=lambda: app.open_app("spreadsheet")),
                dict(label="演示", icon="slides", cmd=lambda: app.open_app("slides")),
                dict(label="日历", icon="calendar", cmd=lambda: app.open_app("calendar")),
            ]),
            dict(label="游戏", icon="folder", sub=[
                dict(label="扫雷", icon="mine", cmd=lambda: app.open_app("minesweeper")),
                dict(label="纸牌", icon="solitaire", cmd=lambda: app.open_app("solitaire")),
                dict(label="空当接龙", icon="freecell", cmd=lambda: app.open_app("freecell")),
                dict(label="蜘蛛纸牌", icon="spider", cmd=lambda: app.open_app("spider")),
                dict(label="红心大战", icon="hearts", cmd=lambda: app.open_app("hearts")),
                dict(label="Chess Titans", icon="chess", cmd=lambda: app.open_app("chess")),
                dict(label="Mahjong Titans", icon="mahjong", cmd=lambda: app.open_app("mahjong")),
                dict(label="Purble Place", icon="purble", cmd=lambda: app.open_app("purble")),
                dict(label="2048", icon="solitaire", cmd=lambda: app.open_app("game2048")),
                dict(label="俄罗斯方块", icon="solitaire", cmd=lambda: app.open_app("tetris")),
            ]),
            dict(label="系统工具", icon="folder", sub=[
                dict(label="控制面板", icon="control", cmd=lambda: app.open_app("control")),
                dict(label="任务管理器", icon="taskmgr", cmd=lambda: app.open_app("taskmgr")),
                dict(label="设备管理器", icon="devmgmt", cmd=lambda: app.open_app("devmgmt")),
                dict(label="磁盘清理", icon="diskcleanup", cmd=lambda: app.open_app("diskcleanup")),
                dict(label="磁盘碎片整理程序", icon="defrag", cmd=lambda: app.open_app("defrag")),
                dict(label="任务计划程序", icon="tasksched", cmd=lambda: app.open_app("tasksched")),
                dict(label="事件查看器", icon="eventviewer", cmd=lambda: app.open_app("eventviewer")),
                dict(label="资源监视器", icon="resmon", cmd=lambda: app.open_app("resmon")),
                dict(label="性能监视器", icon="perfmon", cmd=lambda: app.open_app("perfmon")),
                dict(label="服务", icon="services", cmd=lambda: app.open_app("services")),
                dict(label="系统配置 (msconfig)", icon="msconfig", cmd=lambda: app.open_app("msconfig")),
                dict(label="注册表编辑器", icon="regedit", cmd=lambda: app.open_app("regedit")),
                dict(label="系统还原", icon="sysrestore", cmd=lambda: app.open_app("sysrestore")),
                dict(label="Windows Defender", icon="defender", cmd=lambda: app.open_app("defender")),
                dict(label="Windows 防火墙", icon="firewall", cmd=lambda: app.open_app("firewall")),
                dict(label="BitLocker 驱动器加密", icon="bitlocker", cmd=lambda: app.open_app("bitlocker")),
                dict(label="凭据管理器", icon="credmgr", cmd=lambda: app.open_app("credmgr")),
                dict(label="Windows 轻松传送", icon="easytransfer", cmd=lambda: app.open_app("easytransfer")),
                dict(label="Windows Anytime Upgrade", icon="anytimeupgrade", cmd=lambda: app.open_app("anytimeupgrade")),
                dict(label="Windows 搜索", icon="wsearch", cmd=lambda: app.open_app("wsearch")),
                dict(label="远程桌面连接", icon="rdp", cmd=lambda: app.open_app("rdp")),
                dict(label="Windows PowerShell", icon="powershell", cmd=lambda: app.open_app("powershell")),
                dict(label="Win7 应用商店（独立云端）", icon="gear", cmd=lambda: app.open_app("appstore")),
                dict(label="AI 模型启动器", icon="wmp", cmd=lambda: app.open_app("aihub")),
                dict(label="Win7 音效库（500MB）", icon="volume", cmd=lambda: app.open_app("soundlib")),
                dict(label="应用中心（9GB 资源）", icon="gear", cmd=lambda: app.open_app("appcenter")),
                dict(label="系统备份与还原", icon="folder", cmd=lambda: app.open_app("backupmgr")),
                dict(label="系统属性", icon="sysprops", cmd=lambda: app.open_app("sysprops")),
                dict(label="显示属性", icon="display", cmd=lambda: app.open_app("display")),
                dict(label="Windows 7 信息", icon="win7", cmd=lambda: app.show_win7_assistant_info()),
            ]),
            dict(label="辅助功能", icon="folder", sub=[
                dict(label="放大镜", icon="magnifier", cmd=lambda: app.open_app("magnifier")),
                dict(label="屏幕键盘", icon="osk", cmd=lambda: app.open_app("osk")),
                dict(label="讲述人", icon="narrator", cmd=lambda: app.open_app("narrator")),
                dict(label="Windows 语音识别", icon="speechrec", cmd=lambda: app.open_app("speechrec")),
                dict(label="同步中心", icon="synccenter", cmd=lambda: app.open_app("synccenter")),
                dict(label="Windows 移动中心", icon="mobility", cmd=lambda: app.open_app("mobility")),
                dict(label="连接到投影仪", icon="projection", cmd=lambda: app.open_app("projection")),
            ]),
            dict(sep=True),
            dict(label="Internet Explorer", icon="ie", cmd=lambda: app.open_app("ie")),
            dict(label="Windows Media Player", icon="wmp", cmd=lambda: app.open_app("wmp")),
            dict(label="Windows Update", icon="windowsupdate", cmd=lambda: app.check_update(False)),
        ]

    def _entries(self):
        app = self.app
        left = [
            ("big", "Internet Explorer", "ie", lambda: app.open_app("ie")),
            ("big", "Windows Media Player", "wmp", lambda: app.open_app("wmp")),
            ("sep", "", "", None),
            ("small", "记事本", "notepad", lambda: app.open_app("notepad")),
            ("small", "写字板", "notepad", lambda: app.open_app("wordpad")),
            ("small", "表格", "docs", lambda: app.open_app("spreadsheet")),
            ("small", "应用中心", "gear", lambda: app.open_app("appcenter")),
            ("small", "应用商店", "gear", lambda: app.open_app("appstore")),
            ("small", "AI 模型", "wmp", lambda: app.open_app("aihub")),
            ("small", "画图", "paint", lambda: app.open_app("paint")),
            ("small", "计算器", "calc", lambda: app.open_app("calc")),
            ("small", "命令提示符", "cmd", lambda: app.open_app("cmd")),
        ]
        right = [
            ("right", "我的文档", "docs", lambda: app.open_app("mydocs")),
            ("right", "我的图片", "pics", lambda: app.open_app("mypics")),
            ("right", "我的音乐", "media", lambda: app.open_app("mymusic")),
            ("right", "计算机", "computer", lambda: app.open_app("mycomputer")),
            ("right", "控制面板", "control", lambda: app.open_app("control")),
            ("right", "系统备份与还原", "folder", lambda: app.open_app("backupmgr")),
            ("right", "锁定(L)", "logoff", app.lock_screen),
            ("right", "运行...", "run", app.show_run_dialog),
            ("right", "Windows Update", "ie", lambda: app.check_update(False)),
            ("right", "Windows 7 信息", "win7", lambda: app.show_win7_assistant_info()),
            ("right", "系统属性", "sysprops", lambda: app.open_app("sysprops")),
            ("right", "帮助和支持", "help", lambda: app.msgbox(
                "帮助和支持", "Windows 7 帮助和支持\n\n· 双击桌面图标打开程序\n· 右键桌面更改壁纸\n· 单击开始圆球打开开始菜单\n· 开始菜单可进入 Windows 7 信息", "info")),
        ]
        return left, right

    def _layout(self):
        H, L = self.H, self.L
        W = self.W
        hits = []
        y = 12
        for kind, label, icon, cb in self._left:
            if kind == "sep":
                y += 10
                continue
            h = 44 if kind == "big" else 31
            hits.append((8, y, L - 6, y + h, dict(kind=kind, label=label, icon=icon, cb=cb)))
            y += h
        hits.append((10, H - 54, L - 10, H - 18, dict(kind="allprog", label="所有程序", icon="run", sub=self._all_programs)))
        hits.append((10, H - 96, L - 10, H - 62, dict(kind="search", label="搜索程序和文件", icon="ie", cb=lambda: self.app.msgbox(
            "Windows 搜索", "当前为纯 tkinter 复刻版，搜索索引需在后续更新中提供。\n可使用“运行...”或程序列表启动应用。", "info"))))
        y = 80
        for kind, label, icon, cb in self._right:
            hits.append((L + 4, y, W - 8, y + 32, dict(kind=kind, label=label, icon=icon, cb=cb)))
            y += 32
        fy = H - 48
        hits.append((L + 4, fy, L + 56, H - 6, dict(kind="footer", label="注销", icon="logoff", cb=self.app.logoff)))
        hits.append((L + 58, fy, W - 8, H - 6, dict(kind="shutdown", label="关机", icon="shutdown", cb=self.app.show_shutdown_dialog)))
        return hits

    def show(self):
        if self.visible:
            return
        app = self.app
        self.visible = True
        self._left, self._right = self._entries()
        self.c = tk.Canvas(app.root, width=self.W, height=self.H, highlightthickness=0, bd=0, bg="#FFFFFF")
        self.c._is_startmenu = True
        self.x = 0
        self.y = app.H - TASKBAR_H - self.H
        self.c.place(x=self.x, y=self.y, width=self.W, height=self.H)
        self.c.bind("<Motion>", self._motion)
        self.c.bind("<Button-1>", self._click)
        self.c.bind("<Leave>", self._leave)
        self.hover = None
        self.hits = self._layout()
        self._draw()
        app.raise_chrome()
        play_sound("start")

    def hide(self):
        if not self.visible:
            return
        self.visible = False
        self._close_sub()
        if self._sub_after:
            try:
                self.app.root.after_cancel(self._sub_after)
            except Exception:
                pass
            self._sub_after = None
        try:
            if self.c is not None:
                self.c.destroy()
        except Exception:
            pass
        self.c = None

    def toggle(self):
        if self.visible:
            self.hide()
        else:
            self.show()

    def _draw(self):
        c = self.c
        if c is None:
            return
        c.delete("all")
        W, H, L = self.W, self.H, self.L
        c.create_rectangle(0, 0, W - 1, H - 1, fill="#0C2C55", outline="#6FAFE8")
        c.create_line(0, 0, W, 0, fill="#CFE8FF")
        c.create_rectangle(2, 2, L, H - 2, fill="#F7FAFF", outline="")
        rg = [(0.0, "#2E6FB5"), (0.35, "#1C4E8C"), (1.0, "#0D2C55")]
        for yy in range(2, H - 2):
            c.create_line(L + 1, yy, W - 2, yy, fill=grad_color(rg, (yy - 2) / float(H - 5)))
        for k in range(4):
            c.create_line(L + 1, 3 + k * 2, W - 2, 3 + k * 2, fill="#BFE1FF", stipple="gray25")
        c.create_line(L, 2, L, H - 2, fill="#0A2446")
        ux, uy = L + 18, 16
        c.create_oval(ux, uy, ux + 42, uy + 42, fill="#DCEBFA", outline="#FFFFFF", width=2)
        draw_icon(c, ux + 4, uy + 4, 34, "user")
        c.create_text(L + 66, 38, text="Administrator", anchor="w", fill="#FFFFFF", font=F(9, True))
        c.create_text(L + 66, 55, text="Windows 7 Ultimate", anchor="w", fill="#BFE0FF", font=F(7))
        c.create_line(L + 10, 70, W - 12, 70, fill="#5E9BD8")
        self.hits = self._layout()
        for x0, y0, x1, y1, it in self.hits:
            hov = self.hover is it
            kind = it.get("kind")
            mid = (y0 + y1) // 2
            if kind in ("big", "small"):
                if hov:
                    c.create_rectangle(x0, y0, x1, y1, fill="#D9ECFC", outline="#8FBBEA")
                    c.create_line(x0 + 1, y0 + 1, x0 + 1, y1 - 1, fill="#4C9BF0", width=2)
                tcol = "#0B2A52"
                if kind == "big":
                    draw_icon(c, x0 + 6, y0 + 5, 34, it["icon"])
                    c.create_text(x0 + 48, mid, text=it["label"], anchor="w", fill=tcol, font=F(9, True))
                else:
                    draw_icon(c, x0 + 8, y0 + 4, 23, it["icon"])
                    c.create_text(x0 + 40, mid, text=it["label"], anchor="w", fill=tcol, font=F(9))
            elif kind == "allprog":
                if hov:
                    c.create_rectangle(x0, y0, x1, y1, fill="#D9ECFC", outline="#8FBBEA")
                c.create_oval(x0 + 4, mid - 10, x0 + 24, mid + 10, fill="#3F8BD6", outline="#1C5A9E")
                c.create_polygon(x0 + 10, mid - 5, x0 + 19, mid, x0 + 10, mid + 5, fill="#FFFFFF", outline="")
                c.create_text(x0 + 34, mid, text=it["label"], anchor="w", fill="#0B2A52", font=F(9, True))
            elif kind == "search":
                grad_round(c, x0, y0, x1, y1, 12, [(0.0, "#FFFFFF"), (1.0, "#E9F2FC")], outline="#6FA6DC", tags=())
                c.create_oval(x0 + 10, mid - 8, x0 + 24, mid + 5, outline="#5C87B5", width=2)
                c.create_line(x0 + 22, mid + 3, x0 + 29, mid + 10, fill="#5C87B5", width=2)
                c.create_text(x0 + 36, mid, text=it["label"], anchor="w", fill="#7A98B8", font=F(9))
            elif kind == "right":
                if hov:
                    grad_round(c, x0, y0, x1, y1, 3, [(0.0, "#7FC0F8"), (0.5, "#4A92E0"), (1.0, "#2E6FBE")], outline="#CFE8FF")
                draw_icon(c, x0 + 5, y0 + 5, 21, it["icon"])
                c.create_text(x0 + 34, mid, text=it["label"], anchor="w", fill="#FFFFFF", font=F(9))
            elif kind == "footer":
                if hov:
                    c.create_rectangle(x0, y0, x1, y1, fill="#3F7EC4", outline="")
                draw_icon(c, x0 + 4, mid - 9, 18, it["icon"])
                c.create_text(x0 + 25, mid, text=it["label"], anchor="w", fill="#FFFFFF", font=F(8, True))
            elif kind == "shutdown":
                stops = [(0.0, "#8FC9FF"), (0.2, "#3F8BD6"), (0.75, "#1E5FA8"), (1.0, "#123E75")] if hov else \
                        [(0.0, "#5E9BD8"), (0.2, "#2C6FB8"), (0.75, "#184C86"), (1.0, "#0E315C")]
                grad_round(c, x0, y0, x1, y1, 4, stops, outline="#A9D3FF")
                draw_icon(c, x0 + 5, mid - 8, 17, it["icon"])
                c.create_text(x0 + 26, mid, text=it["label"], anchor="w", fill="#FFFFFF", font=F(8, True))
        c.create_rectangle(0, 0, W - 1, H - 1, outline="#5E9BD8")

    def _find(self, x, y):
        for x0, y0, x1, y1, it in self.hits:
            if x0 <= x <= x1 and y0 <= y <= y1:
                return it
        return None

    def _motion(self, e):
        it = self._find(e.x, e.y)
        if it is not self.hover:
            self.hover = it
            self._draw()
            if self._sub_after:
                try:
                    self.app.root.after_cancel(self._sub_after)
                except Exception:
                    pass
                self._sub_after = None
            if it is not None and it.get("sub"):
                self._sub_after = self.app.root.after(130, lambda it=it: self._open_sub(it))

    def _leave(self, e):
        pass

    def _open_sub(self, it):
        self._sub_after = None
        if self._sub is not None:
            try:
                if self._sub in self.app.menus and self._sub.holder.winfo_exists():
                    return
            except Exception:
                pass
            self._sub = None
        if not self.visible:
            return
        items = it["sub"]() if callable(it["sub"]) else it["sub"]
        sub = XPMenu(self.app, items, self.W + 2, 0)
        bottom = self.y + self.H - 6
        sub.y = max(4, bottom - sub.h)
        sub.holder.place_configure(x=self.x + self.W + 2, y=sub.y)
        self._sub = sub

    def _close_sub(self):
        if self._sub is not None:
            self._sub.close()
            self._sub = None

    def _click(self, e):
        it = self._find(e.x, e.y)
        if it is None:
            return
        if it.get("kind") == "sep":
            return
        if it.get("sub"):
            if self._sub is None:
                self._open_sub(it)
            return
        cb = it.get("cb")
        self.hide()
        if cb:
            self.app.root.after(10, cb)


# ---------------------------------------------------------------- windows 7 start menu
class Win7StartMenu:
    W = 420
    H = 504
    L = 258

    def __init__(self, app):
        self.app = app
        self.visible = False
        self.c = None
        self.hits = []
        self.hover = None
        self._sub = None
        self._sub_after = None
        self._left = []
        self._right = []

    def _all_programs(self):
        app = self.app
        return [
            dict(label="附件", icon="folder", sub=[
                dict(label="记事本", icon="notepad", cmd=lambda: app.open_app("notepad")),
                dict(label="写字板", icon="wordpad", cmd=lambda: app.open_app("wordpad")),
                dict(label="画图", icon="paint", cmd=lambda: app.open_app("paint")),
                dict(label="计算器", icon="calc", cmd=lambda: app.open_app("calc")),
                dict(label="Windows 照片查看器", icon="photoviewer", cmd=lambda: app.open_app("imageviewer")),
                dict(label="截图工具", icon="snipping", cmd=lambda: app.open_app("snipping")),
                dict(label="便笺", icon="sticky", cmd=lambda: app.open_app("stickynotes")),
                dict(label="数学输入面板", icon="mathinput", cmd=lambda: app.open_app("mathinput")),
                dict(label="字符映射表", icon="charmap", cmd=lambda: app.open_app("charmap")),
                dict(label="Windows Journal", icon="journal", cmd=lambda: app.open_app("journal")),
                dict(label="Windows 联系人", icon="contacts", cmd=lambda: app.open_app("contacts")),
                dict(label="XPS 查看器", icon="xps", cmd=lambda: app.open_app("xpsviewer")),
                dict(label="压缩管理器", icon="folder", cmd=lambda: app.open_app("zipmgr")),
                dict(label="日历", icon="desktop", cmd=lambda: app.open_app("calendar")),
                dict(label="命令提示符", icon="cmd", cmd=lambda: app.open_app("cmd")),
                dict(label="Win7-X86 真内核", icon="cmd", cmd=lambda: app.open_app("x86kernel")),
            ]),
            dict(label="影音娱乐", icon="folder", sub=[
                dict(label="Windows Media Center", icon="mediacenter", cmd=lambda: app.open_app("mediacenter")),
                dict(label="Windows Media Player", icon="wmp", cmd=lambda: app.open_app("wmp")),
                dict(label="Windows DVD Maker", icon="dvdmaker", cmd=lambda: app.open_app("dvdmaker")),
                dict(label="Windows 传真和扫描", icon="faxscan", cmd=lambda: app.open_app("faxscan")),
                dict(label="Windows Live 照片库", icon="photogallery", cmd=lambda: app.open_app("photogallery")),
                dict(label="Windows Live 影音制作", icon="moviemaker", cmd=lambda: app.open_app("moviemaker")),
                dict(label="Windows Live Messenger", icon="messenger", cmd=lambda: app.open_app("messenger")),
            ]),
            dict(label="办公", icon="folder", sub=[
                dict(label="写字板", icon="wordpad", cmd=lambda: app.open_app("wordpad")),
                dict(label="表格", icon="spreadsheet", cmd=lambda: app.open_app("spreadsheet")),
                dict(label="演示", icon="slides", cmd=lambda: app.open_app("slides")),
                dict(label="日历", icon="calendar", cmd=lambda: app.open_app("calendar")),
            ]),
            dict(label="游戏", icon="folder", sub=[
                dict(label="扫雷", icon="mine", cmd=lambda: app.open_app("minesweeper")),
                dict(label="纸牌", icon="solitaire", cmd=lambda: app.open_app("solitaire")),
                dict(label="空当接龙", icon="freecell", cmd=lambda: app.open_app("freecell")),
                dict(label="蜘蛛纸牌", icon="spider", cmd=lambda: app.open_app("spider")),
                dict(label="红心大战", icon="hearts", cmd=lambda: app.open_app("hearts")),
                dict(label="Chess Titans", icon="chess", cmd=lambda: app.open_app("chess")),
                dict(label="Mahjong Titans", icon="mahjong", cmd=lambda: app.open_app("mahjong")),
                dict(label="Purble Place", icon="purble", cmd=lambda: app.open_app("purble")),
                dict(label="2048", icon="solitaire", cmd=lambda: app.open_app("game2048")),
                dict(label="俄罗斯方块", icon="solitaire", cmd=lambda: app.open_app("tetris")),
            ]),
            dict(label="系统工具", icon="folder", sub=[
                dict(label="控制面板", icon="control", cmd=lambda: app.open_app("control")),
                dict(label="任务管理器", icon="taskmgr", cmd=lambda: app.open_app("taskmgr")),
                dict(label="设备管理器", icon="devmgmt", cmd=lambda: app.open_app("devmgmt")),
                dict(label="磁盘清理", icon="diskcleanup", cmd=lambda: app.open_app("diskcleanup")),
                dict(label="磁盘碎片整理程序", icon="defrag", cmd=lambda: app.open_app("defrag")),
                dict(label="任务计划程序", icon="tasksched", cmd=lambda: app.open_app("tasksched")),
                dict(label="事件查看器", icon="eventviewer", cmd=lambda: app.open_app("eventviewer")),
                dict(label="资源监视器", icon="resmon", cmd=lambda: app.open_app("resmon")),
                dict(label="性能监视器", icon="perfmon", cmd=lambda: app.open_app("perfmon")),
                dict(label="服务", icon="services", cmd=lambda: app.open_app("services")),
                dict(label="系统配置 (msconfig)", icon="msconfig", cmd=lambda: app.open_app("msconfig")),
                dict(label="注册表编辑器", icon="regedit", cmd=lambda: app.open_app("regedit")),
                dict(label="系统还原", icon="sysrestore", cmd=lambda: app.open_app("sysrestore")),
                dict(label="Windows Defender", icon="defender", cmd=lambda: app.open_app("defender")),
                dict(label="Windows 防火墙", icon="firewall", cmd=lambda: app.open_app("firewall")),
                dict(label="BitLocker 驱动器加密", icon="bitlocker", cmd=lambda: app.open_app("bitlocker")),
                dict(label="凭据管理器", icon="credmgr", cmd=lambda: app.open_app("credmgr")),
                dict(label="Windows 轻松传送", icon="easytransfer", cmd=lambda: app.open_app("easytransfer")),
                dict(label="Windows Anytime Upgrade", icon="anytimeupgrade", cmd=lambda: app.open_app("anytimeupgrade")),
                dict(label="Windows 搜索", icon="wsearch", cmd=lambda: app.open_app("wsearch")),
                dict(label="远程桌面连接", icon="rdp", cmd=lambda: app.open_app("rdp")),
                dict(label="Windows PowerShell", icon="powershell", cmd=lambda: app.open_app("powershell")),
                dict(label="Win7 应用商店（独立云端）", icon="gear", cmd=lambda: app.open_app("appstore")),
                dict(label="AI 模型启动器", icon="wmp", cmd=lambda: app.open_app("aihub")),
                dict(label="Win7 音效库（500MB）", icon="volume", cmd=lambda: app.open_app("soundlib")),
                dict(label="应用中心（9GB 资源）", icon="gear", cmd=lambda: app.open_app("appcenter")),
                dict(label="系统备份与还原", icon="folder", cmd=lambda: app.open_app("backupmgr")),
                dict(label="系统属性", icon="sysprops", cmd=lambda: app.open_app("sysprops")),
                dict(label="显示属性", icon="display", cmd=lambda: app.open_app("display")),
                dict(label="Windows 7 信息", icon="win7", cmd=lambda: app.show_win7_assistant_info()),
            ]),
            dict(label="辅助功能", icon="folder", sub=[
                dict(label="放大镜", icon="magnifier", cmd=lambda: app.open_app("magnifier")),
                dict(label="屏幕键盘", icon="osk", cmd=lambda: app.open_app("osk")),
                dict(label="讲述人", icon="narrator", cmd=lambda: app.open_app("narrator")),
                dict(label="Windows 语音识别", icon="speechrec", cmd=lambda: app.open_app("speechrec")),
                dict(label="同步中心", icon="synccenter", cmd=lambda: app.open_app("synccenter")),
                dict(label="Windows 移动中心", icon="mobility", cmd=lambda: app.open_app("mobility")),
                dict(label="连接到投影仪", icon="projection", cmd=lambda: app.open_app("projection")),
            ]),
            dict(sep=True),
            dict(label="Internet Explorer", icon="ie", cmd=lambda: app.open_app("ie")),
            dict(label="Windows Media Player", icon="wmp", cmd=lambda: app.open_app("wmp")),
            dict(label="Windows Update", icon="windowsupdate", cmd=lambda: app.check_update(False)),
        ]

    def _entries(self):
        app = self.app
        left = [
            ("big", "Internet Explorer", "ie", lambda: app.open_app("ie")),
            ("big", "Windows Media Player", "wmp", lambda: app.open_app("wmp")),
            ("sep", "", "", None),
            ("small", "记事本", "notepad", lambda: app.open_app("notepad")),
            ("small", "写字板", "notepad", lambda: app.open_app("wordpad")),
            ("small", "表格", "docs", lambda: app.open_app("spreadsheet")),
            ("small", "应用中心", "gear", lambda: app.open_app("appcenter")),
            ("small", "应用商店", "gear", lambda: app.open_app("appstore")),
            ("small", "AI 模型", "wmp", lambda: app.open_app("aihub")),
            ("small", "画图", "paint", lambda: app.open_app("paint")),
            ("small", "计算器", "calc", lambda: app.open_app("calc")),
            ("small", "命令提示符", "cmd", lambda: app.open_app("cmd")),
        ]
        right = [
            ("right", "我的文档", "docs", lambda: app.open_app("mydocs")),
            ("right", "我的图片", "pics", lambda: app.open_app("mypics")),
            ("right", "我的音乐", "media", lambda: app.open_app("mymusic")),
            ("right", "计算机", "computer", lambda: app.open_app("mycomputer")),
            ("right", "控制面板", "control", lambda: app.open_app("control")),
            ("right", "系统备份与还原", "folder", lambda: app.open_app("backupmgr")),
            ("right", "运行...", "run", app.show_run_dialog),
            ("right", "Windows Update", "ie", lambda: app.check_update(False)),
            ("right", "Windows 7 信息", "win7", lambda: app.show_win7_assistant_info()),
            ("right", "系统属性", "sysprops", lambda: app.open_app("sysprops")),
            ("right", "帮助和支持", "help", lambda: app.msgbox(
                "帮助和支持", "Windows 7 帮助和支持\n\n· 双击桌面图标打开程序\n· 右键桌面更改壁纸\n· 单击开始圆球打开开始菜单\n· 开始菜单可进入 Windows 7 信息", "info")),
        ]
        return left, right

    def _layout(self):
        H, L = self.H, self.L
        W = self.W
        hits = []
        y = 12
        for kind, label, icon, cb in self._left:
            if kind == "sep":
                y += 10
                continue
            h = 44 if kind == "big" else 31
            hits.append((8, y, L - 6, y + h, dict(kind=kind, label=label, icon=icon, cb=cb)))
            y += h
        hits.append((10, H - 54, L - 10, H - 18, dict(kind="allprog", label="所有程序", icon="run", sub=self._all_programs)))
        hits.append((10, H - 96, L - 10, H - 62, dict(kind="search", label="搜索程序和文件", icon="ie", cb=lambda: self.app.msgbox(
            "Windows 搜索", "当前为纯 tkinter 复刻版，搜索索引需在后续更新中提供。\n可使用“运行...”或程序列表启动应用。", "info"))))
        y = 80
        for kind, label, icon, cb in self._right:
            hits.append((L + 4, y, W - 8, y + 32, dict(kind=kind, label=label, icon=icon, cb=cb)))
            y += 32
        fy = H - 48
        hits.append((L + 4, fy, L + 56, H - 6, dict(kind="footer", label="注销", icon="logoff", cb=self.app.logoff)))
        hits.append((L + 58, fy, W - 8, H - 6, dict(kind="shutdown", label="关机", icon="shutdown", cb=self.app.show_shutdown_dialog)))
        return hits

    def show(self):
        if self.visible:
            return
        app = self.app
        self.visible = True
        self._left, self._right = self._entries()
        self.c = tk.Canvas(app.root, width=self.W, height=self.H, highlightthickness=0, bd=0, bg="#FFFFFF")
        self.c._is_startmenu = True
        self.x = 0
        self.y = app.H - TASKBAR_H - self.H
        self.c.place(x=self.x, y=self.y, width=self.W, height=self.H)
        self.c.bind("<Motion>", self._motion)
        self.c.bind("<Button-1>", self._click)
        self.c.bind("<Leave>", self._leave)
        self.hover = None
        self.hits = self._layout()
        self._draw()
        app.raise_chrome()
        play_sound("start")

    def hide(self):
        if not self.visible:
            return
        self.visible = False
        self._close_sub()
        if self._sub_after:
            try:
                self.app.root.after_cancel(self._sub_after)
            except Exception:
                pass
            self._sub_after = None
        try:
            if self.c is not None:
                self.c.destroy()
        except Exception:
            pass
        self.c = None

    def toggle(self):
        if self.visible:
            self.hide()
        else:
            self.show()

    def _draw(self):
        c = self.c
        if c is None:
            return
        c.delete("all")
        W, H, L = self.W, self.H, self.L
        c.create_rectangle(0, 0, W - 1, H - 1, fill="#0C2C55", outline="#6FAFE8")
        c.create_line(0, 0, W, 0, fill="#CFE8FF")
        c.create_rectangle(2, 2, L, H - 2, fill="#F7FAFF", outline="")
        rg = [(0.0, "#2E6FB5"), (0.35, "#1C4E8C"), (1.0, "#0D2C55")]
        for yy in range(2, H - 2):
            c.create_line(L + 1, yy, W - 2, yy, fill=grad_color(rg, (yy - 2) / float(H - 5)))
        for k in range(4):
            c.create_line(L + 1, 3 + k * 2, W - 2, 3 + k * 2, fill="#BFE1FF", stipple="gray25")
        c.create_line(L, 2, L, H - 2, fill="#0A2446")
        ux, uy = L + 18, 16
        c.create_oval(ux, uy, ux + 42, uy + 42, fill="#DCEBFA", outline="#FFFFFF", width=2)
        draw_icon(c, ux + 4, uy + 4, 34, "user")
        c.create_text(L + 66, 38, text="Administrator", anchor="w", fill="#FFFFFF", font=F(9, True))
        c.create_text(L + 66, 55, text="Windows 7 Ultimate", anchor="w", fill="#BFE0FF", font=F(7))
        c.create_line(L + 10, 70, W - 12, 70, fill="#5E9BD8")
        self.hits = self._layout()
        for x0, y0, x1, y1, it in self.hits:
            hov = self.hover is it
            kind = it.get("kind")
            mid = (y0 + y1) // 2
            if kind in ("big", "small"):
                if hov:
                    c.create_rectangle(x0, y0, x1, y1, fill="#D9ECFC", outline="#8FBBEA")
                    c.create_line(x0 + 1, y0 + 1, x0 + 1, y1 - 1, fill="#4C9BF0", width=2)
                tcol = "#0B2A52"
                if kind == "big":
                    draw_icon(c, x0 + 6, y0 + 5, 34, it["icon"])
                    c.create_text(x0 + 48, mid, text=it["label"], anchor="w", fill=tcol, font=F(9, True))
                else:
                    draw_icon(c, x0 + 8, y0 + 4, 23, it["icon"])
                    c.create_text(x0 + 40, mid, text=it["label"], anchor="w", fill=tcol, font=F(9))
            elif kind == "allprog":
                if hov:
                    c.create_rectangle(x0, y0, x1, y1, fill="#D9ECFC", outline="#8FBBEA")
                c.create_oval(x0 + 4, mid - 10, x0 + 24, mid + 10, fill="#3F8BD6", outline="#1C5A9E")
                c.create_polygon(x0 + 10, mid - 5, x0 + 19, mid, x0 + 10, mid + 5, fill="#FFFFFF", outline="")
                c.create_text(x0 + 34, mid, text=it["label"], anchor="w", fill="#0B2A52", font=F(9, True))
            elif kind == "search":
                grad_round(c, x0, y0, x1, y1, 12, [(0.0, "#FFFFFF"), (1.0, "#E9F2FC")], outline="#6FA6DC", tags=())
                c.create_oval(x0 + 10, mid - 8, x0 + 24, mid + 5, outline="#5C87B5", width=2)
                c.create_line(x0 + 22, mid + 3, x0 + 29, mid + 10, fill="#5C87B5", width=2)
                c.create_text(x0 + 36, mid, text=it["label"], anchor="w", fill="#7A98B8", font=F(9))
            elif kind == "right":
                if hov:
                    grad_round(c, x0, y0, x1, y1, 3, [(0.0, "#7FC0F8"), (0.5, "#4A92E0"), (1.0, "#2E6FBE")], outline="#CFE8FF")
                draw_icon(c, x0 + 5, y0 + 5, 21, it["icon"])
                c.create_text(x0 + 34, mid, text=it["label"], anchor="w", fill="#FFFFFF", font=F(9))
            elif kind == "footer":
                if hov:
                    c.create_rectangle(x0, y0, x1, y1, fill="#3F7EC4", outline="")
                draw_icon(c, x0 + 4, mid - 9, 18, it["icon"])
                c.create_text(x0 + 25, mid, text=it["label"], anchor="w", fill="#FFFFFF", font=F(8, True))
            elif kind == "shutdown":
                stops = [(0.0, "#8FC9FF"), (0.2, "#3F8BD6"), (0.75, "#1E5FA8"), (1.0, "#123E75")] if hov else \
                        [(0.0, "#5E9BD8"), (0.2, "#2C6FB8"), (0.75, "#184C86"), (1.0, "#0E315C")]
                grad_round(c, x0, y0, x1, y1, 4, stops, outline="#A9D3FF")
                draw_icon(c, x0 + 5, mid - 8, 17, it["icon"])
                c.create_text(x0 + 26, mid, text=it["label"], anchor="w", fill="#FFFFFF", font=F(8, True))
        c.create_rectangle(0, 0, W - 1, H - 1, outline="#5E9BD8")

    def _find(self, x, y):
        for x0, y0, x1, y1, it in self.hits:
            if x0 <= x <= x1 and y0 <= y <= y1:
                return it
        return None

    def _motion(self, e):
        it = self._find(e.x, e.y)
        if it is not self.hover:
            self.hover = it
            self._draw()
            if self._sub_after:
                try:
                    self.app.root.after_cancel(self._sub_after)
                except Exception:
                    pass
                self._sub_after = None
            if it is not None and it.get("sub"):
                self._sub_after = self.app.root.after(130, lambda it=it: self._open_sub(it))

    def _leave(self, e):
        pass

    def _open_sub(self, it):
        self._sub_after = None
        if self._sub is not None:
            try:
                if self._sub in self.app.menus and self._sub.holder.winfo_exists():
                    return
            except Exception:
                pass
            self._sub = None
        if not self.visible:
            return
        items = it["sub"]() if callable(it["sub"]) else it["sub"]
        sub = XPMenu(self.app, items, self.W + 2, 0)
        bottom = self.y + self.H - 6
        sub.y = max(4, bottom - sub.h)
        sub.holder.place_configure(x=self.x + self.W + 2, y=sub.y)
        self._sub = sub

    def _close_sub(self):
        if self._sub is not None:
            self._sub.close()
            self._sub = None

    def _click(self, e):
        it = self._find(e.x, e.y)
        if it is None:
            return
        if it.get("kind") == "sep":
            return
        if it.get("sub"):
            if self._sub is None:
                self._open_sub(it)
            return
        cb = it.get("cb")
        self.hide()
        if cb:
            self.app.root.after(10, cb)


# ---------------------------------------------------------------- wallpaper
def draw_cloud(c, cx, cy, s, top, bottom, tags="wall"):
    blobs = [(-0.9, 0.15, 0.75, 0.45), (-0.35, -0.22, 0.8, 0.6), (0.35, -0.08, 0.85, 0.55),
             (0.95, 0.2, 0.7, 0.4), (0.05, 0.22, 1.1, 0.45), (-0.6, 0.3, 0.7, 0.35), (0.7, 0.3, 0.65, 0.35)]
    for dx, dy, rx, ry in blobs:
        c.create_oval(cx + (dx - 0.05) * s - rx * s, cy + (dy + 0.13) * s - ry * s,
                      cx + (dx - 0.05) * s + rx * s, cy + (dy + 0.13) * s + ry * s,
                      fill=bottom, outline="", tags=tags)
    for dx, dy, rx, ry in blobs:
        c.create_oval(cx + dx * s - rx * s, cy + dy * s - ry * s,
                      cx + dx * s + rx * s, cy + dy * s + ry * s,
                      fill=top, outline="", tags=tags)


def fill_hill(c, W, H, ridge, stops, tags="wall", step=3):
    xs = list(range(0, W + step, step))
    ys = [ridge(x / float(W)) * H for x in xs]
    ymin = int(min(ys))
    for y in range(ymin, H, 2):
        i0 = None
        i1 = None
        for i, v in enumerate(ys):
            if v <= y:
                if i0 is None:
                    i0 = i
                i1 = i
        if i0 is None:
            continue
        col = grad_color(stops, (y - ymin) / float(max(1, H - ymin)))
        c.create_line(xs[i0], y, xs[i1] + step, y, fill=col, width=2, tags=tags)


def draw_asset_wallpaper(c, W, H, kind):
    if FORCE_DRAWN:
        return False
    p = os.path.join(assets_root(), "wallpaper", "%s.jpg" % kind)
    if not os.path.isfile(p):
        return False
    _asset_reset(c)
    key = (kind, int(W), int(H))
    img = _ASSET["walls"].get(key)
    if img is None:
        try:
            from PIL import Image, ImageTk
            im = Image.open(p).convert("RGB")
            sc = max(W / float(im.width), H / float(im.height))
            nw = max(W, int(round(im.width * sc)))
            nh = max(H, int(round(im.height * sc)))
            im = im.resize((nw, nh), Image.LANCZOS)
            ox, oy = (nw - W) // 2, (nh - H) // 2
            im = im.crop((ox, oy, ox + W, oy + H))
            img = ImageTk.PhotoImage(im, master=c)
        except Exception:
            try:
                tmp = tk.PhotoImage(master=c, file=p)
            except Exception:
                return False
            if W < tmp.width() * 0.5:
                return False
            img = tmp
        if len(_ASSET["walls"]) > 12:
            _ASSET["walls"].clear()
        _ASSET["walls"][key] = img
    c.create_image(W // 2, H // 2, image=img, tags="wall")
    return True


def draw_dark_wallpaper(c, W, H, kind, tint="#071C36", alpha=0.74, bright=0.82):
    """Draw a wallpaper blended toward dark tint (for logon/loading screens); returns True on success."""
    try:
        from PIL import Image, ImageTk, ImageEnhance
        p = os.path.join(assets_root(), "wallpaper", "%s.jpg" % kind)
        if not os.path.isfile(p):
            return False
        im = Image.open(p).convert("RGB")
        sc = max(W / float(im.width), H / float(im.height))
        nw, nh = max(W, int(round(im.width * sc))), max(H, int(round(im.height * sc)))
        im = im.resize((nw, nh), Image.LANCZOS)
        ox, oy = (nw - W) // 2, (nh - H) // 2
        im = im.crop((ox, oy, ox + W, oy + H))
        im = ImageEnhance.Brightness(im).enhance(bright)
        im = Image.blend(im, Image.new("RGB", (W, H), tint), alpha)
        img = ImageTk.PhotoImage(im, master=c)
        c._dark_wall_img = img
        c.create_image(W // 2, H // 2, image=img, tags="wall")
        return True
    except Exception:
        return False


def draw_wallpaper(c, W, H, kind="bliss"):
    if draw_asset_wallpaper(c, W, H, kind):
        return
    if kind == "win7":
        sky = [(0.0, "#041A3C"), (0.18, "#0A4388"), (0.45, "#1A73CC"), (0.72, "#62AEEA"), (1.0, "#C2E6FF")]
        for y in range(H):
            c.create_line(0, y, W, y, fill=grad_color(sky, y / float(H)), tags="wall")
        cx, cy = W * 0.52, H * 0.56
        maxr = min(W, H) * 0.78
        steps = 44
        for k in range(steps):
            t = k / float(steps - 1)
            r = maxr * (1.0 - t * 0.88)
            col = lerp("#0C4487", "#D6F0FF", t)
            c.create_oval(cx - r, cy - r * 0.62, cx + r, cy + r * 0.62, fill=col, outline="", tags="wall")
        for k in range(9):
            r = maxr * (0.58 + 0.045 * k)
            col = lerp("#2F7FCC", "#F2FBFF", k / 8.0)
            c.create_arc(cx - r, cy - r * 0.62, cx + r, cy + r * 0.62, start=196 + k * 2, extent=68,
                         style="arc", outline=col, width=max(1, int(H * 0.004)), tags="wall")
        c.create_polygon(W * 0.0, H, W * 0.0, H * 0.74, W * 0.10, H * 0.70, W * 0.24, H * 0.71, W * 0.38, H * 0.78,
                         W * 0.55, H * 0.88, W * 0.78, H * 0.95, W * 1.0, H * 0.97, W, H,
                         fill="#2C7C3A", outline="", smooth=True, tags="wall")
        c.create_polygon(W * 0.0, H, W * 0.0, H * 0.86, W * 0.14, H * 0.80, W * 0.30, H * 0.84, W * 0.46, H * 0.92,
                         W * 0.66, H * 0.98, W, H, fill="#1C5A2A", outline="", smooth=True, tags="wall")
        c.create_rectangle(0, 0, W, 2, fill="#9ACBF5", outline="", tags="wall")
        c.tag_raise("wall")
        return
    if kind == "dawn":
        stops = [(0.0, "#1B3B70"), (0.28, "#5A6DA8"), (0.55, "#E38B7A"), (0.78, "#FFC987"), (1.0, "#FFE6B0")]
        for y in range(H):
            c.create_line(0, y, W, y, fill=grad_color(stops, y / float(H)), tags="wall")
        sx, sy = W * 0.72, H * 0.58
        for rr, col in ((160, "#FFD9A0"), (112, "#FFE9BE"), (76, "#FFF7DC")):
            c.create_oval(sx - rr, sy - rr * 0.55, sx + rr, sy + rr * 0.55, fill=col, outline="", tags="wall")
        for layer, (base, amp, col) in enumerate(((0.70, 22, "#6E6FA0"), (0.80, 16, "#4A4E7C"), (0.90, 10, "#2C3055"))):
            pts = []
            for xi in range(0, W + 1, 8):
                t = xi / float(W)
                yy = H * base + math.sin(t * 4.5 + layer * 1.7) * amp + math.cos(t * 9 + layer) * amp * 0.25
                pts += [xi, yy]
            pts += [W, H, 0, H]
            c.create_polygon(pts, fill=col, outline="", tags="wall")
        return
    if kind == "azul":
        for y in range(H):
            c.create_line(0, y, W, y, fill=lerp("#4478B0", "#2F5C8F", y / float(H)), tags="wall")
        return
    if kind == "sunset":
        stops = [(0.0, "#222F6E"), (0.3, "#7A427E"), (0.55, "#D2606A"), (0.72, "#F4A35F"), (0.82, "#FFD58C"), (1.0, "#4A3340")]
        for y in range(H):
            c.create_line(0, y, W, y, fill=grad_color(stops, y / float(H)), tags="wall")
        sx, sy = W * 0.68, H * 0.6
        for rr, col in ((120, "#F9C98A"), (86, "#FFE3A8"), (60, "#FFF3CF")):
            c.create_oval(sx - rr, sy - rr * 0.72, sx + rr, sy + rr * 0.72, fill=col, outline="", tags="wall")
        for layer, (base, amp, col) in enumerate(((0.72, 26, "#5B3A52"), (0.82, 18, "#33203A"), (0.92, 10, "#1D1226"))):
            pts = []
            for xi in range(0, W + 1, 8):
                t = xi / float(W)
                yy = H * base + math.sin(t * 5 + layer * 2.1) * amp + math.sin(t * 13 + layer) * amp * 0.3
                pts += [xi, yy]
            pts += [W, H, 0, H]
            c.create_polygon(pts, fill=col, outline="", tags="wall")
        return
    if kind == "meadow":
        for y in range(H):
            c.create_line(0, y, W, y, fill=lerp("#5FB0F2", "#D8EEFF", y / float(H)), tags="wall")
        draw_cloud(c, W * 0.25, H * 0.18, W * 0.07, "#FFFFFF", "#D5E6F6")
        draw_cloud(c, W * 0.75, H * 0.12, W * 0.055, "#FFFFFF", "#D5E6F6")
        fill_hill(c, W, H, lambda t: 0.58 + 0.03 * math.sin(t * 7), [(0, "#B5E06A"), (0.3, "#79C24A"), (1, "#3E8F2A")])
        fill_hill(c, W, H, lambda t: 0.74 + 0.05 * math.sin(t * 4 + 1.2) * math.sin(t * 2.2), [(0, "#93D452"), (0.3, "#5DB03A"), (1, "#2F7E22")])
        return
    # bliss
    horizon = 0.62
    sky = [(0.0, "#1B5AC2"), (0.25, "#3480E0"), (0.55, "#74B4EE"), (0.8, "#BCDEF7"), (1.0, "#DCEFFC")]
    for y in range(H):
        c.create_line(0, y, W, y, fill=grad_color(sky, y / float(H)), tags="wall")
    cs = W * 0.085
    draw_cloud(c, W * 0.72, H * 0.2, cs * 1.35, "#FFFFFF", "#D2E3F5")
    draw_cloud(c, W * 0.88, H * 0.33, cs * 0.8, "#FBFDFF", "#D9E8F7")
    draw_cloud(c, W * 0.3, H * 0.12, cs * 0.7, "#F4F9FF", "#CFE0F3")
    draw_cloud(c, W * 0.08, H * 0.34, cs * 0.55, "#EEF6FF", "#C9DCF0")
    fill_hill(c, W, H,
              lambda t: horizon - 0.02 - 0.085 * math.exp(-((t - 0.30) / 0.17) ** 2) - 0.055 * math.exp(-((t - 0.9) / 0.15) ** 2),
              [(0.0, "#B4E270"), (0.25, "#82C84C"), (0.6, "#5AA836"), (1.0, "#3F8A29")])
    fill_hill(c, W, H,
              lambda t: horizon + 0.012 - 0.115 * math.exp(-((t - 0.45) / 0.21) ** 2) - 0.05 * math.exp(-((t - 1.04) / 0.18) ** 2),
              [(0.0, "#9BDA5A"), (0.2, "#67BA3E"), (0.5, "#47992E"), (1.0, "#2C7420")])


# ---------------------------------------------------------------- local files / shortcuts
def win7_clean_name(name):
    name = str(name or "").strip()
    if not name or name in (".", ".."):
        return ""
    if any(ch in name for ch in '<>:"/\\|?*') or any(ord(ch) < 32 for ch in name):
        return ""
    return name.rstrip(". ")


def win7_unique_path(d, base, ext=""):
    base = win7_clean_name(base) or "新建"
    p = os.path.join(d, base + ext)
    k = 1
    while os.path.exists(p):
        k += 1
        p = os.path.join(d, "%s (%d)%s" % (base, k, ext))
    return p


def win7_prompt(app, title, fields, on_ok):
    n = max(1, len(fields))
    w, h = 440, 112 + n * 34 + 54
    win = app.mgr.create("prompt", title, w, h, icon="gear", resizable=False)
    app.center_win(win, 3)
    entries = []
    for i, (lab, default) in enumerate(fields):
        y = 18 + i * 34
        tk.Label(win.content, text=lab, bg="#ECE9D8", fg="#000000", font=F(9), anchor="w").place(x=14, y=y + 3, width=96)
        ent = tk.Entry(win.content, font=F(9), bg="#FFFFFF", relief="flat", highlightthickness=1,
                       highlightbackground="#7F9DB9", highlightcolor="#316AC5")
        ent.place(x=112, y=y, width=w - 130, height=24)
        ent.insert(0, str(default or ""))
        entries.append(ent)

    def ok(e=None):
        vals = [x.get().strip() for x in entries]
        win.close()
        on_ok(vals)

    x = w - 14
    for lab, fn in (("确定", ok), ("取消", win.close)):
        b = XPButton(win.content, lab, command=fn, width=76, default=(lab == "确定"))
        x -= 76
        b.place(x=x, y=h - 33 - 12 - 23)
        x -= 8
    for ent in entries:
        ent.bind("<Return>", ok)
    win.after(60, entries[0].focus_set)
    return win


def win7_open_local_path(app, path):
    path = os.path.abspath(str(path or ""))
    if os.path.isdir(path):
        return app.open_app("localfolder", path=path)
    if not os.path.isfile(path):
        app.msgbox("打开", "找不到文件或文件夹：\n" + path, "error")
        return None
    ext = os.path.splitext(path)[1].lower()
    if ext == ".lnk":
        try:
            data = json.loads(open(path, "r", encoding="utf-8").read())
        except Exception:
            data = {}
        return win7_open_shortcut(app, data, os.path.dirname(path))
    if ext in W7_IMAGE_EXT:
        if not win7_image_allowed(app, path):
            app.msgbox("图片查看器", "图片查看器只能查看 Windows 7 模拟器内部的图片（我的图片、壁纸或模拟器下载）。", "info")
            return None
        return app.open_app("imageviewer", path=path, force_new=True)
    if ext in W7_AUDIO_EXT or ext in W7_VIDEO_EXT:
        if not win7_media_allowed(app, path):
            app.msgbox("Windows Media Player", "Windows Media Player 只能播放 Windows 7 模拟器内部的音频和视频。", "info")
            return None
        return app.open_app("wmp", path=path, force_new=True)
    if ext in (".exe", ".msi"):
        app.launch_embedded(path, os.path.basename(path))
        return None
    if ext in (".txt", ".md", ".py", ".json", ".csv", ".log", ".ini", ".bat", ".cmd", ".html", ".htm", ""):
        return app.open_app("notepad", path=path)
    try:
        if sys.platform.startswith("win"):
            os.startfile(path)
            return None
    except Exception:
        pass
    return app.open_app("notepad", path=path)


def win7_find_app_id(app, token):
    t = str(token or "").strip().lower()
    if not t:
        return ""
    aliases = {"notepad": "notepad", "notepad.exe": "notepad", "calc": "calc", "calc.exe": "calc",
               "winmine": "minesweeper", "winmine.exe": "minesweeper", "mspaint": "paint", "mspaint.exe": "paint",
               "cmd": "cmd", "cmd.exe": "cmd", "command": "cmd", "explorer": "mycomputer", "explorer.exe": "mycomputer",
               "iexplore": "ie", "iexplore.exe": "ie", "wmplayer": "wmp", "wmplayer.exe": "wmp", "sol": "solitaire",
               "sol.exe": "solitaire", "control": "display", "sysdm.cpl": "sysprops", "desk.cpl": "display",
               "记事本": "notepad", "计算器": "calc", "画图": "paint", "命令提示符": "cmd", "我的电脑": "mycomputer",
               "我的文档": "mydocs", "回收站": "recycle", "扫雷": "minesweeper", "纸牌": "solitaire",
               "控制面板": "control", "任务管理器": "taskmgr", "应用商店": "appstore", "应用中心": "appcenter",
               "系统属性": "sysprops", "图片查看器": "imageviewer", "媒体播放器": "wmp", "windows media player": "wmp"}
    if t in aliases:
        return aliases[t]
    if t in APP_REG:
        return t
    for aid, d in APP_REG.items():
        if str(d.get("title") or "").strip().lower() == t:
            return aid
    try:
        for ic in getattr(app.desktop, "icons", []):
            if str(ic.get("label") or "").strip().lower() == t:
                if str(ic.get("id") or "").startswith("link:"):
                    continue
                return "icon:" + str(ic.get("id") or "")
    except Exception:
        pass
    return ""


def win7_open_shortcut(app, data, base_dir=""):
    target = str((data or {}).get("target") or "").strip()
    if not target:
        app.msgbox("快捷方式", "快捷方式没有设置目标。", "error")
        return None
    low = target.lower()
    if low.startswith("app:"):
        aid = win7_find_app_id(app, target[4:])
        if aid:
            return app.open_app(aid.replace("icon:", "")) if not aid.startswith("icon:") else win7_open_shortcut(app, {"target": aid[5:]}, base_dir)
    if low.startswith("http://") or low.startswith("https://") or low.startswith("www."):
        w = app.open_app("ie")
        if w is not None and hasattr(w, "ie_nav"):
            w.ie_nav(target if not low.startswith("www.") else "http://" + target)
        return w
    p = os.path.expanduser(target)
    if not os.path.isabs(p) and base_dir:
        cand = os.path.join(base_dir, p)
        if os.path.exists(cand):
            p = cand
    if os.path.exists(p):
        return win7_open_local_path(app, p)
    aid = win7_find_app_id(app, target)
    if aid:
        if aid.startswith("icon:"):
            iid = aid[5:]
            try:
                for ic in app.desktop.icons:
                    if ic.get("id") == iid:
                        cb = ic.get("cb")
                        if cb:
                            cb()
                        return None
            except Exception:
                pass
        else:
            return app.open_app(aid)
    return app.run_command(target)


def win7_create_shortcut_prompt(app, dest_dir, on_done=None):
    try:
        os.makedirs(dest_dir, exist_ok=True)
    except Exception:
        pass

    def ok(vals):
        name = win7_clean_name(vals[0]) if vals else ""
        target = vals[1].strip() if len(vals) > 1 else ""
        if not target:
            app.msgbox("新建快捷方式", "目标不能为空。\n可填写程序名（如 notepad、计算器）、文件路径或网址。", "error")
            return
        if not name:
            name = "新建快捷方式"
        p = win7_unique_path(dest_dir, name, ".lnk")
        data = {"type": "lnk", "name": name, "target": target}
        try:
            with open(p, "w", encoding="utf-8") as fh:
                json.dump(data, fh, ensure_ascii=False, indent=1)
        except Exception as exc:
            app.msgbox("新建快捷方式", "创建失败：\n" + str(exc)[:200], "error")
            return
        if on_done:
            on_done(p)

    win7_prompt(app, "新建快捷方式", [("名称:", "新建快捷方式"), ("目标:", "notepad")], ok)


def win7_create_folder(app, dest_dir, on_done=None):
    try:
        os.makedirs(dest_dir, exist_ok=True)
        p = win7_unique_path(dest_dir, "新建文件夹")
        os.makedirs(p, exist_ok=False)
    except Exception as exc:
        app.msgbox("新建文件夹", "创建失败：\n" + str(exc)[:200], "error")
        return None
    if on_done:
        on_done(p)
    return p


def win7_create_textfile(app, dest_dir, on_done=None):
    try:
        os.makedirs(dest_dir, exist_ok=True)
        p = win7_unique_path(dest_dir, "新建文本文档", ".txt")
        with open(p, "w", encoding="utf-8") as fh:
            fh.write("")
    except Exception as exc:
        app.msgbox("新建文本文档", "创建失败：\n" + str(exc)[:200], "error")
        return None
    if on_done:
        on_done(p)
    return p


def win7_rename_prompt(app, path, on_done=None):
    path = os.path.abspath(str(path or ""))
    if not os.path.exists(path):
        return
    base = os.path.basename(path)
    isdir = os.path.isdir(path)
    ext = "" if isdir else os.path.splitext(base)[1]
    default = base if isdir else base[:-len(ext)] if ext else base
    if not isdir and ext.lower() == ".lnk":
        try:
            data = json.loads(open(path, "r", encoding="utf-8").read())
            default = str(data.get("name") or default)
        except Exception:
            pass

    def ok(vals):
        nm = win7_clean_name(vals[0]) if vals else ""
        if not nm:
            app.msgbox("重命名", "名称不能为空，也不能包含 \\ / : * ? \" < > | 等字符。", "error")
            return
        if ext and not nm.lower().endswith(ext.lower()):
            nm = nm + ext
        if nm == base:
            return
        np = os.path.join(os.path.dirname(path), nm)
        if os.path.exists(np) and os.path.normcase(np) != os.path.normcase(path):
            app.msgbox("重命名", "已存在同名文件或文件夹：\n" + nm, "error")
            return
        try:
            os.rename(path, np)
            if not isdir and ext.lower() == ".lnk":
                try:
                    data = json.loads(open(np, "r", encoding="utf-8").read())
                    data["name"] = os.path.splitext(nm)[0]
                    json.dump(data, open(np, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
                except Exception:
                    pass
        except Exception as exc:
            app.msgbox("重命名", "重命名失败：\n" + str(exc)[:200], "error")
            return
        if on_done:
            on_done(np)

    win7_prompt(app, "重命名", [("新名称:", default)], ok)


def win7_delete_path(app, path, on_done=None, label=None):
    path = os.path.abspath(str(path or ""))
    if not os.path.exists(path):
        return
    nm = label or os.path.basename(path)

    def done(res):
        if not res:
            return
        try:
            if os.path.isdir(path):
                shutil.rmtree(path)
            else:
                os.remove(path)
            app.recycle_bin.append(nm)
        except Exception as exc:
            app.msgbox("删除", "删除失败：\n" + str(exc)[:200], "error")
            return
        if on_done:
            on_done()

    msgbox(app, "删除文件夹" if os.path.isdir(path) else "删除文件",
           "确定要删除“%s”吗？\n%s 会进入回收站。" % (nm, "文件夹内的全部内容" if os.path.isdir(path) else "该文件"),
           "question", buttons=[("删除", True, True), ("取消", False, False)], on_result=done)


# ---------------------------------------------------------------- desktop
class Desktop:
    def __init__(self, app):
        self.app = app
        self.c = tk.Canvas(app.root, highlightthickness=0, bd=0, bg="#3A6EA5")
        self.c.place(x=0, y=0, width=app.W, height=app.H)
        self.c.bind("<Button-1>", self._click)
        self.c.bind("<Double-Button-1>", self._dbl)
        self.c.bind("<B1-Motion>", self._drag)
        self.c.bind("<ButtonRelease-1>", self._release)
        self.c.bind("<Button-3>", self._right)
        self.wallpaper = app.save.get("wallpaper", "bliss")
        try:
            if self.wallpaper not in [w[1] for w in wallpaper_list()]:
                self.wallpaper = "win7" if app.win7 else "bliss"
        except Exception:
            self.wallpaper = "win7" if app.win7 else "bliss"
        self.icons = []
        self.selected = None
        self._press = None
        self.drag_icon = None
        self.icon_view = "medium"
        self.sort_mode = "name"
        self._name_collate = None
        self.auto_arrange = True
        self.align_grid = True
        self.show_icons = True
        self._pos = {}
        self.draw_wallpaper()
        self.reload_icons()

    def draw_wallpaper(self):
        self.c.delete("wall")
        draw_wallpaper(self.c, self.app.W, self.app.H, self.wallpaper)
        self.c.tag_lower("wall")

    def _defs(self):
        app = self.app
        icons = [
            dict(id="mycomputer", label="我的电脑", icon="computer", cb=lambda: app.open_app("mycomputer")),
            dict(id="mydocs", label="我的文档", icon="docs", cb=lambda: app.open_app("mydocs")),
            dict(id="recycle", label="回收站", icon="recyclefull" if app.recycle_bin else "recycle",
                 cb=lambda: app.open_app("recycle")),
            dict(id="ie", label="Internet Explorer", icon="ie", cb=lambda: app.open_app("ie")),
            dict(id="notepad", label="记事本", icon="notepad", cb=lambda: app.open_app("notepad")),
            dict(id="calc", label="计算器", icon="calc", cb=lambda: app.open_app("calc")),
            dict(id="mine", label="扫雷", icon="mine", cb=lambda: app.open_app("minesweeper")),
            dict(id="paint", label="画图", icon="paint", cb=lambda: app.open_app("paint")),
            dict(id="cmd", label="命令提示符", icon="cmd", cb=lambda: app.open_app("cmd")),
            dict(id="wmp", label="Windows Media Player", icon="wmp", cb=lambda: app.open_app("wmp")),
            dict(id="solitaire", label="纸牌", icon="solitaire", cb=lambda: app.open_app("solitaire")),
            dict(id="sysprops", label="系统属性", icon="sysprops", cb=lambda: app.open_app("sysprops")),
            dict(id="appcenter", label="应用中心", icon="gear", cb=lambda: app.open_app("appcenter")),
    dict(id="appstore", label="应用商店", icon="gear", cb=lambda: app.open_app("appstore")),
            dict(id="aihub", label="AI 模型", icon="wmp", cb=lambda: app.open_app("aihub")),
            dict(id="backupmgr", label="备份和还原", icon="folder", cb=lambda: app.open_app("backupmgr")),
            dict(id="control", label="控制面板", icon="control", cb=lambda: app.open_app("control")),
            dict(id="wordpad", label="写字板", icon="notepad", cb=lambda: app.open_app("wordpad")),
            dict(id="spreadsheet", label="表格", icon="docs", cb=lambda: app.open_app("spreadsheet")),
            dict(id="slides", label="演示", icon="media", cb=lambda: app.open_app("slides")),
            dict(id="taskmgr", label="任务管理器", icon="taskmgr", cb=lambda: app.open_app("taskmgr")),
        ] + ([] if app.win7 else [
            dict(id="win7upgrade", label="升级到 Windows 7", icon="win7",
                 cb=lambda: app.show_upgrade_assistant(True)),
        ])
        try:
            installed = win7_store_installed()
            for aid in sorted(installed, key=lambda k: str(installed[k].get("name") or k)):
                meta = installed[aid]
                if str(meta.get("kind") or "app") == "model":
                    continue
                icons.append(dict(id="store_" + aid, label=str(meta.get("name") or aid),
                                  icon=str(meta.get("icon") or "gear"), store_id=aid, store_meta=meta,
                                  cb=lambda m=meta: win7_store_launch(app, m)))
        except Exception:
            pass
        try:
            for mm in win7_ai_model_list():
                icons.append(dict(id="ai_" + mm["id"], label=str(mm["name"]), icon="wmp",
                                  cb=lambda mid=mm["id"]: win7_open_aihub(app, mid)))
        except Exception:
            pass
        return icons


    WIN7_DESK_ORIGIN_X = 4
    WIN7_DESK_ORIGIN_Y = 6
    WIN7_DESK_VIEWS = {"large": (92, 92, 64), "medium": (75, 75, 48), "small": (60, 60, 32)}

    def _grid_metrics(self):
        return self.WIN7_DESK_VIEWS.get(self.icon_view, self.WIN7_DESK_VIEWS["medium"])

    def _grid_rows(self):
        cw, ch, _sz = self._grid_metrics()
        return max(1, (self.app.H - TASKBAR_H - self.WIN7_DESK_ORIGIN_Y * 2) // ch)

    def _name_key(self, ic):
        text = str(ic.get("label") or "")
        if self._name_collate is None:
            self._name_collate = ""
            for loc in ("zh_CN.UTF-8", "zh_CN.utf8", "Chinese_China.936"):
                try:
                    locale.setlocale(locale.LC_COLLATE, loc)
                    self._name_collate = loc
                    break
                except Exception:
                    pass
        if self._name_collate:
            try:
                return locale.strxfrm(text.lower())
            except Exception:
                pass
        return text.lower()

    def _sort_icons(self, icons):
        mode = self.sort_mode
        if mode == "name":
            return sorted(icons, key=self._name_key)
        def stat_key(ic, which):
            p = ic.get("path") or ic.get("file") or ic.get("dir")
            try:
                st = os.stat(p) if p and os.path.exists(p) else None
                return getattr(st, which) if st else 0
            except Exception:
                return 0
        if mode == "size":
            return sorted(icons, key=lambda ic: (-stat_key(ic, "st_size"), self._name_key(ic)))
        if mode == "date":
            return sorted(icons, key=lambda ic: (-stat_key(ic, "st_mtime"), self._name_key(ic)))
        if mode == "type":
            def tkey(ic):
                iid = str(ic.get("id") or "")
                if iid.startswith("dir:") or ic.get("dir"):
                    t = "2"
                elif iid.startswith("file:"):
                    t = "3" + os.path.splitext(str(ic.get("label") or ""))[1].lower()
                elif iid.startswith("link:"):
                    t = "1"
                else:
                    t = "0"
                return (t, self._name_key(ic))
            return sorted(icons, key=tkey)
        return icons

    def reload_icons(self):
        cw, ch, sz = self._grid_metrics()
        rows = self._grid_rows()
        icons = self._sort_icons(self._defs())
        ddir = self.app.desk_dir()
        try:
            names = sorted(n for n in os.listdir(ddir) if not n.startswith("."))
        except Exception:
            names = []
        for n in names:
            p = os.path.join(ddir, n)
            if os.path.isdir(p):
                icons.append(dict(id="dir:" + n, label=n, icon="folder", path=p, dir=p,
                                  cb=lambda pp=p: self.app.open_app("localfolder", path=pp)))
            elif n.lower().endswith(".lnk"):
                label = n[:-4]
                data = {}
                try:
                    raw = json.loads(open(p, "r", encoding="utf-8").read())
                    if isinstance(raw, dict):
                        data = raw
                        label = str(raw.get("name") or label)
                except Exception:
                    pass
                icons.append(dict(id="link:" + n, label=label, icon="link", path=p, file=p, lnk=data,
                                  cb=lambda pp=p, dd=data: win7_open_shortcut(self.app, dd, os.path.dirname(pp))))
            elif os.path.isfile(p):
                low = n.lower()
                if low.endswith(".txt"):
                    label = n[:-4]
                    icon = "txt"
                    cb = lambda pp=p: self.app.open_app("notepad", path=pp)
                else:
                    label = n
                    k = win7_media_kind(p)
                    icon = "pics" if k == "image" else ("media" if k in ("audio", "video") else "txt")
                    cb = lambda pp=p: win7_open_local_path(self.app, pp)
                icons.append(dict(id="file:" + n, label=label, icon=icon, file=p, path=p, cb=cb))
        icons = self._sort_icons(icons)
        used = set()
        if not self.auto_arrange:
            for i, ic in enumerate(icons):
                pos = self._pos.get(ic["id"])
                if pos is not None:
                    ic["x"], ic["y"] = pos
                    col = int(round((ic["x"] - self.WIN7_DESK_ORIGIN_X) / float(cw)))
                    row = int(round((ic["y"] - self.WIN7_DESK_ORIGIN_Y) / float(ch)))
                    used.add((col, row))
        for i, ic in enumerate(icons):
            if "x" in ic and not self.auto_arrange:
                continue
            col = i // rows
            row = i % rows
            if not self.auto_arrange:
                while (col, row) in used:
                    row += 1
                    if row >= rows:
                        row = 0
                        col += 1
                used.add((col, row))
            ic["x"] = self.WIN7_DESK_ORIGIN_X + col * cw
            ic["y"] = self.WIN7_DESK_ORIGIN_Y + row * ch
        self.icons = icons
        self.redraw_icons()

    def redraw_icons(self):
        c = self.c
        c.delete("icon")
        if not self.show_icons:
            return
        cw, ch, sz = self._grid_metrics()
        f = F(8)
        lh = _font_obj(f).metrics("linespace")
        for ic in self.icons:
            tag = ("icon", "ic_" + ic["id"])
            x, y = ic["x"], ic["y"]
            sel = self.selected == ic["id"]
            cx = x + cw // 2
            iy = y + max(0, (50 - sz) // 2) + (1 if sz <= 48 else 2)
            if sel:
                c.create_rectangle(x + 2, y + 1, x + cw - 2, y + ch - 2, fill="#3F87D8", outline="#A6C4F2", width=1, tags=tag)
            draw_icon(c, cx - sz // 2, iy, sz, ic["icon"], tags=tag)
            txt = wrap_label(ic["label"], f, cw - 2, 2)
            lines = txt.split("\n")
            tw = max([_font_obj(f).measure(l) for l in lines] + [10])
            ty = y + 50 if sz <= 48 else y + 68
            if sel:
                c.create_rectangle(cx - tw / 2.0 - 2, ty - 1, cx + tw / 2.0 + 2, ty + len(lines) * lh + 1,
                                   fill="#2F6FD8", outline="", tags=tag)
            c.create_text(cx + 1, ty + 1, text=txt, font=f, fill="#000000", anchor="n", justify="center", tags=tag)
            c.create_text(cx, ty, text=txt, font=f, fill="#FFFFFF", anchor="n", justify="center", tags=tag)

    def _hit(self, x, y):
        if not self.show_icons:
            return None
        cw, ch, _sz = self._grid_metrics()
        for ic in reversed(self.icons):
            if ic["x"] <= x <= ic["x"] + cw and ic["y"] <= y <= ic["y"] + ch:
                return ic
        return None

    def open_icon(self, ic):
        cb = ic.get("cb")
        if cb:
            cb()

    def _click(self, e):
        ic = self._hit(e.x, e.y)
        sel = ic["id"] if ic else None
        if sel != self.selected:
            self.selected = sel
            self.redraw_icons()
        self._press = (ic, e.x_root, e.y_root) if ic else None
        self.drag_icon = None

    def _dbl(self, e):
        ic = self._hit(e.x, e.y)
        if ic:
            self.drag_icon = None
            self._press = None
            self.open_icon(ic)

    def _drag(self, e):
        if not self._press or not self.show_icons:
            return
        ic, sx, sy = self._press
        if self.drag_icon is None:
            if abs(e.x_root - sx) + abs(e.y_root - sy) > 7:
                self.drag_icon = [ic, e.x - ic["x"], e.y - ic["y"]]
        if self.drag_icon and self.drag_icon[0] is ic:
            cw, ch, _sz = self._grid_metrics()
            nx = e.x - self.drag_icon[1]
            ny = e.y - self.drag_icon[2]
            nx = max(0, min(self.app.W - cw, nx))
            ny = max(0, min(self.app.H - TASKBAR_H - ch, ny))
            dx = nx - ic["x"]
            dy = ny - ic["y"]
            if dx or dy:
                self.c.move("ic_" + ic["id"], dx, dy)
                ic["x"], ic["y"] = nx, ny

    def _release(self, e):
        if self.drag_icon:
            ic = self.drag_icon[0]
            cw, ch, _sz = self._grid_metrics()
            if self.auto_arrange or self.align_grid:
                cols = max(1, (self.app.W - self.WIN7_DESK_ORIGIN_X * 2) // cw)
                rows = self._grid_rows()
                col = max(0, min(cols - 1, int(round((ic["x"] - self.WIN7_DESK_ORIGIN_X) / float(cw)))))
                row = max(0, min(rows - 1, int(round((ic["y"] - self.WIN7_DESK_ORIGIN_Y) / float(ch)))))
                ic["x"] = self.WIN7_DESK_ORIGIN_X + col * cw
                ic["y"] = self.WIN7_DESK_ORIGIN_Y + row * ch
            self._pos[ic["id"]] = (ic["x"], ic["y"])
            self.drag_icon = None
            if self.auto_arrange:
                self.reload_icons()
            else:
                self.redraw_icons()
        self._press = None
        self.drag_icon = None

    def set_icon_view(self, mode):
        if mode not in self.WIN7_DESK_VIEWS:
            return
        self.icon_view = mode
        self.reload_icons()
        self.app.persist()

    def set_sort_mode(self, mode):
        self.sort_mode = mode
        self.reload_icons()
        self.app.persist()

    def toggle_auto_arrange(self):
        self.auto_arrange = not self.auto_arrange
        if self.auto_arrange:
            self._pos = {}
        self.reload_icons()
        self.app.persist()

    def toggle_align_grid(self):
        self.align_grid = not self.align_grid
        self.reload_icons()

    def toggle_show_icons(self):
        self.show_icons = not self.show_icons
        self.selected = None
        self.redraw_icons()

    def _right(self, e):
        ic = self._hit(e.x, e.y)
        rx = e.x_root - self.app.root.winfo_rootx()
        ry = e.y_root - self.app.root.winfo_rooty()
        if ic:
            self.selected = ic["id"]
            self.redraw_icons()
            editable = bool(ic.get("path") or ic.get("file") or ic.get("dir"))
            items = [
                dict(label="打开(O)", cmd=lambda: self.open_icon(ic)),
            ]
            if editable:
                items += [
                    dict(sep=True),
                    dict(label="重命名(M)", cmd=lambda: self.rename_icon(ic)),
                ]
            if ic.get("store_id"):
                items += [
                    dict(sep=True),
                    dict(label="卸载(U)", cmd=lambda: self.uninstall_icon(ic)),
                    dict(sep=True),
                    dict(label="属性(R)", cmd=lambda: self.props_icon(ic)),
                ]
            else:
                items += [
                    dict(sep=True),
                    dict(label="删除(D)", cmd=lambda: self.delete_icon(ic)),
                    dict(sep=True),
                    dict(label="属性(R)", cmd=lambda: self.props_icon(ic)),
                ]
        else:
            self.selected = None
            self.redraw_icons()
            items = [
                dict(label="查看(V)", sub=[
                    dict(label="大图标", checked=(self.icon_view == "large"), cmd=lambda: self.set_icon_view("large")),
                    dict(label="中等图标", checked=(self.icon_view == "medium"), cmd=lambda: self.set_icon_view("medium")),
                    dict(label="小图标", checked=(self.icon_view == "small"), cmd=lambda: self.set_icon_view("small")),
                    dict(sep=True),
                    dict(label="自动排列图标", checked=self.auto_arrange, cmd=self.toggle_auto_arrange),
                    dict(label="将图标与网格对齐", checked=self.align_grid, cmd=self.toggle_align_grid),
                    dict(sep=True),
                    dict(label="显示桌面图标", checked=self.show_icons, cmd=self.toggle_show_icons),
                ]),
                dict(label="排序方式(O)", sub=[
                    dict(label="名称", checked=(self.sort_mode == "name"), cmd=lambda: self.set_sort_mode("name")),
                    dict(label="大小", checked=(self.sort_mode == "size"), cmd=lambda: self.set_sort_mode("size")),
                    dict(label="项目类型", checked=(self.sort_mode == "type"), cmd=lambda: self.set_sort_mode("type")),
                    dict(label="修改日期", checked=(self.sort_mode == "date"), cmd=lambda: self.set_sort_mode("date")),
                ]),
                dict(label="刷新(E)", cmd=self.refresh),
                dict(sep=True),
                dict(label="新建(W)", sub=[
                    dict(label="文件夹", icon="folder", cmd=self.new_folder),
                    dict(label="快捷方式", icon="link", cmd=self.new_shortcut),
                    dict(sep=True),
                    dict(label="文本文档", icon="txt", cmd=self.new_textfile),
                ]),
                dict(sep=True),
                dict(label="屏幕分辨率(C)", icon="display", cmd=lambda: self.app.open_app("display")),
                dict(label="个性化(R)", icon="display", cmd=lambda: self.app.open_app("display")),
            ]
        self.app.show_menu(items, rx, ry)

    def uninstall_icon(self, ic):
        aid = ic.get("store_id")
        if not aid:
            return
        label = ic.get("label") or aid
        meta = ic.get("store_meta") or {}
        kind = str(meta.get("kind") or "app")
        txt = "确定卸载模型“%s”吗？\n模型目录会被删除，之后需要重新从独立云端下载。" % label if kind == "model" else "确定卸载“%s”吗？\n应用目录会被删除，应用内保存的数据也会一并删除。" % label
        def done(ok):
            if not ok:
                return
            try:
                win7_store_remove(self.app, aid)
            except Exception:
                pass
            self.selected = None
            self.reload_icons()
            try:
                self.app.notify("应用商店", ("已卸载模型：" if kind == "model" else "已卸载：") + label)
            except Exception:
                pass
        msgbox(self.app, "卸载模型" if kind == "model" else "卸载应用", txt, "question",
               buttons=[("卸载", True, True), ("取消", False, False)], on_result=done)

    def delete_icon(self, ic):
        p = ic.get("path") or ic.get("file") or ic.get("dir")
        if not p or not os.path.exists(p):
            self.app.msgbox("删除文件", "无法删除此项目。\n\n该项目是系统项目，不能删除。", "error")
            return

        def done():
            self.selected = None
            self.reload_icons()

        win7_delete_path(self.app, p, done, ic.get("label"))

    def rename_icon(self, ic):
        p = ic.get("path") or ic.get("file") or ic.get("dir")
        if not p or not os.path.exists(p):
            self.app.msgbox("重命名", "系统项目不能重命名。", "error")
            return

        def done(np):
            self.selected = None
            self.reload_icons()
            self.app.notify("重命名", "已重命名为：%s" % os.path.basename(np))

        win7_rename_prompt(self.app, p, done)

    def props_icon(self, ic):
        p = ic.get("path") or ic.get("file") or ic.get("dir")
        if p and os.path.isdir(p):
            kind = "文件夹"
        elif ic["id"].startswith("link:"):
            kind = "快捷方式"
        elif p:
            kind = "文件"
        else:
            kind = "系统项目"
        extra = "\n位置: " + p if p else ""
        if ic["id"].startswith("link:"):
            extra += "\n目标: " + str((ic.get("lnk") or {}).get("target") or "")
        self.app.msgbox(ic["label"] + " 属性", "名称: %s\n类型: %s%s" % (ic["label"], kind, extra), "info")

    def new_folder(self):
        return win7_create_folder(self.app, self.app.desk_dir(), lambda p: self.reload_icons())

    def new_shortcut(self):
        return win7_create_shortcut_prompt(self.app, self.app.desk_dir(), lambda p: self.reload_icons())

    def new_textfile(self):
        return win7_create_textfile(self.app, self.app.desk_dir(), lambda p: self.reload_icons())

    def rearrange(self):
        self.reload_icons()

    def refresh(self):
        self.draw_wallpaper()
        self.reload_icons()

    def set_wallpaper(self, kind):
        self.wallpaper = kind
        self.draw_wallpaper()
        self.redraw_icons()
        self.app.persist()

# ---------------------------------------------------------------- shared helpers
def read_text_file(path):
    for enc in ("utf-8", "gbk", "latin-1"):
        try:
            with open(path, "r", encoding=enc) as fh:
                return fh.read()
        except UnicodeDecodeError:
            continue
        except Exception:
            return None
    return None


def write_text_file(path, text):
    try:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        return True
    except Exception:
        return False


class XPTabs(tk.Frame):
    def __init__(self, parent, bg="#ECE9D8"):
        super().__init__(parent, bg=bg)
        self.bg = bg
        self.head = tk.Frame(self, bg=bg)
        self.body = tk.Frame(self, bg="#FFFFFF", highlightbackground="#9A9A9A", highlightthickness=1)
        self.head.pack(side="top", anchor="w", padx=5, pady=(5, 0))
        self.body.pack(side="top", fill="both", expand=True, padx=5, pady=(0, 5))
        self.tabs = []
        self.pages = []
        self.cur = -1

    def add(self, title, page):
        idx = len(self.tabs)
        lb = tk.Label(self.head, text=title, font=F(9), padx=12, pady=3, bd=1, relief="raised")
        lb.pack(side="left", padx=(0, 2))
        lb.bind("<Button-1>", lambda e, i=idx: self.select(i))
        page.place(in_=self.body, x=0, y=0, relwidth=1.0, relheight=1.0)
        self.tabs.append(lb)
        self.pages.append(page)
        if idx == 0:
            self.select(0)

    def select(self, i):
        if i == self.cur:
            return
        self.cur = i
        for j, lb in enumerate(self.tabs):
            if j == i:
                lb.configure(bg="#FFFFFF", relief="flat")
            else:
                lb.configure(bg="#DDD9C9", relief="raised")
        for j, pg in enumerate(self.pages):
            if j == i:
                pg.lift()
                pg.place_configure(x=0, y=0, relwidth=1.0, relheight=1.0)
            else:
                pg.place_forget()
        self.pages[i].lift()


class TaskPanel(tk.Canvas):
    """XP explorer left task pane."""

    def __init__(self, parent, width=180):
        super().__init__(parent, width=width, highlightthickness=0, bd=0, bg="#6F9BE0")
        self.pw = width
        self.sections = []
        self.hits = []
        self.bind("<Button-1>", self._click)
        self.bind("<Motion>", self._motion)
        self.hover = None

    def set_sections(self, sections):
        self.sections = sections
        self.hits = []
        self.hover = None
        self.draw()

    def draw(self):
        c = self
        c.delete("all")
        W = self.pw
        # background gradient
        for y in range(0, 700, 2):
            c.create_line(0, y, W, y, fill=lerp("#8FB4EC", "#5E8FDC", min(1.0, y / 600.0)), width=2)
        y = 8
        self.hits = []
        for title, style, links in self.sections:
            # header bar
            if style == "sys":
                stops = [(0.0, "#5AA0F5"), (0.4, "#3479E6"), (1.0, "#2158C6")]
                tcol = "#FFFFFF"
            else:
                stops = [(0.0, "#FCD98A"), (0.4, "#F3B858"), (1.0, "#DD9A32")]
                tcol = "#3A2A00"
            hh = 24
            for i in range(hh):
                c.create_line(8, y + i, W - 8, y + i, fill=grad_color(stops, i / float(hh - 1)))
            c.create_text(16, y + hh // 2, text=title, anchor="w", fill=tcol, font=F(9, True))
            y += hh
            # white card
            card_top = y
            lines = []
            for text, cb in links:
                lines.append((text, cb))
            ch = 10 + len(lines) * 19 + 6
            c.create_rectangle(8, card_top, W - 8, card_top + ch, fill="#FFFFFF", outline="#A8C0E4")
            yy = card_top + 6
            for text, cb in lines:
                item = dict(y0=yy, y1=yy + 18, x0=10, x1=W - 10, cb=cb, text=text)
                self.hits.append(item)
                hov = self.hover is item
                bc = "#2F71CD" if hov else "#1A50B0"
                c.create_text(16, yy + 9, text=text, anchor="w", fill=bc, font=F(9))
                if cb:
                    f = _font_obj(F(9))
                    tw = f.measure(text)
                    c.create_line(16, yy + 15, 16 + tw, yy + 15, fill=bc)
                yy += 19
            y = card_top + ch + 10
        self.configure(scrollregion=(0, 0, W, max(y + 10, 600)))

    def _hit(self, x, y):
        for h in self.hits:
            if h["x0"] <= x <= h["x1"] and h["y0"] <= y <= h["y1"]:
                return h
        return None

    def _motion(self, e):
        h = self._hit(e.x, e.y)
        if h is not self.hover:
            self.hover = h
            self.configure(cursor="hand2" if (h and h.get("cb")) else "")
            self.draw()

    def _click(self, e):
        h = self._hit(e.x, e.y)
        if h and h.get("cb"):
            h["cb"]()


# ---------------------------------------------------------------- notepad
def build_notepad(win, opts):
    app = win.app
    st = {"path": opts.get("path"), "dirty": False, "name": opts.get("name") or "无标题"}
    wrap_mode = [opts.get("wrap", "none")]
    show_stat = [True]

    def update_title():
        name = os.path.basename(st["path"]) if st["path"] else st["name"]
        win.set_title(name + " - 记事本")

    body = tk.Frame(win.content, bg="#ECE9D8")
    holder = tk.Frame(body, bg="#7F9DB9")
    text = tk.Text(holder, bg="#FFFFFF", fg="#000000", font=F(11), relief="flat", bd=0, undo=True,
                   wrap=wrap_mode[0], insertbackground="#000000", selectbackground="#316AC5",
                   selectforeground="#FFFFFF", padx=3, pady=2, highlightthickness=0)
    ys = tk.Scrollbar(holder, command=text.yview, width=15)
    xs = tk.Scrollbar(body, command=text.xview, orient="horizontal", width=15)
    text.configure(yscrollcommand=ys.set, xscrollcommand=xs.set)
    ys.pack(side="right", fill="y", padx=(1, 0), pady=1)
    text.pack(side="left", fill="both", expand=True, padx=1, pady=1)

    status = tk.Frame(win.content, bg="#ECE9D8", height=22)
    stat_lbl = tk.Label(status, text="第 1 行，第 1 列", bg="#ECE9D8", fg="#333333", font=F(8), anchor="e")
    stat_lbl.pack(side="right", padx=10, pady=2)

    def insert_time():
        text.insert("insert", time.strftime("%H:%M %Y/%m/%d"))

    def cursor_pos(e=None):
        ln, col = text.index("insert").split(".")
        stat_lbl.configure(text="第 %d 行，第 %d 列" % (int(ln), int(col) + 1))

    def on_mod(e=None):
        if text.edit_modified():
            st["dirty"] = True
            text.edit_modified(False)

    def text_right(e):
        rx = e.x_root - app.root.winfo_rootx()
        ry = e.y_root - app.root.winfo_rooty()

        def cut():
            try:
                text.event_generate("<<Cut>>")
            except Exception:
                pass

        def copy():
            try:
                text.event_generate("<<Copy>>")
            except Exception:
                pass

        def paste():
            try:
                text.event_generate("<<Paste>>")
            except Exception:
                pass

        app.show_menu([
            dict(label="剪切", shortcut="Ctrl+X", cmd=cut),
            dict(label="复制", shortcut="Ctrl+C", cmd=copy),
            dict(label="粘贴", shortcut="Ctrl+V", cmd=paste),
            dict(sep=True),
            dict(label="全选", shortcut="Ctrl+A", cmd=lambda: text.tag_add("sel", "1.0", "end")),
            dict(label="删除", shortcut="Del", cmd=lambda: text.delete("insert", "insert +1c")),
        ], rx, ry)

    text.bind("<<Modified>>", on_mod)
    text.bind("<KeyRelease>", cursor_pos)
    text.bind("<ButtonRelease-1>", cursor_pos)
    text.bind("<Button-3>", text_right)

    def load_into(t, path):
        text.delete("1.0", "end")
        if t:
            text.insert("1.0", t)
        st["path"] = path
        st["dirty"] = False
        text.edit_modified(False)
        text.edit_reset()
        update_title()
        cursor_pos()

    def save_to(path):
        if write_text_file(path, text.get("1.0", "end-1c")):
            st["path"] = path
            st["dirty"] = False
            update_title()
            return True
        msgbox(app, "记事本", "无法保存文件：\n" + path, "error")
        return False

    def save_as(after=None):
        d = os.path.dirname(st["path"]) if st["path"] else app.doc_dir()

        def ok(p):
            if save_to(p) and after:
                after()

        file_dialog(app, "另存为", init_dir=d, init_file=os.path.basename(st["path"] or "无标题.txt"),
                    on_ok=ok, mode="save")

    def save(after=None):
        if st["path"]:
            if save_to(st["path"]) and after:
                after()
        else:
            save_as(after)

    def confirm_discard(then):
        if not st["dirty"]:
            then()
            return
        name = os.path.basename(st["path"]) if st["path"] else st["name"]

        def done(r):
            if r == "yes":
                save(then)
            elif r == "no":
                then()

        msgbox(app, "记事本", "是否保存对“%s”的更改？" % name, "warn",
               buttons=[("是", "yes", True), ("否", "no", False), ("取消", "cancel", False)], on_result=done)

    def new():
        def go():
            text.delete("1.0", "end")
            st["path"] = None
            st["dirty"] = False
            text.edit_modified(False)
            update_title()

        confirm_discard(go)

    def open_():
        def go():
            d = os.path.dirname(st["path"]) if st["path"] else app.doc_dir()

            def ok(p):
                t = read_text_file(p)
                if t is None:
                    msgbox(app, "记事本", "无法读取文件：\n" + p, "error")
                    return
                load_into(t, p)

            file_dialog(app, "打开", init_dir=d, on_ok=ok, mode="open")

        confirm_discard(go)

    def toggle_wrap():
        wrap_mode[0] = "word" if wrap_mode[0] == "none" else "none"
        text.configure(wrap=wrap_mode[0])
        if wrap_mode[0] == "word":
            xs.pack_forget()
        else:
            xs.pack(side="bottom", fill="x", padx=1, pady=1)

    def cycle_font():
        cur = text.cget("font")
        opts_list = [F(11), F(13), F(16), F(9)]
        try:
            idx = opts_list.index(cur) if isinstance(cur, tuple) else -1
        except Exception:
            idx = -1
        nxt = opts_list[(idx + 1) % len(opts_list)]
        text.configure(font=nxt)

    def toggle_status():
        show_stat[0] = not show_stat[0]
        if show_stat[0]:
            status.pack(side="bottom", fill="x")
        else:
            status.pack_forget()

    def before_close():
        if not st["dirty"]:
            return True
        name = os.path.basename(st["path"]) if st["path"] else st["name"]

        def done(r):
            if r == "yes":
                def go():
                    st["dirty"] = False
                    win.close()
                save(go)
            elif r == "no":
                st["dirty"] = False
                win.close()

        msgbox(app, "记事本", "是否保存对“%s”的更改？" % name, "warn",
               buttons=[("是", "yes", True), ("否", "no", False), ("取消", "cancel", False)], on_result=done)
        return False

    win.before_close = before_close

    def menus_files():
        return [
            dict(label="新建(N)", shortcut="Ctrl+N", cmd=new),
            dict(label="打开(O)...", shortcut="Ctrl+O", cmd=open_),
            dict(label="保存(S)", shortcut="Ctrl+S", cmd=save),
            dict(label="另存为(A)...", shortcut="Ctrl+Shift+S", cmd=save_as),
            dict(sep=True),
            dict(label="退出(X)", shortcut="Alt+F4", cmd=win.close),
        ]

    def menus_edit():
        return [
            dict(label="撤销(U)", shortcut="Ctrl+Z", cmd=lambda: text.event_generate("<<Undo>>")),
            dict(sep=True),
            dict(label="剪切(T)", shortcut="Ctrl+X", cmd=lambda: text.event_generate("<<Cut>>")),
            dict(label="复制(C)", shortcut="Ctrl+C", cmd=lambda: text.event_generate("<<Copy>>")),
            dict(label="粘贴(P)", shortcut="Ctrl+V", cmd=lambda: text.event_generate("<<Paste>>")),
            dict(label="删除(L)", shortcut="Del", cmd=lambda: text.delete("sel.first", "sel.last") if text.tag_ranges("sel") else None),
            dict(sep=True),
            dict(label="全选(A)", shortcut="Ctrl+A", cmd=lambda: text.tag_add("sel", "1.0", "end")),
            dict(label="时间/日期(D)", shortcut="F5", cmd=insert_time),
        ]

    def menus_format():
        return [
            dict(label="自动换行(W)", checked=wrap_mode[0] == "word", cmd=toggle_wrap),
            dict(label="切换字号(F)", shortcut="Ctrl+滚轮", cmd=cycle_font),
        ]

    def menus_view():
        return [dict(label="状态栏(S)", checked=show_stat[0], cmd=toggle_status)]

    MenuBar(win.content, win, [
        ("文件(F)", menus_files),
        ("编辑(E)", menus_edit),
        ("格式(O)", menus_format),
        ("查看(V)", menus_view),
        ("帮助(H)", [dict(label="关于记事本", cmd=lambda: msgbox(
            app, "关于记事本",
            "Windows 7 记事本（Python 复刻版）\n\n版本 6.1 (Build 7601)\n单文件 tkinter 实现：支持新建、打开、保存、\n撤销、查找替换之外的常用编辑功能。", "info"))]),
    ])
    status.pack(side="bottom", fill="x")
    body.pack(side="top", fill="both", expand=True)
    holder.pack(side="top", fill="both", expand=True)
    if wrap_mode[0] == "none":
        xs.pack(side="bottom", fill="x", padx=1, pady=(1, 1))

    text.bind("<Control-n>", lambda e: (new(), "break")[1])
    text.bind("<Control-o>", lambda e: (open_(), "break")[1])
    text.bind("<Control-s>", lambda e: (save(), "break")[1])
    text.bind("<Control-Shift-KeyPress-S>", lambda e: (save_as(), "break")[1])
    text.bind("<Control-Shift-KeyPress-s>", lambda e: (save_as(), "break")[1])
    text.bind("<F5>", lambda e: (insert_time(), "break")[1])
    text.bind("<Control-MouseWheel>", lambda e: (cycle_font(), "break")[1])

    if opts.get("text"):
        load_into(opts["text"], opts.get("path"))
        st["dirty"] = False
    elif st["path"]:
        t = read_text_file(st["path"])
        if t is not None:
            load_into(t, st["path"])
        else:
            st["path"] = None
            update_title()
    else:
        update_title()
        st["dirty"] = False
    text.edit_modified(False)
    text.after(60, text.focus_set)


# ---------------------------------------------------------------- calculator
def build_calc(win, opts):
    app = win.app
    st = {"acc": None, "op": None, "disp": "0", "fresh": True, "mem": 0.0, "err": False}
    dframe = tk.Frame(win.content, bg="#7F9DB9")
    disp = tk.Label(dframe, text="0", bg="#FFFFFF", fg="#000000", font=F(14, True),
                    anchor="e", padx=6, relief="flat")

    def show():
        disp.configure(text=st["disp"])

    def fmt(v):
        if v != v or v in (float("inf"), float("-inf")):
            return None
        if abs(v) < 1e16 and abs(v - round(v)) < 1e-9:
            return str(int(round(v)))
        return "%.12g" % v

    def cur():
        try:
            return float(st["disp"])
        except Exception:
            return 0.0

    def error(msg="除数不能为零。"):
        st["err"] = True
        st["disp"] = msg
        st["acc"] = None
        st["op"] = None
        st["fresh"] = True
        show()

    def compute(a, op, b):
        if op == "+":
            return a + b
        if op == "-":
            return a - b
        if op == "*":
            return a * b
        if op == "/":
            if b == 0:
                return None
            return a / b
        return b

    def digit(d):
        if st["err"]:
            return
        if st["fresh"]:
            st["disp"] = d
            st["fresh"] = False
        else:
            if len(st["disp"].replace("-", "").replace(".", "")) >= 16:
                return
            st["disp"] = d if st["disp"] == "0" else st["disp"] + d
        show()

    def dot():
        if st["err"]:
            return
        if st["fresh"]:
            st["disp"] = "0."
            st["fresh"] = False
        elif "." not in st["disp"]:
            st["disp"] += "."
        show()

    def set_op(op):
        if st["err"]:
            return
        v = cur()
        if st["op"] is not None and not st["fresh"]:
            r = compute(st["acc"], st["op"], v)
            if r is None:
                error()
                return
            st["acc"] = r
            st["disp"] = fmt(r)
        else:
            st["acc"] = v
        st["op"] = op
        st["fresh"] = True
        show()

    def equals():
        if st["err"] or st["op"] is None:
            return
        r = compute(st["acc"], st["op"], cur())
        if r is None:
            error()
            return
        st["disp"] = fmt(r)
        st["acc"] = None
        st["op"] = None
        st["fresh"] = True
        show()

    def do_clear():
        st.update(acc=None, op=None, disp="0", fresh=True, err=False)
        show()

    def do_ce():
        if st["err"]:
            do_clear()
            return
        st["disp"] = "0"
        st["fresh"] = True
        show()

    def back():
        if st["err"] or st["fresh"]:
            return
        d = st["disp"][:-1]
        if d in ("", "-"):
            d = "0"
        st["disp"] = d
        show()

    def negate():
        if st["err"] or st["disp"] == "0":
            return
        st["disp"] = st["disp"][1:] if st["disp"].startswith("-") else "-" + st["disp"]
        show()

    def sqrt_():
        if st["err"]:
            return
        v = cur()
        if v < 0:
            error("函数输入无效。")
            return
        st["disp"] = fmt(math.sqrt(v))
        st["fresh"] = True
        show()

    def inv():
        if st["err"]:
            return
        v = cur()
        if v == 0:
            error()
            return
        st["disp"] = fmt(1.0 / v)
        st["fresh"] = True
        show()

    def percent():
        if st["err"]:
            return
        v = cur()
        if st["op"] in ("+", "-") and st["acc"] is not None:
            r = st["acc"] * v / 100.0
        elif st["op"] in ("*", "/"):
            r = v / 100.0
        else:
            r = 0.0
            st["acc"] = 0.0
        st["disp"] = fmt(r)
        st["fresh"] = True
        show()

    def mem(kind):
        if st["err"] and kind in ("MS", "M+"):
            return
        if kind == "MC":
            st["mem"] = 0.0
        elif kind == "MR":
            st["disp"] = fmt(st["mem"])
            st["fresh"] = True
            show()
        elif kind == "MS":
            st["mem"] = cur()
        elif kind == "M+":
            st["mem"] += cur()

    # display box with sunken border
    dframe.pack(fill="x", padx=8, pady=(8, 2))
    disp.pack(fill="x", padx=1, pady=1)

    grid = tk.Frame(win.content, bg="#ECE9D8")
    grid.pack(padx=8, pady=(2, 8))
    BW, BH = 47, 28
    DCOL = "#00008B"
    OCOL = "#B22222"

    def wrap_cmd(fn):
        def g():
            fn()
            try:
                win.canvas.focus_set()
            except Exception:
                pass
        return g

    def mk(lab):
        if lab.isdigit():
            return XPButton(grid, lab, command=wrap_cmd(lambda: digit(lab)), width=BW, height=BH,
                            font=F(10, True), fg=DCOL)
        if lab == ".":
            return XPButton(grid, lab, command=wrap_cmd(dot), width=BW, height=BH, font=F(10, True), fg=DCOL)
        table = {
            "+": lambda: set_op("+"), "-": lambda: set_op("-"), "*": lambda: set_op("*"), "/": lambda: set_op("/"),
            "=": equals, "√": sqrt_, "%": percent, "1/x": inv, "±": negate, "C": do_clear, "CE": do_ce,
            "←": back, "MC": lambda: mem("MC"), "MR": lambda: mem("MR"), "MS": lambda: mem("MS"), "M+": lambda: mem("M+"),
        }
        fg = DCOL if lab in ("±", "MC", "MR", "MS", "M+") or len(lab) > 2 else OCOL
        font = F(8, True) if len(lab) > 2 else F(10, True)
        return XPButton(grid, lab, command=wrap_cmd(table[lab]), width=BW, height=BH, font=font, fg=fg)

    rows = [["MC", "MR", "MS", "M+"],
            ["←", "CE", "C", "±", "√"],
            ["7", "8", "9", "/", "%"],
            ["4", "5", "6", "*", "1/x"],
            ["1", "2", "3", "-"],
            ["0", ".", "=", "+"]]
    for r, row in enumerate(rows):
        for c, lab in enumerate(row):
            if r == 5 and lab == "0":
                b = mk("0")
                b.configure(width=BW * 2 + 2)
                b.cw = BW * 2 + 2
                b._redraw()
                b.grid(row=r + 1, column=0, columnspan=2, padx=1, pady=1)
                continue
            if r == 5 and lab == ".":
                mk(lab).grid(row=r + 1, column=2, padx=1, pady=1)
            elif r == 5 and lab == "=":
                mk(lab).grid(row=r + 1, column=3, padx=1, pady=1)
            elif r == 5 and lab == "+":
                mk(lab).grid(row=r + 1, column=4, padx=1, pady=1)
            else:
                mk(lab).grid(row=r + 1, column=c, padx=1, pady=1)

    def on_key(e):
        ch = e.char
        if ch.isdigit():
            digit(ch)
        elif ch == ".":
            dot()
        elif ch in "+-*/":
            set_op(ch)
        elif ch in "=\r":
            equals()
        elif e.keysym == "Escape":
            do_clear()
        elif e.keysym == "BackSpace":
            back()
        elif ch == "%":
            percent()

    win.canvas.bind("<Key>", on_key)
    win.content.bind("<Key>", on_key)
    win.canvas.focus_set()
    show()


# ---------------------------------------------------------------- minesweeper
def build_minesweeper(win, opts):
    app = win.app
    CELL = 20
    PAD = 8
    PANEL_Y = 8
    PANEL_H = 36
    FIELD_Y = PANEL_Y + PANEL_H + 6
    NUMCOL = {1: "#0000FF", 2: "#008000", 3: "#FF0000", 4: "#000080", 5: "#800000",
              6: "#008080", 7: "#000000", 8: "#808080"}
    LEVELS = {"初级": (9, 9, 10), "中级": (16, 16, 40), "高级": (30, 16, 99)}
    st = dict(level="初级", rows=9, cols=9, mines=10, cells=None, started=False, over=False,
              won=False, flags=0, opened=0, time=0, gen=0, counter_id=None, timer_id=None, board_w=0, newrec=False)

    def upd_title():
        b = app.ms_best.get(st["level"])
        win.set_title("扫雷 - %s（最佳: %s）" % (st["level"], ("%d 秒" % b) if b else "暂无"))

    def clear_best():
        if st["level"] in app.ms_best:
            del app.ms_best[st["level"]]
            app.persist(force=True)
        upd_title()
    board = tk.Canvas(win.content, bg="#C0C0C0", highlightthickness=0, bd=0)
    board.pack()
    win.content.configure(bg="#C0C0C0")

    def neighbors(r, c):
        out = []
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                if dr == 0 and dc == 0:
                    continue
                nr, nc = r + dr, c + dc
                if 0 <= nr < st["rows"] and 0 <= nc < st["cols"]:
                    out.append((nr, nc))
        return out

    def ledger(v):
        if v < 0:
            return "-" + "%02d" % min(99, -v)
        return "%03d" % min(999, v)

    def update_panel():
        if st["counter_id"] is not None:
            board.itemconfigure(st["counter_id"], text=ledger(st["mines"] - st["flags"]))
        if st["timer_id"] is not None:
            board.itemconfigure(st["timer_id"], text="%03d" % min(999, st["time"]))

    def draw_mine(x0, y0, tag):
        cx, cy = x0 + CELL / 2.0, y0 + CELL / 2.0
        for a in range(8):
            ang = a * math.pi / 4
            board.create_line(cx + 3.5 * math.cos(ang), cy + 3.5 * math.sin(ang),
                              cx + 7.5 * math.cos(ang), cy + 7.5 * math.sin(ang), fill="#000000", width=2, tags=tag)
        board.create_oval(cx - 4.5, cy - 4.5, cx + 4.5, cy + 4.5, fill="#000000", outline="", tags=tag)
        board.create_oval(cx - 3, cy - 3, cx - 1, cy - 1, fill="#FFFFFF", outline="", tags=tag)

    def draw_flag(x0, y0, tag, wrong=False):
        cx = x0 + CELL / 2.0
        board.create_line(cx, y0 + 4, cx, y0 + 15, fill="#000000", width=2, tags=tag)
        board.create_polygon(cx, y0 + 4, cx + 7, y0 + 7.5, cx, y0 + 11, fill="#E01010", outline="#800000", tags=tag)
        board.create_rectangle(cx - 5, y0 + 14, cx + 4, y0 + 17, fill="#000000", outline="", tags=tag)
        board.create_line(cx - 4, y0 + 15, cx + 4, y0 + 15, fill="#C0C0C0", tags=tag)
        if wrong:
            board.create_line(x0 + 3, y0 + 3, x0 + 17, y0 + 17, fill="#FF0000", width=2, tags=tag)
            board.create_line(x0 + 17, y0 + 3, x0 + 3, y0 + 17, fill="#FF0000", width=2, tags=tag)

    def draw_cell(r, c):
        tag = "c_%d_%d" % (r, c)
        board.delete(tag)
        x0 = PAD + c * CELL
        y0 = FIELD_Y + r * CELL
        x1 = x0 + CELL
        y1 = y0 + CELL
        cell = st["cells"][r][c]
        if not cell["open"]:
            board.create_rectangle(x0, y0, x1, y1, fill="#C0C0C0", outline="", tags=tag)
            board.create_line(x0 + 1, y0 + 1, x1 - 1, y0 + 1, fill="#FFFFFF", width=2, tags=tag)
            board.create_line(x0 + 1, y0 + 1, x0 + 1, y1 - 1, fill="#FFFFFF", width=2, tags=tag)
            board.create_line(x0 + 1, y1 - 1, x1 - 1, y1 - 1, fill="#808080", width=2, tags=tag)
            board.create_line(x1 - 1, y0 + 1, x1 - 1, y1 - 1, fill="#808080", width=2, tags=tag)
            if cell["flag"] == 1:
                if st["over"] and not cell["mine"] and not st["won"]:
                    draw_flag(x0, y0, tag, wrong=True)
                else:
                    draw_flag(x0, y0, tag)
            elif cell["flag"] == 2:
                board.create_text(x0 + CELL / 2, y0 + CELL / 2, text="?", fill="#000000",
                                  font=F(10, True), tags=tag)
            return
        if cell["exploded"]:
            board.create_rectangle(x0, y0, x1, y1, fill="#FF0000", outline="", tags=tag)
        else:
            board.create_rectangle(x0, y0, x1, y1, fill="#C0C0C0", outline="", tags=tag)
            board.create_line(x0, y1 - 1, x1 - 1, y1 - 1, fill="#A8A8A8", tags=tag)
            board.create_line(x1 - 1, y0, x1 - 1, y1 - 1, fill="#A8A8A8", tags=tag)
        if cell["mine"]:
            draw_mine(x0, y0, tag)
        elif cell["adj"] > 0:
            board.create_text(x0 + CELL / 2, y0 + CELL / 2, text=str(cell["adj"]),
                              fill=NUMCOL[cell["adj"]], font=F(9, True), tags=tag)

    def draw_face():
        board.delete("face")
        bw = st["board_w"]
        fx = bw // 2 - 15
        fy = 10
        s = 30
        board.create_rectangle(fx, fy, fx + s, fy + s, fill="#C0C0C0", outline="", tags="face")
        board.create_line(fx + 1, fy + 1, fx + s - 1, fy + 1, fill="#FFFFFF", width=2, tags="face")
        board.create_line(fx + 1, fy + 1, fx + 1, fy + s - 1, fill="#FFFFFF", width=2, tags="face")
        board.create_line(fx + 1, fy + s - 1, fx + s - 1, fy + s - 1, fill="#808080", width=2, tags="face")
        board.create_line(fx + s - 1, fy + 1, fx + s - 1, fy + s - 1, fill="#808080", width=2, tags="face")
        cx, cy = fx + s / 2.0, fy + s / 2.0
        board.create_oval(cx - 10, cy - 10, cx + 10, cy + 10, fill="#FFFF00", outline="#000000", width=1, tags="face")
        if st["won"]:
            board.create_rectangle(cx - 8, cy - 5, cx - 1, cy - 1, fill="#000000", outline="", tags="face")
            board.create_rectangle(cx + 1, cy - 5, cx + 8, cy - 1, fill="#000000", outline="", tags="face")
            board.create_line(cx - 1, cy - 3, cx + 1, cy - 3, fill="#000000", tags="face")
            board.create_arc(cx - 6, cy - 2, cx + 6, cy + 8, start=200, extent=140, style="arc", outline="#000000", tags="face")
        elif st["over"]:
            for dx in (-5, 5):
                board.create_line(cx + dx - 2, cy - 5, cx + dx + 2, cy - 1, fill="#000000", width=1, tags="face")
                board.create_line(cx + dx + 2, cy - 5, cx + dx - 2, cy - 1, fill="#000000", width=1, tags="face")
            board.create_arc(cx - 6, cy + 2, cx + 6, cy + 10, start=20, extent=140, style="arc", outline="#000000", tags="face")
        else:
            board.create_oval(cx - 5, cy - 4, cx - 3, cy - 2, fill="#000000", outline="", tags="face")
            board.create_oval(cx + 3, cy - 4, cx + 5, cy - 2, fill="#000000", outline="", tags="face")
            board.create_arc(cx - 6, cy - 4, cx + 6, cy + 7, start=200, extent=140, style="arc", outline="#000000", tags="face")

    def draw_all():
        board.delete("all")
        W = st["board_w"]
        H = FIELD_Y + st["rows"] * CELL + PAD
        bw = W
        # outer raised frame
        board.create_rectangle(0, 0, W, H, fill="#C0C0C0", outline="")
        board.create_line(1, H - 1, 1, 1, W - 1, 1, fill="#FFFFFF", width=2)
        board.create_line(W - 1, 1, W - 1, H - 1, 1, H - 1, fill="#808080", width=2)
        # panel
        px0, py0, px1, py1 = 6, 6, W - 6, 6 + PANEL_H - 6
        board.create_rectangle(px0, py0, px1, py1, fill="#C0C0C0", outline="")
        board.create_line(px0, py0, px1, py0, fill="#7B7B7B", width=2)
        board.create_line(px0, py0, px0, py1, fill="#7B7B7B", width=2)
        board.create_line(px0, py1, px1, py1, fill="#FFFFFF", width=2)
        board.create_line(px1, py0, px1, py1, fill="#FFFFFF", width=2)
        lx = 12
        board.create_rectangle(lx, 12, lx + 42, 34, fill="#000000", outline="#7B7B7B")
        st["counter_id"] = board.create_text(lx + 21, 23, text="000", fill="#FF1F1F", font=Fm(15, True))
        rx = bw - 12 - 42
        board.create_rectangle(rx, 12, rx + 42, 34, fill="#000000", outline="#7B7B7B")
        st["timer_id"] = board.create_text(rx + 21, 23, text="000", fill="#FF1F1F", font=Fm(15, True))
        draw_face()
        # sunken field frame
        board.create_line(PAD - 3, FIELD_Y - 3, W - PAD + 3, FIELD_Y - 3, fill="#7B7B7B", width=2)
        board.create_line(PAD - 3, FIELD_Y - 3, PAD - 3, H - PAD + 3, fill="#7B7B7B", width=2)
        board.create_line(PAD - 3, H - PAD + 3, W - PAD + 3, H - PAD + 3, fill="#FFFFFF", width=2)
        board.create_line(W - PAD + 3, FIELD_Y - 3, W - PAD + 3, H - PAD + 3, fill="#FFFFFF", width=2)
        for r in range(st["rows"]):
            for c in range(st["cols"]):
                draw_cell(r, c)
        update_panel()

    def place_mines(sr, sc):
        rows, cols, mines = st["rows"], st["cols"], st["mines"]
        spots = [(r, c) for r in range(rows) for c in range(cols) if abs(r - sr) > 1 or abs(c - sc) > 1]
        random.shuffle(spots)
        for r, c in spots[:mines]:
            st["cells"][r][c]["mine"] = True
        for r in range(rows):
            for c in range(cols):
                st["cells"][r][c]["adj"] = sum(1 for nr, nc in neighbors(r, c) if st["cells"][nr][nc]["mine"])

    def start_timer():
        g = st["gen"]

        def tick():
            if g != st["gen"] or st["over"] or not st["started"]:
                return
            st["time"] += 1
            update_panel()
            win.after(1000, tick)

        win.after(1000, tick)

    def open_cell(r, c):
        changed = []
        stack = [(r, c)]
        while stack:
            rr, cc = stack.pop()
            cell = st["cells"][rr][cc]
            if cell["open"] or cell["flag"] == 1:
                continue
            cell["open"] = True
            st["opened"] += 1
            changed.append((rr, cc))
            if cell["adj"] == 0 and not cell["mine"]:
                for nr, nc in neighbors(rr, cc):
                    ncell = st["cells"][nr][nc]
                    if not ncell["open"] and ncell["flag"] != 1:
                        stack.append((nr, nc))
        for rr, cc in changed:
            draw_cell(rr, cc)

    def lose(r, c):
        st["over"] = True
        st["gen"] += 1
        st["cells"][r][c]["exploded"] = True
        for rr in range(st["rows"]):
            for cc in range(st["cols"]):
                cell = st["cells"][rr][cc]
                if cell["mine"] and cell["flag"] != 1:
                    cell["open"] = True
        draw_all()

    def win_game():
        st["over"] = True
        st["won"] = True
        st["gen"] += 1
        for rr in range(st["rows"]):
            for cc in range(st["cols"]):
                cell = st["cells"][rr][cc]
                if cell["mine"]:
                    cell["flag"] = 1
                    cell["open"] = False
        st["flags"] = st["mines"]
        prev = app.ms_best.get(st["level"])
        st["newrec"] = bool(st["time"] > 0 and (prev is None or st["time"] < prev))
        if st["newrec"]:
            app.ms_best[st["level"]] = st["time"]
        app.persist(force=True)
        draw_all()
        upd_title()
        best = app.ms_best.get(st["level"])
        msgbox(app, "扫雷", "恭喜你获胜！\n\n难度: %s\n用时: %d 秒\n最佳纪录: %s%s" % (
            st["level"], st["time"], ("%d 秒" % best) if best else "暂无",
            "\n\n新纪录！" if st["newrec"] else ""), "info")

    def new_game(level=None):
        if level:
            st["level"] = level
        rows, cols, mines = LEVELS[st["level"]]
        st.update(rows=rows, cols=cols, mines=mines, started=False, over=False, won=False,
                  flags=0, opened=0, time=0)
        st["gen"] += 1
        st["cells"] = [[dict(mine=False, adj=0, open=False, flag=0, exploded=False) for _ in range(cols)]
                       for _ in range(rows)]
        bw = cols * CELL + 2 * PAD
        bh = FIELD_Y + rows * CELL + PAD
        st["board_w"] = bw
        board.configure(width=bw, height=bh)
        win._set_geo(win.geo[0], win.geo[1], bw + 6, bh + 22 + 33)
        st["newrec"] = False
        draw_all()
        upd_title()

    def on_left(e):
        bw = st["board_w"]
        if e.y < FIELD_Y:
            if bw // 2 - 20 <= e.x <= bw // 2 + 20 and 6 <= e.y <= 44:
                new_game()
            return
        if st["over"]:
            return
        r = (e.y - FIELD_Y) // CELL
        c = (e.x - PAD) // CELL
        if not (0 <= r < st["rows"] and 0 <= c < st["cols"]):
            return
        if not st["started"]:
            place_mines(r, c)
            st["started"] = True
            start_timer()
        cell = st["cells"][r][c]
        if cell["open"] or cell["flag"] == 1:
            return
        if cell["mine"]:
            lose(r, c)
            return
        open_cell(r, c)
        if st["opened"] >= st["rows"] * st["cols"] - st["mines"]:
            win_game()

    def on_right(e):
        if st["over"] or e.y < FIELD_Y:
            return
        r = (e.y - FIELD_Y) // CELL
        c = (e.x - PAD) // CELL
        if not (0 <= r < st["rows"] and 0 <= c < st["cols"]):
            return
        cell = st["cells"][r][c]
        if cell["open"]:
            return
        cell["flag"] = (cell["flag"] + 1) % 3
        st["flags"] = sum(1 for row in st["cells"] for cc in row if cc["flag"] == 1)
        draw_cell(r, c)
        update_panel()

    board.bind("<Button-1>", on_left)
    board.bind("<Button-3>", on_right)

    def level_items():
        return [dict(label="新游戏", shortcut="F2", cmd=lambda: new_game())] + [dict(sep=True)] + [
            dict(label=lv, checked=(st["level"] == lv), cmd=lambda l=lv: new_game(l)) for lv in ("初级", "中级", "高级")
        ] + [dict(sep=True), dict(label="清除最佳成绩", cmd=lambda: clear_best()), dict(label="退出", cmd=win.close)]

    MenuBar(win.content, win, [
        ("游戏", level_items),
        ("帮助", [dict(label="关于扫雷", cmd=lambda: msgbox(
            app, "关于扫雷", "扫雷（Python 复刻版）\n\n左键翻开方块，右键插旗/问号。\n翻开所有非雷方块即可获胜。\n\n最佳成绩："
            + "   ".join("%s %s" % (k, ("%d 秒" % app.ms_best[k]) if k in app.ms_best else "--") for k in ("初级", "中级", "高级"))
            + "\n（成绩随存档 win7_save.json 保存）", "info"))]),
    ])
    win.canvas.bind("<F2>", lambda e: new_game())
    new_game()


# ---------------------------------------------------------------- paint
class ToolBtn(tk.Canvas):
    def __init__(self, parent, tool, cb, size=30):
        super().__init__(parent, width=size, height=size, bg="#ECE9D8", highlightthickness=0, bd=0)
        self.tool = tool
        self.cb = cb
        self.sel = False
        self.sz = size
        self.bind("<Button-1>", lambda e: cb(tool))
        self.draw()

    def draw(self):
        c = self
        s = self.sz
        c.delete("all")
        if self.sel:
            c.create_rectangle(0, 0, s - 1, s - 1, fill="#D8D4C4", outline="#8A8A8A")
            c.create_line(1, s - 2, s - 2, s - 2, fill="#FFFFFF")
        else:
            c.create_rectangle(1, 1, s - 2, s - 2, fill="#ECE9D8", outline="#FFFFFF")
            c.create_line(s - 1, 1, s - 1, s - 1, 0, s - 1, fill="#808080")
        t = self.tool
        if t == "pencil":
            c.create_line(9, 21, 20, 10, fill="#E8A020", width=4)
            c.create_polygon(21, 7, 24, 6, 23, 9, fill="#555555", outline="")
            c.create_polygon(5, 25, 8, 18, 12, 22, fill="#333333", outline="")
        elif t == "brush":
            c.create_line(11, 19, 21, 9, fill="#9A6A2E", width=5)
            c.create_oval(5, 19, 13, 26, fill="#222222", outline="")
        elif t == "eraser":
            c.create_polygon(7, 20, 15, 11, 23, 17, 15, 25, fill="#F4A6B8", outline="#8A4A5A")
            c.create_line(11, 15, 19, 21, fill="#8A4A5A")
        elif t == "line":
            c.create_line(7, 22, 22, 8, fill="#000000", width=2)
        elif t == "rect":
            c.create_rectangle(7, 10, 22, 22, outline="#000000", width=2)
        elif t == "ellipse":
            c.create_oval(6, 11, 23, 22, outline="#000000", width=2)


PAINT_PALETTE = ["#000000", "#808080", "#800000", "#808000", "#008000", "#008080", "#000080", "#800080",
                 "#808040", "#004040", "#0080FF", "#004080", "#8000FF", "#804000",
                 "#FFFFFF", "#C0C0C0", "#FF0000", "#FFFF00", "#00FF00", "#00FFFF", "#0000FF", "#FF00FF",
                 "#FFFF80", "#00FF80", "#80FFFF", "#8080FF", "#FF0080", "#FF8040"]


def build_paint(win, opts):
    app = win.app
    CW, CH = 620, 440
    st = dict(tool="pencil", fg="#000000", bg="#FFFFFF", width=1, ops=[], start=None, pts=None, preview=None)
    tool_btns = {}

    # palette bar
    pal = tk.Canvas(win.content, height=46, bg="#ECE9D8", highlightthickness=0, bd=0)

    left = tk.Frame(win.content, bg="#ECE9D8", width=66)
    body = tk.Frame(win.content, bg="#ECE9D8")
    holder = tk.Frame(body, bg="#808080")
    cv = tk.Canvas(holder, bg="#FFFFFF", width=CW, height=CH, highlightthickness=0, bd=0)
    cv.pack(padx=1, pady=1)

    status = tk.Frame(win.content, bg="#ECE9D8", height=22)
    stat_lbl = tk.Label(status, text="对于帮助，请按 F1 键", bg="#ECE9D8", fg="#333333", font=F(8), anchor="w")
    stat_lbl.pack(side="left", padx=8, pady=2)

    def set_tool(t):
        st["tool"] = t
        for k, b in tool_btns.items():
            b.sel = (k == t)
            b.draw()

    tools = [("pencil", "铅笔"), ("brush", "刷子"), ("eraser", "橡皮"), ("line", "直线"),
             ("rect", "矩形"), ("ellipse", "椭圆")]
    tg = tk.Frame(left, bg="#ECE9D8")
    tg.pack(side="top", padx=4, pady=(2, 2))
    for i, (t, _name) in enumerate(tools):
        b = ToolBtn(tg, t, set_tool)
        b.grid(row=i // 2, column=i % 2, padx=1, pady=1)
        tool_btns[t] = b
    tool_btns["pencil"].sel = True

    wf = tk.Frame(left, bg="#ECE9D8")
    wf.pack(side="top", padx=4, pady=4)
    tk.Label(wf, text="线宽", bg="#ECE9D8", font=F(8)).pack(side="top")
    wrow = tk.Frame(wf, bg="#ECE9D8")
    wrow.pack(side="top")
    wbtns = []

    def set_width(w):
        st["width"] = w
        for i, b in enumerate(wbtns):
            b.default = (i + 1 == w)
            b._redraw()

    for i in range(1, 6):
        b = XPButton(wrow, str(i), command=lambda w=i: set_width(w), width=22, height=20,
                     font=F(8), pad=2, default=(i == 1))
        b.grid(row=(i - 1) // 3, column=(i - 1) % 3, padx=1, pady=1)
        wbtns.append(b)

    left.pack(side="left", fill="y", padx=(4, 2), pady=4)
    status.pack(side="bottom", fill="x")
    pal.pack(side="bottom", fill="x", padx=4, pady=(0, 2))
    body.pack(side="left", fill="both", expand=True, padx=(0, 6), pady=4)
    holder.pack(side="top", anchor="nw")

    # --- ops
    def style(tool):
        if tool == "pencil":
            return st["fg"], 1, False
        if tool == "brush":
            return st["fg"], st["width"] * 3, False
        if tool == "eraser":
            return "#FFFFFF", 8 + st["width"], True
        return st["fg"], st["width"], False

    def render_op(op):
        t = op["t"]
        if t == "free":
            pts = op["pts"]
            if len(pts) == 1:
                r = op["w"] / 2.0
                cv.create_oval(pts[0][0] - r, pts[0][1] - r, pts[0][0] + r, pts[0][1] + r,
                               fill=op["col"], outline=op["col"], tags=("draw",))
            for i in range(1, len(pts)):
                cv.create_line(pts[i - 1][0], pts[i - 1][1], pts[i][0], pts[i][1], fill=op["col"],
                               width=op["w"], capstyle="round", tags=("draw",))
        elif t == "line":
            cv.create_line(op["a"][0], op["a"][1], op["b"][0], op["b"][1], fill=op["col"],
                           width=op["w"], tags=("draw",))
        elif t == "rect":
            cv.create_rectangle(op["a"][0], op["a"][1], op["b"][0], op["b"][1], outline=op["col"],
                                width=op["w"], tags=("draw",))
        elif t == "oval":
            cv.create_oval(op["a"][0], op["a"][1], op["b"][0], op["b"][1], outline=op["col"],
                           width=op["w"], tags=("draw",))

    def redraw_all():
        cv.delete("draw")
        for op in st["ops"]:
            render_op(op)

    def cpos(e):
        return max(0, min(CW - 1, e.x)), max(0, min(CH - 1, e.y))

    def on_press(e):
        x, y = cpos(e)
        st["start"] = (x, y)
        st["pts"] = [(x, y)]

    def on_drag(e):
        if st["start"] is None:
            return
        x, y = cpos(e)
        tool = st["tool"]
        col, w, _erase = style(tool)
        stat_lbl.configure(text="%d, %d" % (x, y))
        if tool in ("pencil", "brush", "eraser"):
            px, py = st["pts"][-1]
            if (px, py) != (x, y):
                cv.create_line(px, py, x, y, fill=col, width=w, capstyle="round", tags=("draw",))
                st["pts"].append((x, y))
        else:
            x0, y0 = st["start"]
            if st["preview"] is not None:
                cv.delete(st["preview"])
            if tool == "line":
                it = cv.create_line(x0, y0, x, y, fill=col, width=w, tags=("preview",))
            elif tool == "rect":
                it = cv.create_rectangle(min(x0, x), min(y0, y), max(x0, x), max(y0, y), outline=col, width=w,
                                         tags=("preview",))
            else:
                it = cv.create_oval(min(x0, x), min(y0, y), max(x0, x), max(y0, y), outline=col, width=w,
                                    tags=("preview",))
            st["preview"] = it

    def on_release(e):
        if st["start"] is None:
            return
        x, y = cpos(e)
        tool = st["tool"]
        x0, y0 = st["start"]
        col, w, _erase = style(tool)
        if tool in ("pencil", "brush", "eraser"):
            pts = st["pts"] if st["pts"] else [(x0, y0)]
            op = dict(t="free", pts=pts, col=col, w=w)
            # live items already drawn; if single click draw dot
            if len(pts) == 1 and (x0, y0) == (x, y):
                render_op(op)
            st["ops"].append(op)
        else:
            cv.delete("preview")
            st["preview"] = None
            if tool == "line":
                if (x0, y0) == (x, y):
                    st["start"] = None
                    return
                op = dict(t="line", a=(x0, y0), b=(x, y), col=col, w=w)
            else:
                pa = (min(x0, x), min(y0, y))
                pb = (max(x0, x), max(y0, y))
                if pa == pb:
                    st["start"] = None
                    return
                op = dict(t="rect" if tool == "rect" else "oval", a=pa, b=pb, col=col, w=w)
            st["ops"].append(op)
            render_op(op)
        st["start"] = None
        st["pts"] = None

    cv.bind("<Button-1>", on_press)
    cv.bind("<B1-Motion>", on_drag)
    cv.bind("<ButtonRelease-1>", on_release)
    cv.bind("<Motion>", lambda e: stat_lbl.configure(text="%d, %d" % (e.x, e.y)) if e.x < CW else None)

    # --- palette
    def draw_pal():
        pal.delete("all")
        for i, col in enumerate(PAINT_PALETTE):
            r = i // 14
            c = i % 14
            x0 = 8 + c * 18
            y0 = 5 + r * 18
            pal.create_rectangle(x0, y0, x0 + 16, y0 + 16, fill=col, outline="#8A8A8A")
            if col == st["fg"]:
                pal.create_rectangle(x0 - 1, y0 - 1, x0 + 17, y0 + 17, outline="#FF0000", width=2)
        # fg / bg indicator
        ix = 8 + 14 * 18 + 40
        pal.create_rectangle(ix + 12, 14, ix + 34, 36, fill=st["bg"], outline="#555555")
        pal.create_rectangle(ix, 6, ix + 22, 28, fill=st["fg"], outline="#555555")
        pal.create_text(ix + 60, 21, text="前景/背景", anchor="w", fill="#444444", font=F(8))

    def pal_click(e):
        idx = None
        if e.x >= 8 and e.x < 8 + 14 * 18 and e.y >= 5 and e.y < 5 + 36:
            c = (e.x - 8) // 18
            r = (e.y - 5) // 18
            idx = r * 14 + c
        if idx is not None and 0 <= idx < len(PAINT_PALETTE):
            st["fg"] = PAINT_PALETTE[idx]
            draw_pal()

    def pal_rclick(e):
        if e.x >= 8 and e.x < 8 + 14 * 18 and e.y >= 5 and e.y < 5 + 36:
            c = (e.x - 8) // 18
            r = (e.y - 5) // 18
            idx = r * 14 + c
            if 0 <= idx < len(PAINT_PALETTE):
                st["bg"] = PAINT_PALETTE[idx]
                draw_pal()

    pal.bind("<Button-1>", pal_click)
    pal.bind("<Button-3>", pal_rclick)

    def clear_all():
        st["ops"] = []
        cv.delete("draw")
        cv.delete("preview")

    def undo():
        if st["ops"]:
            st["ops"].pop()
            redraw_all()

    def do_save():
        try:
            from PIL import Image, ImageDraw
        except Exception:
            msgbox(app, "画图", "当前环境未安装 Pillow，无法导出 PNG。\n（.py 文件本身不依赖 Pillow，其余功能正常）", "error")
            return

        def ok(path):
            img = Image.new("RGB", (CW, CH), "white")
            d = ImageDraw.Draw(img)
            for op in st["ops"]:
                t = op["t"]
                if t == "free":
                    pts = op["pts"]
                    if len(pts) == 1:
                        r = max(1, op["w"] / 2.0)
                        d.ellipse([pts[0][0] - r, pts[0][1] - r, pts[0][0] + r, pts[0][1] + r], fill=op["col"])
                    else:
                        d.line([tuple(p) for p in pts], fill=op["col"], width=op["w"], joint="curve")
                elif t == "line":
                    d.line([op["a"], op["b"]], fill=op["col"], width=op["w"])
                elif t == "rect":
                    d.rectangle([op["a"], op["b"]], outline=op["col"], width=op["w"])
                elif t == "oval":
                    d.ellipse([op["a"], op["b"]], outline=op["col"], width=op["w"])
            try:
                img.save(path)
            except Exception as ex:
                msgbox(app, "画图", "保存失败：%s" % ex, "error")
                return
            msgbox(app, "画图", "图片已保存到：\n" + path, "info")

        file_dialog(app, "另存为", init_dir=app.pics_dir(), init_file="未命名.png", on_ok=ok, mode="save",
                    filter_ext=".png")

    MenuBar(win.content, win, [
        ("文件", lambda: [
            dict(label="新建", shortcut="Ctrl+N", cmd=clear_all),
            dict(label="另存为 PNG...", shortcut="Ctrl+S", cmd=do_save),
            dict(sep=True),
            dict(label="退出", cmd=win.close),
        ]),
        ("编辑", lambda: [
            dict(label="撤销", shortcut="Ctrl+Z", cmd=undo),
            dict(label="清除图像", cmd=clear_all),
        ]),
        ("帮助", [dict(label="关于画图", cmd=lambda: msgbox(
            app, "关于画图",
            "画图（Python 复刻版）\n\n铅笔、刷子、橡皮、直线、矩形、椭圆；\n28 色调色板、5 档线宽、撤销、导出 PNG。", "info"))]),
    ])
    win.canvas.bind("<Control-z>", lambda e: undo())
    win.content.bind("<Control-z>", lambda e: undo())
    draw_pal()

# ---------------------------------------------------------------- virtual fs
def make_vfs():
    return {
        "C:": {
            "Documents and Settings": {
                "Administrator": {
                    "桌面": {},
                    "我的文档": {
                        "我的简历.txt": "姓名：Administrator\n职业：Windows 7 体验者\n爱好：写 Python、玩游戏、逛 Internet",
                        "日记.txt": "2026 年 12 月 27 日  晴\n\n今天在 Python 里装了一个 Windows 7。\n扫雷初级 23 秒通关，画图保存了一张 PNG。",
                    },
                    "收藏夹": {"Windows 7 主页.url": "[InternetShortcut]\nURL=http://www.microsoft.com/windowsxp"},
                },
                "All Users": {"共享文档": {}, "开始菜单": {}},
            },
            "WINDOWS": {
                "system32": {"cmd.exe": "...", "notepad.exe": "...", "calc.exe": "...", "winmine.exe": "...",
                             "mspaint.exe": "...", "sol.exe": "...", "taskmgr.exe": "..."},
                "explorer.exe": "...",
                "win.ini": "; for 16-bit app support\n[fonts]\n[extensions]\n[mci extensions]\n",
                "system.ini": "; for 16-bit app support\n[drivers]\nwave=mmdrv.dll\ntimer=timer.drv\n",
            },
            "下载": {},
            "Program Files": {
                "Internet Explorer": {"iexplore.exe": "..."},
                "Windows Media Player": {"wmplayer.exe": "..."},
                "Windows NT": {"Accessories": {"wordpad.exe": "..."}, "Pinball": {"pinball.exe": "..."}},
            },
            "AUTOEXEC.BAT": "@echo off\n",
            "boot.ini": "[boot loader]\ntimeout=30\ndefault=multi(0)disk(0)rdisk(0)partition(1)\\WINDOWS\n"
                        "[operating systems]\nmulti(0)disk(0)rdisk(0)partition(1)\\WINDOWS=\"Microsoft Windows 7 Ultimate\" /noexecute=optin /fastdetect",
            "MSDOS.SYS": "IO.SYS\nMSDOS.SYS\nWINBOOT.SYS",
        },
        "D:": {
            "游戏": {"扫雷通关记录.txt": "初级：23 秒\n高级：99 秒"},
            "备份": {"说明.txt": "这是 D 盘的备份文件夹。"},
        },
    }


# ---------------------------------------------------------------- command prompt
def build_cmd(win, opts):
    app = win.app
    vfs = app.vfs
    cwd = ["C:", "Documents and Settings", "Administrator"]
    hist = []
    hist_pos = [0]
    text = tk.Text(win.content, bg="#000000", fg="#CCCCCC", font=Fm(11), insertbackground="#CCCCCC",
                   relief="flat", bd=0, wrap="word", padx=6, pady=4, highlightthickness=0,
                   selectbackground="#316AC5", selectforeground="#FFFFFF")
    text.pack(fill="both", expand=True)

    def out(s=""):
        text.insert("end", str(s) + "\n")

    def prompt_str():
        if len(cwd) > 1:
            return cwd[0] + "\\" + "\\".join(cwd[1:]) + ">"
        return cwd[0] + "\\>"

    def resolve(path):
        p = path.strip().strip('"')
        if not p:
            return None, None
        if len(p) >= 2 and p[1] == ":":
            comps = [p[0].upper() + ":"] + [x for x in p[2:].replace("/", "\\").split("\\") if x]
        elif p.startswith("\\"):
            comps = [cwd[0]] + [x for x in p.replace("/", "\\").split("\\") if x]
        else:
            comps = list(cwd) + [x for x in p.replace("/", "\\").split("\\") if x]
        nc = []
        for c in comps:
            if c == ".":
                continue
            if c == "..":
                if len(nc) > 1:
                    nc.pop()
                continue
            nc.append(c)
        node = vfs
        real = []
        for c in nc:
            if not isinstance(node, dict):
                return None, None
            hit = None
            for k in node:
                if k.lower() == c.lower():
                    hit = k
                    break
            if hit is None:
                return None, None
            real.append(hit)
            node = node[hit]
        return real, node

    def disp_path(comps):
        return comps[0] + "\\" + "\\".join(comps[1:])

    def do_dir(arg):
        if arg:
            comps, node = resolve(arg)
        else:
            comps, node = list(cwd), None
            nd = vfs
            for c in cwd:
                nd = nd[c]
            node = nd
        if node is None:
            out("系统找不到指定的路径。")
            return
        if not isinstance(node, dict):
            out("文件名、目录名或卷标语法不正确。")
            return
        out(" 驱动器 %s 中的卷没有标签。" % comps[0][:1])
        out(" 卷的序列号是 3C4F-1A2B")
        out("")
        out(" %s 的目录" % disp_path(comps))
        out("")
        now = time.strftime("%Y-%m-%d  %H:%M")
        nd = nf = 0
        sz = 0
        for k in sorted(node.keys()):
            v = node[k]
            if isinstance(v, dict):
                out("%s    <DIR>          %s" % (now, k))
                nd += 1
            else:
                b = len(str(v).encode("utf-8"))
                out("%s    %14d %s" % (now, b, k))
                nf += 1
                sz += b
        out("%16d 个文件 %13d 字节" % (nf, sz))
        out("%16d 个目录 %13d 可用字节" % (nd, 40 * 1024 * 1024 * 1024))

    def do_tree(node=None, prefix="", depth=0):
        if depth > 3:
            return
        for k in sorted(node.keys()):
            v = node[k]
            if isinstance(v, dict):
                out(prefix + "+---" + k)
                do_tree(v, prefix + "    ", depth + 1)
            else:
                out(prefix + "|   " + k)

    def truncate_cmd(s, limit=200):
        return s

    def run_line(line):
        parts = line.strip().split(None, 1)
        if not parts:
            return None
        cmd = parts[0].lower()
        arg = parts[1].strip() if len(parts) > 1 else ""
        app_open = {
            "notepad": "notepad", "notepad.exe": "notepad", "calc": "calc", "calc.exe": "calc",
            "mspaint": "paint", "mspaint.exe": "paint", "winmine": "minesweeper", "winmine.exe": "minesweeper",
            "explorer": "mycomputer", "explorer.exe": "mycomputer", "iexplore": "ie", "iexplore.exe": "ie",
            "wmplayer": "wmp", "wmplayer.exe": "wmp", "sol": "solitaire", "sol.exe": "solitaire",
            "control": "display", "sysdm.cpl": "sysprops", "desk.cpl": "display", "taskmgr": "sysprops",
        }
        if cmd == "cls":
            text.delete("1.0", "end")
            return "clear"
        if cmd == "exit":
            return "exit"
        if cmd == "help":
            out("有关某个命令的详细信息，请键入 HELP 命令名")
            out("CD             显示当前目录的名称或将其更改。")
            out("CLS            清除屏幕。")
            out("DATE           显示或设置日期。")
            out("DIR            显示目录中的文件和子目录列表。")
            out("ECHO           显示消息。")
            out("EXIT           退出 CMD.EXE 程序。")
            out("IPCONFIG       显示 IP 配置信息。")
            out("PING           测试到目标主机的连接。")
            out("START          启动程序或打开文档。")
            out("SYSTEMINFO     显示计算机的系统信息。")
            out("TASKLIST       显示当前正在运行的进程。")
            out("TIME           显示或设置系统时间。")
            out("TITLE          设置命令提示窗口的窗口标题。")
            out("TREE           以图形显示驱动器或路径的目录结构。")
            out("TYPE           显示文本文件的内容。")
            out("VER            显示 Windows 版本。")
            out("WHOAMI         显示当前用户名。")
            return None
        if cmd == "dir":
            do_dir(arg)
            return None
        if cmd == "cd" or cmd == "chdir":
            if not arg:
                out(disp_path(cwd))
                return None
            comps, node = resolve(arg)
            if comps is None:
                out("系统找不到指定的路径。")
            elif not isinstance(node, dict):
                out("目录名无效。")
            else:
                cwd[:] = comps
            return None
        if cmd == "echo":
            out(arg if arg else "ECHO 处于打开状态。")
            return None
        if cmd == "ver":
            out("")
            out("Microsoft Windows 7 [版本 6.1.7601]")
            out("")
            return None
        if cmd == "winver":
            app.msgbox("关于 Windows", "Microsoft (R) Windows\n版本 6.1 (Build 7601: Service Pack 1)\n"
                       "版权所有 (C) 2009 Microsoft Corporation。保留所有权利。\n\n此产品已授权给：\n  Administrator\n  00426-OEM-8992662-00173", "info")
            return None
        if cmd == "date":
            out("当前日期: %s" % time.strftime("%Y-%m-%d %A"))
            return None
        if cmd == "time":
            out("当前时间: %s" % time.strftime("%H:%M:%S.%f")[:11])
            return None
        if cmd == "whoami":
            out("danjie-pc\\administrator")
            return None
        if cmd == "hostname":
            out("DANJIE-PC")
            return None
        if cmd == "ipconfig":
            out("")
            out("Windows IP Configuration")
            out("")
            out("Ethernet adapter 本地连接:")
            out("")
            out("        Connection-specific DNS Suffix  . : localdomain")
            out("        IP Address. . . . . . . . . . . . : 192.168.1.101")
            out("        Subnet Mask . . . . . . . . . . . : 255.255.255.0")
            out("        Default Gateway . . . . . . . . . : 192.168.1.1")
            out("")
            return None
        if cmd == "ping":
            host = arg.split()[0] if arg else "127.0.0.1"
            out("")
            out("正在 Ping %s [192.168.1.1] 具有 32 字节的数据:" % host)
            for i in range(4):
                ms = random.randint(1, 24)
                out("来自 192.168.1.1 的回复: 字节=32 时间=%dms TTL=64" % ms)
            out("")
            out("192.168.1.1 的 Ping 统计信息:")
            out("    数据包: 已发送 = 4，已接收 = 4，丢失 = 0 (0%% 丢失)，")
            out("")
            return None
        if cmd == "type":
            if not arg:
                out("命令语法不正确。")
                return None
            comps, node = resolve(arg)
            if node is None:
                out("系统找不到指定的文件。")
            elif isinstance(node, dict):
                out("拒绝访问。")
            else:
                for ln in str(node).split("\n"):
                    out(ln)
            return None
        if cmd == "tree":
            out("文件夹 PATH 列表")
            out("卷序列号为 3C4F-1A2B")
            out(disp_path(cwd))
            nd = vfs
            for c in cwd:
                nd = nd[c]
            do_tree(nd)
            return None
        if cmd == "tasklist":
            out("")
            out("映像名称                       PID 会话名              会话#       内存使用")
            out("========================= ======== ================ =========== ============")
            procs = [("System Idle Process", 0, 28), ("System", 4, 236), ("smss.exe", 548, 388),
                     ("csrss.exe", 608, 4096), ("winlogon.exe", 632, 5248), ("services.exe", 676, 3320),
                     ("svchost.exe", 852, 4820), ("explorer.exe", 1236, 14320)]
            for i, w in enumerate(app.mgr.wins):
                procs.append(("%s.exe" % w.app_id[:14], 2000 + i * 4, 8000 + i * 1230))
            for name, pid, mem in procs:
                out("%-25s %6d Console                    0 %10s K" % (name, pid, "{:,}".format(mem)))
            out("")
            return None
        if cmd == "systeminfo":
            out("")
            out("主机名:           DANJIE-PC")
            out("OS 名称:          Microsoft Windows 7 Ultimate")
            out("OS 版本:          6.1.7601 Service Pack 1 Build 7601")
            out("OS 制造商:        Microsoft Corporation")
            out("系统制造商:       丹劫电脑")
            out("系统型号:         Python Virtual Machine")
            out("系统类型:         X86-based PC")
            out("处理器:           1 个处理器已安装。")
            out("                  [01]: x86 Family 15 Model 2 Stepping 9 GenuineIntel ~2400 Mhz")
            out("BIOS 版本:        tkinter BIOS 1.0")
            out("物理内存总量:     4096 MB")
            out("可用的物理内存:   %d MB" % random.randint(1800, 2600))
            out("")
            return None
        if cmd == "title":
            win.set_title((arg or "C:\\WINDOWS\\system32\\cmd.exe") + " - 命令提示符")
            return None
        if cmd == "start":
            if not arg:
                app.open_app("cmd")
                return None
            low = arg.lower()
            for k, v in app_open.items():
                if low == k or low.startswith(k + " "):
                    app.open_app(v)
                    return None
            out("系统找不到指定的文件。")
            return None
        if cmd == "shutdown":
            app.show_shutdown_dialog()
            return None
        if cmd == "color":
            out("")
            return None
        if cmd in ("mkdir", "md"):
            if not arg:
                out("命令语法不正确。")
                return None
            comps, node = resolve(arg)
            if comps is not None and isinstance(node, dict):
                out("当文件已存在时，无法创建该文件。")
                return None
            pp = list(cwd) + [x for x in arg.strip().strip('"').replace("/", "\\").split("\\") if x and x != "."]
            name = pp[-1]
            nd = vfs
            for c in pp[:-1]:
                hit = next((k for k in nd if k.lower() == c.lower() and isinstance(nd[k], dict)), None) if isinstance(nd, dict) else None
                if hit is None:
                    out("系统找不到指定的路径。")
                    return None
                nd = nd[hit]
            nd[name] = {}
            return None
        if cmd in ("del", "erase"):
            if not arg:
                out("命令语法不正确。")
                return None
            comps, node = resolve(arg)
            pp = list(cwd)
            nd = vfs
            leafs = [x for x in arg.strip().strip('"').replace("/", "\\").split("\\") if x]
            okd = False
            if comps is not None and not isinstance(node, dict):
                nd = vfs
                for c in comps[:-1]:
                    nd = nd[c]
                del nd[comps[-1]]
                app.log_event("文件系统", "CMD 删除文件 %s" % arg.strip())
                return None
            out("找不到 %s" % arg)
            return None
        if cmd in ("copy", "cp", "move", "mv", "ren", "rename"):
            ps = [x.strip().strip('"') for x in arg.split(None, 1)] if arg else []
            if len(ps) < 2:
                out("命令语法不正确。")
                return None
            c1, n1 = resolve(ps[0]); c2, n2 = resolve(ps[1])
            if c1 is None or n1 is None:
                out("系统找不到指定的文件。")
                return None
            nd = vfs
            for c in c1[:-1]:
                nd = nd[c]
            if cmd in ("ren", "rename"):
                nm = ps[1].strip('"')
                if isinstance(nd, dict) and c1[-1] in nd:
                    nd[nm] = nd.pop(c1[-1])
                return None
            if c2 is None or not isinstance(n2, dict):
                out("系统找不到指定的路径。")
                return None
            nm = c1[-1] if c1[-1] not in n2 else "副本 - " + c1[-1]
            n2[nm] = n1
            if cmd in ("move", "mv"):
                del nd[c1[-1]]
            return None
        if cmd == "findstr":
            ps = arg.split(None, 1)
            if len(ps) < 2:
                out("FINDSTR: 错误的命令行")
                return None
            kw = ps[0].strip('"')
            c1, n1 = resolve(ps[1].strip('"'))
            if n1 is None or isinstance(n1, dict):
                out("FINDSTR: 无法打开 %s" % ps[1])
                return None
            for ln in str(n1).split("\n"):
                if kw.lower() in ln.lower():
                    out(ln.strip())
            return None
        if cmd == "taskkill":
            low = arg.lower()
            pid = None
            if "/pid" in low:
                try:
                    pid = int(low.split("/pid", 1)[1].split()[0])
                except Exception:
                    pid = None
            im = None
            if "/im" in low:
                im = low.split("/im", 1)[1].split()[0].strip('"')
            killed = []
            for i, w in enumerate(list(app.mgr.wins)):
                if not w.alive:
                    continue
                if (pid and 2000 + i * 4 == pid) or (im and (w.app_id.lower() in im or im.startswith(w.app_id.lower()))):
                    try:
                        w.close(); killed.append(w.title)
                    except Exception:
                        pass
            if killed:
                out("成功: 已终止进程 %s" % ("、".join(killed)[:80]))
                app.log_event("进程", "taskkill 终止：%s" % "、".join(killed)[:120])
            else:
                out("错误: 没有找到进程 \"%s\"。" % (im or pid or arg))
            return None
        if cmd == "net":
            if arg.lower().startswith("user"):
                out("")
                out("用户帐户        Administrator            Administrator            Built-in account")
                out("                Guest                    Guest                    Built-in account")
                users = app.save.get("local_users") or []
                for u in users:
                    out("%-15s %-24s %s" % (u.get("name", "")[:15], u.get("desc", "本地帐户")[:24], "本地帐户"))
                out("命令成功完成。")
                return None
            out("这个命令的语法是:")
            out("NET USER [username [password | *] [options]] [/domain]")
            return None
        if cmd == "sc":
            if "query" in arg.lower():
                out("SERVICE_NAME: wuauserv")
                out("        TYPE               : 20  WIN32_SHARE_PROCESS")
                out("        STATE              : 4  RUNNING")
                out("SERVICE_NAME: Winmgmt")
                out("        STATE              : 4  RUNNING")
                out("SERVICE_NAME: Spooler")
                out("        STATE              : 1  STOPPED")
                return None
            out("[SC] 输入帮助: sc query | sc start | sc stop")
            return None
        if cmd == "reg":
            low = arg.lower()
            if low.startswith("query"):
                out("")
                out("HKEY_CURRENT_USER\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer")
                out("    Wallpaper    REG_SZ    %s" % app.desktop.wallpaper)
                out("    Volume       REG_DWORD    0x%x" % int(app.volume))
                return None
            out("REG 命令支持 query 查询模拟注册表。")
            return None
        if cmd == "set":
            if not arg:
                out("ALLUSERSPROFILE=C:\\ProgramData")
                out("COMPUTERNAME=DANJIE-PC")
                out("OS=Windows_NT")
                out("PROCESSOR_ARCHITECTURE=x86")
                out("USERNAME=Administrator")
                out("USERPROFILE=C:\\Users\\Administrator")
                return None
            if "=" in arg:
                out("")
                return None
            out("环境变量 %s 没有定义" % arg)
            return None
        if cmd == "shutdown":
            app.show_shutdown_dialog()
            return None
        if cmd == "systeminfo" or cmd == "ver":
            pass
        if cmd in app_open:
            app.open_app(app_open[cmd])
            return None
        out("'%s' 不是内部或外部命令，也不是可运行的程序" % parts[0])
        out("或批处理文件。")
        return None

    def set_prompt():
        text.insert("end", prompt_str())
        text.mark_set("pstart", "end-1c")
        text.mark_gravity("pstart", "left")
        text.see("end")

    def on_return(e):
        line = text.get("pstart", "end-1c")
        hist.append(line)
        hist_pos[0] = len(hist)
        text.insert("end", "\n")
        res = run_line(line)
        if res == "exit":
            win.close()
            return "break"
        if res == "clear":
            text.delete("1.0", "end")
        set_prompt()
        return "break"

    def on_key(e):
        if e.keysym == "BackSpace":
            if text.compare("insert", "<=", "pstart"):
                return "break"
        return None

    def on_up(e):
        if not hist:
            return "break"
        if hist_pos[0] > 0:
            hist_pos[0] -= 1
        text.delete("pstart", "end")
        text.insert("end", hist[hist_pos[0]])
        return "break"

    def on_down(e):
        if not hist:
            return "break"
        if hist_pos[0] < len(hist) - 1:
            hist_pos[0] += 1
            text.delete("pstart", "end")
            text.insert("end", hist[hist_pos[0]])
        elif hist_pos[0] == len(hist) - 1:
            hist_pos[0] = len(hist)
            text.delete("pstart", "end")
        return "break"

    text.bind("<Return>", on_return)
    text.bind("<Key>", on_key, add="+")
    text.bind("<Up>", on_up)
    text.bind("<Down>", on_down)

    out("Microsoft Windows 7 [版本 6.1.7601]")
    out("(C) 版权所有 1985-2001 Microsoft Corp.")
    out("")
    set_prompt()
    win.after(60, text.focus_set)


# ---------------------------------------------------------------- explorer
def build_explorer(win, opts):
    app = win.app
    vfs = app.vfs
    _v0 = opts.get("view", "mycomputer")
    st = dict(view=(_v0 if isinstance(_v0, dict) else dict(kind=_v0)), hist=[], hidx=-1, sel=None, hits=[], items=[])
    addr_var = tk.StringVar()

    def vfs_get(path):
        node = vfs
        for c in path:
            if not isinstance(node, dict):
                return None
            if c in node:
                node = node[c]
                continue
            hit = None
            for k in node:
                if k.lower() == c.lower():
                    hit = k
                    break
            if hit is None:
                return None
            node = node[hit]
        return node

    def view_display(view):
        k = view["kind"]
        if k == "mycomputer":
            return "我的电脑"
        if k == "drive":
            p = view["path"]
            if len(p) == 1:
                return "本地磁盘 (%s)" % p[0]
            return p[0] + "\\" + "\\".join(p[1:])
        return {"mydocs": "我的文档", "mypics": "我的图片", "mymusic": "我的音乐", "recycle": "回收站"}.get(k, k)

    def view_title(view):
        k = view["kind"]
        if k == "mycomputer":
            return "我的电脑"
        if k == "drive":
            p = view["path"]
            if len(p) == 1:
                return "本地磁盘 (%s)" % p[0]
            return p[-1]
        return {"mydocs": "我的文档", "mypics": "我的图片", "mymusic": "我的音乐", "recycle": "回收站"}.get(k, k)

    def view_items(view):
        k = view["kind"]
        items = []
        if k == "mycomputer":
            items = [
                dict(type="header", label="在这台计算机上存储的文件"),
                dict(type="item", label="共享文档", icon="folder", detail="共享文档",
                     open_view=dict(kind="drive", path=["C:", "Documents and Settings", "All Users", "共享文档"])),
                dict(type="item", label="Administrator 的文档", icon="docs", detail="Administrator 的文档",
                     open_view=dict(kind="mydocs")),
                dict(type="item", label="我的文档", icon="docs", detail="我的文档", open_view=dict(kind="mydocs")),
                dict(type="header", label="硬盘"),
                dict(type="item", label="本地磁盘 (C:)", icon="hd",
                     detail="本地磁盘\n文件系统: NTFS\n可用空间: 38.2 GB\n总大小: 40.0 GB", open_view=dict(kind="drive", path=["C:"])),
                dict(type="item", label="本地磁盘 (D:)", icon="hd",
                     detail="本地磁盘\n文件系统: FAT32\n可用空间: 19.9 GB\n总大小: 20.0 GB", open_view=dict(kind="drive", path=["D:"])),
                dict(type="header", label="有可移动存储的设备"),
                dict(type="item", label="3.5 软盘 (A:)", icon="floppy", detail="3.5 英寸软盘",
                     action=lambda: app.msgbox("3.5 软盘 (A:)", "请将磁盘插入驱动器 A:。", "error")),
                dict(type="item", label="CD 驱动器 (E:)", icon="cd", detail="CD 驱动器",
                     action=lambda: app.msgbox("CD 驱动器 (E:)", "请将磁盘插入驱动器 E:。", "error")),
            ]
        elif k == "drive":
            node = vfs_get(view["path"])
            if isinstance(node, dict):
                for key in sorted(node.keys(), key=lambda s: (not isinstance(node[s], dict), s.lower())):
                    v = node[key]
                    if isinstance(v, dict):
                        items.append(dict(type="item", label=key, icon="folder", detail="文件夹",
                                          open_view=dict(kind="drive", path=view["path"] + [key])))
                    else:
                        items.append(dict(type="item", label=key, icon="txt", detail="文本文档  %d 字节" % len(str(v).encode("utf-8")),
                                          action=lambda kk=key, vv=v: app.open_app("notepad", text=vv, name=kk)))
            try:
                cur = [str(x).lower() for x in view["path"]]
                for f in app.dl_files:
                    if [str(x).lower() for x in (f.get("path") or [])] == cur:
                        fsz = int(f.get("size") or 0)
                        items.append(dict(type="item", label=f["name"], icon="dl",
                                          detail="%s  %.2f MB" % (f["name"], fsz / 1048576.0),
                                          dl=f, action=lambda ff=f: app.open_dl_file(ff)))
            except Exception:
                pass
            if not items:
                items = [dict(type="empty", label="此文件夹为空。")]
        elif k == "mydocs":
            try:
                for n in sorted(os.listdir(app.doc_dir())):
                    p = os.path.join(app.doc_dir(), n)
                    if os.path.isfile(p):
                        items.append(dict(type="item", label=n, icon="txt", detail=p, fs=p,
                                          action=lambda pp=p: app.open_app("notepad", path=pp)))
            except Exception:
                pass
        elif k == "mypics":
            try:
                for n in sorted(os.listdir(app.pics_dir())):
                    p = os.path.join(app.pics_dir(), n)
                    if os.path.isfile(p):
                        items.append(dict(type="item", label=n, icon="pics", detail=p, fs=p,
                                          action=lambda pp=p: app.open_app("imageviewer", path=pp, force_new=True)))
            except Exception:
                pass
        elif k == "mymusic":
            try:
                for n in sorted(os.listdir(app.music_dir())):
                    p = os.path.join(app.music_dir(), n)
                    if os.path.isfile(p):
                        items.append(dict(type="item", label=n, icon="media", detail=p + "\n双击用 Windows Media Player 播放", fs=p,
                                          action=lambda pp=p: app.open_app("wmp", path=pp, force_new=True)))
            except Exception:
                pass
        elif k == "recycle":
            for n in app.recycle_bin:
                if isinstance(n, dict):
                    items.append(dict(type="item", label=n.get("name", "文件"), icon="txt", rb=n,
                                      detail="原位置：%s\n删除时间：%s" % (n.get("path", ""), n.get("time", ""))))
                else:
                    items.append(dict(type="item", label=str(n), icon="txt", rb=n, detail="已删除的文件（模拟，无原始路径）"))
        if not items:
            items = [dict(type="empty", label="此文件夹为空。")]
        return items

    # ---- UI
    tb = tk.Canvas(win.content, height=40, bg="#ECE9D8", highlightthickness=0, bd=0)
    abar = tk.Frame(win.content, bg="#ECE9D8")
    tk.Label(abar, text="地址(D)", bg="#ECE9D8", font=F(9)).pack(side="left", padx=(8, 4))
    addr_entry = tk.Entry(abar, textvariable=addr_var, font=F(9), bg="#FFFFFF", relief="flat",
                          highlightthickness=1, highlightbackground="#7F9DB9", highlightcolor="#316AC5")
    addr_entry.pack(side="left", fill="x", expand=True, ipady=2)
    go_btn = XPButton(abar, "转到", command=lambda: on_go(), width=52, height=21)
    go_btn.pack(side="left", padx=(4, 8))

    status = tk.Frame(win.content, bg="#ECE9D8", height=22)
    stat_lbl = tk.Label(status, text="就绪", bg="#ECE9D8", fg="#333333", font=F(8), anchor="w")
    stat_lbl.pack(side="left", padx=8, pady=2)

    main = tk.Frame(win.content, bg="#ECE9D8")
    panel = TaskPanel(main, width=188)
    panel.app = app
    right = tk.Frame(main, bg="#FFFFFF", highlightbackground="#7F9DB9", highlightthickness=1)
    lc = tk.Canvas(right, bg="#FFFFFF", highlightthickness=0, bd=0)
    lc.pack(fill="both", expand=True)

    MenuBar(win.content, win, [
        ("文件(F)", [dict(label="关闭", cmd=win.close)]),
        ("编辑(E)", [dict(label="复制", shortcut="Ctrl+C", cmd=lambda: do_copy(False)),
                     dict(label="剪切", shortcut="Ctrl+X", cmd=lambda: do_copy(True)),
                     dict(label="粘贴", shortcut="Ctrl+V", cmd=lambda: do_paste()),
                     dict(sep=True),
                     dict(label="删除", shortcut="Delete", cmd=lambda: do_delete()),
                     dict(label="重命名", shortcut="F2", cmd=lambda: do_rename())]),
        ("查看(V)", [dict(label="刷新", shortcut="F5", cmd=lambda: navigate(st["view"], push=False)),
                     dict(label="大图标", checked=True, cmd=lambda: None), dict(label="列表", cmd=lambda: None)]),
        ("收藏(A)", [dict(label="我的文档", icon="docs", cmd=lambda: navigate(dict(kind="mydocs"))),
                     dict(label="我的电脑", icon="computer", cmd=lambda: navigate(dict(kind="mycomputer")))]),
        ("帮助(H)", [dict(label="关于 Windows", cmd=lambda: app.open_app("sysprops"))]),
    ])
    tb.pack(side="top", fill="x")
    abar.pack(side="top", fill="x", pady=(0, 3))
    status.pack(side="bottom", fill="x")
    main.pack(side="top", fill="both", expand=True)
    panel.pack(side="left", fill="y")
    right.pack(side="left", fill="both", expand=True, padx=(0, 4), pady=(0, 4))

    TB_HITS = []

    def draw_toolbar():
        c = tb
        c.delete("all")
        W = max(600, win.w)
        c.create_line(0, 38, W, 38, fill="#C5C2B8")
        items = [("back", "后退", "◀", "#3FA83A"), ("forward", "前进", "▶", "#3FA83A"),
                 ("up", "向上", "▲", "#E8A020"), ("search", "搜索", "🔍", "#3C7FE0"),
                 ("folders", "文件夹", "▤", "#E8A020"), ("views", "视图", "▦", "#3C7FE0")]
        TB_HITS.clear()
        x = 10
        for key, label, glyph, col in items:
            if key == "search":
                x += 8
                c.create_line(x - 4, 5, x - 4, 34, fill="#C5C2B8")
            if glyph in ("🔍", "▤", "▦"):
                if key == "search":
                    draw_icon(c, x + 6, 4, 22, "search")
                elif key == "folders":
                    draw_icon(c, x + 6, 4, 22, "folder")
                else:
                    c.create_rectangle(x + 6, 6, x + 28, 24, outline="#3C7FE0", width=2)
                    c.create_line(x + 6, 12, x + 28, 12, fill="#3C7FE0")
                    c.create_line(x + 17, 6, x + 17, 24, fill="#3C7FE0")
            else:
                c.create_oval(x + 6, 4, x + 24, 22, fill=col, outline=lerp(col, "#000000", 0.35))
                c.create_text(x + 15, 13, text=glyph, fill="#FFFFFF", font=("DejaVu Sans", 8, "bold"))
            c.create_text(x + 16, 31, text=label, fill="#000000", font=F(8))
            TB_HITS.append((x + 2, 2, x + 44, 38, key))
            x += 52
        # update enabled state hint via color not needed

    def on_tb_click(e):
        for x0, y0, x1, y1, key in TB_HITS:
            if x0 <= e.x <= x1 and y0 <= e.y <= y1:
                if key == "back":
                    if st["hidx"] > 0:
                        st["hidx"] -= 1
                        navigate(st["hist"][st["hidx"]], push=False)
                elif key == "forward":
                    if st["hidx"] < len(st["hist"]) - 1:
                        st["hidx"] += 1
                        navigate(st["hist"][st["hidx"]], push=False)
                elif key == "up":
                    go_up()
                elif key == "search":
                    app.msgbox("搜索", "搜索助理：在此版本中请输入地址栏路径，例如 C:\\WINDOWS。", "info")
                return

    tb.bind("<Button-1>", on_tb_click)

    def go_up():
        v = st["view"]
        if v["kind"] == "drive" and len(v["path"]) > 1:
            navigate(dict(kind="drive", path=v["path"][:-1]))
        elif v["kind"] in ("mydocs", "mypics", "mymusic", "recycle"):
            navigate(dict(kind="mycomputer"))

    def on_go():
        t = addr_var.get().strip()
        if not t:
            return
        if t in ("我的电脑", "我的文档", "我的图片", "我的音乐", "回收站"):
            navigate(dict(kind={"我的电脑": "mycomputer", "我的文档": "mydocs", "我的图片": "mypics",
                                "我的音乐": "mymusic", "回收站": "recycle"}[t]))
            return
        if len(t) >= 2 and t[1] == ":":
            comps = [t[0].upper() + ":"] + [x for x in t[2:].split("\\") if x]
            node = vfs_get(comps)
            if isinstance(node, dict):
                navigate(dict(kind="drive", path=comps))
                return
        app.msgbox("我的电脑", "Windows 找不到“%s”。\n请检查拼写并重试。" % t, "error")

    addr_entry.bind("<Return>", lambda e: on_go())

    def draw_list():
        lc.update_idletasks()
        W = lc.winfo_width()
        if W < 50:
            W = 520
        lc.delete("all")
        st["hits"] = []
        x = 14
        y = 10
        CELLW = 92
        ROWH = 86
        items = st["items"]
        in_row = False
        for it in items:
            if it["type"] == "header":
                if in_row:
                    y += ROWH
                    x = 14
                    in_row = False
                lc.create_text(14, y + 4, text=it["label"], anchor="nw", fill="#1A4DB0", font=F(9, True))
                y += 26
                continue
            if it["type"] == "empty":
                lc.create_text(20, y + 6, text=it["label"], anchor="nw", fill="#666666", font=F(9))
                y += 22
                continue
            if x + CELLW > W:
                x = 14
                y += ROWH
            sel = st["sel"] is it
            if sel:
                lc.create_rectangle(x + 2, y - 2, x + CELLW - 2, y + 74, fill="#316AC5", outline="")
            draw_icon(lc, x + (CELLW - 44) // 2, y, 44, it["icon"])
            f = F(9)
            txt = wrap_label(it["label"], f, CELLW - 6, 2)
            lc.create_text(x + CELLW / 2, y + 48, text=txt, anchor="n", justify="center",
                           fill="#FFFFFF" if sel else "#000000", font=f)
            st["hits"].append((x, y - 2, x + CELLW, y + 74, it))
            x += CELLW
            in_row = True
        n_show = sum(1 for it in items if it["type"] == "item")
        stat_lbl.configure(text="%d 个对象" % n_show if st["sel"] is None else (st["sel"].get("detail") or st["sel"]["label"]))

    def hit_item(x, y):
        for x0, y0, x1, y1, it in reversed(st["hits"]):
            if x0 <= x <= x1 and y0 <= y <= y1:
                return it
        return None

    def open_item(it):
        if it.get("open_view"):
            navigate(it["open_view"])
        elif it.get("action"):
            it["action"]()

    def on_lc_click(e):
        try:
            lc.focus_set()
        except Exception:
            pass
        it = hit_item(e.x, e.y)
        if it is not st["sel"]:
            st["sel"] = it
            draw_list()

    def on_lc_dbl(e):
        it = hit_item(e.x, e.y)
        if it:
            st["sel"] = it
            open_item(it)

    def on_lc_motion(e):
        it = hit_item(e.x, e.y)
        lc.configure(cursor="hand2" if it else "")

    def on_lc_right(e):
        it = hit_item(e.x, e.y)
        rx = e.x_root - app.root.winfo_rootx()
        ry = e.y_root - app.root.winfo_rooty()
        if it:
            st["sel"] = it
            draw_list()
            its = []
            if it.get("open_view") or it.get("action"):
                its.append(dict(label="打开", cmd=lambda: open_item(it)))
            ff = it.get("dl")
            if ff is not None:
                if its:
                    its.append(dict(sep=True))
                its.append(dict(label="在模拟系统内运行", icon="dl", cmd=lambda: app.open_dl_file(ff)))

                def del_dl():
                    try:
                        app.dl_files.remove(ff)
                    except Exception:
                        pass
                    app.persist(force=True)
                    st["sel"] = None
                    navigate(st["view"], push=False)

                its.append(dict(label="删除", cmd=del_dl))
            if it.get("fs"):
                if its:
                    its.append(dict(sep=True))
                its.append(dict(label="复制", cmd=lambda: do_copy(False)))
                its.append(dict(label="剪切", cmd=lambda: do_copy(True)))
                its.append(dict(label="重命名", cmd=lambda: do_rename()))
                its.append(dict(label="删除", cmd=lambda: do_delete()))
                if os.path.isfile(it["fs"]) and it["fs"].lower().endswith(".zip"):
                    its.append(dict(label="解压到当前文件夹", cmd=lambda: extract_zip(it["fs"])))
            if its:
                its.append(dict(sep=True))
            if it.get("fs"):
                its.append(dict(label="属性", cmd=lambda: show_props(it["fs"])))
                its.append(dict(label="打开方式", sub=[dict(label="记事本", icon="notepad", cmd=lambda: app.open_app("notepad", path=it["fs"])),
                    dict(label="图片查看器", icon="photoviewer", cmd=lambda: app.open_app("imageviewer", path=it["fs"], force_new=True)),
                    dict(label="Windows Media Player", icon="wmp", cmd=lambda: app.open_app("wmp", path=it["fs"], force_new=True))]))
            else:
                its.append(dict(label="属性", cmd=lambda: app.msgbox(it["label"] + " 属性", it.get("detail") or it["label"], "info")))
            app.show_menu(its, rx, ry)
        else:
            st["sel"] = None
            draw_list()
            its0 = [
                dict(label="刷新", cmd=lambda: navigate(st["view"], push=False)),
                dict(label="查看", sub=[dict(label="大图标", checked=True, cmd=lambda: None)]),
            ]
            if st.get("view", {}).get("kind") in ("mydocs", "mypics", "mymusic"):
                its0.append(dict(label="粘贴", cmd=lambda: do_paste()))
                its0.append(dict(label="新建文本文档", cmd=lambda: do_new_txt()))
            its0 += [
                dict(sep=True),
                dict(label="属性", icon="display", cmd=lambda: app.open_app("display")),
            ]
            app.show_menu(its0, rx, ry)

    lc.bind("<Button-1>", on_lc_click)
    lc.bind("<Double-Button-1>", on_lc_dbl)
    lc.bind("<Button-3>", on_lc_right)
    lc.bind("<Motion>", on_lc_motion)
    lc.bind("<Configure>", lambda e: draw_list())

    def real_dir(view=None):
        v = view or st.get("view") or {}
        k = v.get("kind")
        try:
            if k == "mydocs":
                return app.doc_dir()
            if k == "mypics":
                return app.pics_dir()
            if k == "mymusic":
                return app.music_dir()
        except Exception:
            return ""
        return ""

    def _exp_refresh():
        st["sel"] = None
        draw_list()

    def do_copy(cut=False):
        it = st.get("sel")
        pth = (it or {}).get("fs")
        if not pth or not os.path.exists(pth):
            stat_lbl.configure(text="请先选中一个文件")
            return
        app._w7_clip = dict(mode="cut" if cut else "copy", path=pth)
        stat_lbl.configure(text=("已剪切：" if cut else "已复制：") + os.path.basename(pth))

    def do_paste(target=None):
        clip = getattr(app, "_w7_clip", None)
        d = target or real_dir()
        if not d or not os.path.isdir(d):
            stat_lbl.configure(text="当前文件夹不支持粘贴")
            return
        if not clip or not os.path.isfile(clip.get("path", "")):
            stat_lbl.configure(text="剪贴板中没有文件")
            return
        src = clip["path"]
        name = os.path.basename(src)
        dst = os.path.join(d, name)
        mode = clip.get("mode", "copy")

        def do_it():
            try:
                stat_lbl.configure(text="正在%s：%s ..." % ("移动" if mode == "cut" else "复制", name))
                app.root.update_idletasks()
                if mode == "cut":
                    shutil.move(src, dst)
                    app._w7_clip = None
                else:
                    with open(src, "rb") as fi, open(dst, "wb") as fo:
                        while True:
                            blk = fi.read(4 * 1024 * 1024)
                            if not blk:
                                break
                            fo.write(blk)
                    try:
                        shutil.copystat(src, dst)
                    except Exception:
                        pass
                stat_lbl.configure(text="%s完成：%s（%s）" % ("移动" if mode == "cut" else "复制", name, _fmt_size(os.path.getsize(dst))))
                _exp_refresh()
            except Exception as exc:
                app.msgbox("文件操作失败", str(exc), "error")

        if os.path.abspath(src) == os.path.abspath(dst) or os.path.exists(dst):
            if os.path.abspath(src) == os.path.abspath(dst):
                stem, ext = os.path.splitext(name)
                dst = os.path.join(d, stem + " - 副本" + ext)
                n = 2
                while os.path.exists(dst):
                    dst = os.path.join(d, "%s - 副本 (%d)%s" % (stem, n, ext))
                    n += 1
            else:
                app.msgbox("确认替换", "目标文件夹已存在同名文件：\n%s\n\n是否替换？" % name, "warn",
                           buttons=[("替换", "over", True), ("跳过", "skip", False)],
                           on_result=lambda r: do_it() if r == "over" else stat_lbl.configure(text="已跳过：" + name))
                return
        do_it()

    def do_delete():
        it = st.get("sel")
        pth = (it or {}).get("fs")
        if not pth or not os.path.isfile(pth):
            stat_lbl.configure(text="请先选中一个文件")
            return
        nm = os.path.basename(pth)

        def real(_=None):
            try:
                _rbd = os.path.join(winxp_data_dir(), "Win7_Sim", "$Recycle.Bin")
                os.makedirs(_rbd, exist_ok=True)
                _dst = os.path.join(_rbd, "%d_%s" % (int(time.time() * 1000), nm))
                shutil.move(pth, _dst)
                app.recycle_bin.append(dict(name=nm, path=pth, store=_dst, time=time.strftime("%Y-%m-%d %H:%M:%S")))
                stat_lbl.configure(text="已删除（移入回收站）：" + nm)
                play_sound("recycle")
                _exp_refresh()
            except Exception as exc:
                app.msgbox("删除失败", str(exc), "error")
        app.msgbox("删除文件", "确定要把 %s 移入回收站吗？" % nm, "warn",
                   buttons=[("删除", True, True), ("取消", False, False)],
                   on_result=lambda r: real() if r else None)

    def show_props(pth):
        try:
            stt = os.stat(pth)
            fsz = stt.st_size
            mt = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(stt.st_mtime))
            ro = "只读" if not (stt.st_mode & 0o200) else "可读写"
        except Exception:
            fsz, mt, ro = 0, "", ""
        d = tk.Toplevel(win)
        d.title(os.path.basename(pth) + " 属性")
        d.geometry("420x300")
        d.configure(bg="#ECE9D8")
        try:
            d.transient(app.root)
            d.grab_set()
        except Exception:
            pass
        tk.Label(d, text=os.path.basename(pth), bg="#ECE9D8", fg="#123A68", font=F(10, True), anchor="w").pack(fill="x", padx=12, pady=(10, 4))
        info = "类型：%s\n位置：%s\n大小：%s（%d 字节）\n修改时间：%s\n属性：%s\n" % (
            os.path.splitext(pth)[1].lower() or "文件", os.path.dirname(pth), _fmt_size(fsz), fsz, mt, ro)
        tk.Label(d, text=info, bg="#FFFFFF", fg="#222222", font=F(9), justify="left", anchor="nw", relief="solid", bd=1).pack(fill="both", expand=True, padx=12, pady=6)
        rv = tk.BooleanVar(value=not (os.stat(pth).st_mode & 0o200) if os.path.exists(pth) else False)
        tk.Checkbutton(d, text="只读(R)", variable=rv, bg="#ECE9D8", font=F(9)).pack(anchor="w", padx=12)

        def ok():
            try:
                if os.path.exists(pth):
                    os.chmod(pth, 0o444 if rv.get() else 0o644)
            except Exception:
                pass
            d.destroy()
        bf = tk.Frame(d, bg="#ECE9D8")
        bf.pack(fill="x", padx=12, pady=10)
        XPButton(bf, "确定", command=ok, width=76, height=24).pack(side="right")
        XPButton(bf, "取消", command=d.destroy, width=76, height=24).pack(side="right", padx=6)

    def _ask_text(title, prompt, initial=""):
        d = tk.Toplevel(win)
        d.title(title)
        d.geometry("380x150")
        d.configure(bg="#ECE9D8")
        try:
            d.transient(app.root)
            d.grab_set()
        except Exception:
            pass
        tk.Label(d, text=prompt, bg="#ECE9D8", font=F(9), anchor="w").pack(fill="x", padx=12, pady=(14, 4))
        vv = tk.StringVar(value=initial)
        ee = tk.Entry(d, textvariable=vv, font=F(9))
        ee.pack(fill="x", padx=12)
        out = [None]

        def ok():
            out[0] = vv.get().strip()
            d.destroy()
        bf = tk.Frame(d, bg="#ECE9D8")
        bf.pack(fill="x", padx=12, pady=12)
        XPButton(bf, "确定", command=ok, width=76, height=24).pack(side="right")
        XPButton(bf, "取消", command=d.destroy, width=76, height=24).pack(side="right", padx=6)
        ee.bind("<Return>", lambda e: ok())
        ee.focus_set()
        ee.selection_range(0, "end")
        d.wait_window()
        return out[0]

    def do_rename():
        it = st.get("sel")
        pth = (it or {}).get("fs")
        if not pth or not os.path.isfile(pth):
            stat_lbl.configure(text="请先选中一个文件")
            return
        old = os.path.basename(pth)
        stem, ext = os.path.splitext(old)
        nv = _ask_text("重命名", "新文件名：", old)
        if not nv or nv == old:
            return
        if any(ch in nv for ch in '\\/:*?"<>|'):
            app.msgbox("重命名", "文件名不能包含 \\ / : * ? \" < > |", "error")
            return
        if not os.path.splitext(nv)[1] and ext:
            nv += ext
        dst = os.path.join(os.path.dirname(pth), nv)
        if os.path.exists(dst):
            app.msgbox("重命名", "已存在同名文件：" + nv, "error")
            return
        try:
            os.rename(pth, dst)
            stat_lbl.configure(text="已重命名：" + nv)
            _exp_refresh()
        except Exception as exc:
            app.msgbox("重命名失败", str(exc), "error")

    def do_new_txt():
        d = real_dir()
        if not d:
            return
        name = _ask_text("新建文本文档", "文件名：", "新建文本文档.txt")
        if not name:
            return
        if not name.lower().endswith(".txt"):
            name += ".txt"
        pth = os.path.join(d, name)
        if os.path.exists(pth):
            app.msgbox("新建", "已存在同名文件", "error")
            return
        with open(pth, "w", encoding="utf-8") as fh:
            fh.write("")
        _exp_refresh()

    def extract_zip(zpath):
        d = os.path.dirname(zpath)
        base = os.path.splitext(os.path.basename(zpath))[0] or "解压文件"
        target = os.path.join(d, base)
        n = 2
        while os.path.exists(target):
            target = os.path.join(d, "%s (%d)" % (base, n))
            n += 1
        try:
            import zipfile
            stat_lbl.configure(text="正在解压 %s ..." % os.path.basename(zpath))
            app.root.update_idletasks()
            cnt = 0
            total = 0
            os.makedirs(target, exist_ok=True)
            with zipfile.ZipFile(zpath) as z:
                for info in z.infolist():
                    if info.is_dir():
                        continue
                    nm = info.filename.replace("\\", "/")
                    parts = [q for q in nm.split("/") if q not in ("", ".")]
                    if not parts or any(q == ".." for q in parts) or os.path.isabs(nm) or ":" in parts[0]:
                        continue
                    total += int(info.file_size or 0)
                    if cnt >= 500 or total > 200 * 1024 * 1024:
                        raise RuntimeError("压缩包过大或文件过多，已中止")
                    dst = os.path.join(target, *parts)
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    with z.open(info) as fi, open(dst, "wb") as fo:
                        shutil.copyfileobj(fi, fo, 1024 * 1024)
                    cnt += 1
            stat_lbl.configure(text="解压完成：%d 个文件 → %s" % (cnt, os.path.basename(target)))
            _exp_refresh()
        except Exception as exc:
            app.msgbox("解压失败", str(exc), "error")

    lc.bind("<Control-c>", lambda e: do_copy(False))
    lc.bind("<Control-x>", lambda e: do_copy(True))
    lc.bind("<Control-v>", lambda e: do_paste())
    lc.bind("<F2>", lambda e: do_rename())
    lc.bind("<F5>", lambda e: navigate(st["view"], push=False))

    def update_panel():
        v = st["view"]
        k = v["kind"]
        if k == "mycomputer":
            panel.set_sections([
                ("系统任务", "sys", [("查看系统信息", lambda: app.open_app("sysprops")),
                                    ("添加或删除程序", lambda: app.msgbox("添加或删除程序", "当前安装的程序：\n· Windows 7 Ultimate\n· Internet Explorer 8\n· Windows Media Player 12\n· 扫雷 / 纸牌 / 2048 / 俄罗斯方块\n· 写字板 / 表格 / 演示 / 应用中心 / 系统备份与还原", "info")),
                                    ("更改一个设置", lambda: app.open_app("display"))]),
                ("其它位置", "sys", [("我的文档", lambda: navigate(dict(kind="mydocs"))),
                                    ("我的图片", lambda: navigate(dict(kind="mypics"))),
                                    ("我的音乐", lambda: navigate(dict(kind="mymusic")))]),
                ("详细信息", "sys", [("我的电脑", None), ("系统文件夹", None)]),
            ])
        elif k == "recycle":
            panel.set_sections([
                ("回收站任务", "sys", [("清空回收站", empty_recycle),
                                    ("还原所选项目", lambda: restore_selected()),
                                    ("还原所有项目", lambda: restore_recycle())]),
                ("其它位置", "sys", [("我的电脑", lambda: navigate(dict(kind="mycomputer")))]),
            ])
        else:
            panel.set_sections([
                ("文件和文件夹任务", "file", [("创建一个新文件夹", lambda: None),
                                          ("发布此文件夹", lambda: None),
                                          ("共享此文件夹", lambda: None)]),
                ("其它位置", "sys", [("我的文档", lambda: navigate(dict(kind="mydocs"))),
                                    ("我的电脑", lambda: navigate(dict(kind="mycomputer"))),
                                    ("我的图片", lambda: navigate(dict(kind="mypics")))]),
                ("详细信息", "sys", [(view_title(v), None)]),
            ])

    def empty_recycle():
        if not app.recycle_bin:
            app.msgbox("回收站", "回收站已经是空的。", "info")
            return
        def _do(r=None):
            if not r:
                return
            for n in app.recycle_bin:
                if isinstance(n, dict):
                    for _kp in (n.get("store"), n.get("path")):
                        try:
                            if _kp and os.path.isfile(_kp) and "$Recycle.Bin" in _kp:
                                os.remove(_kp)
                        except Exception:
                            pass
            app.recycle_bin = []
            st["sel"] = None
            navigate(st["view"], push=False)
            play_sound("recycle")
            app.desktop.reload_icons()
        app.msgbox("删除多个文件", "确实要永久删除这 %d 项吗？" % len(app.recycle_bin), "warn",
                   buttons=[("是", True, True), ("否", False, False)], on_result=_do)

    def _rb_restore(item):
        if isinstance(item, dict) and item.get("path"):
            src = item.get("store") or item["path"]
            if os.path.exists(item["path"]):
                return False, "原位置已存在同名文件"
            if not os.path.exists(src):
                return None, "回收站中找不到原文件内容"
            try:
                os.makedirs(os.path.dirname(item["path"]), exist_ok=True)
                shutil.move(src, item["path"])
                return True, item.get("name", "")
            except Exception as exc:
                return False, str(exc)
        return None, "该项没有可恢复的原始路径"

    def restore_selected():
        it = st.get("sel")
        if not it or "rb" not in it:
            app.msgbox("回收站", "请先在回收站中选中要还原的项目。", "info")
            return
        rb = it.get("rb")
        ok, msg = _rb_restore(rb)
        if ok is None:
            app.msgbox("还原", msg, "warn")
            return
        if not ok:
            app.msgbox("还原失败", msg, "error")
            return
        try:
            app.recycle_bin.remove(rb)
        except Exception:
            pass
        st["sel"] = None
        navigate(st["view"], push=False)
        app.desktop.reload_icons()
        play_sound("restore")

    def restore_recycle():
        okn = 0
        for rb in list(app.recycle_bin):
            ok, _m = _rb_restore(rb)
            if ok:
                try:
                    app.recycle_bin.remove(rb)
                except Exception:
                    pass
                okn += 1
        st["sel"] = None
        navigate(st["view"], push=False)
        app.desktop.reload_icons()
        if okn == 0:
            app.msgbox("回收站", "没有可自动还原的项目（仅记录文件名的旧条目无法自动还原）。", "info")

    def navigate(view, push=True):
        if push:
            st["hist"] = st["hist"][:st["hidx"] + 1]
            st["hist"].append(view)
            st["hidx"] = len(st["hist"]) - 1
        st["view"] = view
        st["sel"] = None
        win.set_title(view_title(view))
        addr_var.set(view_display(view))
        st["items"] = view_items(view)
        update_panel()
        draw_list()

    navigate(st["view"], push=True)


# ---------------------------------------------------------------- internet explorer
IE_SEARCH_URL = "https://cn.bing.com/search?q="
IE_SEARCH_ENGINES = (
    ("bing", "\u5fc5\u5e94", "https://cn.bing.com/search?q="),
    ("baidu", "\u767e\u5ea6", "https://www.baidu.com/s?wd="),
    ("google", "\u8c37\u6b4c", "https://www.google.com/search?q="),
    ("sogou", "\u641c\u72d7", "https://www.sogou.com/web?query="),
    ("so", "360\u641c\u7d22", "https://www.so.com/s?q="),
)
IE_SEARCH_MAP = {k: (label, url) for k, label, url in IE_SEARCH_ENGINES}
IE_SEARCH_ALIASES = {"bing": "bing", "\u5fc5\u5e94": "bing", "baidu": "baidu", "bd": "baidu", "\u767e\u5ea6": "baidu",
                     "google": "google", "g": "google", "gg": "google", "\u8c37\u6b4c": "google",
                     "sogou": "sogou", "sg": "sogou", "\u641c\u72d7": "sogou", "so": "so", "360": "so", "\u641c\u7d22": "so"}
IE_UA = ("Mozilla/5.0 (Windows NT 6.1; WOW64) AppleWebKit/537.36 (KHTML, like Gecko) "
         "Chrome/120.0.0.0 Safari/537.36")
_IE_SKIP = {"script", "style", "noscript", "svg", "template", "iframe", "object", "canvas", "select",
            "option", "textarea", "button", "audio", "video", "map", "math"}
_IE_BLOCK = {"p", "div", "section", "article", "main", "header", "footer", "aside", "nav", "figure",
             "figcaption", "table", "thead", "tbody", "tfoot", "tr", "dl", "dt", "dd", "form",
             "fieldset", "center", "address", "caption", "details", "summary"}
_IE_INLINE = {"b": "b", "strong": "b", "i": "i", "em": "i", "cite": "i", "var": "i", "u": "", "s": "",
              "strike": "", "code": "c", "kbd": "c", "samp": "c", "tt": "c", "small": "", "big": "",
              "sub": "", "sup": "", "span": "", "font": "", "label": "", "abbr": "", "q": "", "mark": "b",
              "ins": "", "del": "", "time": "", "bdi": "", "bdo": ""}
_IE_H = ("h1", "h2", "h3", "h4", "h5", "h6")


def ie_search_engine_get():
    try:
        v = str(load_save().get("ie_search_engine") or "bing")
        if v in IE_SEARCH_MAP:
            return v
    except Exception:
        pass
    return "bing"


def ie_norm_url(text, engine=None):
    t = (text or "").strip()
    if not t:
        return ""
    low = t.lower()
    if low.startswith(("http://", "https://", "ftp://", "file://", "about:")):
        return t
    host = t.split("/")[0]
    if low.startswith("www.") or ("." in host and " " not in host and not host.startswith(".") and not host.endswith(".")):
        return "http://" + t
    ek = engine if engine in IE_SEARCH_MAP else ie_search_engine_get()
    return IE_SEARCH_MAP[ek][1] + urllib.parse.quote_plus(t)


def ie_decompress(data, enc):
    enc = (enc or "").lower()
    if not data:
        return data
    if "gzip" in enc:
        try:
            return gzip.GzipFile(fileobj=io.BytesIO(data)).read(4 * 1024 * 1024)
        except Exception:
            return data
    if "deflate" in enc:
        try:
            return zlib_decompress(data)
        except Exception:
            return data
    return data


_QT_PY = [False]


def _py_has_qtweb(exe):
    try:
        if os.path.normcase(os.path.abspath(exe)) == os.path.normcase(os.path.abspath(sys.executable)):
            import importlib.util
            return bool(importlib.util.find_spec("PyQt6.QtWebEngineWidgets")) and bool(importlib.util.find_spec("PyQt6.QtWebEngineCore"))
        code = "import importlib.util as u,sys;sys.stdout.write('1' if u.find_spec('PyQt6.QtWebEngineWidgets') and u.find_spec('PyQt6.QtWebEngineCore') else '0')"
        kw = {}
        if sys.platform.startswith("win"):
            kw["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        r = subprocess.run([exe, "-c", code], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=20, **kw)
        return (r.stdout or b"").strip() == b"1"
    except Exception:
        return False


def _candidate_pythons():
    out = []
    keys = []

    def add(p):
        try:
            p = (p or "").strip().strip('"')
            if not p or not os.path.isfile(p):
                return
            k = os.path.normcase(os.path.abspath(p))
            if k not in keys:
                keys.append(k)
                out.append(p)
        except Exception:
            pass

    add(sys.executable)
    if sys.platform.startswith("win"):
        kw = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)}
        try:
            r = subprocess.run(["py", "-0p"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=10, **kw)
            for line in (r.stdout or b"").decode("utf-8", "replace").splitlines():
                m = re.search(r"[A-Za-z]:\\[^\s]*?python(?:w)?\.exe", line)
                if m:
                    add(m.group(0))
        except Exception:
            pass
        try:
            import winreg
            for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
                try:
                    core = winreg.OpenKey(root, "Software\\Python\\PythonCore")
                except Exception:
                    continue
                i = 0
                while True:
                    try:
                        name = winreg.EnumKey(core, i)
                        i += 1
                    except Exception:
                        break
                    try:
                        ip = winreg.OpenKey(core, name + "\\InstallPath")
                    except Exception:
                        continue
                    for vn in ("ExecutablePath", ""):
                        try:
                            v = winreg.QueryValueEx(ip, vn)[0]
                            if vn == "" and v and not str(v).lower().endswith(".exe"):
                                v = os.path.join(str(v), "python.exe")
                            add(v)
                        except Exception:
                            pass
        except Exception:
            pass
        try:
            import shutil
            for nm in ("python", "python3", "python3.12", "python3.13"):
                add(shutil.which(nm))
        except Exception:
            pass
    return out


def qtweb_python():
    if _QT_PY[0] is not False:
        return _QT_PY[0]
    _QT_PY[0] = ""
    for exe in _candidate_pythons():
        if _py_has_qtweb(exe):
            _QT_PY[0] = exe
            break
    return _QT_PY[0]


def qtweb_available():
    return bool(qtweb_python())


_WX_PY = [False]


def _py_has_wx(exe):
    try:
        code = "import sys\ntry:\n import wx, wx.html2 as h\n sys.stdout.write('1' if hasattr(h,'WebViewBackendEdge') else '0')\nexcept Exception:\n sys.stdout.write('0')"
        kw = {}
        if sys.platform.startswith("win"):
            kw["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        r = subprocess.run([exe, "-c", code], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=8, **kw)
        return (r.stdout or b"").strip() == b"1"
    except Exception:
        return False


def wxie_python():
    if not sys.platform.startswith("win"):
        return ""
    if _WX_PY[0] is not False:
        return _WX_PY[0]
    _WX_PY[0] = ""
    try:
        import importlib.util
        if importlib.util.find_spec("wx") and importlib.util.find_spec("wx.html2") and _py_has_wx(sys.executable):
            _WX_PY[0] = sys.executable
            return _WX_PY[0]
    except Exception:
        pass
    me = os.path.normcase(os.path.abspath(sys.executable))
    cands = [e for e in _candidate_pythons() if os.path.normcase(os.path.abspath(e)) != me]
    cands.sort(key=lambda x: 0 if "py312" in x.lower() else 1)
    for exe in cands:
        if _py_has_wx(exe):
            _WX_PY[0] = exe
            break
    return _WX_PY[0]


def wxie_available():
    return bool(wxie_python())


_IE_KERNEL_CACHE = [None]


def ie_kernel_available(refresh=False):
    if refresh or _IE_KERNEL_CACHE[0] is None:
        _IE_KERNEL_CACHE[0] = bool(wxie_available() or qtweb_available())
    return bool(_IE_KERNEL_CACHE[0])


def _spawn_ie(args_tail):
    wx = wxie_python()
    if not wx:
        return _spawn_qtweb(args_tail)
    env = dict(os.environ)
    flags = 0
    if sys.platform.startswith("win"):
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return subprocess.Popen([wx, os.path.abspath(__file__)] + args_tail, env=env,
                            creationflags=flags, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _spawn_qtweb(args_tail):
    py = qtweb_python() or sys.executable
    env = dict(os.environ)
    env["QTWEBENGINE_CHROMIUM_FLAGS"] = (env.get("QTWEBENGINE_CHROMIUM_FLAGS", "") + " --autoplay-policy=no-user-gesture-required").strip()
    flags = 0
    if sys.platform.startswith("win"):
        flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return subprocess.Popen([py, os.path.abspath(__file__)] + args_tail, env=env,
                            creationflags=flags, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def launch_qtweb(url):
    try:
        _spawn_qtweb(["--qtweb", url])
        return True
    except Exception:
        return False


def launch_qtweb_embed(url, hwnd, cmd_file, state_file):
    if not sys.platform.startswith("win"):
        return None
    try:
        if wxie_python():
            return _spawn_ie(["--wxie", url, "--embed", str(int(hwnd)),
                              "--embed-cmd", cmd_file, "--embed-state", state_file])
        return _spawn_qtweb(["--qtweb", url, "--embed", str(int(hwnd)),
                             "--embed-cmd", cmd_file, "--embed-state", state_file])
    except Exception:
        return None


def qtweb_wheels_dir():
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "wheels")


def qtweb_wheels_present():
    try:
        d = qtweb_wheels_dir()
        return os.path.isdir(d) and any(f.lower().endswith(".whl") for f in os.listdir(d))
    except Exception:
        return False


EXTRA_LIB_NAMES = ("PyQt6 / PyQt6-WebEngine", "wxPython", "unicorn")


def _extra_mod_ok(name):
    try:
        import importlib.util
        return importlib.util.find_spec(name) is not None
    except Exception:
        return False


def extra_libs_missing():
    out = []
    if not (_extra_mod_ok("PyQt6") and _extra_mod_ok("PyQt6.QtWebEngineWidgets")):
        out.append("PyQt6 / PyQt6-WebEngine")
    if not (_extra_mod_ok("wx") and _extra_mod_ok("wx.html2")):
        out.append("wxPython")
    if not _extra_mod_ok("unicorn"):
        out.append("unicorn")
    return out


def extra_libs_install(missing=None, status=None):
    if not sys.platform.startswith("win"):
        return False, "仅 Windows 自动安装", []
    wheels = qtweb_wheels_dir()
    if not qtweb_wheels_present():
        return False, "缺少 wheels 文件夹或离线安装包", []
    missing = list(extra_libs_missing() if missing is None else missing)
    if not missing:
        return True, "", []
    base = [sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "--no-input"]
    groups = []
    if any(x.startswith("PyQt6") for x in missing):
        groups.append(("PyQt6 / PyQt6-WebEngine", ["PyQt6", "PyQt6-WebEngine"], []))
    if any(x == "wxPython" for x in missing):
        groups.append(("wxPython", ["wxPython"], ["--no-deps"]))
    if any(x == "unicorn" for x in missing):
        groups.append(("unicorn", ["unicorn"], []))
    installed = []
    errors = []
    for label, pkgs, extra in groups:
        if status:
            try:
                status(label)
            except Exception:
                pass
        cmds = [base + extra + ["--no-index", "--find-links", wheels] + pkgs,
                base + extra + pkgs,
                base + extra + ["-i", "https://pypi.tuna.tsinghua.edu.cn/simple"] + pkgs,
                base + extra + ["-i", "https://mirrors.aliyun.com/pypi/simple/"] + pkgs]
        ok = False
        msg = ""
        for cmd in cmds:
            try:
                r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=1800)
                out = (r.stdout or b"").decode("utf-8", "replace").strip()
                if r.returncode == 0:
                    ok = True
                    break
                msg = out.splitlines()[-1] if out else ("pip exit %s" % r.returncode)
            except Exception as exc:
                msg = str(exc) or exc.__class__.__name__
        if ok:
            installed.append(label)
        else:
            errors.append("%s: %s" % (label, msg))
    try:
        _WX_PY[0] = False
        _IE_KERNEL_CACHE[0] = None
    except Exception:
        pass
    return (len(errors) == 0), "; ".join(errors), installed


def _ver_tuple(s):
    m = re.match(r"(\d+)(?:\.(\d+))?(?:\.(\d+))?", str(s or ""))
    if not m:
        return (0, 0, 0)
    return tuple(int(x or 0) for x in m.groups())


def _pkg_version(name):
    try:
        from importlib import metadata
        return metadata.version(name)
    except Exception:
        return ""


def ai_runtime_status():
    need = ("torch", "transformers", "tokenizers", "safetensors", "huggingface_hub", "numpy")
    missing = [nm for nm in need if not _extra_mod_ok(nm)]
    if missing:
        return False, "缺少运行库：" + "、".join(missing)
    tv = _ver_tuple(_pkg_version("torch"))
    tfv = _ver_tuple(_pkg_version("transformers"))
    tkv = _ver_tuple(_pkg_version("tokenizers"))
    hv = _ver_tuple(_pkg_version("huggingface_hub"))
    nv = _ver_tuple(_pkg_version("numpy"))
    if tfv[0] >= 5 and tv < (2, 6):
        return False, "transformers 版本过高，需要 PyTorch>=2.6（当前 torch %s）" % _pkg_version("torch")
    if tfv[0] < 5 and hv[0] >= 1:
        return False, "transformers 与 huggingface_hub 版本不兼容（hub %s）" % _pkg_version("huggingface_hub")
    if tfv[0] >= 5 and tkv < (0, 22):
        return False, "transformers 与 tokenizers 版本不兼容（tokenizers %s）" % _pkg_version("tokenizers")
    if tfv[0] < 5 and tkv >= (0, 20):
        return False, "transformers 与 tokenizers 版本不兼容（tokenizers %s）" % _pkg_version("tokenizers")
    if tv < (2, 2) and nv[0] >= 2:
        return False, "torch 与 numpy 2.x 不兼容（torch %s / numpy %s）" % (_pkg_version("torch"), _pkg_version("numpy"))
    return True, ""


AI_RUNTIME_WHEELS = (
    ("torch-2.1.0-cp310-cp310-win_amd64.whl", 192330959, "0bd691efea319b14ef239ede16d8a45c246916456fa3ed4f217d8af679433cc6"),
    ("transformers-4.44.2-py3-none-any.whl", 9465369, "1c02c65e7bfa5e52a634aff3da52138b583fc6f263c1f28d547dc144ba3d412d"),
    ("tokenizers-0.19.1-cp310-none-win_amd64.whl", 2220036, "bea6f9947e9419c2fda21ae6c32871e3d398cba549b93f4a65a2d369662d9403"),
    ("huggingface_hub-0.25.2-py3-none-any.whl", 436575, "1897caf88ce7f97fe0110603d8f66ac264e3ba6accdf30cd66cc0fed5282ad25"),
    ("numpy-1.26.4-cp310-cp310-win_amd64.whl", 15808905, "b97fe8060236edf3662adfc2c633f56a08ae30560c56310562cb4f95500022d5"),
)


def _ai_file_ok(path, size, sha):
    try:
        if not os.path.isfile(path) or os.path.getsize(path) != int(size):
            return False
        import hashlib
        h = hashlib.sha256()
        with open(path, "rb") as fh:
            for blk in iter(lambda: fh.read(1048576), b""):
                h.update(blk)
        return h.hexdigest().lower() == str(sha).lower()
    except Exception:
        return False


def _ai_wheel_urls(name):
    enc = urllib.parse.quote(name)
    base = "https://github.com/aohu20/win7/releases/download/v2.38/"
    return ["https://ghproxy.net/" + base + enc, "https://gh-proxy.com/" + base + enc,
            "https://ghfast.top/" + base + enc, base + enc]


def ai_runtime_fetch_wheels(status=None):
    if not sys.platform.startswith("win"):
        return False, "仅 Windows 下载"
    root_dir = os.path.dirname(os.path.abspath(__file__))
    dst_dir = os.path.join(root_dir, "wheels_extra")
    try:
        os.makedirs(dst_dir, exist_ok=True)
    except Exception as exc:
        return False, str(exc) or exc.__class__.__name__
    for name, size, sha in AI_RUNTIME_WHEELS:
        if name.startswith("torch-") and _extra_mod_ok("torch"):
            continue
        dst = os.path.join(dst_dir, name)
        if _ai_file_ok(dst, size, sha):
            continue
        tmp = dst + ".part"
        cdir = os.path.join(dst_dir, "_dl_" + name.split("-")[0])
        try:
            shutil.rmtree(cdir, ignore_errors=True)
            os.makedirs(cdir, exist_ok=True)
            if os.path.isfile(tmp):
                os.remove(tmp)
            last = [-1]

            def on_bytes(got, total, pct):
                step = int(got * 100 / max(1, int(total or size)))
                if step != last[0]:
                    last[0] = step
                    if status:
                        try:
                            status("正在多线程下载 %s：%d%%（%.1f / %.1f MB）" % (
                                name.split("-")[0], step, got / 1048576.0, int(total or size) / 1048576.0))
                        except Exception:
                            pass
            _store_download_model_cached(_ai_wheel_urls(name), tmp, cdir, int(size * 1.5) + 1048576, int(size), sha, on_bytes=on_bytes)
            if not _ai_file_ok(tmp, size, sha):
                raise RuntimeError("校验失败")
            os.replace(tmp, dst)
            if status:
                try:
                    status("%s 下载完成（%.1f MB）" % (name.split("-")[0], size / 1048576.0))
                except Exception:
                    pass
        except Exception as exc:
            try:
                if os.path.isfile(tmp):
                    os.remove(tmp)
            except Exception:
                pass
            return False, "%s 下载失败：%s" % (name.split("-")[0], str(exc) or exc.__class__.__name__)
        finally:
            shutil.rmtree(cdir, ignore_errors=True)
    return True, ""


def ai_runtime_install(status=None):
    if not sys.platform.startswith("win"):
        return False, "仅 Windows 自动安装", []
    root_dir = os.path.dirname(os.path.abspath(__file__))
    wheel_dirs = []
    for d in (os.path.join(root_dir, "wheels_extra"), os.path.join(root_dir, "wheels")):
        if os.path.isdir(d):
            wheel_dirs.append(d)
    if sys.version_info[:2] <= (3, 11):
        pkgs = ["torch==2.1.0", "transformers==4.44.2", "tokenizers==0.19.1",
                "huggingface_hub==0.25.2", "numpy==1.26.4", "safetensors>=0.4.1"]
    else:
        pkgs = ["torch>=2.6", "transformers", "tokenizers", "safetensors>=0.4.1",
                "huggingface_hub>=0.23.2", "numpy<2"]
    if sys.version_info[:2] <= (3, 11):
        ok_f, msg_f = ai_runtime_fetch_wheels(status)
        if not ok_f and status:
            try:
                status("加速下载未完成（%s），尝试在线安装..." % msg_f[:80])
            except Exception:
                pass
    base = [sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "--no-input", "--upgrade"]
    cmds = []
    if wheel_dirs:
        cmd = list(base) + ["--no-index"]
        for d in wheel_dirs:
            cmd += ["--find-links", d]
        cmds.append(("离线安装", cmd + pkgs))
    cmds.append(("阿里云镜像", list(base) + ["-i", "https://mirrors.aliyun.com/pypi/simple/"] + pkgs))
    cmds.append(("PyPI 官方源", list(base) + ["-i", "https://pypi.org/simple/"] + pkgs))
    last = ""
    for label, cmd in cmds:
        if status:
            try:
                status("AI 运行库：正在%s（首次约 1~3 分钟）..." % label)
            except Exception:
                pass
        try:
            r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=1800)
            out = (r.stdout or b"").decode("utf-8", "replace").strip()
            if r.returncode == 0:
                return True, "", ["AI 运行库"]
            lines = [x for x in out.splitlines() if x.strip()]
            last = lines[-1] if lines else ("pip exit %s" % r.returncode)
        except Exception as exc:
            last = str(exc) or exc.__class__.__name__
    return False, last, []


def qtweb_install():
    ok, msg, _installed = extra_libs_install()
    return ok, msg

DL_EXTS = (".exe", ".msi", ".msix", ".zip", ".rar", ".7z", ".apk", ".dmg", ".pkg", ".iso")


def ie_is_download(url):
    try:
        pu = urllib.parse.urlparse(url or "")
        return os.path.splitext(urllib.parse.unquote(pu.path))[1].lower() in DL_EXTS
    except Exception:
        return False


def ie_dl_name(url, cd=""):
    name = ""
    if cd:
        m = re.search(r"filename\*=(?:UTF-8'')?([^;]+)", cd, re.I)
        if not m:
            m = re.search(r"filename=([^;]+)", cd, re.I)
        if m:
            name = urllib.parse.unquote(m.group(1).strip().strip('"'))
    if not name:
        try:
            name = os.path.basename(urllib.parse.unquote(urllib.parse.urlparse(url).path))
        except Exception:
            name = ""
    name = re.sub(r'[\\/:*?"<>|]+', "_", name).strip() or "download.bin"
    return name


def run_wxie(url, embed=0, cmd_file="", state_file=""):
    if not sys.platform.startswith("win") or not embed:
        return 2
    try:
        import ctypes
        import wx
        import wx.html2
        backend = getattr(wx.html2, "WebViewBackendEdge", 1)
    except Exception:
        return 2
    try:
        u = win32_u32()
        u.GetWindowLongW.argtypes = [ctypes.c_void_p, ctypes.c_int]
        u.GetWindowLongW.restype = ctypes.c_long
        u.SetWindowLongW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_long]
        u.SetWindowLongW.restype = ctypes.c_long
    except Exception:
        return 2
    app = wx.App(False)
    app.SetAppName("Internet Explorer")
    frame = wx.Frame(None, title="Internet Explorer", style=wx.BORDER_NONE, size=(900, 640))
    panel = wx.Panel(frame)
    try:
        wv = wx.html2.WebView.New(panel, backend=backend)
    except Exception:
        try:
            wv = wx.html2.WebView.New(panel)
        except Exception:
            return 2
    try:
        sz = wx.BoxSizer(wx.VERTICAL)
        sz.Add(wv, 1, wx.EXPAND)
        panel.SetSizer(sz)
    except Exception:
        pass
    dl_file = (state_file + ".dl") if state_file else ""

    def put_dl(du):
        if not dl_file or not du.startswith(("http://", "https://")):
            return
        try:
            tmp = dl_file + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                fh.write(du)
            os.replace(tmp, dl_file)
        except Exception:
            pass

    def on_wxmsg(evt):
        try:
            s = evt.GetString() or ""
            if s.startswith("DL:"):
                put_dl(s[3:].strip())
        except Exception:
            pass

    def on_newwin(evt):
        try:
            nu = evt.GetURL() or ""
            if nu.startswith(("http://", "https://")):
                if ie_is_download(nu):
                    put_dl(nu)
                else:
                    wv.LoadURL(nu)
        except Exception:
            pass

    try:
        wv.AddScriptMessageHandler("wxdl")
        wv.Bind(wx.html2.EVT_WEBVIEW_SCRIPT_MESSAGE_RECEIVED, on_wxmsg)
        wv.Bind(wx.html2.EVT_WEBVIEW_NEWWINDOW, on_newwin)
        wv.AddUserScript("(function(){document.addEventListener('click',function(e){var a=e.target&&e.target.closest?e.target.closest('a[href]'):null;if(!a)return;var h=a.getAttribute('href')||'';if(a.hasAttribute('download')||/\\.(exe|msi|msix|zip|rar|7z|apk|dmg|pkg|iso)(\\?|#|$)/i.test(h)){e.preventDefault();e.stopPropagation();try{window.wxdl.postMessage('DL:'+a.href)}catch(x){}}},true);})();", 0)
    except Exception:
        pass
    frame.Show()
    try:
        hwnd = int(frame.GetHandle())
        GWL_STYLE = -16
        stv = u.GetWindowLongW(hwnd, GWL_STYLE)
        stv &= ~0x00C00000
        stv &= ~0x00CF0000
        stv &= ~0x00040000
        stv &= ~0x00010000
        stv &= ~0x00000080
        stv |= 0x40000000 | 0x10000000 | 0x02000000 | 0x04000000
        u.SetWindowLongW(hwnd, GWL_STYLE, stv)
        u.SetParent(hwnd, int(embed))
        rc = (ctypes.c_long * 4)()
        u.GetClientRect(int(embed), ctypes.byref(rc))
        u.SetWindowPos(hwnd, 0, 0, 0, max(50, rc[2]), max(50, rc[3]), 0x0004 | 0x0020 | 0x0040)
    except Exception:
        pass
    box = dict(w=0, h=0, cmd="", dead=False)

    def write_state():
        if not state_file:
            return
        try:
            txt = "url\t%s\ntitle\t%s\n" % (wv.GetCurrentURL() or "",
                                               (wv.GetCurrentTitle() or url).replace("\n", " ").replace("\t", " "))
            tmp = state_file + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                fh.write(txt)
            os.replace(tmp, state_file)
        except Exception:
            pass

    def tick(evt):
        if box["dead"]:
            return
        try:
            if not u.IsWindow(int(embed)):
                box["dead"] = True
                try:
                    frame.Destroy()
                except Exception:
                    pass
                app.ExitMainLoop()
                return
            rc = (ctypes.c_long * 4)()
            u.GetClientRect(int(embed), ctypes.byref(rc))
            w, h = max(50, rc[2]), max(50, rc[3])
            if (w, h) != (box["w"], box["h"]):
                box["w"], box["h"] = w, h
                u.SetWindowPos(hwnd, 0, 0, 0, w, h, 0x0004 | 0x0020 | 0x0040)
        except Exception:
            pass
        if cmd_file:
            try:
                cmd = ""
                if os.path.isfile(cmd_file):
                    with open(cmd_file, "r", encoding="utf-8") as fh:
                        raw = fh.read().strip()
                    if raw:
                        cmd = raw.split("|", 1)[1] if "|" in raw else raw
                if not cmd:
                    box["cmd"] = ""
                elif cmd != box["cmd"]:
                    box["cmd"] = cmd
                    low = cmd.lower()
                    if low.startswith("url:"):
                        wv.LoadURL(ie_norm_url(cmd[4:].strip()))
                    elif low == "back":
                        if wv.CanGoBack():
                            wv.GoBack()
                    elif low == "forward":
                        if wv.CanGoForward():
                            wv.GoForward()
                    elif low == "refresh":
                        wv.Reload()
                    elif low == "stop":
                        wv.Stop()
                    with open(cmd_file, "w", encoding="utf-8") as fh:
                        fh.write("")
            except Exception:
                pass
        write_state()

    wv.LoadURL(url)
    tm = wx.Timer(frame)
    frame.Bind(wx.EVT_TIMER, tick, tm)
    tm.Start(120)
    write_state()
    app.MainLoop()
    return 0


def run_qtweb(url, embed=0, cmd_file="", state_file=""):
    os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--autoplay-policy=no-user-gesture-required")
    try:
        from PyQt6.QtCore import Qt, QTimer, QUrl
        import ctypes
        from PyQt6.QtGui import QAction
        from PyQt6.QtWebEngineCore import QWebEngineSettings
        from PyQt6.QtWebEngineWidgets import QWebEngineView
        from PyQt6.QtWidgets import QApplication, QLineEdit, QMainWindow, QToolBar
    except Exception as exc:
        sys.stderr.write("QtWebEngine unavailable: %s\n" % exc)
        return 2
    app = QApplication(sys.argv[:1])
    app.setApplicationName("Internet Explorer")

    class _View(QWebEngineView):
        def createWindow(self, mode):
            return self

    win = QMainWindow()
    if embed:
        try:
            win.setWindowFlags(win.windowFlags() | Qt.WindowType.FramelessWindowHint)
        except Exception:
            pass
    view = _View(win)
    try:
        win.setCentralWidget(view)
    except Exception:
        pass
    try:
        prof = view.page().profile()
        ua = re.sub(r"\s*QtWebEngine/\S+", "", prof.userAgent() or "")
        if ua:
            prof.setUserAgent(ua)
        s = view.settings()
        for attr in ("PlaybackRequiresUserGesture", "JavascriptEnabled", "FullScreenSupportEnabled",
                     "JavascriptCanOpenWindows", "LocalContentCanAccessRemoteUrls"):
            try:
                s.setAttribute(getattr(QWebEngineSettings.WebAttribute, attr), attr != "PlaybackRequiresUserGesture")
            except Exception:
                pass
        try:
            view.page().fullScreenRequested.connect(lambda req: req.accept())
        except Exception:
            pass
    except Exception:
        pass
    bar = QToolBar("导航")
    bar.setMovable(False)
    if not embed:
        win.addToolBar(bar)
    act = QAction("后退", win)
    act.triggered.connect(view.back)
    bar.addAction(act)
    act = QAction("前进", win)
    act.triggered.connect(view.forward)
    bar.addAction(act)
    act = QAction("刷新", win)
    act.triggered.connect(view.reload)
    bar.addAction(act)
    act = QAction("停止", win)
    act.triggered.connect(view.stop)
    bar.addAction(act)
    addr = QLineEdit(win)
    addr.setMinimumWidth(520)
    bar.addWidget(addr)

    def go_addr():
        t = addr.text().strip()
        if t:
            view.setUrl(QUrl.fromUserInput(ie_norm_url(t)))

    addr.returnPressed.connect(go_addr)
    act = QAction("转到", win)
    act.triggered.connect(go_addr)
    bar.addAction(act)
    act = QAction("主页", win)
    act.triggered.connect(lambda: view.setUrl(QUrl("https://cn.bing.com/")))
    bar.addAction(act)
    view.urlChanged.connect(lambda u: addr.setText(u.toString()))
    view.titleChanged.connect(lambda t: win.setWindowTitle(((t or url) + " - Microsoft Internet Explorer")[:110]))
    if embed:
        view.setUrl(QUrl(url))
        win.resize(800, 600)
        win.show()
        uh = dict(hwnd=0, u=None)
        try:
            import ctypes
            u = win32_u32()
            hwnd = int(win.winId())
            GWL_STYLE = -16
            style = u.GetWindowLongW(hwnd, GWL_STYLE)
            style &= ~0x00C00000
            style &= ~0x00CF0000
            style &= ~0x00040000
            style &= ~0x00010000
            style &= ~0x00000080
            style |= 0x40000000 | 0x10000000 | 0x02000000
            u.SetWindowLongW(hwnd, GWL_STYLE, style)
            u.SetParent(hwnd, int(embed))
            rc = (ctypes.c_long * 4)()
            u.GetClientRect(int(embed), ctypes.byref(rc))
            u.SetWindowPos(hwnd, 0, 0, 0, max(50, rc[2]), max(50, rc[3]), 0x0004 | 0x0020 | 0x0040)
            uh["hwnd"] = hwnd
            uh["u"] = u
        except Exception:
            pass

        def write_state():
            if not state_file:
                return
            try:
                txt = "url\t%s\ntitle\t%s\n" % (view.url().toString(),
                                                (view.title() or url).replace("\n", " ").replace("\t", " "))
                tmp = state_file + ".tmp"
                with open(tmp, "w", encoding="utf-8") as fh:
                    fh.write(txt)
                os.replace(tmp, state_file)
            except Exception:
                pass

        view.urlChanged.connect(lambda _u: write_state())
        view.titleChanged.connect(lambda _t: write_state())
        write_state()
        box = dict(last_cmd="", w=0, h=0)

        def tick_embed():
            u = uh["u"]
            hwnd = uh["hwnd"]
            if u is not None and hwnd:
                try:
                    if not u.IsWindow(int(embed)):
                        app.quit()
                        return
                    rc = (ctypes.c_long * 4)()
                    u.GetClientRect(int(embed), ctypes.byref(rc))
                    w, h = max(50, rc[2]), max(50, rc[3])
                    if (w, h) != (box["w"], box["h"]):
                        box["w"], box["h"] = w, h
                        u.SetWindowPos(hwnd, 0, 0, 0, w, h, 0x0004 | 0x0010 | 0x0020 | 0x0002)
                except Exception:
                    pass
            if cmd_file:
                try:
                    cmd = ""
                    if os.path.isfile(cmd_file):
                        with open(cmd_file, "r", encoding="utf-8") as fh:
                            raw = fh.read().strip()
                        if raw:
                            cmd = raw.split("|", 1)[1] if "|" in raw else raw
                    if not cmd:
                        box["last_cmd"] = ""
                    elif cmd != box["last_cmd"]:
                        box["last_cmd"] = cmd
                        low = cmd.lower()
                        if low.startswith("url:"):
                            view.setUrl(QUrl(ie_norm_url(cmd[4:].strip())))
                        elif low == "back":
                            view.back()
                        elif low == "forward":
                            view.forward()
                        elif low == "refresh":
                            view.reload()
                        elif low == "stop":
                            view.stop()
                        with open(cmd_file, "w", encoding="utf-8") as fh:
                            fh.write("")
                except Exception:
                    pass

        tm = QTimer()
        tm.timeout.connect(tick_embed)
        tm.start(120)

        def _embed_focus():
            try:
                win.activateWindow()
                win.raise_()
            except Exception:
                pass
        QTimer.singleShot(200, _embed_focus)
        return app.exec()

    view.setUrl(QUrl(url))
    win.setWindowTitle((url + " - Microsoft Internet Explorer")[:110])
    win.resize(1100, 760)
    win.show()
    def _front():
        try:
            win.raise_()
            win.activateWindow()
        except Exception:
            pass
        if sys.platform.startswith("win"):
            try:
                h = int(win.winId())
                u = win32_u32()
                u.ShowWindow(h, 9)
                u.BringWindowToTop(h)
                u.SetForegroundWindow(h)
                u.SetWindowPos(h, -1, 0, 0, 0, 0, 3)
                u.SetWindowPos(h, -2, 0, 0, 0, 0, 3)
            except Exception:
                pass
    _front()
    QTimer.singleShot(350, _front)
    return app.exec()


IE_PROXY = ""


def ie_fetch(url, timeout=15, maxbytes=2 * 1024 * 1024):
    """Fetch a URL with the stdlib. Returns dict(ok, status, url, ctype, data, err)."""
    res = dict(ok=False, status=0, url=url, ctype="", data=b"", err="")
    if url.startswith("file://"):
        try:
            p = urllib.parse.unquote(url[7:])
            if p.startswith("/") and len(p) > 2 and p[2] == ":":
                p = p[1:]
            with open(p, "rb") as fh:
                res.update(ok=True, status=200, ctype="text/html", data=fh.read(maxbytes))
        except Exception as exc:
            res["err"] = str(exc) or exc.__class__.__name__
        return res
    req = urllib.request.Request(url, headers={
        "User-Agent": IE_UA,
        "Accept": "text/html,application/xhtml+xml,image/avif,image/webp,image/*,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.6",
        "Accept-Encoding": "gzip, deflate"})
    try:
        _opener = urllib.request.build_opener(urllib.request.ProxyHandler({"http": IE_PROXY, "https": IE_PROXY})) if IE_PROXY else None
        _ctx = _opener.open(req, timeout=timeout) if _opener is not None else urllib.request.urlopen(req, timeout=timeout)
        with _ctx as resp:
            data = ie_decompress(resp.read(maxbytes), resp.info().get("Content-Encoding"))
            res.update(ok=True, status=getattr(resp, "status", 200), url=resp.geturl(),
                       ctype=(resp.info().get("Content-Type") or "").lower(), data=data)
    except urllib.error.HTTPError as exc:
        res.update(status=exc.code, url=url, err="HTTP %s" % exc.code)
        try:
            body = exc.read(maxbytes) or b""
            ct = (exc.headers.get("Content-Type") or "").lower() if exc.headers else ""
            body = ie_decompress(body, exc.headers.get("Content-Encoding") if exc.headers else "")
            if body and ("text/html" in ct or not ct):
                res.update(ok=True, ctype=ct or "text/html", data=body)
        except Exception:
            pass
    except Exception as exc:
        res["err"] = str(exc) or exc.__class__.__name__
    return res


def zlib_decompress(data):
    import zlib
    try:
        return zlib.decompress(data, -15)
    except Exception:
        return zlib.decompress(data)


def ie_decode(data, ctype=""):
    charset = ""
    m = re.search(r"charset=([\w\-]+)", ctype or "", re.I)
    if m:
        charset = m.group(1)
    if not charset:
        head = data[:4096].decode("ascii", "ignore")
        m = re.search(r"""charset\s*=\s*["']?([\w\-]+)""", head, re.I)
        if m:
            charset = m.group(1)
    cands = ([charset] if charset else []) + ["utf-8", "gb18030", "latin-1"]
    for enc in cands:
        try:
            return data.decode(enc)
        except Exception:
            continue
    return data.decode("utf-8", errors="replace")


class _IEHtmlParser(HTMLParser):
    """Very small HTML -> block list converter: headings, paragraphs, lists, links, images, pre."""

    def __init__(self):
        HTMLParser.__init__(self, convert_charrefs=True)
        self.title = ""
        self.blocks = []
        self._runs = []
        self._kind = "p"
        self._level = 0
        self._skip = 0
        self._in_title = False
        self._a = []
        self._flags = []
        self._pre = 0
        self._lists = []
        self._bullet = None

    def _cur_flags(self):
        f = ""
        for ch, _ in self._flags:
            if ch and ch not in f:
                f += ch
        return f

    def _href(self):
        for h, _ in reversed(self._a):
            if h:
                return h
        return None

    def _flush(self, kind=None):
        kind = kind or self._kind
        runs = self._runs
        self._runs = []
        if not runs or len(self.blocks) > 900:
            return
        if kind == "pre":
            text = "".join(t for t, f, h in runs).strip("\n")
            if text.strip():
                self.blocks.append(("pre", 0, [(text[:8000], "", None)]))
            return
        out = []
        prev_sp = True
        for t, f, h in runs:
            t2 = ""
            for ch in t:
                if ch in " \t\r\n\u00a0\u3000":
                    if not prev_sp:
                        t2 += " "
                        prev_sp = True
                else:
                    t2 += ch
                    prev_sp = False
            if t2:
                out.append([t2, f, h])
        while out and out[-1][0].endswith(" "):
            out[-1][0] = out[-1][0][:-1]
            if not out[-1][0]:
                out.pop()
        if not out or not any(t.strip() for t, f, h in out):
            return
        if kind == "li" and self._bullet:
            out.insert(0, [self._bullet, "", None])
            self._bullet = None
        self.blocks.append((kind, self._level, [(t[:4000], f, h) for t, f, h in out]))

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if tag == "title":
            self._in_title = True
            return
        if self._skip:
            if tag in _IE_SKIP:
                self._skip += 1
            return
        if tag in _IE_SKIP:
            self._skip = 1
        elif tag in _IE_H:
            self._flush()
            self._kind = tag
            self._level = 0
        elif tag in _IE_BLOCK:
            self._flush()
            self._kind = "p"
            self._level = 0
        elif tag in ("ul", "ol"):
            self._flush()
            self._lists.append([tag, 0])
        elif tag == "li":
            self._flush()
            self._kind = "li"
            self._level = len(self._lists)
            if self._lists and self._lists[-1][0] == "ol":
                self._lists[-1][1] += 1
                self._bullet = "%d. " % self._lists[-1][1]
            else:
                self._bullet = "\u2022 "
        elif tag == "br":
            self._runs.append(("\n", self._cur_flags(), self._href()))
        elif tag == "hr":
            self._flush()
            self.blocks.append(("hr", 0, []))
        elif tag == "img":
            src = d.get("src") or d.get("data-src") or d.get("data-original") or ""
            alt = re.sub(r"\s+", " ", d.get("alt") or "").strip()
            if src or alt:
                self._flush()
                self.blocks.append(("img", 0, [(src, alt, self._href())]))
        elif tag == "a":
            self._a.append((d.get("href") or "", len(self._a)))
        elif tag in ("td", "th"):
            if self._runs:
                self._runs.append(("  |  ", "", None))
        elif tag in _IE_INLINE:
            self._flags.append((_IE_INLINE[tag], tag))
        elif tag == "pre":
            self._flush()
            self._pre += 1
            self._kind = "pre"

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
            return
        if self._skip:
            if tag in _IE_SKIP and self._skip > 0:
                self._skip -= 1
            return
        if tag in _IE_H:
            self._flush()
            self._kind = "p"
        elif tag in _IE_BLOCK:
            self._flush()
        elif tag in ("ul", "ol"):
            self._flush()
            if self._lists:
                self._lists.pop()
            self._kind = "p"
        elif tag == "li":
            self._flush()
            self._kind = "p"
        elif tag == "a":
            if self._a:
                self._a.pop()
        elif tag in _IE_INLINE:
            for i in range(len(self._flags) - 1, -1, -1):
                if self._flags[i][1] == tag:
                    del self._flags[i]
                    break
        elif tag == "pre":
            self._flush()
            self._pre = max(0, self._pre - 1)
            self._kind = "p"

    def handle_data(self, data):
        if self._in_title:
            self.title += data
            return
        if self._skip or not data:
            return
        self._runs.append((data, self._cur_flags(), self._href()))


def ie_parse_html(text):
    p = _IEHtmlParser()
    try:
        p.feed(text)
        p.close()
    except Exception:
        pass
    try:
        p._flush()
    except Exception:
        pass
    title = re.sub(r"\s+", " ", p.title or "").strip()
    return title, p.blocks


def _ie_make_photo(c, data, maxw):
    """Decode image bytes into (PhotoImage, w, h) scaled to fit maxw x 420, or None."""
    if not data:
        return None
    try:
        from PIL import Image, ImageTk
        im = Image.open(io.BytesIO(data))
        im.load()
        if im.mode not in ("RGB", "RGBA"):
            im = im.convert("RGBA")
        w, h = im.size
        sc = min(1.0, maxw / float(max(1, w)), 420.0 / float(max(1, h)))
        if sc < 0.999:
            im = im.resize((max(1, int(w * sc)), max(1, int(h * sc))), Image.LANCZOS)
        photo = ImageTk.PhotoImage(im, master=c)
        return (photo, photo.width(), photo.height())
    except Exception:
        pass
    try:
        photo = tk.PhotoImage(master=c, data=base64.b64encode(data).decode("ascii"))
        if photo.width() > maxw or photo.height() > 420:
            return None
        return (photo, photo.width(), photo.height())
    except Exception:
        return None


def _ie_word_units(text):
    out = []
    buf = ""
    cjk_punct = "\u3001\u3002\uff0c\uff1b\uff1a\uff01\uff1f\uff08\uff09\u300a\u300b\u201c\u201d\u2018\u2019\u2014\u2026\u00b7"
    for ch in text:
        if ch == "\u00a0":
            ch = " "
        if ch == "\n":
            if buf:
                out.append(buf)
                buf = ""
            out.append("\n")
        elif ch == " ":
            if buf:
                out.append(buf)
                buf = ""
            out.append(" ")
        elif ord(ch) > 0x2E7F or ch in cjk_punct:
            if buf:
                out.append(buf)
                buf = ""
            out.append(ch)
        else:
            buf += ch
    if buf:
        out.append(buf)
    return out


def build_ie(win, opts):
    app = win.app
    global IE_PROXY
    try:
        IE_PROXY = str(app.save.get("ie_proxy") or "").strip()
    except Exception:
        IE_PROXY = ""
    st = dict(hist=[], hidx=-1, page=dict(kind="home"), links=[], W=700, todo=[], job=0, imgcache={},
              img_n=0, widgets=[], installing=False, engine=ie_search_engine_get(),
              emb=dict(proc=None, holder=None, cmd_file="", state_file="", last_url="", last_title="", seq=0),
              history=[], downloads=[], favs=[dict(name="欢迎页", url="about:home"),
               dict(name="必应搜索", url="https://www.bing.com/"), dict(name="示例网站", url="http://example.com/")],
              tabs=[dict(hist=[], hidx=-1, page=dict(kind="home"))], cur=0)
    addr_var = tk.StringVar()
    engine_var = tk.StringVar()

    tabbar = tk.Frame(win.content, bg="#DCE6F2", height=26)
    tb = tk.Canvas(win.content, height=48, bg="#ECE9D8", highlightthickness=0, bd=0)
    abar = tk.Frame(win.content, bg="#ECE9D8")
    tk.Label(abar, text="地址(D)", bg="#ECE9D8", font=F(9)).pack(side="left", padx=(8, 4))
    addr_entry = tk.Entry(abar, textvariable=addr_var, font=F(9), bg="#FFFFFF", relief="flat",
                          highlightthickness=1, highlightbackground="#7F9DB9", highlightcolor="#316AC5")
    addr_entry.pack(side="left", fill="x", expand=True, ipady=2)
    XPButton(abar, "转到", command=lambda: on_go(), width=52, height=21).pack(side="left", padx=(4, 4))
    tk.Label(abar, text="\u641c\u7d22:", bg="#ECE9D8", font=F(9)).pack(side="left", padx=(2, 2))
    eng_menu = tk.OptionMenu(abar, engine_var, *[x[1] for x in IE_SEARCH_ENGINES], command=lambda v: on_engine_label(v))
    eng_menu.configure(font=F(8), bg="#FFFFFF", fg="#000000", relief="flat", highlightthickness=1,
                       highlightbackground="#7F9DB9", width=7, anchor="w")
    eng_menu["menu"].configure(font=F(8))
    eng_menu.pack(side="left", padx=(0, 8))
    status = tk.Frame(win.content, bg="#ECE9D8", height=22)
    stat_lbl = tk.Label(status, text="完成", bg="#ECE9D8", fg="#333333", font=F(8), anchor="w")
    stat_lbl.pack(side="left", padx=8, pady=2)
    page_frame = tk.Frame(win.content, bg="#FFFFFF")
    vsb = tk.Scrollbar(page_frame, orient="vertical")
    vsb.pack(side="right", fill="y")
    page = tk.Canvas(page_frame, bg="#FFFFFF", highlightthickness=0, bd=0, yscrollcommand=vsb.set,
                     yscrollincrement=24)
    page.pack(side="left", fill="both", expand=True)
    vsb.configure(command=page.yview)
    page.bind("<MouseWheel>", lambda e: page.yview_scroll(-3 if e.delta > 0 else 3, "units"))
    page.bind("<Button-4>", lambda e: page.yview_scroll(-3, "units"))
    page.bind("<Button-5>", lambda e: page.yview_scroll(3, "units"))

    MenuBar(win.content, win, [
        ("文件(F)", [dict(label="新建标签页", shortcut="Ctrl+T", cmd=lambda: new_tab()),
                     dict(label="关闭当前标签页", shortcut="Ctrl+W", cmd=lambda: close_tab()),
                     dict(sep=True), dict(label="关闭", cmd=win.close)]),
        ("编辑(E)", [dict(label="在页面中查找", shortcut="Ctrl+F", cmd=lambda: open_find()),
                     dict(label="复制当前网址", cmd=lambda: copy_url())]),
        ("查看(V)", [dict(label="刷新", shortcut="F5", cmd=lambda: refresh())]),
        ("收藏夹(A)", [dict(label="添加到收藏夹", shortcut="Ctrl+D", cmd=lambda: add_favorite()),
                     dict(label="管理收藏夹", cmd=lambda: open_favs()),
                     dict(sep=True), dict(label="欢迎页", icon="ie", cmd=lambda: navigate(dict(kind="home"))),
                     dict(label="必应搜索", icon="search", cmd=lambda: navigate(dict(kind="search")))]),
        ("工具(T)", [dict(label="历史记录", shortcut="Ctrl+H", cmd=lambda: open_history()),
                     dict(label="下载管理器", shortcut="Ctrl+J", cmd=lambda: open_downloads()),
                     dict(sep=True),
                     dict(label="Internet 选项", cmd=lambda: open_internet_options())]),
        ("帮助(H)", [dict(label="关于 Internet Explorer", cmd=lambda: navigate(dict(kind="about")))]),
    ])
    tabbar.pack(side="top", fill="x")
    tb.pack(side="top", fill="x")
    abar.pack(side="top", fill="x", pady=(0, 3))
    status.pack(side="bottom", fill="x")
    page_frame.pack(side="top", fill="both", expand=True)

    TB_HITS = []

    def draw_toolbar():
        c = tb
        c.delete("all")
        W = max(700, win.w)
        c.create_line(0, 46, W, 46, fill="#C5C2B8")
        items = [("back", "后退", "back"), ("forward", "前进", "forward"), ("stop", "停止", "stop"),
                 ("refresh", "刷新", "refresh"), ("home", "主页", "home"), ("search", "搜索", "search"),
                 ("favs", "收藏夹", "favs")]
        TB_HITS.clear()
        x = 10
        for key, label, kind in items:
            if key == "search":
                x += 8
                c.create_line(x - 4, 4, x - 4, 40, fill="#C5C2B8")
            cx, cy = x + 18, 16
            if kind in ("back", "forward"):
                c.create_oval(cx - 11, cy - 11, cx + 11, cy + 11, fill="#3FA83A" if kind == "back" else "#8FC98A",
                              outline="#1C6E24", width=2)
                if kind == "back":
                    c.create_line(cx + 4, cy, cx - 5, cy, fill="#FFFFFF", width=2)
                    c.create_line(cx - 5, cy, cx - 1, cy - 4, fill="#FFFFFF", width=2)
                    c.create_line(cx - 5, cy, cx - 1, cy + 4, fill="#FFFFFF", width=2)
                else:
                    c.create_line(cx - 4, cy, cx + 5, cy, fill="#FFFFFF", width=2)
                    c.create_line(cx + 5, cy, cx + 1, cy - 4, fill="#FFFFFF", width=2)
                    c.create_line(cx + 5, cy, cx + 1, cy + 4, fill="#FFFFFF", width=2)
            elif kind == "stop":
                c.create_oval(cx - 11, cy - 11, cx + 11, cy + 11, fill="#E04A38", outline="#8A1A0E", width=2)
                c.create_line(cx - 5, cy - 5, cx + 5, cy + 5, fill="#FFFFFF", width=2)
                c.create_line(cx + 5, cy - 5, cx - 5, cy + 5, fill="#FFFFFF", width=2)
            elif kind == "refresh":
                c.create_oval(cx - 11, cy - 11, cx + 11, cy + 11, fill="#3F86E8", outline="#1A4FA8", width=2)
                c.create_arc(cx - 6, cy - 6, cx + 6, cy + 6, start=40, extent=270, style="arc", outline="#FFFFFF", width=2)
                c.create_polygon(cx + 3, cy - 8, cx + 8, cy - 3, cx + 2, cy - 2, fill="#FFFFFF")
            elif kind == "home":
                c.create_oval(cx - 11, cy - 11, cx + 11, cy + 11, fill="#E8A020", outline="#8A5A00", width=2)
                c.create_polygon(cx - 7, cy, cx, cy - 7, cx + 7, cy, fill="#FFFFFF")
                c.create_rectangle(cx - 4, cy, cx + 4, cy + 6, fill="#FFFFFF")
            elif kind == "search":
                draw_icon(c, cx - 11, cy - 11, 22, "search")
            else:
                draw_icon(c, cx - 11, cy - 11, 22, "folder")
            c.create_text(cx, 37, text=label, fill="#000000", font=F(8))
            TB_HITS.append((x, 0, x + 44, 46, key))
            x += 48

    tb.bind("<Button-1>", lambda e: on_tb(e))

    def on_tb(e):
        for x0, y0, x1, y1, key in TB_HITS:
            if x0 <= e.x <= x1 and y0 <= e.y <= y1:
                if key == "back":
                    if embed_alive():
                        embed_cmd("back")
                    elif st["hidx"] > 0:
                        st["hidx"] -= 1
                        show(st["hist"][st["hidx"]], push=False)
                elif key == "forward":
                    if embed_alive():
                        embed_cmd("forward")
                    elif st["hidx"] < len(st["hist"]) - 1:
                        st["hidx"] += 1
                        show(st["hist"][st["hidx"]], push=False)
                elif key == "refresh":
                    refresh()
                elif key == "home":
                    _hh = str(app.save.get("ie_home") or "").strip()
                    if _hh:
                        go(_hh)
                    else:
                        navigate(dict(kind="home"))
                elif key == "search":
                    navigate(dict(kind="search"))
                elif key == "favs":
                    open_favs()
                elif key == "stop":
                    if embed_alive():
                        embed_cmd("stop")
                    else:
                        st["job"] += 1
                        stat_lbl.configure(text="已停止")
                return

    # ---- text layout on the page canvas
    def _font(size, flags, bold_all=False, italic_all=False):
        stl = ""
        if bold_all or "b" in flags:
            stl += "bold "
        if italic_all or "i" in flags:
            stl += "italic "
        stl = stl.strip() or "normal"
        if "c" in flags:
            return (MONO_FONT, max(7, size - 1), stl)
        return (UI_FONT, size, stl)

    def flow_runs(runs, y, size, color, bold_all=False, italic_all=False, indent=0):
        c = page
        W = st["W"]
        left = 24 + indent
        right = W - 24
        base_font = _font(size, "", bold_all, italic_all)
        lh = int(_font_obj(base_font).metrics("linespace")) + 3
        cur = []
        x = [left]
        cy = [y]

        def flush():
            while cur and cur[-1][0] == " ":
                cur.pop()
            if not cur:
                return
            for text, flags, href, x0, w in cur:
                f = _font(size, flags, bold_all, italic_all)
                fill = "#1A4FD0" if href else ("#7A1FA0" if "c" in flags else color)
                c.create_text(x0, cy[0], text=text, anchor="nw", font=f, fill=fill)
                if href:
                    asc = int(_font_obj(f).metrics("ascent"))
                    by = cy[0] + asc + 2
                    c.create_line(x0, by, x0 + w, by, fill=fill)
                    st["links"].append((x0 - 2, cy[0] - 1, x0 + w + 2, cy[0] + lh, (lambda h: (lambda: follow(h)))(href)))
            cur[:] = []
            x[0] = left
            cy[0] += lh

        for text, flags, href in runs:
            f = _font(size, flags, bold_all, italic_all)
            fo = _font_obj(f)
            for unit in _ie_word_units(text):
                if unit == "\n":
                    flush()
                    continue
                if unit == " ":
                    if cur:
                        sw = fo.measure(" ")
                        cur.append((" ", flags, href, x[0], sw))
                        x[0] += sw
                    continue
                w = fo.measure(unit)
                if x[0] + w > right and cur:
                    flush()
                cur.append((unit, flags, href, x[0], w))
                x[0] += w
        flush()
        return cy[0]

    def draw_img(src, alt, href, y, base):
        c = page
        W = st["W"]
        maxw = max(160, W - 60)
        photo = None
        if src.startswith("data:"):
            try:
                head, b64 = src.split(",", 1)
                data = base64.b64decode(b64) if ";base64" in head else urllib.parse.unquote_to_bytes(b64)
                photo = _ie_make_photo(c, data, maxw)
            except Exception:
                photo = None
        elif src and st["img_n"] < 12:
            full = urllib.parse.urljoin(base, src)
            if full.lower().startswith(("http://", "https://")):
                key = (full, maxw)
                if key not in st["imgcache"]:
                    st["img_n"] += 1
                    try:
                        res = ie_fetch(full, timeout=5, maxbytes=3 * 1024 * 1024)
                        st["imgcache"][key] = _ie_make_photo(c, res["data"], maxw) if (res["ok"] and res["data"]) else None
                    except Exception:
                        st["imgcache"][key] = None
                photo = st["imgcache"].get(key)
        if photo is None:
            if alt:
                return flow_runs([("[\u56fe\u7247] " + alt, "i", href)], y, 9, "#666666") + 2
            return y
        pw, ph = photo[1], photo[2]
        c.create_image(24, y, image=photo[0], anchor="nw")
        if href:
            st["links"].append((22, y - 2, 26 + pw, y + ph + 2, (lambda h: (lambda: follow(h)))(href)))
        return y + ph + 10

    _IE_H_SIZE = {"h1": 17, "h2": 15, "h3": 13, "h4": 12, "h5": 11, "h6": 11}

    def draw_blocks(pg, y):
        c = page
        W = st["W"]
        base = pg.get("url", "")
        for kind, level, runs in pg.get("blocks", []):
            if kind == "hr":
                c.create_line(24, y + 4, W - 24, y + 4, fill="#BBBBBB")
                y += 14
            elif kind == "img":
                src, alt, href = runs[0]
                y = draw_img(src or "", alt or "", href, y, base)
            elif kind == "pre":
                item = c.create_text(24, y, text=runs[0][0], anchor="nw", fill="#222222", font=Fm(9),
                                     width=max(200, W - 48), justify="left")
                bb = c.bbox(item)
                y = (bb[3] if bb else y + 20) + 10
            elif kind in _IE_H_SIZE:
                y = flow_runs(runs, y, _IE_H_SIZE[kind], "#111111", bold_all=True) + 3
            elif kind == "li":
                y = flow_runs(runs, y, 10, "#1A1A1A", indent=16 + max(0, level - 1) * 20) + 1
            else:
                y = flow_runs(runs, y, 10, "#1A1A1A") + 6
            if y > 40000:
                c.create_text(24, y, text="\u2026\u2026\uff08\u9875\u9762\u8fc7\u957f\uff0c\u5df2\u622a\u65ad\u663e\u793a\uff09",
                              anchor="nw", fill="#888888", font=F(9))
                break
        return y

    def follow(href):
        h = (href or "").strip()
        if not h:
            return
        low = h.lower()
        if low.startswith(("javascript:", "#", "data:")):
            return
        if low.startswith("mailto:"):
            app.msgbox("Internet Explorer", "\u90ae\u4ef6\u94fe\u63a5: " + h[7:], "info")
            return
        base = st["page"].get("url", "")
        full = urllib.parse.urljoin(base, h) if base.startswith(("http://", "https://", "file://")) else h
        go(full)

    # ---- embedded real IE kernel (Windows: Chromium HWND parented into this window)
    def embed_alive():
        e = st["emb"]
        try:
            return bool(e.get("holder") is not None and e.get("proc") is not None and e["proc"].poll() is None)
        except Exception:
            return False

    def embed_cmd(cmd):
        e = st["emb"]
        if not embed_alive():
            return False
        try:
            e["seq"] += 1
            tmp = e["cmd_file"] + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                fh.write("%d|%s\n" % (e["seq"], cmd))
            os.replace(tmp, e["cmd_file"])
            return True
        except Exception:
            return False

    def stop_embed():
        e = st["emb"]
        h = e.get("holder")
        e["holder"] = None
        if h is not None:
            try:
                h.destroy()
            except Exception:
                pass
        p = e.get("proc")
        e["proc"] = None
        if p is not None:
            try:
                if p.poll() is None:
                    p.terminate()
            except Exception:
                pass
        for k in ("cmd_file", "state_file"):
            fp = e.get(k)
            if fp:
                for x in (fp, fp + ".tmp", fp + ".dl", fp + ".dl.tmp"):
                    try:
                        os.remove(x)
                    except Exception:
                        pass
        e["cmd_file"] = ""
        e["state_file"] = ""
        e["last_url"] = ""
        e["last_title"] = ""

    def start_embed(url, push=True):
        stop_embed()
        if not sys.platform.startswith("win") or not ie_kernel_available():
            return False
        holder = None
        try:
            import tempfile
            holder = tk.Frame(page_frame, bg="#FFFFFF")
            holder.place(x=0, y=0, relwidth=1, relheight=1)
            holder.lift()
            holder.update_idletasks()
            app.root.update_idletasks()
            base = os.path.join(tempfile.gettempdir(), "winxp_emb_%d_%d" % (os.getpid(), int(time.time() * 1000) % 1000000))
            cmd_file = base + ".cmd"
            state_file = base + ".state"
            with open(cmd_file, "w", encoding="utf-8") as fh:
                fh.write("")
            proc = launch_qtweb_embed(url, holder.winfo_id(), cmd_file, state_file)
            if proc is None:
                raise RuntimeError("spawn failed")
            st["emb"].update(proc=proc, holder=holder, cmd_file=cmd_file, state_file=state_file, last_url=url)
            show(dict(kind="qtembed", url=url, title="真 IE 内核"), push=push)
            stat_lbl.configure(text="正在用真 IE 内核加载网页...")
            return True
        except Exception:
            stop_embed()
            return False

    def poll_embed():
        e = st["emb"]
        if e.get("holder") is None:
            return
        try:
            df = (e.get("state_file") or "") + ".dl"
            if e.get("state_file") and os.path.isfile(df):
                with open(df, "r", encoding="utf-8") as fh:
                    du = fh.read().strip()
                try:
                    os.remove(df)
                except Exception:
                    pass
                if du.startswith(("http://", "https://")):
                    start_download(du)
        except Exception:
            pass
        if e.get("proc") is not None and e["proc"].poll() is not None:
            old = st["page"] if st["page"].get("kind") == "qtembed" else {}
            stop_embed()
            if win.alive and st["page"].get("kind") == "qtembed":
                show(dict(kind="qt", url=old.get("url", ""), title="真 IE 内核已退出"), push=False)
            return
        try:
            sf = e.get("state_file") or ""
            if sf and os.path.isfile(sf):
                with open(sf, "r", encoding="utf-8", errors="replace") as fh:
                    lines = fh.read().splitlines()
                d = {}
                for ln in lines:
                    if "\t" in ln:
                        k, val = ln.split("\t", 1)
                        d[k] = val
                u = d.get("url", "")
                if u and u.startswith(("http://", "https://", "file://")) and u != e.get("last_url"):
                    e["last_url"] = u
                    if st["page"].get("kind") == "qtembed":
                        st["page"]["url"] = u
                    try:
                        if win.focus_get() is not addr_entry:
                            addr_var.set(u)
                    except Exception:
                        pass
                t = d.get("title", "")
                if t and t != e.get("last_title"):
                    e["last_title"] = t
                    if st["page"].get("kind") == "qtembed":
                        st["page"]["title"] = t
                    try:
                        win.set_title((t or "Microsoft Internet Explorer")[:90] + " - Microsoft Internet Explorer")
                    except Exception:
                        pass
        except Exception:
            pass

    def start_download(url, name=""):
        state = dict(pct=0, msg="正在连接下载源...", err=None, done=False, path="", name=name or "", total=0)
        rec = dict(url=url, name=name or os.path.basename(urllib.parse.urlparse(url).path) or "文件", status="下载中",
                   size=0, path="", time=time.strftime("%H:%M:%S"))
        try:
            st.setdefault("downloads", []).append(rec)
        except Exception:
            pass
        dwin = None
        parent = None
        lbls = {}
        try:
            dwin = app.mgr.create("dl_%d" % int(time.time() * 1000), "文件下载", 420, 156, icon="ie", resizable=False)
            parent = dwin.content
        except Exception:
            dwin = None
            parent = None
        if parent is not None:
            try:
                fr = tk.Frame(parent, bg="#ECE9D8")
                fr.pack(fill="both", expand=True)
                tk.Label(fr, text="正在下载文件（保存到模拟系统 C:\\下载）", bg="#ECE9D8", fg="#003399", font=F(10, True), anchor="w").place(x=16, y=12)
                lbls["name"] = tk.Label(fr, text=(name or os.path.basename(urllib.parse.urlparse(url).path) or "文件")[:48], bg="#ECE9D8", fg="#222222", font=F(8), anchor="w")
                lbls["name"].place(x=16, y=42)
                lbls["msg"] = tk.Label(fr, text=state["msg"], bg="#ECE9D8", fg="#222222", font=F(8), anchor="w")
                lbls["msg"].place(x=16, y=68)
                lbls["bar"] = tk.Canvas(fr, width=380, height=18, bg="#FFFFFF", highlightthickness=1, highlightbackground="#7F9DB9", bd=0)
                lbls["bar"].place(x=16, y=94)
                lbls["pct"] = tk.Label(fr, text="0%", bg="#ECE9D8", fg="#222222", font=F(8))
                lbls["pct"].place(x=16, y=118)
            except Exception:
                pass

        def work():
            try:
                req = urllib.request.Request(url, headers={"User-Agent": IE_UA, "Accept": "*/*"})
                buf = bytearray()
                with urllib.request.urlopen(req, timeout=25) as r:
                    total = int(r.headers.get("Content-Length") or 0)
                    nm = name or ie_dl_name(r.geturl() or url, r.headers.get("Content-Disposition") or "")
                    state["name"] = nm
                    state["total"] = total
                    while True:
                        chunk = r.read(262144)
                        if not chunk:
                            break
                        buf.extend(chunk)
                        got = len(buf)
                        if total:
                            state["pct"] = min(99, int(got * 100 / total))
                            state["msg"] = "%.2f / %.2f MB" % (got / 1048576.0, total / 1048576.0)
                        else:
                            state["msg"] = "已下载 %.2f MB" % (got / 1048576.0)
                nm = app.add_dl_file(["C:", "下载"], nm, bytes(buf))
                state["name"] = nm
                state["path"] = "C:\\下载\\" + nm
                state["pct"] = 100
                state["done"] = True
                rec.update(name=nm, status="已完成", size=len(buf), path=state["path"])
            except Exception as exc:
                state["err"] = str(exc) or exc.__class__.__name__
                state["done"] = True
                rec.update(status="失败", error=str(exc)[:80])

        threading.Thread(target=work, daemon=True).start()

        def poll():
            try:
                if parent is not None and dwin is not None and getattr(dwin, "alive", False):
                    lbls["name"].configure(text=(state.get("name") or "文件")[:48])
                    lbls["msg"].configure(text=state.get("msg") or "")
                    pc = max(0, min(100, int(state.get("pct") or 0)))
                    lbls["pct"].configure(text="%d%%" % pc)
                    bar = lbls["bar"]
                    bar.delete("all")
                    wpx = int(380 * pc / 100.0)
                    x = 2
                    while x < wpx:
                        bar.create_rectangle(x, 2, min(wpx, x + 7), 16, fill="#2F7BE0", outline="")
                        x += 9
            except Exception:
                pass
            if not state.get("done"):
                if dwin is not None and getattr(dwin, "alive", False):
                    try:
                        dwin.after(150, poll)
                    except Exception:
                        pass
                return
            try:
                if dwin is not None and dwin.alive:
                    dwin.close()
            except Exception:
                pass
            if state.get("err"):
                app.msgbox("文件下载", "下载失败：\n" + str(state["err"])[:300], "error")
                return
            pth = state.get("path") or ""
            nm = state.get("name") or ""

            def act(res, nm=nm):
                if res == "run":
                    for ff in list(app.dl_files):
                        if ff.get("name") == nm and (ff.get("path") or [])[-1:] == ["下载"]:
                            app.open_dl_file(ff)
                            break
                elif res == "open":
                    try:
                        app.open_app("mycomputer", view=dict(kind="drive", path=["C:", "下载"]))
                    except Exception:
                        pass
            app.msgbox("文件下载", "下载完成：%s\n\n已保存到模拟系统：%s\n（保存在存档 win7_save.json 里，重启后仍在）\n\n是否立即运行该文件？（会在真实 Windows 上安装/打开）" % (nm, pth), "info",
                       buttons=[("立即运行", "run", True), ("打开所在文件夹", "open", False), ("关闭", "close", False)], on_result=act)

        poll()

    # ---- network loading (background thread -> polled on the Tk thread)
    def open_url(url, push=True, force_reader=False):
        if not force_reader and url.startswith(("http://", "https://")) and ie_is_download(url):
            start_download(url)
            return
        if not force_reader and url.startswith(("http://", "https://")):
            if embed_alive():
                embed_cmd("url:" + url)
                stat_lbl.configure(text="正在用真 IE 内核打开网页...")
                return
            if ie_kernel_available():
                if start_embed(url, push):
                    return
                if launch_qtweb(url):
                    show(dict(kind="qt", url=url, title="真 IE 内核"), push=push)
                    return
        st["job"] += 1
        myjob = st["job"]
        stat_lbl.configure(text="\u6b63\u5728\u6253\u5f00\u7f51\u9875 " + truncate(url, F(8), 260) + " ...")
        win.set_title("\u6b63\u5728\u6253\u5f00\u7f51\u9875... - Microsoft Internet Explorer")

        def work():
            res = ie_fetch(url)

            def done():
                if myjob != st["job"] or not win.alive:
                    return
                on_fetched(url, res, push)

            st["todo"].append(done)

        threading.Thread(target=work, daemon=True).start()

    def on_fetched(url, res, push):
        if not res["ok"]:
            show(dict(kind="error", url=url, why=res.get("err") or ("HTTP %s" % res.get("status", ""))), push=push)
            return
        ctype = res["ctype"]
        data = res["data"]
        final = res["url"] or url
        if ctype.startswith("image/"):
            maxw = max(200, st["W"] - 60)
            photo = _ie_make_photo(page, data, maxw)
            show(dict(kind="webimg", url=final, title=os.path.basename(final.split("?")[0]) or "\u56fe\u7247", photo=photo), push=push)
            return
        if "pdf" in ctype or "application/octet-stream" in ctype:
            show(dict(kind="page", url=final, title=os.path.basename(final.split("?")[0]) or final,
                      text="\u6b64\u5730\u5740\u8fd4\u56de\u7684\u662f\u4e0b\u8f7d\u6587\u4ef6\uff08%s\uff0c%d \u5b57\u8282\uff09\uff0c\n\u590d\u523b\u7248 Internet Explorer \u4ec5\u80fd\u6d4f\u89c8\u7f51\u9875\u6587\u672c\u4e0e\u56fe\u7247\uff0c\u4e0d\u652f\u6301\u4e0b\u8f7d\u4e0e PDF\u3002" % (ctype, len(data))), push=push)
            return
        text = ie_decode(data, ctype)
        title, blocks = ie_parse_html(text)
        if not title:
            title = urllib.parse.urlparse(final).netloc or final
        low = text.lower()
        vlen = sum(len("".join(t for t, f, h in b[2]).strip()) for b in blocks if b[0] != "img")
        if vlen < 40 and ("<script" in low or "byted_acrawler" in low or "__ac_nonce" in low) and len(text) > 800:
            show(dict(kind="needsjs", url=final, title=title[:80],
                      host=urllib.parse.urlparse(final).netloc or final), push=push)
            return
        if not blocks:
            blocks = [("p", 0, [("\uff08\u6b64\u9875\u9762\u6ca1\u6709\u53ef\u663e\u793a\u7684\u6587\u672c\u5185\u5bb9\uff09", "i", None)])]
        show(dict(kind="web", url=final, title=title[:120], blocks=blocks, status=res["status"]), push=push)

    def poll_jobs():
        while st["todo"]:
            fn = st["todo"].pop(0)
            try:
                fn()
            except Exception:
                pass
        poll_embed()
        if win.alive:
            win.after(60, poll_jobs)

    def on_go():
        go(addr_var.get())

    def set_engine(key, redraw=True):
        if key not in IE_SEARCH_MAP:
            return
        st["engine"] = key
        engine_var.set(IE_SEARCH_MAP[key][0])
        try:
            app.save["ie_search_engine"] = key
            app.persist()
        except Exception:
            pass
        if redraw and st.get("page", {}).get("kind") == "search":
            draw_page()

    def on_engine_label(label):
        for k, lab, _u in IE_SEARCH_ENGINES:
            if lab == label:
                set_engine(k)
                return

    def go(text):
        t = (text or "").strip()
        if not t:
            return
        eng = st.get("engine") or "bing"
        parts = t.split(None, 1)
        if len(parts) == 2 and parts[0].lower() in IE_SEARCH_ALIASES:
            eng = IE_SEARCH_ALIASES[parts[0].lower()]
            t = parts[1].strip()
            if not t:
                return
        low = t.lower()
        if low == "about:blank":
            navigate(dict(kind="blank"))
            return
        if low in ("about:home", "home"):
            navigate(dict(kind="home"))
            return
        if low.startswith("file://"):
            p = urllib.parse.unquote(t[7:])
            if p.startswith("/") and len(p) > 2 and p[2] == ":":
                p = p[1:]
            if os.path.isfile(p):
                navigate(dict(kind="local", path=p))
            else:
                show(dict(kind="error", url=t, why="\u627e\u4e0d\u5230\u6587\u4ef6"), push=True)
            return
        u = ie_norm_url(t, eng)
        if u.startswith(("http://", "https://", "ftp://")):
            open_url(u)
        else:
            navigate(dict(kind="error", url=t, why="\u65e0\u6cd5\u8bc6\u522b\u7684\u5730\u5740"))

    def start_qt_install():
        if st.get("installing"):
            stat_lbl.configure(text="正在安装真 IE 内核，请稍候...")
            return
        st["installing"] = True
        stat_lbl.configure(text="正在安装真 IE 内核（PyQt6 + PyQt6-WebEngine）...")
        show(dict(kind="installing", url="", title="正在安装真 IE 内核"), push=False)

        def work():
            ok, msg = qtweb_install()

            def done():
                st["installing"] = False
                if ok and ie_kernel_available():
                    app.msgbox("真 IE 内核", "真 IE 内核安装完成！\n\n现在在地址栏输入网址（如 www.douyin.com）\n会用 Chromium 内核窗口打开，可显示视频与脚本网页。", "info")
                    draw_page()
                else:
                    show(dict(kind="needsjs", url="", title="安装失败", host=""), push=False)
                    app.msgbox("真 IE 内核", "安装失败。\n" + (msg or "")[:400] + "\n\n也可以手动在命令行执行：\npython -m pip install --no-index --find-links wheels PyQt6 PyQt6-WebEngine", "error")

            st["todo"].append(done)

        threading.Thread(target=work, daemon=True).start()

    def open_with_qt(u=None):
        u = (u or st["page"].get("url") or "").strip()
        if not u.startswith(("http://", "https://")):
            stat_lbl.configure(text="当前页面没有可以用真内核打开的网址")
            return
        if not ie_kernel_available():
            start_qt_install()
            return
        if embed_alive():
            embed_cmd("url:" + u)
            return
        if start_embed(u, False):
            return
        if launch_qtweb(u):
            show(dict(kind="qt", url=u, title="真 IE 内核"), push=False)
        else:
            stat_lbl.configure(text="无法启动真 IE 内核窗口")

    def open_external(u=None):
        u = (u or st["page"].get("url") or "").strip()
        if not u.startswith(("http://", "https://")):
            stat_lbl.configure(text="\u5f53\u524d\u9875\u9762\u6ca1\u6709\u53ef\u6253\u5f00\u7684\u7f51\u5740")
            return
        try:
            import webbrowser
            ok = webbrowser.open(u, new=2)
            stat_lbl.configure(text="\u5df2\u8c03\u7528\u7cfb\u7edf\u6d4f\u89c8\u5668\u6253\u5f00\u6b64\u7f51\u5740" if ok else "\u672a\u80fd\u627e\u5230\u7cfb\u7edf\u6d4f\u89c8\u5668")
        except Exception:
            stat_lbl.configure(text="\u672a\u80fd\u8c03\u7528\u7cfb\u7edf\u6d4f\u89c8\u5668")

    def refresh():
        if embed_alive():
            embed_cmd("refresh")
            return
        pg = st["page"]
        if pg.get("kind") in ("web", "webimg", "needsjs") and pg.get("url", "").startswith(("http://", "https://")):
            open_url(pg["url"], push=False)
        else:
            draw_page()

    addr_entry.bind("<Return>", lambda e: on_go())
    engine_var.set(IE_SEARCH_MAP.get(st.get("engine"), IE_SEARCH_MAP["bing"])[0])

    def link(x, y, text, cb, size=10, anchor="w"):
        f = F(size)
        item = page.create_text(x, y, text=text, anchor=anchor, fill="#1A4FD0", font=f)
        bb = page.bbox(item)
        page.create_line(bb[0], bb[3] - 1, bb[2], bb[3] - 1, fill="#1A4FD0")
        st["links"].append((bb[0] - 3, bb[1] - 3, bb[2] + 3, bb[3] + 3, cb))
        return bb[3] - bb[1]

    def draw_page():
        c = page
        for wd in st["widgets"]:
            try:
                wd.destroy()
            except Exception:
                pass
        st["widgets"] = []
        c.delete("all")
        st["links"] = []
        c.update_idletasks()
        W = c.winfo_width()
        if W < 100:
            W = max(640, win.w - 32)
        st["W"] = W
        pg = st["page"]
        kind = pg["kind"]
        url = pg.get("url", "")
        title = "Microsoft Internet Explorer"
        if kind == "home":
            title = "\u6b22\u8fce\u4f7f\u7528 Internet Explorer"
            url = "about:home"
            hgrad(c, 0, 0, W, 84, [(0.0, "#1B59C4"), (0.5, "#3F88E4"), (1.0, "#A9D3F7")])
            c.create_text(28, 30, text="\u6b22\u8fce\u4f7f\u7528 Internet Explorer", anchor="w", fill="#FFFFFF", font=(UI_FONT, 19, "bold"))
            c.create_text(28, 60, text="\u66f4\u5feb\u901f\u3001\u66f4\u5b89\u5168\u3001\u66f4\u7b80\u5355", anchor="w", fill="#DCEBFF", font=F(10))
            c.create_text(W - 22, 46, text="Microsoft", anchor="e", fill="#FFFFFF", font=("DejaVu Sans", 16, "bold"))
            y = 108
            home_lines = ["\u5728\u4e0b\u65b9\u5730\u5740\u680f\u8f93\u5165\u7f51\u5740\uff08\u5982 example.com\uff09\u6216\u5173\u952e\u8bcd\u56de\u8f66\uff1a",
                          "\u00b7 \u8f93\u5165\u7f51\u5740\u53ef\u4ee5\u6253\u5f00\u771f\u5b9e\u7f51\u9875\uff08\u7eaf\u6587\u672c\u3001\u94fe\u63a5\u3001\u56fe\u7247\uff09",
                          "\u00b7 \u8f93\u5165\u5173\u952e\u8bcd\u56de\u8f66\u4f1a\u7528\u5f53\u524d\u5f15\u64ce\u641c\u7d22\uff08\u5fc5\u5e94/\u767e\u5ea6/\u8c37\u6b4c/\u641c\u72d7/360\uff09\u771f\u5b9e\u7ed3\u679c",
                          "\u00b7 \u5185\u7f6e\u9605\u8bfb\u5668\u4e0d\u6267\u884c JavaScript\uff0c\u4e0d\u652f\u6301\u89c6\u9891\u4e0e\u590d\u6742 CSS \u6392\u7248"]
            if ie_kernel_available():
                home_lines.append("\u00b7 \u5df2\u88c5\u771f IE \u5185\u6838\uff08Chromium\uff09\uff1a\u8f93\u5165\u7f51\u5740\u4f1a\u7528\u771f\u5185\u6838\u7a97\u53e3\u6253\u5f00\uff0c\u53ef\u663e\u793a\u6296\u97f3\u3001\u89c6\u9891\u7b49\u811a\u672c\u7f51\u9875")
            else:
                home_lines.append("\u00b7 \u672a\u88c5\u771f IE \u5185\u6838\uff1a\u83dc\u5355 \u5de5\u5177 \u2192 \u5b89\u88c5\u771f IE \u5185\u6838 \u540e\u53ef\u6253\u5f00\u6296\u97f3\u7b49\u811a\u672c\u7f51\u9875")
            for ln in home_lines:
                c.create_text(30, y, text=ln, anchor="w", fill="#222222", font=F(10))
                y += 24
            y += 14
            c.create_text(30, y, text="\u5e38\u7528\u94fe\u63a5", anchor="w", fill="#1A4DB0", font=F(10, True))
            y += 26
            y += link(44, y, "\u793a\u4f8b\u7f51\u7ad9 example.com\uff08\u8054\u7f51\uff09", lambda: go("https://example.com/")) + 12
            y += link(44, y, "Python \u5b98\u7f51 python.org\uff08\u8054\u7f51\uff09", lambda: go("https://www.python.org/")) + 12
            y += link(44, y, "\u641c\u7d22\u5f15\u64ce\uff08\u8054\u7f51\uff09", lambda: navigate(dict(kind="search"))) + 12
            y += link(44, y, "Microsoft Windows 7 \u4e3b\u9875\uff08\u672c\u5730\u6f14\u793a\uff09", lambda: navigate(dict(kind="xp"))) + 12
            y += link(44, y, "\u5173\u4e8e Internet Explorer", lambda: navigate(dict(kind="about"))) + 12
        elif kind == "xp":
            title = "Microsoft Windows 7 \u4e3b\u9875"
            hgrad(c, 0, 0, W, 70, [(0.0, "#2E8B2A"), (0.6, "#5FBF4A"), (1.0, "#C8ECB0")])
            c.create_text(28, 36, text="Windows 7 Professional", anchor="w", fill="#FFFFFF", font=("DejaVu Sans", 19, "bold"))
            y = 100
            for ln in ("Windows 7 \u662f Microsoft \u4e8e 2001 \u5e74\u53d1\u5e03\u7684\u7ecf\u5178\u64cd\u4f5c\u7cfb\u7edf\uff0c",
                       "\u4ee5 Luna \u84dd\u8272\u4e3b\u9898\u3001\u84dd\u5929\u767d\u4e91\u7eff\u8349\u5730\u58c1\u7eb8\u548c\u5f00\u59cb\u83dc\u5355\u95fb\u540d\u3002",
                       "\u672c\u9875\u9762\u662f\u590d\u523b\u7248\u5185\u7f6e\u7684\u672c\u5730\u6f14\u793a\u9875\u3002"):
                c.create_text(30, y, text=ln, anchor="w", fill="#222222", font=F(10))
                y += 26
            y += 10
            link(30, y, "\u2190 \u8fd4\u56de\u6b22\u8fce\u9875", lambda: navigate(dict(kind="home")))
        elif kind == "about":
            title = "\u5173\u4e8e Internet Explorer"
            url = "about:blank"
            y = 40
            for ln in ("\u5173\u4e8e Internet Explorer\uff08Python \u590d\u523b\u7248\uff09", "",
                       "\u7248\u672c: 8.0.6001.18702\uff08\u590d\u523b\uff09",
                       "\u5f15\u64ce: Python \u6807\u51c6\u5e93 urllib + html.parser\uff0ctkinter Canvas \u6392\u7248",
                       "\u652f\u6301: \u771f\u5b9e\u7f51\u9875\u6587\u672c\u3001\u94fe\u63a5\u3001\u56fe\u7247\uff08\u8fde\u63a5\u4e92\u8054\u7f51\u65f6\uff09",
                       "\u4e0d\u652f\u6301: JavaScript\u3001CSS \u5e03\u5c40\u3001\u89c6\u9891\u3001Cookie \u4e0e\u767b\u5f55",
                       "\u9700\u8981 JavaScript \u7684\u7f51\u9875\u4f1a\u63d0\u793a\uff0c\u53ef\u70b9\u51fb\u6309\u94ae\u7528\u7cfb\u7edf\u6d4f\u89c8\u5668\u6253\u5f00"):
                c.create_text(30, y, text=ln, anchor="w", fill="#222222", font=F(10, True if y == 40 else False))
                y += 28
            link(30, y + 10, "\u2190 \u8fd4\u56de\u6b22\u8fce\u9875", lambda: navigate(dict(kind="home")))
        elif kind == "search":
            ekey = st.get("engine") if st.get("engine") in IE_SEARCH_MAP else "bing"
            elabel, eurl = IE_SEARCH_MAP[ekey]
            title = elabel + "\u641c\u7d22"
            url = eurl
            hgrad(c, 0, 0, W, 76, [(0.0, "#1B59C4"), (0.6, "#3F88E4"), (1.0, "#9CCCF5")])
            c.create_text(28, 38, text=elabel + "\uff08\u8054\u7f51\u771f\u5b9e\u641c\u7d22\uff09", anchor="w", fill="#FFFFFF", font=(UI_FONT, 18, "bold"))
            ex = 28
            for ek, el, _eu in IE_SEARCH_ENGINES:
                eb = XPButton(c, el, command=(lambda kk: (lambda: set_engine(kk)))(ek), width=62, height=22)
                if ek == ekey:
                    eb.fill = "#FFD75E"
                    eb._redraw()
                c.create_window(ex, 84, window=eb, anchor="nw")
                st["widgets"].append(eb)
                ex += 68
            ent = tk.Entry(c, font=F(10), bg="#FFFFFF", relief="flat", highlightthickness=1,
                           highlightbackground="#7F9DB9", highlightcolor="#316AC5")
            c.create_window(28, 122, window=ent, width=336, height=26, anchor="nw")
            btn = XPButton(c, "\u641c\u7d22", command=lambda: (ent.get().strip() and go(ent.get().strip())), width=62, height=24)
            c.create_window(370, 122, window=btn, anchor="nw")
            ent.bind("<Return>", lambda e: (ent.get().strip() and go(ent.get().strip())))
            st["widgets"] += [ent, btn]
            c.create_text(30, 164, text="\u8f93\u5165\u5173\u952e\u8bcd\u540e\u56de\u8f66\uff0c\u5c06\u7528" + elabel + "\u641c\u7d22\u771f\u5b9e\u7f51\u9875\uff08\u9700\u8981\u8054\u7f51\uff09\uff1a", anchor="w", fill="#222222", font=F(10))
            y = 180
            for q in ("Windows 7", "Python tkinter \u6559\u7a0b", "\u626b\u96f7 \u73a9\u6cd5", "\u7eb8\u724c \u63a5\u9f99"):
                y += link(44, y, q, (lambda qq: (lambda: go(qq)))(q)) + 10
            link(30, y + 16, "\u2190 \u8fd4\u56de\u6b22\u8fce\u9875", lambda: navigate(dict(kind="home")))
        elif kind == "local":
            path = pg.get("path", "")
            title = os.path.basename(path)
            url = "file://" + path
            t = read_text_file(path) or ""
            c.create_text(24, 24, text=title, anchor="nw", fill="#111111", font=F(11, True))
            c.create_text(24, 54, text=t, anchor="nw", fill="#222222", font=F(10), width=max(200, W - 48), justify="left")
        elif kind == "error":
            title = "\u65e0\u6cd5\u663e\u793a\u7f51\u9875"
            shown = url or "http://www.example.com/"
            c.create_text(28, 36, text="\u65e0\u6cd5\u663e\u793a\u7f51\u9875", anchor="w", fill="#000000", font=(UI_FONT, 19, "bold"))
            c.create_line(28, 62, W - 28, 62, fill="#CCCCCC")
            c.create_text(28, 88, text="Internet Explorer \u65e0\u6cd5\u663e\u793a\u8be5\u7f51\u9875", anchor="w", fill="#000000", font=F(11, True))
            c.create_text(28, 118, text="\u60a8\u6b63\u5728\u67e5\u627e\u7684\u7f51\u9875\u53ef\u80fd\u6682\u65f6\u4e0d\u53ef\u7528\uff0c\u6216\u8005\u7f51\u7ad9\u7684\u6280\u672f\u95ee\u9898\u5bfc\u81f4\u3002", anchor="w", fill="#222222", font=F(10))
            y = 150
            c.create_text(28, y, text="\u60a8\u53ef\u4ee5\u5c1d\u8bd5\u4ee5\u4e0b\u64cd\u4f5c:", anchor="w", fill="#222222", font=F(10))
            for ln in ("\u00b7 \u68c0\u67e5\u5730\u5740\u680f\u4e2d\u952e\u5165\u7684\u7f51\u5740\u662f\u5426\u6b63\u786e",
                       "\u00b7 \u5355\u51fb\u201c\u5237\u65b0\u201d\u6309\u94ae\u91cd\u8bd5\uff08\u6309 F5\uff09",
                       "\u00b7 \u68c0\u67e5\u60a8\u7684\u7f51\u7edc\u8fde\u63a5\u662f\u5426\u6b63\u5e38",
                       "\u00b7 \u90e8\u5206\u7f51\u7ad9\u4f1a\u62d2\u7edd\u975e\u6d4f\u89c8\u5668\u5ba2\u6237\u7aef\u8bbf\u95ee"):
                y += 24
                c.create_text(40, y, text=ln, anchor="w", fill="#222222", font=F(10))
            y += 36
            c.create_text(28, y, text="\u627e\u4e0d\u5230\u670d\u52a1\u5668\u6216 DNS \u9519\u8bef  (%s)%s" % (
                shown, ("  " + str(pg.get("why"))) if pg.get("why") else ""), anchor="w", fill="#555555", font=F(9))
            link(28, y + 36, "\u2190 \u8fd4\u56de\u6b22\u8fce\u9875", lambda: navigate(dict(kind="home")))
        elif kind == "needsjs":
            title = pg.get("title") or "\u6b64\u7f51\u9875\u9700\u8981 JavaScript"
            c.create_text(28, 34, text="\u6b64\u7f51\u9875\u9700\u8981 JavaScript", anchor="w", fill="#000000", font=(UI_FONT, 19, "bold"))
            c.create_line(28, 62, W - 28, 62, fill="#CCCCCC")
            c.create_text(28, 92, text="Internet Explorer\uff08Python \u590d\u523b\u7248\uff09\u4e0d\u6267\u884c JavaScript\uff0c\u65e0\u6cd5\u663e\u793a\u8fd9\u4e2a\u7f51\u9875\u3002", anchor="w", fill="#222222", font=F(10))
            c.create_text(28, 122, text="\u7ad9\u70b9 %s \u7684\u9875\u9762\u7531\u811a\u672c\u52a8\u6001\u751f\u6210\uff08\u5982\u6296\u97f3\u3001B \u7ad9\u3001\u5fae\u535a\u7b49\uff09\uff0c\u9700\u8981\u5b8c\u6574\u6d4f\u89c8\u5668\u624d\u80fd\u663e\u793a\u4e0e\u64ad\u653e\u89c6\u9891\u3002" % (pg.get("host") or ""), anchor="w", fill="#222222", font=F(10))
            c.create_text(28, 154, text="\u53ef\u9009\uff1a\u7528\u771f IE \u5185\u6838\uff08Chromium\uff0c\u53ef\u6267\u884c JavaScript \u4e0e\u64ad\u653e\u89c6\u9891\uff09\u6216\u7535\u8111\u81ea\u5e26\u7684\u6d4f\u89c8\u5668\u6253\u5f00\uff1a", anchor="w", fill="#222222", font=F(10))
            btn = XPButton(c, "用真 IE 内核打开" if ie_kernel_available() else "安装真 IE 内核(离线)", command=(lambda u=pg.get("url", ""): open_with_qt(u)), width=150, height=26)
            c.create_window(28, 180, window=btn, anchor="nw")
            st["widgets"].append(btn)
            btn2 = XPButton(c, "用系统浏览器打开", command=lambda u=pg.get("url", ""): open_external(u), width=132, height=26)
            c.create_window(202, 180, window=btn2, anchor="nw")
            st["widgets"].append(btn2)
            c.create_text(28, 228, text=pg.get("url", ""), anchor="w", fill="#1A4FD0", font=F(9))
            link(28, 262, "\u2190 \u8fd4\u56de\u6b22\u8fce\u9875", lambda: navigate(dict(kind="home")))
        elif kind == "qtembed":
            title = pg.get("title") or "\u771f IE \u5185\u6838"
            c.create_text(24, 30, text="\u6b63\u5728\u7528\u771f IE \u5185\u6838\uff08Chromium\uff09\u663e\u793a\u7f51\u9875...", anchor="w", fill="#555555", font=F(10))
        elif kind == "qt":
            title = "真 IE 内核 - Microsoft Internet Explorer"
            c.create_text(28, 34, text="已用真 IE 内核（Chromium）打开此网址", anchor="w", fill="#000000", font=(UI_FONT, 17, "bold"))
            c.create_line(28, 62, W - 28, 62, fill="#CCCCCC")
            c.create_text(28, 92, text="网页已用真 IE 内核（Chromium）显示，支持 JavaScript、视频播放与登录；Windows 下内嵌在当前窗口内显示，其他系统为独立窗口。", anchor="w", fill="#222222", font=F(10))
            c.create_text(28, 122, text=pg.get("url", ""), anchor="w", fill="#1A4FD0", font=F(9))
            b1 = XPButton(c, "再次用真内核打开", command=lambda u=pg.get("url", ""): open_with_qt(u), width=124, height=26)
            c.create_window(28, 152, window=b1, anchor="nw")
            st["widgets"].append(b1)
            link(28, 206, "改用内置阅读器打开（不执行 JavaScript）", lambda u=pg.get("url", ""): open_url(u, push=False, force_reader=True))
            link(28, 232, "用系统浏览器打开", lambda u=pg.get("url", ""): open_external(u))
            link(28, 268, "\u2190 \u8fd4\u56de\u6b22\u8fce\u9875", lambda: navigate(dict(kind="home")))
        elif kind == "installing":
            title = "正在安装真 IE 内核"
            c.create_text(28, 34, text="正在安装真 IE 内核（PyQt6 + PyQt6-WebEngine）", anchor="w", fill="#000000", font=(UI_FONT, 17, "bold"))
            c.create_line(28, 62, W - 28, 62, fill="#CCCCCC")
            c.create_text(28, 92, text="优先从程序自带的 wheels 文件夹离线安装（约 152 MB，1~3 分钟）；没有自带安装包时才联网下载（约 220 MB）。", anchor="w", fill="#222222", font=F(10))
            c.create_text(28, 122, text="安装期间请保持本窗口打开，完成后会自动提示；安装完成后在地址栏输入网址即用 Chromium 内核打开。", anchor="w", fill="#222222", font=F(10))
        elif kind == "blank":
            title = "about:blank"
            url = "about:blank"
        elif kind == "web":
            title = pg.get("title") or url
            url = pg.get("url", "")
            ti = c.create_text(24, 18, text=title, anchor="nw", fill="#111111", font=F(15, True),
                               width=max(240, W - 48), justify="left")
            bb = c.bbox(ti)
            y = (bb[3] if bb else 44) + 6
            c.create_text(24, y, text=url, anchor="nw", fill="#2E7D32", font=F(8))
            y += 18
            c.create_line(24, y, W - 24, y, fill="#CCCCCC")
            y += 12
            draw_blocks(pg, y)
        elif kind == "webimg":
            title = pg.get("title", "\u56fe\u7247")
            url = pg.get("url", "")
            ph = pg.get("photo")
            if ph is not None:
                c.create_image(max(20, (W - ph[1]) // 2), 20, image=ph[0], anchor="nw")
            else:
                c.create_text(24, 24, text="\uff08\u65e0\u6cd5\u663e\u793a\u6b64\u56fe\u7247\uff09", anchor="nw", fill="#666666", font=F(10))
        elif kind == "page":
            title = pg.get("title", "")
            url = pg.get("url", "")
            c.create_text(28, 36, text=title, anchor="w", fill="#000000", font=(UI_FONT, 18, "bold"))
            c.create_line(28, 60, W - 28, 60, fill="#CCCCCC")
            c.create_text(28, 84, text=pg.get("text", ""), anchor="nw", fill="#222222", font=F(10), width=max(200, W - 56), justify="left")
            items = c.find_all()
            bottom = c.bbox(items[-1])[3] if items else 200
            link(28, bottom + 30, "\u2190 \u8fd4\u56de\u6b22\u8fce\u9875", lambda: navigate(dict(kind="home")))
        addr_var.set(url)
        win.set_title((title or "Microsoft Internet Explorer") + " - Microsoft Internet Explorer")
        stat_lbl.configure(text="\u65e0\u6cd5\u663e\u793a\u7f51\u9875" if kind == "error" else ("\u9700\u8981 JavaScript" if kind == "needsjs" else "\u5b8c\u6210"))
        c.update_idletasks()
        bb = c.bbox("all")
        total = (bb[3] + 30) if bb else 0
        c.configure(scrollregion=(0, 0, W, max(total, page.winfo_height())))
        c.yview_moveto(0)

    def show(pg, push=True):
        if pg.get("kind") != "qtembed" and st["emb"].get("holder") is not None:
            stop_embed()
        if push:
            st["hist"] = st["hist"][:st["hidx"] + 1]
            st["hist"].append(pg)
            st["hidx"] = len(st["hist"]) - 1
            try:
                if pg.get("kind") in ("web", "page", "webimg", "search", "error"):
                    _u = pg.get("url") or ("搜索：" + str(pg.get("q") or "")) or pg.get("kind")
                    _t = pg.get("title") or _u
                    hl = st.setdefault("history", [])
                    if not hl or hl[-1][1] != _u:
                        hl.append((time.strftime("%m-%d %H:%M"), _u, _t, pg))
                        del hl[:-150]
            except Exception:
                pass
        elif 0 <= st["hidx"] < len(st["hist"]):
            st["hist"][st["hidx"]] = pg
        st["page"] = pg
        draw_page()
        try:
            save_cur_tab()
            render_tabs()
        except Exception:
            pass

    def navigate(pg):
        show(pg, push=True)

    def on_page_click(e):
        for x0, y0, x1, y1, cb in reversed(st["links"]):
            if x0 <= e.x <= x1 and y0 <= e.y <= y1:
                cb()
                return

    def on_page_motion(e):
        over = any(x0 <= e.x <= x1 and y0 <= e.y <= y1 for x0, y0, x1, y1, cb in st["links"])
        cur = "hand2" if over else ""
        if str(page["cursor"]) != cur:
            page.configure(cursor=cur)

    page.bind("<Button-1>", on_page_click)
    page.bind("<Motion>", on_page_motion)
    def _tab_title(pg):
        k = pg.get("kind")
        if k == "home":
            return "欢迎页"
        if k == "search":
            return "搜索：" + str(pg.get("q") or pg.get("engine") or "")
        if k in ("web", "page", "webimg", "needsjs", "error", "about", "qt", "qtembed"):
            t = str(pg.get("title") or pg.get("url") or "").strip()
            return (t[:16] + "…") if len(t) > 17 else (t or "新标签页")
        return {"about": "关于", "installing": "安装内核", "blank": "空白页"}.get(k, "新标签页")

    def render_tabs():
        try:
            for w in tabbar.winfo_children():
                w.destroy()
        except Exception:
            return
        for i, tb_ in enumerate(st.get("tabs") or [st.get("cur", 0)]):
            if i >= len(st.get("tabs", [])):
                break
            cur = i == st.get("cur", 0)
            pg = st["tabs"][i].get("page") or {}
            b = tk.Button(tabbar, text=_tab_title(pg), font=F(8), relief="flat", bd=0, padx=8,
                          bg="#FFFFFF" if cur else "#C9D9EC", fg="#123A68" if cur else "#334E6B",
                          activebackground="#FFFFFF", command=lambda ii=i: switch_tab(ii))
            b.pack(side="left", padx=(2, 0), pady=2)
        nb = tk.Button(tabbar, text="＋", font=F(10, True), relief="flat", bd=0, padx=6, bg="#DCE6F2",
                       fg="#1F5FA8", command=lambda: new_tab())
        nb.pack(side="left", padx=2, pady=2)
        tk.Label(tabbar, text="Ctrl+T 新建 · Ctrl+W 关闭 · Ctrl+F 查找 · Ctrl+H 历史 · Ctrl+J 下载",
                 bg="#DCE6F2", fg="#5B7188", font=F(8)).pack(side="right", padx=8)

    def save_cur_tab():
        try:
            st["tabs"][st["cur"]] = dict(hist=st["hist"], hidx=st["hidx"], page=st["page"])
        except Exception:
            pass

    def load_tab(i):
        t = st["tabs"][i]
        st["hist"] = list(t.get("hist") or [])
        st["hidx"] = int(t.get("hidx", len(st["hist"]) - 1))
        st["page"] = t.get("page") or dict(kind="home")
        st["cur"] = i
        draw_page()
        render_tabs()

    def switch_tab(i):
        if i == st.get("cur") or i < 0 or i >= len(st.get("tabs") or []):
            return
        save_cur_tab()
        try:
            if embed_alive():
                stop_embed()
        except Exception:
            pass
        load_tab(i)

    def new_tab():
        save_cur_tab()
        try:
            if embed_alive():
                stop_embed()
        except Exception:
            pass
        st["tabs"].append(dict(hist=[dict(kind="home")], hidx=0, page=dict(kind="home")))
        load_tab(len(st["tabs"]) - 1)
        try:
            addr_entry.focus_set()
        except Exception:
            pass

    def close_tab():
        tabs = st.get("tabs") or []
        if len(tabs) <= 1:
            win.close()
            return
        i = st.get("cur", 0)
        del tabs[i]
        st["cur"] = max(0, i - 1)
        try:
            if embed_alive():
                stop_embed()
        except Exception:
            pass
        load_tab(st["cur"])

    def _dlg(title, w=420, h=260):
        d = tk.Toplevel(win)
        d.title(title)
        d.geometry("%dx%d" % (w, h))
        d.configure(bg="#ECE9D8")
        try:
            d.transient(app.root)
            d.grab_set()
        except Exception:
            pass
        return d

    def open_history():
        d = _dlg("历史记录", 540, 360)
        tk.Label(d, text="最近访问的网页（双击打开）", bg="#ECE9D8", fg="#123A68", font=F(10, True)).pack(anchor="w", padx=12, pady=(10, 4))
        lb = tk.Listbox(d, font=F(9), bg="#FFFFFF", selectbackground="#316AC5", selectforeground="#FFFFFF")
        lb.pack(fill="both", expand=True, padx=12, pady=4)
        hl = list(reversed(st.get("history") or []))

        def fill():
            lb.delete(0, "end")
            if not hl:
                lb.insert("end", "  （暂无历史记录）")
            for t, u, ti, _pg in hl:
                lb.insert("end", "  %s  %s" % (t, ti[:44]))

        def op(e=None):
            sel = lb.curselection()
            if not sel or not hl or sel[0] >= len(hl):
                return
            u = hl[sel[0]][1]
            d.destroy()
            go(u)
        lb.bind("<Double-Button-1>", op)
        fill()
        bf = tk.Frame(d, bg="#ECE9D8")
        bf.pack(fill="x", padx=12, pady=(0, 10))
        XPButton(bf, "打开", command=op, width=76, height=26).pack(side="left")
        XPButton(bf, "清空历史", command=lambda: (st.update(history=[]), hl.clear(), fill()), width=96, height=26).pack(side="left", padx=6)
        XPButton(bf, "关闭", command=d.destroy, width=76, height=26).pack(side="right")

    def add_favorite():
        u = addr_var.get().strip()
        if not u:
            u = "about:home"
        d = _dlg("添加到收藏夹", 420, 200)
        tk.Label(d, text="名称：", bg="#ECE9D8", font=F(9)).place(x=14, y=16)
        nv = tk.StringVar(value=(st.get("page", {}).get("title") or u)[:60])
        en = tk.Entry(d, textvariable=nv, font=F(9), width=44)
        en.place(x=70, y=16)
        tk.Label(d, text="网址：", bg="#ECE9D8", font=F(9)).place(x=14, y=48)
        uv = tk.StringVar(value=u)
        eu = tk.Entry(d, textvariable=uv, font=F(9), width=44)
        eu.place(x=70, y=48)

        def ok():
            name = (nv.get() or uv.get()).strip()
            url = (uv.get() or "").strip()
            if url:
                st.setdefault("favs", []).append(dict(name=name, url=url))
                app.notify("收藏夹", "已添加收藏：%s" % name)
            d.destroy()
        XPButton(d, "确定", command=ok, width=78, height=26).place(x=70, y=100)
        XPButton(d, "取消", command=d.destroy, width=78, height=26).place(x=160, y=100)
        en.focus_set()

    def open_favs():
        d = _dlg("收藏夹", 540, 360)
        tk.Label(d, text="收藏夹（双击打开）", bg="#ECE9D8", fg="#123A68", font=F(10, True)).pack(anchor="w", padx=12, pady=(10, 4))
        lb = tk.Listbox(d, font=F(9), bg="#FFFFFF", selectbackground="#316AC5", selectforeground="#FFFFFF")
        lb.pack(fill="both", expand=True, padx=12, pady=4)
        favs = st.setdefault("favs", [])

        def fill():
            lb.delete(0, "end")
            for f in favs:
                lb.insert("end", "  %s    %s" % (f["name"][:24], f["url"][:64]))

        def op(e=None):
            sel = lb.curselection()
            if not sel or sel[0] >= len(favs):
                return
            u = favs[sel[0]]["url"]
            d.destroy()
            if u == "about:home":
                navigate(dict(kind="home"))
            else:
                go(u)

        def dele():
            sel = lb.curselection()
            if sel and sel[0] < len(favs):
                favs.pop(sel[0])
                fill()
        lb.bind("<Double-Button-1>", op)
        fill()
        bf = tk.Frame(d, bg="#ECE9D8")
        bf.pack(fill="x", padx=12, pady=(0, 10))
        XPButton(bf, "打开", command=op, width=70, height=26).pack(side="left")
        XPButton(bf, "删除", command=dele, width=70, height=26).pack(side="left", padx=6)
        XPButton(bf, "添加当前页", command=lambda: (d.destroy(), add_favorite()), width=100, height=26).pack(side="left")
        XPButton(bf, "关闭", command=d.destroy, width=70, height=26).pack(side="right")

    def open_downloads():
        d = _dlg("下载管理器", 600, 360)
        tk.Label(d, text="下载记录（保存在模拟系统 C:\\下载）", bg="#ECE9D8", fg="#123A68", font=F(10, True)).pack(anchor="w", padx=12, pady=(10, 4))
        lb = tk.Listbox(d, font=F(9), bg="#FFFFFF", selectbackground="#316AC5", selectforeground="#FFFFFF")
        lb.pack(fill="both", expand=True, padx=12, pady=4)
        recs = st.setdefault("downloads", [])

        def fill():
            lb.delete(0, "end")
            if not recs:
                lb.insert("end", "  （暂无下载记录）")
            for r in reversed(recs):
                sz = ("%.1f KB" % (r.get("size", 0) / 1024.0)) if r.get("size") else "--"
                lb.insert("end", "  %s  %s  %s  %s" % (r.get("status", ""), sz, r.get("time", ""), r.get("name", "")[:36]))

        def op(e=None):
            sel = lb.curselection()
            if not sel or sel[0] >= len(recs):
                return
            r = list(reversed(recs))[sel[0]]
            for ff in app.dl_files:
                if ff.get("name") == r.get("name"):
                    d.destroy()
                    app.open_dl_file(ff)
                    return
            app.msgbox("下载管理器", "未找到该文件的模拟存档记录。", "info")
        lb.bind("<Double-Button-1>", op)
        fill()
        bf = tk.Frame(d, bg="#ECE9D8")
        bf.pack(fill="x", padx=12, pady=(0, 10))
        XPButton(bf, "打开文件", command=op, width=88, height=26).pack(side="left")
        XPButton(bf, "清空记录", command=lambda: (recs.clear(), fill()), width=88, height=26).pack(side="left", padx=6)
        XPButton(bf, "关闭", command=d.destroy, width=76, height=26).pack(side="right")

    def open_internet_options():
        d = _dlg("Internet 选项", 460, 250)
        tk.Label(d, text="代理服务器（留空表示直接连接，例如 http://127.0.0.1:7890）", bg="#ECE9D8", fg="#123A68", font=F(9, True)).place(x=14, y=14)
        pv = tk.StringVar(value=str(app.save.get("ie_proxy") or ""))
        ep = tk.Entry(d, textvariable=pv, font=F(9), width=50)
        ep.place(x=14, y=42)
        tk.Label(d, text="主页网址（新建标签页/主页按钮打开）", bg="#ECE9D8", fg="#123A68", font=F(9, True)).place(x=14, y=78)
        hv = tk.StringVar(value=str(app.save.get("ie_home") or ""))
        eh = tk.Entry(d, textvariable=hv, font=F(9), width=50)
        eh.place(x=14, y=104)
        tk.Label(d, text="支持 http:// 与 https:// 代理；保存后立即对内置阅读器与下载生效。", bg="#ECE9D8", fg="#5B7188", font=F(8)).place(x=14, y=132)

        def save():
            global IE_PROXY
            IE_PROXY = pv.get().strip()
            app.save["ie_proxy"] = IE_PROXY
            app.save["ie_home"] = hv.get().strip()
            try:
                app.persist()
            except Exception:
                pass
            stat_lbl.configure(text="Internet 选项已保存")
            d.destroy()
        XPButton(d, "确定", command=save, width=78, height=26).place(x=14, y=170)
        XPButton(d, "取消", command=d.destroy, width=78, height=26).place(x=104, y=170)

    def open_find():
        d = _dlg("查找", 400, 118)
        tk.Label(d, text="查找内容：", bg="#ECE9D8", font=F(9)).place(x=12, y=18)
        fv = tk.StringVar()
        ef = tk.Entry(d, textvariable=fv, font=F(9), width=32)
        ef.place(x=82, y=18)
        hits = [0, []]

        def clear_marks():
            for it, old in hits[1]:
                try:
                    page.itemconfigure(it, fill=old)
                except Exception:
                    pass
            hits[1] = []
            hits[0] = 0

        def do_find(e=None):
            clear_marks()
            q = fv.get().strip().lower()
            if not q:
                return
            for it in page.find_all():
                if page.type(it) != "text":
                    continue
                txt = str(page.itemcget(it, "text") or "")
                if q in txt.lower():
                    old = page.itemcget(it, "fill")
                    hits[1].append((it, old))
                    page.itemconfigure(it, fill="#E8590C")
            if not hits[1]:
                stat_lbl.configure(text="找不到 “%s”" % fv.get().strip())
                return
            hit = hits[0] % len(hits[1])
            hits[0] += 1
            it = hits[1][hit][0]
            bb = page.bbox(it)
            if bb:
                total = max(1.0, float(page.cget("scrollregion").split()[3]) if page.cget("scrollregion") else 1.0)
                page.yview_moveto(max(0.0, (bb[1] - 80) / total))
            stat_lbl.configure(text="找到 %d 处匹配（第 %d 处）" % (len(hits[1]), hit + 1))
        XPButton(d, "查找下一个", command=do_find, width=96, height=26).place(x=82, y=56)
        XPButton(d, "关闭", command=lambda: (clear_marks(), d.destroy()), width=70, height=26).place(x=190, y=56)
        ef.bind("<Return>", do_find)
        d.protocol("WM_DELETE_WINDOW", lambda: (clear_marks(), d.destroy()))
        ef.focus_set()

    def copy_url():
        try:
            app.root.clipboard_clear()
            app.root.clipboard_append(addr_var.get())
            stat_lbl.configure(text="已复制当前网址")
        except Exception:
            pass

    def _ie_cleanup():
        stop_embed()
        return True

    win.before_close = _ie_cleanup
    win.after(30, render_tabs)
    def _ie_bind(_seq, _fn):
        for _w in (win.canvas, win.content):
            try:
                _w.bind(_seq, _fn)
            except Exception:
                pass
    _ie_bind("<Control-t>", lambda e: new_tab())
    _ie_bind("<Control-T>", lambda e: new_tab())
    _ie_bind("<Control-w>", lambda e: close_tab())
    _ie_bind("<Control-W>", lambda e: close_tab())
    _ie_bind("<Control-f>", lambda e: open_find())
    _ie_bind("<Control-F>", lambda e: open_find())
    _ie_bind("<Control-h>", lambda e: open_history())
    _ie_bind("<Control-H>", lambda e: open_history())
    _ie_bind("<Control-j>", lambda e: open_downloads())
    _ie_bind("<Control-J>", lambda e: open_downloads())
    _ie_bind("<Control-d>", lambda e: add_favorite())
    _ie_bind("<Control-D>", lambda e: add_favorite())
    win.ie_nav = lambda url: go(url)
    win.ie_go = go
    win.ie_st = st
    win.ie_set_engine = set_engine
    draw_toolbar()
    navigate(dict(kind="home"))
    win.after(60, poll_jobs)


# ---------------------------------------------------------------- media player
W7_AUDIO_EXT = (".wav", ".mp3", ".m4a", ".ogg", ".flac", ".wma")
W7_VIDEO_EXT = (".mp4", ".avi", ".mkv", ".mov", ".wmv", ".webm", ".flv", ".m4v", ".mpg", ".mpeg")
W7_IMAGE_EXT = (".png", ".jpg", ".jpeg", ".gif", ".bmp")


def win7_media_kind(path):
    e = os.path.splitext(str(path or ""))[1].lower()
    if e in W7_AUDIO_EXT:
        return "audio"
    if e in W7_VIDEO_EXT:
        return "video"
    if e in W7_IMAGE_EXT:
        return "image"
    return ""


def win7_media_duration(path):
    e = os.path.splitext(str(path or ""))[1].lower()
    try:
        if e == ".wav":
            import wave
            with wave.open(path, "rb") as wf:
                fr = wf.getframerate()
                if fr:
                    return wf.getnframes() / float(fr)
            return 0.0
        if e == ".mp3":
            raw = open(path, "rb").read(131072)
            pos = 0
            if raw[:3] == b"ID3" and len(raw) >= 10:
                sz = ((raw[6] & 127) << 21) | ((raw[7] & 127) << 14) | ((raw[8] & 127) << 7) | (raw[9] & 127)
                pos = 10 + sz
            brs = [0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320, 0]
            srs = [44100, 48000, 32000, 0]
            for i in range(max(0, pos), min(len(raw) - 4, pos + 4096)):
                if raw[i] == 255 and (raw[i + 1] & 224) == 224:
                    ver = (raw[i + 1] >> 3) & 3
                    br = brs[(raw[i + 2] >> 4) & 15]
                    sr = srs[(raw[i + 2] >> 2) & 3]
                    if ver == 1 and br and sr:
                        flen = 144000 * br // sr
                        if flen > 0:
                            spf = 1152
                            total = os.path.getsize(path) - (i + pos)
                            return max(0.0, (total / float(flen)) * (spf / float(sr)))
            return 0.0
    except Exception:
        pass
    return 0.0


def _win7_mci(cmd):
    try:
        import ctypes
        buf = ctypes.create_unicode_buffer(512)
        err = ctypes.windll.winmm.mciSendStringW(cmd, buf, 511, 0)
        return int(err), buf.value
    except Exception as exc:
        return 1, str(exc)


class Win7AudioBackend:
    def __init__(self):
        self.mode = ""
        self.path = ""
        self.alias = "w7wmp_%d" % os.getpid()
        self.proc = None
        self.dur = 0.0
        self.base = 0.0
        self.started = 0.0
        self.paused_at = 0.0
        self.paused_total = 0.0

    def open(self, path, kind=""):
        self.close()
        self.path = path
        ext = os.path.splitext(path)[1].lower()
        if sys.platform.startswith("win"):
            for typ in ("", "mpegvideo", "waveaudio"):
                p = os.path.abspath(path).replace('"', "")
                cmd = 'open "%s" %s alias %s' % (p, ("type " + typ) if typ else "", self.alias)
                err, _ = _win7_mci(cmd)
                if err == 0:
                    self.mode = "mci"
                    _win7_mci("set %s time format milliseconds" % self.alias)
                    e2, txt = _win7_mci("status %s length" % self.alias)
                    try:
                        self.dur = max(0.0, float(txt) / 1000.0) if e2 == 0 else 0.0
                    except Exception:
                        self.dur = 0.0
                    if self.dur <= 0:
                        self.dur = win7_media_duration(path)
                    return self.dur
            if ext == ".wav":
                try:
                    import winsound
                    self.mode = "winsound"
                    self.dur = win7_media_duration(path)
                    return self.dur
                except Exception:
                    pass
        fp = shutil.which("ffplay")
        if fp:
            self.mode = "ffplay"
            self.dur = win7_media_duration(path)
            self.base = 0.0
            self._start_ffplay(0.0)
            return self.dur
        raise RuntimeError("当前系统没有可用的音频播放内核（Windows 需要 winmm，其他系统需要 ffplay）")

    def _start_ffplay(self, start=0.0):
        cmd = [shutil.which("ffplay") or "ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet"]
        if start and start > 0.2:
            cmd += ["-ss", "%.2f" % start]
        cmd.append(self.path)
        kw = {}
        if sys.platform.startswith("win"):
            kw["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        self.proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **kw)
        self.base = start
        self.started = time.time()
        self.paused_at = 0.0
        self.paused_total = 0.0

    def play(self):
        if self.mode == "mci":
            _win7_mci("play %s from 0" % self.alias)
        elif self.mode == "winsound":
            try:
                import winsound
                winsound.PlaySound(self.path, winsound.SND_FILENAME | winsound.SND_ASYNC)
            except Exception:
                pass
        elif self.mode == "ffplay":
            if self.proc is None or self.proc.poll() is not None:
                self._start_ffplay(self.base)
            else:
                self.resume()

    def pause(self):
        if self.mode == "mci":
            _win7_mci("pause %s" % self.alias)
        elif self.mode == "winsound":
            try:
                import winsound
                winsound.PlaySound(None, 0)
            except Exception:
                pass
        elif self.mode == "ffplay" and self.proc and self.proc.poll() is None:
            if sys.platform.startswith("win"):
                try:
                    self.proc.suspend()
                except Exception:
                    pass
            else:
                try:
                    os.kill(self.proc.pid, 19)
                except Exception:
                    pass
            self.paused_at = time.time()

    def resume(self):
        if self.mode == "mci":
            _win7_mci("resume %s" % self.alias)
        elif self.mode == "winsound":
            self.play()
        elif self.mode == "ffplay" and self.proc and self.proc.poll() is None:
            if sys.platform.startswith("win"):
                try:
                    self.proc.resume()
                except Exception:
                    pass
            else:
                try:
                    os.kill(self.proc.pid, 18)
                except Exception:
                    pass
            if self.paused_at:
                self.paused_total += time.time() - self.paused_at
                self.paused_at = 0.0

    def stop(self):
        if self.mode == "mci":
            _win7_mci("stop %s" % self.alias)
            _win7_mci("seek %s to 0" % self.alias)
        elif self.mode == "winsound":
            try:
                import winsound
                winsound.PlaySound(None, 0)
            except Exception:
                pass
        elif self.mode == "ffplay" and self.proc:
            try:
                self.proc.terminate()
            except Exception:
                pass
            self.proc = None
            self.base = 0.0

    def seek(self, sec):
        sec = max(0.0, float(sec))
        if self.dur > 0:
            sec = min(sec, max(0.0, self.dur - 0.2))
        if self.mode == "mci":
            ms = int(sec * 1000)
            _win7_mci("play %s from %d" % (self.alias, ms))
        elif self.mode == "ffplay":
            if self.proc:
                try:
                    self.proc.terminate()
                except Exception:
                    pass
            self._start_ffplay(sec)

    def position(self):
        if self.mode == "mci":
            err, txt = _win7_mci("status %s position" % self.alias)
            if err == 0:
                try:
                    return max(0.0, float(txt) / 1000.0)
                except Exception:
                    pass
            return 0.0
        if self.mode == "ffplay":
            t = self.base + (time.time() - self.started - self.paused_total)
            if self.paused_at:
                t -= (time.time() - self.paused_at)
            if self.dur > 0:
                t = min(t, self.dur)
            return max(0.0, t)
        return 0.0

    def is_done(self):
        if self.mode == "ffplay":
            return self.proc is None or self.proc.poll() is not None
        if self.mode == "mci":
            err, txt = _win7_mci("status %s mode" % self.alias)
            if err == 0 and str(txt).strip().lower() == "stopped":
                if self.dur > 0:
                    return self.position() >= max(0.0, self.dur - 0.4)
                return True
        return False

    def close(self):
        if self.mode == "mci":
            _win7_mci("stop %s" % self.alias)
            _win7_mci("close %s" % self.alias)
        elif self.mode == "winsound":
            try:
                import winsound
                winsound.PlaySound(None, 0)
            except Exception:
                pass
        elif self.mode == "ffplay" and self.proc:
            try:
                self.proc.terminate()
            except Exception:
                pass
        self.proc = None
        self.mode = ""
        self.path = ""


def win7_qtvideo_available():
    try:
        import importlib.util
        return importlib.util.find_spec("PyQt6.QtMultimediaWidgets") is not None
    except Exception:
        return False


def win7_launch_qtvideo(path):
    kw = {}
    if sys.platform.startswith("win"):
        kw["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    subprocess.Popen([sys.executable, os.path.abspath(__file__), "--qtvideo", os.path.abspath(path)],
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **kw)


def win7_open_video(path, prefer_kernel=False):
    path = os.path.abspath(path)
    if prefer_kernel:
        if win7_qtvideo_available():
            try:
                win7_launch_qtvideo(path)
                return "内置 Qt 视频内核"
            except Exception:
                pass
        raise RuntimeError("内置 Qt 视频内核不可用，请改用系统默认播放器")
    if sys.platform.startswith("win"):
        try:
            os.startfile(path)
            return "系统默认播放器"
        except Exception:
            if win7_qtvideo_available():
                try:
                    win7_launch_qtvideo(path)
                    return "内置 Qt 视频内核"
                except Exception:
                    pass
            raise
    xo = shutil.which("xdg-open")
    if xo:
        subprocess.Popen([xo, path], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return "系统默认播放器"
    if win7_qtvideo_available():
        try:
            win7_launch_qtvideo(path)
            return "内置 Qt 视频内核"
        except Exception:
            pass
    fp = shutil.which("ffplay")
    if fp:
        subprocess.Popen([fp, "-loglevel", "quiet", path], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return "FFplay 内核"
    raise RuntimeError("未找到系统默认播放器、内置 Qt 视频内核或 ffplay")


def run_qtvideo(path):
    try:
        from PyQt6.QtCore import QUrl, Qt
        from PyQt6.QtMultimedia import QMediaPlayer, QAudioOutput
        from PyQt6.QtMultimediaWidgets import QVideoWidget
        from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
                                     QPushButton, QSlider, QLabel, QFileDialog)
    except Exception as exc:
        sys.stderr.write("QtMultimedia unavailable: %s\n" % exc)
        return 2
    qapp = QApplication(sys.argv[:1] + ["win7video"])
    mw = QMainWindow()
    mw.resize(854, 520)
    mw.setWindowTitle("Windows Media Player 12 - 视频")
    cw = QWidget()
    lay = QVBoxLayout(cw)
    lay.setContentsMargins(4, 4, 4, 4)
    video = QVideoWidget()
    lay.addWidget(video, 1)
    bar = QHBoxLayout()
    btn_play = QPushButton("暂停")
    btn_stop = QPushButton("停止")
    btn_open = QPushButton("打开视频")
    sld = QSlider(Qt.Orientation.Horizontal)
    lab = QLabel("00:00 / 00:00")
    bar.addWidget(btn_play)
    bar.addWidget(btn_stop)
    bar.addWidget(sld, 1)
    bar.addWidget(lab)
    bar.addWidget(btn_open)
    lay.addLayout(bar)
    mw.setCentralWidget(cw)
    player = QMediaPlayer()
    audio = QAudioOutput()
    player.setAudioOutput(audio)
    player.setVideoOutput(video)

    def fmt(ms):
        s = max(0, int(ms or 0) // 1000)
        return "%02d:%02d" % (s // 60, s % 60)

    def load(p):
        player.setSource(QUrl.fromLocalFile(os.path.abspath(p)))
        mw.setWindowTitle("Windows Media Player 12 - " + os.path.basename(p))
        player.play()

    def toggle():
        stt = player.playbackState()
        if stt == QMediaPlayer.PlaybackState.PlayingState:
            player.pause()
            btn_play.setText("播放")
        else:
            player.play()
            btn_play.setText("暂停")

    def stop():
        player.stop()
        btn_play.setText("播放")

    def open_dlg():
        p, _ = QFileDialog.getOpenFileName(mw, "打开视频", "", "视频文件 (*.mp4 *.avi *.mkv *.mov *.wmv *.webm *.flv *.m4v);;所有文件 (*.*)")
        if p:
            load(p)

    def dur_changed(d):
        sld.setRange(0, max(0, int(d)))
        lab.setText("%s / %s" % (fmt(player.position()), fmt(d)))

    def pos_changed(p):
        if not sld.isSliderDown():
            sld.setValue(int(p))
        lab.setText("%s / %s" % (fmt(p), fmt(player.duration())))

    def seek_release():
        player.setPosition(int(sld.value()))

    btn_play.clicked.connect(toggle)
    btn_stop.clicked.connect(stop)
    btn_open.clicked.connect(open_dlg)
    player.durationChanged.connect(dur_changed)
    player.positionChanged.connect(pos_changed)
    sld.sliderReleased.connect(seek_release)
    if path and os.path.isfile(path):
        load(path)
    else:
        open_dlg()
    return qapp.exec()


def win7_media_allowed(app, path):
    """Only allow audio/video files stored inside the Windows 7 simulator."""
    try:
        real = os.path.realpath(str(path or ""))
        import tempfile
        roots = [app.fs_root, os.path.join(tempfile.gettempdir(), "winxp_dl")]
        for root in roots:
            rr = os.path.realpath(root)
            try:
                if os.path.commonpath([rr, real]) == rr:
                    return True
            except Exception:
                pass
    except Exception:
        pass
    return False


def build_wmp(win, opts):
    app = win.app
    playlist = []
    seen = set()

    def add_media(path, silent=True):
        try:
            p = os.path.abspath(str(path or ""))
        except Exception:
            return False
        if not p or not os.path.isfile(p):
            return False
        kind = win7_media_kind(p)
        if kind not in ("audio", "video"):
            if not silent:
                app.msgbox("Windows Media Player", "不支持的媒体格式：\n" + os.path.basename(p), "error")
            return False
        if not win7_media_allowed(app, p):
            if not silent:
                app.msgbox("Windows Media Player", "Windows Media Player 只能播放 Windows 7 模拟器内部的音频和视频（音乐、视频、我的文档、桌面或模拟器下载）。", "info")
            return False
        key = os.path.normcase(p)
        if key in seen:
            return False
        seen.add(key)
        playlist.append((os.path.basename(p), p, kind))
        return True

    def scan_dir(d):
        try:
            for n in sorted(os.listdir(d)):
                p = os.path.join(d, n)
                if os.path.isfile(p) and win7_media_kind(p) in ("audio", "video"):
                    add_media(p)
        except Exception:
            pass

    def scan_tree(root):
        for d in (app.music_dir(), app.video_dir(), app.doc_dir(), app.desk_dir()):
            scan_dir(d)

    scan_tree(app.fs_root)
    for p in (opts.get("paths") or []):
        add_media(p)
    if opts.get("path"):
        add_media(opts["path"])

    st = dict(playing=False, idx=0, t=0.0, dur=0.0, gen=0, W=526, backend=None, backend_path="",
              status="选择音频并点击播放；视频会用系统播放器或内置可选内核打开", video_label="", video_kernel=False)
    win.content.configure(bg="#1B1B1B")
    W = 526
    top = tk.Frame(win.content, bg="#2A2A2A", height=26)
    tk.Label(top, text="现在播放", bg="#2A2A2A", fg="#CCCCCC", font=F(8)).pack(side="left", padx=10)
    tk.Label(top, text="Windows Media Player 12", bg="#2A2A2A", fg="#888888", font=F(8)).pack(side="right", padx=10)
    viz = tk.Canvas(win.content, width=W, height=150, bg="#000000", highlightthickness=0, bd=0)
    ctrl = tk.Canvas(win.content, width=W, height=58, bg="#2A2A2A", highlightthickness=0, bd=0)
    pl_frame = tk.Frame(win.content, bg="#111111")
    lb = tk.Listbox(pl_frame, bg="#101010", fg="#DDDDDD", font=F(9), selectbackground="#2F6FD8",
                    selectforeground="#FFFFFF", highlightthickness=0, bd=0, activestyle="none", height=5)
    lb.pack(fill="both", expand=True, padx=6, pady=3)
    tools = tk.Frame(win.content, bg="#2A2A2A")
    top.pack(side="top", fill="x")
    viz.pack(side="top", padx=6, pady=(4, 0))
    ctrl.pack(side="top", padx=6, pady=(2, 0))
    pl_frame.pack(side="top", fill="both", expand=True, padx=6, pady=3)
    tools.pack(side="top", fill="x", padx=6, pady=(0, 5))

    def fmt_time(sec):
        sec = max(0, int(sec or 0))
        return "%d:%02d" % (sec // 60, sec % 60)

    def update_list():
        lb.delete(0, "end")
        for i, (name, p, kind) in enumerate(playlist):
            tag = "视频" if kind == "video" else "音频"
            d = win7_media_duration(p)
            ds = fmt_time(d) if d > 0 else "--:--"
            lb.insert("end", "  %02d. [%s] %s%s%s" % (i + 1, tag, name, " " * max(1, 24 - len(name)), ds))
        if playlist:
            idx = max(0, min(len(playlist) - 1, st["idx"]))
            st["idx"] = idx
            lb.selection_clear(0, "end")
            lb.selection_set(idx)

    def cur_item():
        if playlist and 0 <= st["idx"] < len(playlist):
            return playlist[st["idx"]]
        return None

    def stop_audio():
        b = st.get("backend")
        if b is not None:
            try:
                b.close()
            except Exception:
                pass
        st["backend"] = None
        st["backend_path"] = ""
        st["playing"] = False

    def draw_viz():
        c = viz
        c.delete("v")
        it = cur_item()
        ph = st["t"] * 3.2 + st["idx"] * 1.7
        n = 26
        bw = (W - 24) / float(n)
        isvid = bool(it and it[2] == "video")
        if not isvid:
            for i in range(n):
                if st["playing"]:
                    v = 0.12 + 0.88 * abs(math.sin(ph * 1.9 + i * 0.62) * math.sin(ph * 0.73 + i * 0.27) * math.sin(ph + i))
                else:
                    v = 0.08 + 0.10 * abs(math.sin(i * 0.9))
                h = max(2, int(v * 112))
                x0 = 12 + i * bw + 2
                x1 = 12 + (i + 1) * bw - 1
                c.create_rectangle(x0, 144 - h, x1, 144, fill=lerp("#1D55C8", "#FF9A2E", min(1.0, v * 1.25)),
                                   outline="", tags="v")
            title = it[0] if it else "未选择媒体"
            sub = ("正在播放" if st["playing"] else "已暂停") + "  ·  " + st.get("status", "")
        else:
            c.create_text(W // 2, 62, text="▶", fill="#F28C1E", font=("DejaVu Sans", 30, "bold"), tags="v")
            title = it[0] if it else "视频"
            sub = "视频文件 · 点击播放用系统播放器或内置视频内核打开"
        c.create_text(14, 16, text=title[:52], anchor="w", fill="#FFFFFF", font=(UI_FONT, 12, "bold"), tags="v")
        c.create_text(14, 36, text=sub[:68], anchor="w", fill="#9FB6D8", font=F(8), tags="v")
        if it and it[2] == "audio" and st.get("status"):
            c.create_text(14, 124, text=st["status"][:66], anchor="w", fill="#7F95B5", font=F(8), tags="v")

    def draw_ctrl():
        c = ctrl
        c.delete("all")
        cy = 28
        for key, x in (("prev", 28), ("play", 64), ("stop", 100), ("next", 136)):
            c.create_oval(x - 14, cy - 14, x + 14, cy + 14, fill="#3A3A3A", outline="#666666")
        c.create_polygon(20, cy, 28, cy - 6, 28, cy + 6, fill="#DDDDDD")
        c.create_rectangle(17, cy - 6, 19, cy + 6, fill="#DDDDDD", outline="")
        if st["playing"]:
            c.create_rectangle(57, cy - 7, 61, cy + 7, fill="#F28C1E", outline="")
            c.create_rectangle(67, cy - 7, 71, cy + 7, fill="#F28C1E", outline="")
        else:
            c.create_polygon(57, cy - 8, 74, cy, 57, cy + 8, fill="#F28C1E")
        c.create_rectangle(93, cy - 6, 107, cy + 2, fill="#DDDDDD", outline="")
        c.create_polygon(144, cy, 136, cy - 6, 136, cy + 6, fill="#DDDDDD")
        c.create_rectangle(145, cy - 6, 147, cy + 6, fill="#DDDDDD", outline="")
        sx0, sx1, sy = 172, W - 104, cy + 4
        c.create_line(sx0, sy, sx1, sy, fill="#555555", width=3)
        frac = min(1.0, st["t"] / st["dur"]) if st["dur"] > 0 else 0.0
        kx = sx0 + (sx1 - sx0) * frac
        c.create_line(sx0, sy, kx, sy, fill="#2F8BE8", width=3)
        c.create_rectangle(kx - 3, sy - 5, kx + 3, sy + 5, fill="#E8E8E8", outline="#333333")
        c.create_text(sx0, 10, text=fmt_time(st["t"]) if st["dur"] > 0 else "--:--", anchor="w",
                      fill="#AAAAAA", font=F(8))
        c.create_text(sx1, 10, text=fmt_time(st["dur"]) if st["dur"] > 0 else "--:--", anchor="e",
                      fill="#AAAAAA", font=F(8))
        c.create_text(W - 10, cy, text="🔊", anchor="e", fill="#CCCCCC", font=("DejaVu Sans", 11))

    def status_msg(msg):
        st["status"] = str(msg or "")
        draw_viz()

    def select_index(i, autoplay=False):
        if not playlist:
            return
        old = st["idx"]
        st["idx"] = i % len(playlist)
        if st["idx"] != old and st.get("backend") is not None:
            stop_audio()
        st["t"] = 0.0
        it = cur_item()
        st["dur"] = win7_media_duration(it[1]) if it else 0.0
        lb.selection_clear(0, "end")
        lb.selection_set(st["idx"])
        if autoplay:
            play_index(st["idx"])
        else:
            st["playing"] = False
            if it:
                if it[2] == "video":
                    status_msg("已选择视频：点击播放用系统播放器或内置视频内核打开")
                else:
                    status_msg("已选择音频：%s" % it[0])
            draw_ctrl()
            draw_viz()

    def play_index(i=None):
        if not playlist:
            status_msg("播放列表为空，请点击“打开媒体”添加音频或视频")
            return
        if i is not None and i != st["idx"]:
            select_index(i, False)
        it = cur_item()
        if not it:
            return
        name, path, kind = it
        if kind == "video":
            stop_audio()
            st["playing"] = False
            try:
                label = win7_open_video(path, prefer_kernel=bool(st.get("video_kernel")))
                st["video_label"] = label
                status_msg("已用%s打开视频：%s" % (label, name))
            except Exception as exc:
                status_msg("视频打开失败：%s" % str(exc)[:60])
                app.msgbox("Windows Media Player", "无法打开视频：\n%s\n\n%s" % (name, str(exc)[:200]), "error")
            draw_ctrl()
            draw_viz()
            return
        try:
            b = st.get("backend")
            if b is None or st.get("backend_path") != path or b.mode == "":
                stop_audio()
                b = Win7AudioBackend()
                dur = b.open(path, kind)
                st["backend"] = b
                st["backend_path"] = path
                st["dur"] = dur or win7_media_duration(path)
                b.play()
            else:
                if st["playing"]:
                    b.pause()
                    st["playing"] = False
                else:
                    b.resume()
                    st["playing"] = True
            st["playing"] = bool(st.get("backend") is not None)
            st["t"] = 0.0
            status_msg("正在播放（%s）" % ("MCI" if b.mode == "mci" else ("winsound" if b.mode == "winsound" else "ffplay")))
        except Exception as exc:
            stop_audio()
            status_msg("无法播放：%s" % str(exc)[:70])
            app.msgbox("Windows Media Player", "无法播放音频：\n%s\n\n%s" % (name, str(exc)[:200]), "error")
        draw_ctrl()
        draw_viz()

    def toggle_play():
        it = cur_item()
        if not it:
            status_msg("播放列表为空，请点击“打开媒体”添加音频或视频")
            return
        if it[2] == "video":
            play_index()
            return
        b = st.get("backend")
        if st["playing"] and b is not None:
            b.pause()
            st["playing"] = False
            status_msg("已暂停：%s" % it[0])
        elif b is not None and st.get("backend_path") == it[1]:
            b.resume()
            st["playing"] = True
            status_msg("正在播放（%s）" % ("MCI" if b.mode == "mci" else ("winsound" if b.mode == "winsound" else "ffplay")))
        else:
            play_index()
        draw_ctrl()
        draw_viz()

    def stop_playback():
        stop_audio()
        st["t"] = 0.0
        status_msg("已停止")
        draw_ctrl()
        draw_viz()

    def next_track():
        if not playlist:
            return
        ni = (st["idx"] + 1) % len(playlist)
        if playlist[ni][2] == "video":
            select_index(ni, False)
        else:
            select_index(ni, True)

    def prev_track():
        if not playlist:
            return
        ni = (st["idx"] - 1) % len(playlist)
        if playlist[ni][2] == "video":
            select_index(ni, False)
        else:
            select_index(ni, True)

    def ctrl_click(e):
        x, y = e.x, e.y
        if 6 < y < 48:
            if 14 <= x < 44:
                prev_track()
                return
            if 50 <= x < 80:
                toggle_play()
                return
            if 86 <= x < 116:
                stop_playback()
                return
            if 122 <= x < 152:
                next_track()
                return
        sx0, sx1 = 172, W - 104
        if sx0 - 4 <= x <= sx1 + 4 and 8 <= y <= 48:
            if st["dur"] <= 0:
                return
            sec = max(0.0, min(st["dur"] - 0.2, (x - sx0) / float(sx1 - sx0) * st["dur"]))
            st["t"] = sec
            b = st.get("backend")
            if b is not None and st.get("backend_path") == (cur_item() or (None, ""))[1]:
                try:
                    b.seek(sec)
                except Exception:
                    pass
            draw_ctrl()

    def on_pick(e=None):
        sel = lb.curselection()
        if sel:
            select_index(sel[0], False)

    def on_dbl(e=None):
        sel = lb.curselection()
        if sel:
            select_index(sel[0], False)
            play_index(sel[0])

    def open_media_dialog():
        before = len(playlist)
        scan_tree(app.fs_root)
        update_list()
        added = len(playlist) - before
        if added > 0:
            select_index(before, False)
            status_msg("已从模拟器媒体库添加 %d 个文件" % added)
        else:
            status_msg("模拟器媒体库已是最新（音乐/视频/我的文档/桌面）")

    def open_image_dialog():
        app.open_app("imageviewer")

    def open_folder_dialog():
        app.open_app("mymusic")

    XPButton(tools, "刷新媒体库", command=open_media_dialog, width=84, height=21).pack(side="left", padx=(0, 4))
    XPButton(tools, "我的音乐", command=open_folder_dialog, width=76, height=21).pack(side="left", padx=(0, 4))
    XPButton(tools, "打开图片", command=open_image_dialog, width=76, height=21).pack(side="left", padx=(0, 4))
    vid_mode_btn = XPButton(tools, "视频：系统", command=lambda: toggle_video_kernel(), width=92, height=21)
    vid_mode_btn.pack(side="left", padx=(0, 4))

    def toggle_video_kernel():
        if not win7_qtvideo_available():
            status_msg("当前 Python 未安装 PyQt6 QtMultimedia，继续使用系统默认播放器")
            return
        st["video_kernel"] = not bool(st.get("video_kernel"))
        try:
            vid_mode_btn.text = "视频：Qt内核" if st["video_kernel"] else "视频：系统"
            vid_mode_btn._state = "normal"
            vid_mode_btn._redraw()
        except Exception:
            pass
        status_msg("视频打开方式已切换为：%s" % ("内置 Qt 视频内核" if st["video_kernel"] else "系统默认播放器"))

    tk.Label(tools, text="WAV/MP3 · MP4", bg="#2A2A2A", fg="#888888", font=F(8)).pack(side="right")

    ctrl.bind("<Button-1>", ctrl_click)
    lb.bind("<<ListboxSelect>>", on_pick)
    lb.bind("<Double-Button-1>", on_dbl)
    update_list()
    if playlist:
        select_index(0, False)

    g = st["gen"]

    def tick():
        if g != st["gen"] or not win.alive:
            return
        b = st.get("backend")
        if st["playing"] and b is not None:
            try:
                pos = b.position()
                if pos is not None:
                    st["t"] = pos
                if b.is_done():
                    st["playing"] = False
                    if playlist and (st["dur"] <= 0 or st["t"] >= st["dur"] - 0.6):
                        next_track()
                    else:
                        status_msg("播放结束")
            except Exception:
                st["playing"] = False
        draw_viz()
        draw_ctrl()
        win.after(120, tick)

    def cleanup():
        stop_audio()
        st["gen"] += 1
        return True

    win.before_close = cleanup
    win.wmp_toggle = toggle_play
    win.wmp_state = st
    win.wmp_playlist = playlist
    win.wmp_add = add_media
    win.wmp_update = update_list
    win.wmp_play_index = play_index
    win.wmp_open_media = open_media_dialog
    win.wmp_open_image = open_image_dialog
    draw_viz()
    draw_ctrl()
    tick()


# ---------------------------------------------------------------- system properties
def build_sysprops(win, opts):
    app = win.app
    bf = tk.Frame(win.content, bg="#ECE9D8")
    bf.pack(side="bottom", fill="x", padx=10, pady=8)
    tabs = XPTabs(win.content)
    tabs.pack(side="top", fill="both", expand=True)
    p1 = tk.Frame(tabs.body, bg="#FFFFFF")
    p2 = tk.Frame(tabs.body, bg="#FFFFFF")
    tabs.add("常规", p1)
    tabs.add("计算机名", p2)

    c1 = tk.Canvas(p1, bg="#FFFFFF", highlightthickness=0, bd=0)
    c1.place(x=0, y=0, relwidth=1.0, relheight=1.0)
    is7 = bool(app.win7)
    if is7:
        draw_win7_logo(c1, 46, 34, 42)
    else:
        fl = asset_photo(c1, "img/flag.png", 52, 46)
        if fl is not None:
            c1.create_image(22, 12, image=fl, anchor="nw")
        else:
            draw_flag(c1, 24, 20, 46)
    c1.create_text(84, 34, text="Microsoft® Windows 7" if is7 else "Microsoft® Windows 7", anchor="w",
                   fill="#1A4F9E" if is7 else "#1A3F8F", font=("DejaVu Sans", 13, "bold"))
    c1.create_text(84, 58, text="Ultimate" if is7 else "Professional", anchor="w", fill="#444444", font=("DejaVu Sans", 10, "italic"))
    c1.create_line(24, 84, 370, 84, fill="#C8C8C8")
    if is7:
        used = max(int(app.save.get("win7_size_mb") or 9216), 9216)
        lines = [("系统:", True), ("    Microsoft Windows 7", False), ("    Ultimate 版本 (Build 7601: Service Pack 1)", False),
                 ("注册到:", True), ("    Administrator", False), ("    00330-80000-00000-AA123", False),
                 ("计算机:", True), ("    Intel(R) Core(TM) i3 CPU 2.93GHz", False),
                 ("    8192 MB 的内存", False), ("    硬盘空间: 最低 9 GB（已用 %d MB）" % used, False)]
        lines.append(("版本: 独立版（Windows 7 云端版）", False))
    else:
        lines = [("系统:", True), ("    Microsoft Windows 7", False), ("    Professional 版本 2002", False),
                 ("    Service Pack 3", False), ("注册到:", True), ("    Administrator", False),
                 ("    52273-640-0000356-23914", False), ("计算机:", True),
                 ("    Intel(R) Pentium(R) 4 CPU 2.40GHz", False), ("    512 MB 的内存", False)]
        if app.save.get("xp_small"):
            lines.append(("XP 小更新: 已安装（%s）" % app.save.get("xp_small"), False))
    y = 102
    for t, bold in lines:
        c1.create_text(26, y, text=t, anchor="w", fill="#000000", font=F(9, bold))
        y += 21

    c2 = tk.Canvas(p2, bg="#FFFFFF", highlightthickness=0, bd=0)
    c2.place(x=0, y=0, relwidth=1.0, relheight=1.0)
    c2.create_text(24, 24, text="Windows 使用以下信息在网络上标识您的计算机。", anchor="w", fill="#000000", font=F(9))
    y = 64
    for t, bold in [("计算机名:", True), ("    DANJIE-PC", False), ("", False),
                    ("完整计算机名:", True), ("    danjie-pc", False), ("", False),
                    ("工作组:", True), ("    WORKGROUP", False)]:
        c2.create_text(24, y, text=t, anchor="w", fill="#000000", font=F(9, bold))
        y += 22
    XPButton(p2, "更改...", command=lambda: app.msgbox(
        "计算机名称更改", "更改计算机名需要重新启动计算机。\n（此复刻版中计算机名固定为 DANJIE-PC）", "info", parent=None),
             width=78).place(x=24, y=y + 8)

    def _go_upgrade():
        win.close()
        app.show_upgrade_assistant(True)

    if not is7:
        XPButton(bf, "升级到 Windows 7", command=_go_upgrade, width=126).pack(side="left")
    else:
        XPButton(bf, "系统信息", command=app.show_win7_assistant_info, width=86).pack(side="left")
    XPButton(bf, "确定", command=win.close, width=76, default=True).pack(side="right", padx=(8, 0))
    XPButton(bf, "取消", command=win.close, width=76).pack(side="right", padx=(8, 0))
    XPButton(bf, "应用(A)", width=76, disabled=True).pack(side="right", padx=(8, 0))


# ---------------------------------------------------------------- display properties
WALLPAPERS = [("Windows 7", "win7"), ("雪湖日出", "win7_lake"),
              ("山涧瀑布", "win7_fall"), ("繁花", "win7_flower"), ("晨曦", "dawn")] + [
    ("Win7 高清壁纸 %02d" % i, "win7hd%02d" % i) for i in range(1, 32)]


def wallpaper_list():
    if FORCE_DRAWN:
        return [("Windows 7（自绘）", "win7"), ("晨曦（自绘）", "dawn")]
    return WALLPAPERS


def build_display(win, opts):
    app = win.app
    walls = wallpaper_list()
    bf = tk.Frame(win.content, bg="#ECE9D8")
    bf.pack(side="bottom", fill="x", padx=10, pady=8)
    tabs = XPTabs(win.content)
    tabs.pack(side="top", fill="both", expand=True)
    p1 = tk.Frame(tabs.body, bg="#FFFFFF")
    p2 = tk.Frame(tabs.body, bg="#FFFFFF")
    tabs.add("桌面", p1)
    tabs.add("设置", p2)

    prev_frame = tk.Frame(p1, bg="#808080")
    prev_frame.place(x=16, y=16)
    prev = tk.Canvas(prev_frame, width=176, height=124, bg="#3A6EA5", highlightthickness=0, bd=0)
    prev.pack(padx=2, pady=2)
    tk.Label(p1, text="背景(K):", bg="#FFFFFF", font=F(9)).place(x=218, y=14)
    lb = tk.Listbox(p1, font=F(9), bd=0, highlightthickness=1, highlightbackground="#A0A0A0",
                    selectbackground="#316AC5", selectforeground="#FFFFFF", activestyle="none")
    lb.place(x=218, y=36, width=164, height=152)
    sbw = tk.Scrollbar(p1, orient="vertical", command=lb.yview)
    lb.configure(yscrollcommand=sbw.set)
    sbw.place(x=382, y=36, width=16, height=152)

    cur_key = app.desktop.wallpaper

    def draw_preview(kind):
        prev.delete("all")
        draw_wallpaper(prev, 176, 124, kind)
        prev.create_rectangle(0, 0, 175, 123, outline="#555555")

    def on_sel(e=None):
        sel = lb.curselection()
        if sel:
            draw_preview(walls[sel[0]][1])

    for name, key in walls:
        lb.insert("end", "  " + name)
    for i, (name, key) in enumerate(walls):
        if key == cur_key:
            lb.selection_set(i)
    lb.bind("<<ListboxSelect>>", on_sel)
    draw_preview(cur_key)
    tk.Label(p1, text="选择一个背景图片，或单击“浏览”查找其他图片。", bg="#FFFFFF", fg="#666666", font=F(8)).place(x=16, y=200)
    XPButton(p1, "应用壁纸", command=lambda: apply(), width=80).place(x=316, y=196)

    def apply():
        sel = lb.curselection()
        if sel:
            app.desktop.set_wallpaper(walls[sel[0]][1])

    c2 = tk.Canvas(p2, bg="#FFFFFF", highlightthickness=0, bd=0)
    c2.place(x=0, y=0, relwidth=1.0, relheight=1.0)
    c2.create_text(24, 28, text="显示:", anchor="w", font=F(9), fill="#000000")
    c2.create_text(84, 28, text="即插即用监视器 (Python 虚拟显示器)", anchor="w", font=F(9), fill="#000000")
    c2.create_text(24, 60, text="屏幕分辨率", anchor="w", font=F(9, True), fill="#000000")
    c2.create_text(84, 84, text="%d x %d 像素" % (app.W, app.H), anchor="w", font=F(9), fill="#000000")
    c2.create_text(24, 120, text="颜色质量", anchor="w", font=F(9, True), fill="#000000")
    c2.create_text(84, 144, text="最高 (32 位)", anchor="w", font=F(9), fill="#000000")
    c2.create_text(24, 190, text="提示：默认全屏运行，按 F10 可随时切换全屏/窗口模式；\n也可用 --windowed --size 1024x768 以窗口方式启动。", anchor="w",
                   font=F(8), fill="#666666", justify="left")

    def ok():
        apply()
        win.close()

    XPButton(bf, "确定", command=ok, width=76, default=True).pack(side="right", padx=(8, 0))
    XPButton(bf, "取消", command=win.close, width=76).pack(side="right", padx=(8, 0))
    XPButton(bf, "应用(A)", command=apply, width=76).pack(side="right", padx=(8, 0))


# ---------------------------------------------------------------- solitaire
def build_solitaire(win, opts):
    app = win.app
    CW, CH = 64, 88
    W, H = 584, 440
    TX = [14 + i * 82 for i in range(7)]
    CY_TOP = 14
    TY = 116
    RANKS = ["", "A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K"]
    SUITS = ["♠", "♥", "♦", "♣"]
    RED = (1, 2)
    st = dict(stock=[], waste=[], found=[[], [], [], []], tab=[[] for _ in range(7)], sel=None, hits=[])
    cv = tk.Canvas(win.content, width=W, height=H, bg="#0A7A3C", highlightthickness=0, bd=0)
    cv.pack(padx=3, pady=3)
    win.content.configure(bg="#0A7A3C")

    def is_red(card):
        return card[1] in RED

    def is_run(cards):
        for i in range(len(cards) - 1):
            a, b = cards[i], cards[i + 1]
            if a[0] != b[0] + 1 or is_red(a) == is_red(b):
                return False
        return True

    def can_put_tab(card, col_cards):
        if not col_cards:
            return card[0] == 13
        top = col_cards[-1]
        return top[2] and is_red(top) != is_red(card) and top[0] == card[0] + 1

    def can_put_found(card, k):
        pile = st["found"][k]
        if not pile:
            return card[0] == 1
        top = pile[-1]
        return top[1] == card[1] and top[0] == card[0] - 1

    def draw_back(x, y):
        cv.create_polygon(rr_points(x + 3, y + 3, x + CW + 3, y + CH + 3, 6), fill="#052B15", outline="")
        cv.create_polygon(rr_points(x, y, x + CW, y + CH, 6), fill="#2F62C4", outline="#DCE6F5", width=2)
        cv.create_polygon(rr_points(x + 8, y + 8, x + CW - 8, y + CH - 8, 4), fill="#3D74D8", outline="#9FC0F0", width=1)
        cv.create_text(x + CW / 2, y + CH / 2, text="✦", fill="#CFE0FA", font=("DejaVu Sans", 14))

    def draw_face(x, y, card, hi=False):
        r, s = card[0], card[1]
        col = "#C8232C" if s in RED else "#111111"
        cv.create_polygon(rr_points(x + 3, y + 3, x + CW + 3, y + CH + 3, 6), fill="#052B15", outline="")
        cv.create_polygon(rr_points(x, y, x + CW, y + CH, 6), fill="#FFFFFF",
                          outline="#FFD23C" if hi else "#24487F", width=3 if hi else 1)
        cv.create_text(x + 7, y + 3, text=RANKS[r], anchor="nw", fill=col, font=("DejaVu Sans", 10, "bold"))
        cv.create_text(x + 7, y + 19, text=SUITS[s], anchor="nw", fill=col, font=("DejaVu Sans", 9))
        cv.create_text(x + CW / 2, y + CH / 2 + 6, text=SUITS[s], fill=col, font=("DejaVu Sans", 20))

    def draw_slot(x, y):
        cv.create_polygon(rr_points(x, y, x + CW, y + CH, 6), fill="#0B5F30", outline="#2E8F58", width=1)

    def draw():
        cv.delete("all")
        hits = []
        st["hits"] = hits
        if st["stock"]:
            draw_back(TX[0], CY_TOP)
        else:
            draw_slot(TX[0], CY_TOP)
            cv.create_text(TX[0] + CW / 2, CY_TOP + CH / 2, text="↻", fill="#2E8F58", font=("DejaVu Sans", 24))
        hits.append((TX[0], CY_TOP, TX[0] + CW, CY_TOP + CH, "stock", 0, 0))
        wx = TX[1]
        if not st["waste"]:
            draw_slot(wx, CY_TOP)
            hits.append((wx, CY_TOP, wx + CW, CY_TOP + CH, "waste_empty", 0, 0))
        else:
            show = st["waste"][-3:]
            for i, card in enumerate(show):
                draw_face(wx + i * 16, CY_TOP, card, hi=(st["sel"] == ("waste",) and i == len(show) - 1))
            lx = wx + (len(show) - 1) * 16
            hits.append((lx, CY_TOP, lx + CW, CY_TOP + CH, "waste", 0, 0))
        for k in range(4):
            fx = TX[3 + k]
            pile = st["found"][k]
            if not pile:
                draw_slot(fx, CY_TOP)
                hits.append((fx, CY_TOP, fx + CW, CY_TOP + CH, "found_empty", k, 0))
            else:
                draw_face(fx, CY_TOP, pile[-1], hi=(st["sel"] == ("found", k)))
                hits.append((fx, CY_TOP, fx + CW, CY_TOP + CH, "found", k, 0))
        for cidx in range(7):
            col = st["tab"][cidx]
            if not col:
                draw_slot(TX[cidx], TY)
                hits.append((TX[cidx], TY, TX[cidx] + CW, TY + CH, "tab_empty", cidx, 0))
                continue
            y = TY
            for i, card in enumerate(col):
                hi = bool(st["sel"] and st["sel"][0] == "tab" and st["sel"][1] == cidx and i >= st["sel"][2])
                if card[2]:
                    draw_face(TX[cidx], y, card, hi=hi)
                else:
                    draw_back(TX[cidx], y)
                hits.append((TX[cidx], y, TX[cidx] + CW, y + CH, "tab", cidx, i))
                y += 21 if card[2] else 13

    def sel_cards():
        s = st["sel"]
        if not s:
            return None
        if s[0] == "waste":
            return [st["waste"][-1]] if st["waste"] else None
        if s[0] == "found":
            k = s[1]
            return [st["found"][k][-1]] if st["found"][k] else None
        _, c, i = s
        return list(st["tab"][c][i:])

    def pop_selected():
        s = st["sel"]
        if s[0] == "waste":
            return [st["waste"].pop()]
        if s[0] == "found":
            return [st["found"][s[1]].pop()]
        _, c, i = s
        cards = st["tab"][c][i:]
        del st["tab"][c][i:]
        if st["tab"][c] and not st["tab"][c][-1][2]:
            st["tab"][c][-1][2] = True
        return cards

    def try_move(zone, a):
        cards = sel_cards()
        if not cards:
            return False
        ok = False
        if zone in ("found", "found_empty"):
            ok = len(cards) == 1 and can_put_found(cards[0], a)
        elif zone in ("tab", "tab_empty"):
            if zone == "tab" and st["sel"][0] == "tab" and st["sel"][1] == a:
                return False
            ok = can_put_tab(cards[0], st["tab"][a])
        if ok:
            moved = pop_selected()
            if zone in ("found", "found_empty"):
                st["found"][a].append(moved[0])
            else:
                st["tab"][a].extend(moved)
            st["sel"] = None
            return True
        return False

    def check_win():
        if all(len(f) == 13 for f in st["found"]):
            st["sel"] = None
            app.sol_wins += 1
            app.persist(force=True)
            msgbox(app, "纸牌", "恭喜你赢了！\n\n所有 52 张牌都已移入右上角的牌墩。\n这是本机累计赢下的第 %d 局（记录随存档保存）。" % app.sol_wins, "info",
                   buttons=[("再来一局", True, True), ("关闭", False, False)],
                   on_result=lambda r: new_game() if r else None)

    def hit_at(x, y):
        for r in reversed(st["hits"]):
            if r[0] <= x <= r[2] and r[1] <= y <= r[3]:
                return r
        return None

    def on_click(e):
        hit = hit_at(e.x, e.y)
        if hit is None:
            if st["sel"] is not None:
                st["sel"] = None
                draw()
            return
        zone, a, b = hit[4], hit[5], hit[6]
        if zone == "stock":
            st["sel"] = None
            if st["stock"]:
                card = st["stock"].pop()
                st["waste"].append([card[0], card[1], True])
            else:
                st["stock"] = [[c[0], c[1], False] for c in reversed(st["waste"])]
                st["waste"] = []
            draw()
            return
        if st["sel"] is not None:
            if try_move(zone, a):
                draw()
                check_win()
                return
            st["sel"] = None
        if zone == "waste":
            st["sel"] = ("waste",)
            draw()
            return
        if zone == "found":
            st["sel"] = ("found", a)
            draw()
            return
        if zone == "tab":
            col, i = a, b
            card = st["tab"][col][i]
            if not card[2]:
                if i == len(st["tab"][col]) - 1:
                    card[2] = True
                    draw()
                return
            run = st["tab"][col][i:]
            if all(c[2] for c in run) and is_run(run):
                st["sel"] = ("tab", col, i)
                draw()
            return
        st["sel"] = None
        draw()

    def on_dbl(e):
        hit = hit_at(e.x, e.y)
        if hit is None:
            return
        zone, a, b = hit[4], hit[5], hit[6]
        if zone == "waste":
            st["sel"] = ("waste",)
        elif zone == "tab":
            col = a
            col_cards = st["tab"][col]
            if b != len(col_cards) - 1 or not col_cards[b][2]:
                return
            st["sel"] = ("tab", col, b)
        else:
            return
        for k in range(4):
            if try_move("found_empty", k):
                break
        draw()
        check_win()

    def new_game():
        deck = [[r, s, False] for s in range(4) for r in range(1, 14)]
        random.shuffle(deck)
        st["stock"] = deck
        st["waste"] = []
        st["found"] = [[], [], [], []]
        st["tab"] = [[] for _ in range(7)]
        for i in range(7):
            for j in range(i, 7):
                card = st["stock"].pop()
                st["tab"][j].append([card[0], card[1], j == i])
        st["sel"] = None
        draw()

    cv.bind("<Button-1>", on_click)
    cv.bind("<Double-Button-1>", on_dbl)
    MenuBar(win.content, win, [
        ("游戏", [dict(label="发牌", shortcut="F2", cmd=new_game), dict(sep=True), dict(label="退出", cmd=win.close)]),
        ("帮助", [dict(label="关于纸牌", cmd=lambda: msgbox(
            app, "关于纸牌",
            "纸牌（Klondike 接龙 · Python 复刻版）\n\n单击牌堆发牌；单击选中一张牌或一列牌，\n再单击目标列或右上角牌墩移动；双击自动送上牌墩。", "info"))]),
    ])
    win.canvas.bind("<F2>", lambda e: new_game())
    new_game()


# ---------------------------------------------------------------- dialogs
def msgbox(app, title, message, kind="info", buttons=None, on_result=None, width=390):
    buttons = buttons or [("确定", True, True)]
    f = F(9)
    fm = _font_obj(f)
    est = 0
    for ln in message.split("\n"):
        est += max(1, int(fm.measure(ln) / float(width - 104)) + 1)
    h = max(146, 100 + est * 17)
    win = app.mgr.create("msgbox", title, width, h, icon="msg", resizable=False)
    app.center_win(win, 3)
    play_sound({"error": "error", "warn": "exclam"}.get(kind, "ding"))
    ic = tk.Canvas(win.content, width=36, height=36, bg="#ECE9D8", highlightthickness=0, bd=0)
    ic.place(x=16, y=18)
    draw_msg_icon(ic, 0, 0, 36, kind)
    lbl = tk.Label(win.content, text=message, bg="#ECE9D8", fg="#000000", font=f, justify="left", anchor="nw",
                   wraplength=width - 96)
    lbl.place(x=64, y=18, width=width - 80, height=h - 33 - 76)

    default_val = [None]
    for lab, val, is_def in buttons:
        if is_def:
            default_val[0] = val

    def pick(v):
        if not win.alive:
            return
        win.close()
        if on_result:
            on_result(v)

    x = width - 14
    for lab, val, is_def in reversed(buttons):
        b = XPButton(win.content, lab, command=lambda v=val: pick(v), width=76, default=is_def)
        x -= 76
        b.place(x=x, y=h - 33 - 12 - 23)
        x -= 8
    if default_val[0] is not None:
        win.canvas.bind("<Return>", lambda e: pick(default_val[0]))
        win.canvas.focus_set()
    return win


def file_dialog(app, title, init_dir=None, init_file="", on_ok=None, mode="open", filter_ext=".txt"):
    init_dir = init_dir or app.doc_dir()
    if not os.path.isdir(init_dir):
        init_dir = app.fs_root
    w, h = 580, 408
    win = app.mgr.create("filedlg", title, w, h, icon="folder", resizable=False)
    app.center_win(win, 4)
    st = dict(dir=init_dir, entries=[])
    dir_var = tk.StringVar(value=init_dir)
    name_var = tk.StringVar(value=init_file)

    top = tk.Frame(win.content, bg="#ECE9D8")
    top.pack(side="top", fill="x", padx=10, pady=(10, 4))
    tk.Label(top, text="查找范围(I):", bg="#ECE9D8", font=F(9)).pack(side="left")
    de = tk.Entry(top, textvariable=dir_var, font=F(9), bg="#FFFFFF", relief="flat",
                  highlightthickness=1, highlightbackground="#7F9DB9", highlightcolor="#316AC5")
    de.pack(side="left", fill="x", expand=True, padx=(6, 6), ipady=2)
    XPButton(top, "向上", command=lambda: go_up(), width=52, height=21).pack(side="left")

    mid = tk.Frame(win.content, bg="#ECE9D8")
    mid.pack(side="top", fill="both", expand=True, padx=10)
    places = tk.Listbox(mid, width=16, font=F(9), bd=0, highlightthickness=1, highlightbackground="#9AA7B8",
                        selectbackground="#316AC5", selectforeground="#FFFFFF", activestyle="none")
    places.pack(side="left", fill="y")
    for pn in ("我的文档", "桌面", "图片", "音乐"):
        places.insert("end", "  " + pn)
    rframe = tk.Frame(mid, bg="#7F9DB9")
    rframe.pack(side="left", fill="both", expand=True, padx=(6, 0))
    flb = tk.Listbox(rframe, font=F(9), bg="#FFFFFF", bd=0, highlightthickness=0, selectbackground="#316AC5",
                     selectforeground="#FFFFFF", activestyle="none")
    flb.pack(side="left", fill="both", expand=True, padx=1, pady=1)

    bot = tk.Frame(win.content, bg="#ECE9D8")
    bot.pack(side="bottom", fill="x", padx=10, pady=8)
    tk.Label(bot, text="文件名(N):", bg="#ECE9D8", font=F(9)).grid(row=0, column=0, sticky="w")
    ne = tk.Entry(bot, textvariable=name_var, font=F(9), bg="#FFFFFF", relief="flat",
                  highlightthickness=1, highlightbackground="#7F9DB9", highlightcolor="#316AC5")
    ne.grid(row=0, column=1, columnspan=2, sticky="we", padx=(6, 0), ipady=2)
    tk.Label(bot, text="文件类型(T):", bg="#ECE9D8", font=F(9)).grid(row=1, column=0, sticky="w", pady=(6, 0))
    ftype = "文本文档 (*.txt)" if filter_ext == ".txt" else ("PNG 图片 (*.png)" if filter_ext == ".png" else "所有文件 (*.*)")
    tk.Label(bot, text=ftype, bg="#FFFFFF", anchor="w", font=F(9), highlightthickness=1,
             highlightbackground="#9AA7B8").grid(row=1, column=1, sticky="we", padx=(6, 0), pady=(6, 0), ipady=2)
    bf = tk.Frame(bot, bg="#ECE9D8")
    bf.grid(row=0, column=3, rowspan=2, padx=(8, 0))
    bot.columnconfigure(1, weight=1)

    def refresh_list():
        flb.delete(0, "end")
        st["entries"] = []
        try:
            names = sorted(os.listdir(st["dir"]))
        except Exception:
            names = []
        dirs = []
        files = []
        for n in names:
            p = os.path.join(st["dir"], n)
            if os.path.isdir(p):
                dirs.append(n)
            elif filter_ext == ".*" or mode == "open" or n.lower().endswith(filter_ext.lower()):
                if mode == "save" and not n.lower().endswith(filter_ext.lower()):
                    continue
                files.append(n)
        for n in dirs:
            flb.insert("end", "  [目录] " + n)
            st["entries"].append((n, True))
        for n in files:
            flb.insert("end", "          " + n)
            st["entries"].append((n, False))
        dir_var.set(st["dir"])

    def enter_dir(d):
        if os.path.isdir(d):
            st["dir"] = d
            refresh_list()

    def go_up():
        d = os.path.dirname(st["dir"].rstrip("/"))
        if d and d != st["dir"]:
            enter_dir(d)

    def confirm(e=None):
        name = name_var.get().strip()
        if not name:
            return
        if os.path.isabs(name):
            p = name
        else:
            p = os.path.join(st["dir"], name)
        if mode == "save":
            if filter_ext and filter_ext != ".*" and not p.lower().endswith(filter_ext.lower()):
                p = p + filter_ext
            win.close()
            if on_ok:
                on_ok(p)
        else:
            if not os.path.isfile(p):
                msgbox(app, title, "找不到文件\n请确认文件名是否正确后重试。", "error")
                return
            win.close()
            if on_ok:
                on_ok(p)

    def on_place(e=None):
        sel = places.curselection()
        if not sel:
            return
        idx = sel[0]
        enter_dir([app.doc_dir(), app.desk_dir(), app.pics_dir(), app.music_dir()][idx])

    def on_list_sel(e=None):
        sel = flb.curselection()
        if sel:
            n, isdir = st["entries"][sel[0]]
            if not isdir:
                name_var.set(n)

    def on_list_dbl(e=None):
        sel = flb.curselection()
        if not sel:
            return
        n, isdir = st["entries"][sel[0]]
        if isdir:
            enter_dir(os.path.join(st["dir"], n))
        else:
            name_var.set(n)
            confirm()

    places.bind("<<ListboxSelect>>", on_place)
    flb.bind("<<ListboxSelect>>", on_list_sel)
    flb.bind("<Double-Button-1>", on_list_dbl)
    de.bind("<Return>", lambda e: enter_dir(dir_var.get().strip()))
    ne.bind("<Return>", confirm)
    XPButton(bf, "打开" if mode == "open" else "保存", command=confirm, width=76, default=True).pack(side="top", pady=(0, 4))
    XPButton(bf, "取消", command=win.close, width=76).pack(side="top")
    refresh_list()
    win.after(60, ne.focus_set)
    return win

# ---------------------------------------------------------------- application registry
# ---------------------------------------------------------------- Win7-X86 real-mode kernel (pure-Python host + Unicorn x86 CPU)
X86_BOOT_HEX = (
    "66e98f0000009057494e585058383600020401000200020080f84000120002000000000000000000800029584e495757"
    "494e585020583836202046415431362020200000000000004b45524e454c202042494e426f6f74696e672057494e5850"
    "2d583836206b65726e656c2066726f6d204641543136206469736b2e2e2e0d0a004469736b20626f6f74206661696c75"
    "72650d0a00fa31c08ed88ec08ed0bc007cfb678815427c0000be537c66e8d7000000b800108ec031dbb8810066e8d800"
    "0000660f82b500000031ffb910005189febb487cb90b00268a043a0775064643e2f5eb0c5983c720e2e466e98e000000"
    "59268b451aa3437cb800088ec031dba1437c83f802727783f8f8736d83e802c1e00205a100a3457cb904005153a1457c"
    "66e8740000005b59725467ff05457c000081c30002e2e4a1437cd1e031d2bb0002f7f383c00152b800208ec031db5aa1"
    "437cd1e05231d2b90002f7f183c0015a5231db66e8310000005a89d3268b07a3437cb800088ec0eb86ea00000008be81"
    "7c66e802000000ebfe5056ac84c07406b40ecd10ebf55e5866c331d2b91200f7f188d1fec1a2477c678025477c000001"
    "d1e888c5678a35477c0000678a15427c0000b80102cd1366c3"
)
X86_KERNEL_HEX = (
    "b800088ed88ec08ed0bcfeffbe810266e817000000be0e0366e80e00000066e81900000066e88b000000ebe95056ac84"
    "c07406b40ecd10ebf55e5866c3bfbf0430e4cd163c0d743c3c08741c3c2072f03c7f73ecb40ecd1089fb81ebbf0483fb"
    "3c73dd880547ebd889fb81ebbf0474d04fc60500b008b40ecd10b020cd10b008cd10ebbcc60500b00db40ecd10b00acd"
    "1066c3803c20750346ebf866c38a043a05750c3c0074044647ebf231c066c3b00108c066c3bebf0466e8d5ffffff803c"
    "00660f8489010000bf9f048a043c0074143c2074103c6172063c7a77022c2088054746ebe6c6050066e8a5ffffff89f3"
    "be9f04bf530266e8a1ffffff660f8494000000be9f04bf580266e88effffff660f84a2000000be9f04bf5c0266e87bff"
    "ffff660f8499000000be9f04bf600266e868ffffff660f8491000000be9f04bf640266e855ffffff660f8489000000be"
    "9f04bf690266e842ffffff660f848e000000be9f04bf6f0266e82fffffff660f848b000000be9f04bf730266e81cffff"
    "ff660f84ba000000be130366e89bfeffff66e9ba000000be2e0366e88cfeffffbe420366e883feffffbe850366e87afe"
    "ffff66e999000000b401cd6066e98f000000b80300cd1066e984000000bed60366e856feffffeb7989da803f007406b4"
    "02cd60eb6cbe130466e83efeffffeb6189da803f007503ba7802b404cd60eb5189da803f007430b405cd60721fb80010"
    "8ed88ec09a00010010b800088ed88ec0b00db40ecd10b00acd10eb25be440466e8f7fdffffeb1abe2a0466e8ecfdffff"
    "eb0fbe550466e8e1fdffffb4ffcd60ebfe66c348454c500044495200434c530056455200545950450057524954450052"
    "554e0045584954004e4f54452e5458540057494e58502d58383620302e3120287265616c2d6d6f646520783836206b65"
    "726e656c2c20626f6f7465642066726f6d204641543136206469736b20696d616765290d0a33322d626974206469736b"
    "2066696c652073617665642061732077696e78705f7838362e696d672c206b65726e656c206c6f616465642062792062"
    "6f6f7420736563746f722e0d0a00433a5c3e0042616420636f6d6d616e64206f722066696c65206e616d650d0a004845"
    "4c5020202d20746869732068656c700d0a00444952202f20545950452066696c65202f2052554e2066696c652e434f4d"
    "202f205752495445205b66696c655d202f20434c53202f20564552202f20455849540d0a0052554e206c6f6164732061"
    "202e434f4d2070726f6772616d20696e746f203078313030303a307831303020616e642063616c6c732069743b206974"
    "2072657475726e73207769746820524554462e0d0a0057494e58502d583836206b65726e656c20302e31202020435055"
    "3a20556e69636f726e207838362020204469736b3a2046415431362031364d420d0a0055736167653a20545950452066"
    "696c656e616d650d0a0055736167653a2052554e2066696c656e616d652e434f4d0d0a0046696c65206e6f7420666f75"
    "6e640d0a005368757474696e6720646f776e2057494e58502d5838362e204469736b20696d6167652073617665642e20"
    "596f752063616e20636c6f736520746869732077696e646f772e0d0a0000000000000000000000000000000000000000"
    "000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000"
    "000000000000000000000000000000000000000000000000000000000000000000"
)
X86_HELLO_HEX = (
    "ba0f01b409cd21ba9301b409cd21cb48656c6c6f2066726f6d2061207265616c20783836206d616368696e652d636f64"
    "652070726f6772616d210d0a4c6f616465642066726f6d204641543136206469736b20627920746865206b65726e656c"
    "2c2072756e6e696e67206174203078313030303a30783130302c207072696e74696e672076696120494e54203231682e"
    "0d0a2450726f6772616d2066696e69736865642c2072657475726e696e6720746f206b65726e656c202852455446292e"
    "2e2e0d0a24"
)
X86_README = ("Win7-X86 disk image (FAT16, 16 MB)\r\n"
              "Commands: HELP, DIR, TYPE file, RUN file.COM, WRITE [file], CLS, VER, EXIT\r\n"
              "Kernel and programs are real x86 machine code, executed on Unicorn CPU.\r\n")


def x86_has_unicorn():
    try:
        import unicorn  # noqa
        return True
    except Exception:
        return False


class X86Fat16(object):
    SEC = 512
    TOTAL_SEC = 32768
    SPC = 4
    RESERVED = 1
    NFATS = 2
    ROOTENT = 512
    SPF = 64
    ROOT_SECS = 32
    DATA_START = 161
    CLUSTER = 2048

    def __init__(self, path, boot_sector):
        self.path = path
        self.CLUSTERS = (self.TOTAL_SEC - self.DATA_START) // self.SPC
        if os.path.isfile(path) and os.path.getsize(path) == self.TOTAL_SEC * self.SEC:
            with open(path, "rb") as fh:
                self.img = bytearray(fh.read())
        else:
            self.img = bytearray(self.TOTAL_SEC * self.SEC)
            self.img[0:self.SEC] = boot_sector.ljust(self.SEC, b"\x00")[:self.SEC]
            fat = bytearray(self.SPF * self.SEC)
            struct.pack_into("<H", fat, 0, 0xFFF8)
            struct.pack_into("<H", fat, 2, 0xFFFF)
            for i in range(self.NFATS):
                off = (self.RESERVED + i * self.SPF) * self.SEC
                self.img[off:off + len(fat)] = fat
            self.flush()

    def flush(self):
        tmp = self.path + ".tmp"
        with open(tmp, "wb") as fh:
            fh.write(self.img)
        os.replace(tmp, self.path)

    def _fo(self, c):
        return self.RESERVED * self.SEC + c * 2

    def get_fat(self, c):
        return struct.unpack_from("<H", self.img, self._fo(c))[0]

    def set_fat(self, c, v):
        for i in range(self.NFATS):
            struct.pack_into("<H", self.img, (self.RESERVED + i * self.SPF) * self.SEC + c * 2, v)

    def _root(self):
        return (self.RESERVED + self.NFATS * self.SPF) * self.SEC

    def entries(self):
        out = []
        base = self._root()
        for i in range(self.ROOTENT):
            e = self.img[base + i * 32: base + i * 32 + 32]
            if e[0] == 0:
                break
            if e[0] == 0xE5 or e[11] == 0x0F or (e[11] & 0x08):
                continue
            nm = e[0:8].decode("ascii", "replace").rstrip()
            ex = e[8:11].decode("ascii", "replace").rstrip()
            out.append(dict(slot=i, raw=nm, ext=ex, full=(nm + ("." + ex if ex else "")),
                            size=struct.unpack_from("<I", e, 28)[0], cluster=struct.unpack_from("<H", e, 26)[0]))
        return out

    def find(self, fname):
        n = (fname or "").upper()
        for e in self.entries():
            if e["full"] == n:
                return e
        return None

    def _chain(self, c):
        out = []
        seen = set()
        while 2 <= c < 0xFFF8 and c not in seen:
            seen.add(c)
            out.append(c)
            c = self.get_fat(c)
        return out

    def read(self, fname):
        e = self.find(fname)
        if not e or e["cluster"] < 2:
            return None
        data = bytearray()
        for c in self._chain(e["cluster"]):
            off = (self.DATA_START + (c - 2) * self.SPC) * self.SEC
            data += self.img[off:off + self.CLUSTER]
        return bytes(data[:e["size"]])

    def _alloc(self, n):
        need = (n + self.CLUSTER - 1) // self.CLUSTER
        free = []
        c = 2
        while c < 2 + self.CLUSTERS and len(free) < need:
            if self.get_fat(c) == 0:
                free.append(c)
            c += 1
        if len(free) < need:
            raise RuntimeError("disk full")
        for i, c in enumerate(free):
            self.set_fat(c, free[i + 1] if i + 1 < len(free) else 0xFFFF)
        return free

    def write(self, fname, data):
        fs = fname.upper()
        base_n, ext = (fs.rsplit(".", 1) + [""])[:2] if "." in fs else (fs, "")
        clean = lambda t: "".join(ch for ch in t if ch.isalnum() or ch in "_~$!#%&'-@^`{}()")
        n83 = (clean(base_n)[:8].ljust(8) + clean(ext)[:3].ljust(3)).encode("ascii", "replace")
        e = self.find(fs)
        base = self._root()
        if e:
            for x in self._chain(e["cluster"]):
                self.set_fat(x, 0)
            slot = e["slot"]
            if not data:
                self.img[base + slot * 32] = 0xE5
                self.flush()
                return
        else:
            slot = None
            for i in range(self.ROOTENT):
                b = self.img[base + i * 32]
                if b == 0 or b == 0xE5:
                    slot = i
                    break
            if slot is None:
                raise RuntimeError("root dir full")
        chain = self._alloc(len(data)) if data else []
        for i, c in enumerate(chain):
            off = (self.DATA_START + (c - 2) * self.SPC) * self.SEC
            chunk = data[i * self.CLUSTER:(i + 1) * self.CLUSTER]
            self.img[off:off + self.CLUSTER] = chunk.ljust(self.CLUSTER, b"\x00")
        ent = bytearray(32)
        ent[0:11] = n83
        ent[11] = 0x20
        struct.pack_into("<H", ent, 26, chain[0] if chain else 0)
        struct.pack_into("<I", ent, 28, len(data))
        self.img[base + slot * 32: base + slot * 32 + 32] = ent
        self.flush()


class X86VM(object):
    ROWS = 25
    COLS = 80

    def __init__(self, img_path, boot):
        from unicorn import Uc, UC_ARCH_X86, UC_MODE_16, UC_HOOK_INTR, UC_PROT_ALL
        from unicorn import x86_const as X
        self.X = X
        self.fat = X86Fat16(img_path, boot)
        self.screen = [[" "] * self.COLS for _ in range(self.ROWS)]
        self.cx = 0
        self.cy = 0
        self.keys = []
        self.halted = False
        self.uc = Uc(UC_ARCH_X86, UC_MODE_16)
        self.uc.mem_map(0, 0x110000, UC_PROT_ALL)
        self.uc.mem_write(0x7C00, bytes(self.fat.img[0:self.fat.SEC]))
        self.uc.hook_add(UC_HOOK_INTR, self._intr)
        for r, v in ((X.UC_X86_REG_CS, 0), (X.UC_X86_REG_DS, 0), (X.UC_X86_REG_ES, 0), (X.UC_X86_REG_SS, 0),
                     (X.UC_X86_REG_SP, 0x7C00), (X.UC_X86_REG_DX, 0x80), (X.UC_X86_REG_IP, 0x7C00)):
            self.uc.reg_write(r, v)

    def putc(self, ch):
        if ch == 13:
            self.cx = 0
        elif ch == 10:
            self.cy += 1
        elif ch == 8:
            if self.cx > 0:
                self.cx -= 1
                self.screen[self.cy % self.ROWS][self.cx] = " "
        else:
            if ch < 32 or ch > 126:
                ch = 32
            self.screen[self.cy % self.ROWS][self.cx % self.COLS] = chr(ch)
            self.cx += 1
            if self.cx >= self.COLS:
                self.cx = 0
                self.cy += 1
        if self.cy >= self.ROWS:
            self.screen.pop(0)
            self.screen.append([" "] * self.COLS)
            self.cy = self.ROWS - 1

    def puts(self, s):
        for ch in s:
            self.putc(ord(ch))

    def lines(self):
        return ["".join(r) for r in self.screen]

    def key(self, ch):
        self.keys.append(int(ch) & 0xFF)

    def _flag(self, bit, on):
        X = self.X
        f = self.uc.reg_read(X.UC_X86_REG_EFLAGS)
        f = (f | bit) if on else (f & ~bit)
        self.uc.reg_write(X.UC_X86_REG_EFLAGS, f)

    def _str(self, seg, off):
        addr = (seg << 4) + (off & 0xFFFF)
        data = bytearray()
        for i in range(4096):
            b = self.uc.mem_read(addr + i, 1)[0]
            if b == 0:
                break
            data.append(b)
        return bytes(data)

    def _cstr(self, seg, off):
        addr = (seg << 4) + (off & 0xFFFF)
        data = bytearray()
        for i in range(256):
            b = self.uc.mem_read(addr + i, 1)[0]
            if b == 0:
                break
            data.append(b)
        return bytes(data).decode("ascii", "replace")

    def _intr(self, uc, intno, ud):
        X = self.X
        ax = uc.reg_read(X.UC_X86_REG_AX)
        ah = (ax >> 8) & 0xFF
        al = ax & 0xFF
        if intno == 0x10:
            if ah == 0x0E:
                self.putc(al)
            elif ah == 0x00 and al == 0x03:
                self.screen = [[" "] * self.COLS for _ in range(self.ROWS)]
                self.cx = 0
                self.cy = 0
            elif ah == 0x02:
                dx = uc.reg_read(X.UC_X86_REG_DX)
                self.cx = dx & 0xFF
                self.cy = (dx >> 8) & 0xFF
        elif intno == 0x16:
            if ah in (0x00, 0x01):
                if self.keys:
                    k = self.keys.pop(0)
                    uc.reg_write(X.UC_X86_REG_AX, k)
                    if ah == 0x01:
                        self._flag(0x40, False)
                elif ah == 0x01:
                    self._flag(0x40, True)
                else:
                    uc.reg_write(X.UC_X86_REG_AX, 0)
        elif intno == 0x13:
            if ah in (0x02, 0x03):
                cx = uc.reg_read(X.UC_X86_REG_CX)
                dx = uc.reg_read(X.UC_X86_REG_DX)
                sec = cx & 0x3F
                cyl = ((cx >> 8) & 0xFF) | ((cx & 0xC0) << 2)
                head = (dx >> 8) & 0xFF
                lba = (cyl * 2 + head) * 18 + (sec - 1)
                addr = (uc.reg_read(X.UC_X86_REG_ES) << 4) + uc.reg_read(X.UC_X86_REG_BX)
                if lba < 0 or lba + al > self.fat.TOTAL_SEC or sec == 0:
                    self._flag(0x01, True)
                    uc.reg_write(X.UC_X86_REG_AX, (0x01 << 8) | al)
                    return
                if ah == 0x02:
                    uc.mem_write(addr, bytes(self.fat.img[lba * 512:(lba + al) * 512]))
                else:
                    self.fat.img[lba * 512:(lba + al) * 512] = bytes(uc.mem_read(addr, al * 512))
                    self.fat.flush()
                self._flag(0x01, False)
                uc.reg_write(X.UC_X86_REG_AX, al)
            elif ah == 0x00:
                self._flag(0x01, False)
                uc.reg_write(X.UC_X86_REG_AX, 0)
        elif intno == 0x21:
            if ah == 0x09:
                s = self._str(uc.reg_read(X.UC_X86_REG_DS), uc.reg_read(X.UC_X86_REG_DX) & 0xFFFF)
                for b in s.split(b"$")[0]:
                    self.putc(b)
            elif ah == 0x02:
                self.putc(uc.reg_read(X.UC_X86_REG_DX) & 0xFF)
            elif ah == 0x4C:
                self.halted = True
                uc.emu_stop()
        elif intno == 0x60:
            self._svc60(ah)

    def _svc60(self, ah):
        X = self.X
        ds = self.uc.reg_read(X.UC_X86_REG_DS)
        dx = self.uc.reg_read(X.UC_X86_REG_DX) & 0xFFFF
        if ah == 1:
            self.puts("\r\n Name      Ext Size  (FAT16 16MB disk, cluster 2KB)\r\n")
            self.puts(" ---------------------------------------------\r\n")
            ents = self.fat.entries()
            for e in ents:
                self.puts(" %-8s %3s %8d\r\n" % (e["raw"], e["ext"], e["size"]))
            self.puts(" %d file(s)\r\n" % len(ents))
        elif ah == 2:
            nm = self._cstr(ds, dx)
            data = self.fat.read(nm) if nm else None
            if data is None:
                self.puts("File not found: " + nm + "\r\n")
            else:
                txt = data.decode("utf-8", "replace").replace("\r\n", "\n").replace("\n", "\r\n")
                self.puts(txt)
                if not txt.endswith("\n"):
                    self.puts("\r\n")
        elif ah == 4:
            nm = self._cstr(ds, dx) or "NOTE.TXT"
            txt = ("Win7-X86 kernel note file\r\nwritten at %s\r\n" % time.strftime("%Y-%m-%d %H:%M:%S") +
                   "This content lives in real sectors of the FAT16 disk image (winxp_x86.img),\r\n" +
                   "written by the kernel through INT 13h BIOS disk writes.\r\n")
            data = txt.encode("utf-8")
            try:
                self.fat.write(nm, data)
                self.puts("Wrote %s (%d bytes) to FAT16 disk\r\n" % (nm.upper(), len(data)))
            except Exception as exc:
                self.puts("Write failed: %s\r\n" % exc)
        elif ah == 5:
            nm = self._cstr(ds, dx)
            data = self.fat.read(nm) if nm else None
            if data is None or len(data) > 0xE000:
                self._flag(0x01, True)
                return
            self._flag(0x01, False)
            self.uc.mem_write(0x10100, data + b"\x00")
        elif ah == 0xFF:
            self.halted = True
            self.uc.emu_stop()

    def step(self, count=60000):
        if self.halted:
            return
        X = self.X
        try:
            ip = self.uc.reg_read(X.UC_X86_REG_IP)
            cs = self.uc.reg_read(X.UC_X86_REG_CS)
            self.uc.emu_start(cs * 16 + ip, 0, count=count)
        except Exception as exc:
            if not self.halted:
                self.puts("\r\n[CPU fault: %s]\r\n" % str(exc)[:80])
                self.halted = True


def x86_install_unicorn():
    base = [sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "--no-input"]
    wheels = qtweb_wheels_dir()
    attempts = []
    try:
        if sys.platform.startswith("win") and os.path.isdir(wheels) and any(f.lower().startswith("unicorn") and f.lower().endswith(".whl") for f in os.listdir(wheels)):
            attempts.append(base + ["--no-index", "--find-links", wheels, "unicorn"])
    except Exception:
        pass
    attempts += [base + ["unicorn"], base + ["-i", "https://pypi.tuna.tsinghua.edu.cn/simple", "unicorn"],
                 base + ["-i", "https://mirrors.aliyun.com/pypi/simple/", "unicorn"]]
    msg = ""
    for cmd in attempts:
        try:
            r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=300,
                               creationflags=(0x08000000 if sys.platform.startswith("win") else 0))
            if r.returncode == 0:
                return True, ""
            out = (r.stdout or b"").decode("utf-8", "replace").strip()
            msg = out.splitlines()[-1] if out else ("pip exit %s" % r.returncode)
        except Exception as exc:
            msg = str(exc) or exc.__class__.__name__
    return False, msg


def build_x86kernel(win, opts):
    app = win.app
    if not x86_has_unicorn():
        def after(res):
            if res:
                def work():
                    app._x86_install_res = x86_install_unicorn()
                    app._x86_pip_done = True
                app._x86_pip_done = False
                threading.Thread(target=work, daemon=True).start()

                def poll():
                    if app._x86_pip_done:
                        ok = x86_has_unicorn()
                        emsg = (app._x86_install_res[1] if isinstance(getattr(app, "_x86_install_res", None), tuple) else "") or ""
                        app.msgbox("Win7-X86", ("unicorn 安装成功，请重新从开始菜单打开 Win7-X86 真内核。" if ok else
                                    "unicorn 安装失败。\n" + emsg[:200] + "\n可手动执行：python -m pip install --no-index --find-links wheels unicorn"), "info" if ok else "error")
                    else:
                        win.after(500, poll)
                win.after(500, poll)
        app.msgbox("Win7-X86", "运行真内核需要额外库 unicorn（约 16 MB）。\n安装包已自带 wheels/unicorn 离线轮子，优先离线安装，缺失时再联网。\n现在自动安装吗？", "question",
                   buttons=[("安装", True, True), ("取消", False, False)], on_result=after)
        return
    img = os.path.join(winxp_data_dir(), "winxp_x86.img")
    boot = bytes.fromhex(X86_BOOT_HEX)
    try:
        vm = X86VM(img, boot)
    except Exception as exc:
        app.msgbox("Win7-X86", "无法创建虚拟机：\n" + str(exc)[:200], "error")
        return
    try:
        if vm.fat.find("KERNEL.BIN") is None:
            vm.fat.write("KERNEL.BIN", bytes.fromhex(X86_KERNEL_HEX))
        if vm.fat.find("HELLO.COM") is None:
            vm.fat.write("HELLO.COM", bytes.fromhex(X86_HELLO_HEX))
        if vm.fat.find("README.TXT") is None:
            vm.fat.write("README.TXT", X86_README.encode("utf-8"))
    except Exception:
        pass
    cv = tk.Canvas(win.content, bg="#000000", highlightthickness=0, bd=0)
    cv.pack(fill="both", expand=True)
    font = Fm(10)
    st = dict(cw=8, ch=16, step=35000)
    try:
        st["cw"] = max(6, tkfont.Font(font=font).measure("M"))
    except Exception:
        pass

    def draw():
        cv.delete("all")
        for i, ln in enumerate(vm.lines()):
            if ln.strip():
                cv.create_text(8, 8 + i * st["ch"], text=ln.rstrip(), anchor="nw", fill="#C8C8C8", font=font)
        cx = min(vm.cx, vm.COLS - 1)
        cy = min(vm.cy, vm.ROWS - 1)
        x = 8 + cx * st["cw"]
        y = 8 + cy * st["ch"]
        cv.create_rectangle(x, y + 2, x + st["cw"], y + st["ch"] - 2, fill="#C8C8C8", outline="")

    def advance(n=2):
        for _ in range(n):
            vm.step(st["step"])
            if vm.halted:
                break

    def tick():
        if not getattr(win, "alive", False):
            return
        if not vm.halted:
            advance(2)
        draw()
        try:
            win.after(30, tick)
        except Exception:
            pass

    def on_key(e):
        ks = e.keysym
        if ks == "Return":
            vm.key(13)
        elif ks == "BackSpace":
            vm.key(8)
        elif ks == "space":
            vm.key(32)
        elif getattr(e, "char", "") and len(e.char) == 1 and 32 <= ord(e.char) < 127:
            vm.key(ord(e.char))
        else:
            return "break"
        advance(3)
        draw()
        return "break"

    cv.bind("<Button-1>", lambda e: (cv.focus_set(), None))
    cv.bind("<Key>", on_key)
    try:
        win.after(150, lambda: (cv.focus_set() if win.alive else None))
    except Exception:
        pass
    tick()



# ---------------------------------------------------------------- wordpad (Rich text)
def build_wordpad(win, opts):
    app = win.app
    st = {"path": opts.get("path"), "name": opts.get("name") or "文档1", "dirty": False, "size": 12, "bold": False, "italic": False}
    body = tk.Frame(win.content, bg="#ECE9D8")
    bar = tk.Frame(body, bg="#ECE9D8")
    bar.pack(side="top", fill="x", padx=4, pady=3)
    holder = tk.Frame(body, bg="#7F9DB9")
    text = tk.Text(holder, bg="#FFFFFF", fg="#000000", font=F(12), relief="flat", bd=0, undo=True,
                   wrap="word", padx=6, pady=4, insertbackground="#000000", selectbackground="#316AC5",
                   selectforeground="#FFFFFF", highlightthickness=0)
    ys = tk.Scrollbar(holder, command=text.yview, width=15)
    text.configure(yscrollcommand=ys.set)
    ys.pack(side="right", fill="y", padx=(1, 0), pady=1)
    text.pack(side="left", fill="both", expand=True, padx=1, pady=1)
    stat = tk.Frame(win.content, bg="#ECE9D8", height=22)
    lbl = tk.Label(stat, text="", bg="#ECE9D8", fg="#333333", font=F(8), anchor="e")
    lbl.pack(side="right", padx=10)

    def update_title():
        nm = os.path.basename(st["path"]) if st["path"] else st["name"]
        win.set_title(nm + " - 写字板")

    def upd_stat(e=None):
        try:
            lbl.configure(text="字符数: %d" % len(text.get("1.0", "end-1c")))
        except Exception:
            pass

    def set_tag(tag, on=None):
        try:
            if not text.tag_ranges("sel"):
                text.insert("insert", " " if not on else "")
            a, b = (text.index("sel.first"), text.index("sel.last")) if text.tag_ranges("sel") else (text.index("insert"), text.index("insert"))
            if text.tag_ranges("sel"):
                if on is False or (on is None and tag in text.tag_names("sel.first")):
                    text.tag_remove(tag, a, b)
                else:
                    text.tag_add(tag, a, b)
            text.focus_set()
        except Exception:
            pass

    def set_size(delta=0):
        st["size"] = max(8, min(36, st["size"] + delta))
        font = F(st["size"], st["bold"], st["italic"])
        text.configure(font=font)
        if text.tag_ranges("sel"):
            text.tag_configure("size_all", font=font)
            text.tag_add("size_all", "sel.first", "sel.last")

    def toggle_bold():
        st["bold"] = not st["bold"]
        text.configure(font=F(st["size"], st["bold"], st["italic"]))

    def toggle_italic():
        st["italic"] = not st["italic"]
        text.configure(font=F(st["size"], st["bold"], st["italic"]))

    def toggle_underline():
        set_tag("underline")

    def color(col):
        if text.tag_ranges("sel"):
            text.tag_configure("col_" + col, foreground=col)
            text.tag_add("col_" + col, "sel.first", "sel.last")

    def align(just):
        if not text.tag_ranges("sel"):
            text.tag_add(just, "1.0", "end")
            text.tag_configure(just, justify=just)
        else:
            text.tag_add(just, "sel.first", "sel.last")
            text.tag_configure(just, justify=just)

    for lab, cb, w in [("B", toggle_bold, 24), ("I", toggle_italic, 24), ("U", toggle_underline, 24),
                       ("A-", lambda: set_size(-2), 30), ("A+", lambda: set_size(2), 30),
                       ("左", lambda: align("left"), 30), ("中", lambda: align("center"), 30), ("右", lambda: align("right"), 30),
                       ("黑", lambda: color("#000000"), 30), ("红", lambda: color("#C02020"), 30), ("蓝", lambda: color("#1F4FC0"), 30)]:
        XPButton(bar, lab, command=cb, width=w, height=22).pack(side="left", padx=1)

    def save_to(p):
        if write_text_file(p, text.get("1.0", "end-1c")):
            st["path"] = p
            st["dirty"] = False
            update_title()
            return True
        msgbox(app, "写字板", "无法保存文件：\n" + p, "error")
        return False

    def save_as(after=None):
        d = os.path.dirname(st["path"]) if st["path"] else app.doc_dir()
        def ok(p):
            if save_to(p) and after:
                after()
        file_dialog(app, "另存为", init_dir=d, init_file=os.path.basename(st["path"] or "文档1.txt"), on_ok=ok, mode="save")

    def save(after=None):
        if st["path"]:
            if save_to(st["path"]) and after:
                after()
        else:
            save_as(after)

    def new():
        text.delete("1.0", "end")
        st["path"] = None
        st["dirty"] = False
        update_title()

    def open_():
        def ok(p):
            t = read_text_file(p)
            if t is None:
                msgbox(app, "写字板", "无法读取文件：\n" + p, "error")
                return
            text.delete("1.0", "end")
            text.insert("1.0", t)
            st["path"] = p
            st["dirty"] = False
            update_title()
        file_dialog(app, "打开", init_dir=app.doc_dir(), on_ok=ok, mode="open")

    def on_mod(e=None):
        if text.edit_modified():
            st["dirty"] = True
            text.edit_modified(False)

    text.bind("<<Modified>>", on_mod)
    text.bind("<KeyRelease>", upd_stat)
    MenuBar(win.content, win, [
        ("文件(F)", lambda: [dict(label="新建(N)", cmd=new), dict(label="打开(O)...", cmd=open_),
                            dict(label="保存(S)", cmd=save), dict(label="另存为(A)...", cmd=save_as),
                            dict(sep=True), dict(label="退出(X)", cmd=win.close)]),
        ("编辑(E)", lambda: [dict(label="撤销(U)", cmd=lambda: text.event_generate("<<Undo>>")),
                            dict(sep=True), dict(label="剪切(T)", cmd=lambda: text.event_generate("<<Cut>>")),
                            dict(label="复制(C)", cmd=lambda: text.event_generate("<<Copy>>")),
                            dict(label="粘贴(P)", cmd=lambda: text.event_generate("<<Paste>>")),
                            dict(label="全选(A)", cmd=lambda: text.tag_add("sel", "1.0", "end"))]),
        ("格式(O)", lambda: [dict(label="粗体(B)", cmd=toggle_bold), dict(label="斜体(I)", cmd=toggle_italic),
                            dict(label="下划线(U)", cmd=toggle_underline), dict(label="放大字体", cmd=lambda: set_size(2)),
                            dict(label="缩小字体", cmd=lambda: set_size(-2))]),
        ("帮助(H)", lambda: [dict(label="关于写字板", cmd=lambda: msgbox(
            app, "关于写字板", "Windows 7 写字板（Python 复刻版）\n\n支持字体样式、颜色、对齐、字号调整，\n纯文本保存与读取；单文件 tkinter 实现。", "info"))]),
    ])
    body.pack(side="top", fill="both", expand=True)
    holder.pack(side="top", fill="both", expand=True)
    stat.pack(side="bottom", fill="x")
    if opts.get("text"):
        text.insert("1.0", opts["text"])
    elif st["path"] and os.path.isfile(st["path"]):
        t = read_text_file(st["path"])
        if t is not None:
            text.insert("1.0", t)
    update_title()
    upd_stat()
    win.extra = {"text": text, "save": save}


# ---------------------------------------------------------------- spreadsheet
def build_spreadsheet(win, opts):
    import re as _re
    import csv as _csv
    app = win.app
    cells = {}
    ROWS, COLS = 24, 10
    CW, RH, HW, HH = 84, 24, 36, 24
    sel = [0, 0]
    bar = tk.Frame(win.content, bg="#ECE9D8")
    bar.pack(side="top", fill="x", padx=6, pady=4)
    tk.Label(bar, text="单元格:", bg="#ECE9D8", font=F(9)).pack(side="left")
    cell_lbl = tk.Label(bar, text="A1", bg="#ECE9D8", fg="#1F4FC0", font=F(9, True), width=6)
    cell_lbl.pack(side="left", padx=(4, 6))
    tk.Label(bar, text="fx", bg="#ECE9D8", font=F(9, True)).pack(side="left")
    entry_var = tk.StringVar()
    entry = tk.Entry(bar, textvariable=entry_var, font=Fm(9), bg="#FFFFFF", relief="flat", highlightthickness=1,
                     highlightbackground="#7F9DB9", highlightcolor="#316AC5")
    entry.pack(side="left", fill="x", expand=True, padx=(4, 4), ipady=2)

    def cname(c):
        return chr(ord("A") + c)

    def addr(r, c):
        return "%s%d" % (cname(c), r + 1)

    def parse_ref(txt):
        m = _re.match(r"^([A-Z])(\d+)$", txt.upper())
        if not m:
            return None
        return int(m.group(2)) - 1, ord(m.group(1)) - ord("A")

    def num(v):
        try:
            return float(v)
        except Exception:
            return None

    def calc(r, c, seen=None):
        seen = seen or set()
        key = (r, c)
        if key in seen:
            return ""
        seen.add(key)
        raw = str(cells.get(key, "")).strip()
        if not raw.startswith("="):
            return raw
        expr = raw[1:].strip().upper()
        m = _re.match(r"^(SUM|AVG|MIN|MAX|COUNT)\(([A-Z]\d+):([A-Z]\d+)\)$", expr)
        if m:
            a = parse_ref(m.group(2))
            b = parse_ref(m.group(3))
            if a and b:
                r0, r1 = sorted((a[0], b[0]))
                c0, c1 = sorted((a[1], b[1]))
                vals = []
                for rr in range(max(0, r0), min(ROWS - 1, r1) + 1):
                    for cc in range(max(0, c0), min(COLS - 1, c1) + 1):
                        v = num(calc(rr, cc, set(seen)))
                        if v is not None:
                            vals.append(v)
                op = m.group(1)
                if op == "COUNT":
                    return str(len(vals))
                if not vals:
                    return "0"
                if op == "SUM":
                    return "%.10g" % sum(vals)
                if op == "AVG":
                    return "%.10g" % (sum(vals) / float(len(vals)))
                if op == "MIN":
                    return "%.10g" % min(vals)
                return "%.10g" % max(vals)
        def repl(mm):
            rc = parse_ref(mm.group(0))
            if not rc:
                return "0"
            v = num(calc(rc[0], rc[1], set(seen)))
            return str(v if v is not None else 0)
        e2 = _re.sub(r"\b[A-Z]\d+\b", repl, expr)
        if not _re.match(r"^[0-9+\-*/().%\s]+$", e2):
            return "#NAME?"
        try:
            return "%.10g" % float(eval(e2, {"__builtins__": {}}, {}))
        except Exception:
            return "#ERROR!"

    canvas = tk.Canvas(win.content, bg="#FFFFFF", highlightthickness=0, bd=0)
    canvas.pack(side="top", fill="both", expand=True)
    def draw():
        canvas.delete("all")
        w = HW + COLS * CW
        h = HH + ROWS * RH
        canvas.configure(scrollregion=(0, 0, w, h))
        for c in range(COLS):
            x = HW + c * CW
            canvas.create_rectangle(x, 0, x + CW, HH, fill="#DCE6F2", outline="#9AA7B8")
            canvas.create_text(x + CW // 2, HH // 2, text=cname(c), font=F(9, True))
        for r in range(ROWS):
            y = HH + r * RH
            canvas.create_rectangle(0, y, HW, y + RH, fill="#DCE6F2", outline="#9AA7B8")
            canvas.create_text(HW // 2, y + RH // 2, text=str(r + 1), font=F(9))
            for c in range(COLS):
                x = HW + c * CW
                fill = "#EAF2FF" if (r, c) == tuple(sel) else "#FFFFFF"
                canvas.create_rectangle(x, y, x + CW, y + RH, fill=fill, outline="#C4CEDB")
                txt = str(calc(r, c))
                if len(txt) > 13:
                    txt = txt[:12] + "…"
                canvas.create_text(x + 4, y + RH // 2, text=txt, anchor="w", font=F(9))
    def show_sel():
        cell_lbl.configure(text=addr(*sel))
        entry_var.set(str(cells.get(tuple(sel), "")))
    def set_cell(r, c, raw):
        if str(raw).strip():
            cells[(r, c)] = str(raw).strip()
        else:
            cells.pop((r, c), None)
        draw()
    def on_click(e):
        x = canvas.canvasx(e.x)
        y = canvas.canvasy(e.y)
        c = int((x - HW) // CW)
        r = int((y - HH) // RH)
        if 0 <= r < ROWS and 0 <= c < COLS:
            sel[0], sel[1] = r, c
            show_sel()
            draw()
            entry.focus_set()
    def commit(e=None):
        set_cell(sel[0], sel[1], entry_var.get())
        return "break"
    canvas.bind("<Button-1>", on_click)
    entry.bind("<Return>", commit)
    funcs = tk.Frame(win.content, bg="#ECE9D8")
    funcs.pack(side="bottom", fill="x", padx=6, pady=3)
    def save_csv_to(p):
        try:
            with open(p, "w", newline="", encoding="utf-8-sig") as fh:
                wr = _csv.writer(fh)
                for r in range(ROWS):
                    row = []
                    for c in range(COLS):
                        raw = str(cells.get((r, c), ""))
                        row.append(calc(r, c) if raw.startswith("=") else raw)
                    if any(str(x).strip() for x in row):
                        wr.writerow(row)
            msgbox(app, "表格", "已保存：\n" + p, "info")
        except Exception as exc:
            msgbox(app, "表格", "保存失败：" + str(exc), "error")
    def save_as():
        file_dialog(app, "另存为", init_dir=app.doc_dir(), init_file="工作簿1.csv", on_ok=save_csv_to, mode="save", filter_ext=".*")
    def load_csv_from(p):
        try:
            with open(p, "r", encoding="utf-8-sig", errors="ignore") as fh:
                rows = list(_csv.reader(fh))
            cells.clear()
            for r, row in enumerate(rows[:ROWS]):
                for c, val in enumerate(row[:COLS]):
                    if str(val).strip():
                        cells[(r, c)] = str(val).strip()
            draw()
            show_sel()
        except Exception as exc:
            msgbox(app, "表格", "打开失败：" + str(exc), "error")
    def open_csv():
        file_dialog(app, "打开", init_dir=app.doc_dir(), on_ok=load_csv_from, mode="open", filter_ext=".*")
    def new_sheet():
        cells.clear()
        draw()
        show_sel()
    for lab, cb in [("新建", new_sheet), ("打开 CSV", open_csv), ("保存 CSV", save_as)]:
        XPButton(funcs, lab, command=cb, width=78, height=22).pack(side="left", padx=2)
    tk.Label(funcs, text="支持公式：=SUM(A1:A5)  =AVG(...)  =MIN(...)  =MAX(...)  =COUNT(...)  =A1+B1*2", bg="#ECE9D8", font=F(8), fg="#555555").pack(side="right")
    draw()
    show_sel()
    win.extra = {"cells": cells, "set_cell": set_cell, "calc": calc, "load_csv": load_csv_from, "save_csv": save_csv_to}


# ---------------------------------------------------------------- slides
def build_slides(win, opts):
    app = win.app
    slides = opts.get("slides") or [
        {"title": "Windows 7 演示", "body": "欢迎使用 Windows 7 演示（Python 复刻版）\n\n· 支持多张幻灯片\n· 可编辑标题与正文\n· 支持全屏放映\n· 支持保存 / 打开 JSON 演示文稿"},
        {"title": "功能概览", "body": "1. 左侧切换幻灯片\n2. 右侧编辑内容\n3. 点击“放映”进入全屏\n4. 空格 / 点击切换下一页，Esc 退出"},
        {"title": "谢谢观看", "body": "Windows 7 Standalone · V2.31"},
    ]
    cur = [0]
    overlay = [None]
    body = tk.Frame(win.content, bg="#ECE9D8")
    body.pack(side="top", fill="both", expand=True)
    left = tk.Frame(body, bg="#ECE9D8", width=180)
    left.pack(side="left", fill="y", padx=(8, 4), pady=6)
    lb = tk.Listbox(left, width=24, font=F(9), bg="#FFFFFF", highlightthickness=1, highlightbackground="#9AA7B8",
                    selectbackground="#316AC5", selectforeground="#FFFFFF", activestyle="none")
    lb.pack(side="top", fill="both", expand=True)
    right = tk.Frame(body, bg="#ECE9D8")
    right.pack(side="left", fill="both", expand=True, padx=(4, 8), pady=6)
    cv = tk.Canvas(right, bg="#1B2A3A", height=280, highlightthickness=1, highlightbackground="#8C9BB0")
    cv.pack(side="top", fill="x")
    tk.Label(right, text="标题:", bg="#ECE9D8", font=F(9), anchor="w").pack(side="top", fill="x", pady=(6, 0))
    title_var = tk.StringVar()
    t_ent = tk.Entry(right, textvariable=title_var, font=F(13, True), bg="#FFFFFF", relief="flat",
                     highlightthickness=1, highlightbackground="#7F9DB9", highlightcolor="#316AC5")
    t_ent.pack(side="top", fill="x", pady=2, ipady=3)
    tk.Label(right, text="正文:", bg="#ECE9D8", font=F(9), anchor="w").pack(side="top", fill="x", pady=(4, 0))
    b_txt = tk.Text(right, height=6, font=F(10), bg="#FFFFFF", relief="flat", wrap="word",
                    highlightthickness=1, highlightbackground="#7F9DB9", highlightcolor="#316AC5", padx=4, pady=3)
    b_txt.pack(side="top", fill="both", expand=True, pady=2)
    def refresh_list():
        lb.delete(0, "end")
        for i, s in enumerate(slides):
            lb.insert("end", " 幻灯片 %d · %s" % (i + 1, (s.get("title") or "")[:12]))
        if slides:
            lb.selection_set(cur[0])
    def draw_preview():
        cv.delete("all")
        w, h = 640, 360
        try:
            w = max(500, cv.winfo_width())
        except Exception:
            pass
        cv.create_rectangle(8, 8, w - 8, 280, fill="#FFFFFF", outline="#5C7A99", width=2)
        if not slides:
            return
        s = slides[cur[0]]
        cv.create_text(34, 34, text=s.get("title") or "", anchor="nw", fill="#163A70", font=F(18, True), width=w - 60)
        cv.create_text(34, 88, text=s.get("body") or "", anchor="nw", fill="#222222", font=F(11), width=w - 60)
        cv.create_text(w - 22, 266, text="%d / %d" % (cur[0] + 1, len(slides)), anchor="e", fill="#6A7F95", font=F(8))
    def load_editor():
        if not slides:
            title_var.set("")
            b_txt.delete("1.0", "end")
            draw_preview()
            return
        s = slides[cur[0]]
        title_var.set(s.get("title") or "")
        b_txt.delete("1.0", "end")
        b_txt.insert("1.0", s.get("body") or "")
        draw_preview()
    def sync_current(e=None):
        if not slides:
            return
        slides[cur[0]] = {"title": title_var.get(), "body": b_txt.get("1.0", "end-1c")}
        idx = cur[0]
        lb.delete(idx, idx)
        lb.insert(idx, " 幻灯片 %d · %s" % (idx + 1, (title_var.get() or "")[:12]))
        lb.selection_clear(0, "end")
        lb.selection_set(idx)
        draw_preview()
    title_var.trace_add("write", lambda *a: sync_current())
    b_txt.bind("<KeyRelease>", sync_current)
    def on_select(e=None):
        sel = lb.curselection()
        if sel:
            cur[0] = sel[0]
            load_editor()
    lb.bind("<<ListboxSelect>>", on_select)
    def new_slide():
        slides.append({"title": "新幻灯片", "body": "在此输入正文"})
        cur[0] = len(slides) - 1
        refresh_list()
        load_editor()
    def del_slide():
        if len(slides) <= 1:
            return
        slides.pop(cur[0])
        cur[0] = max(0, min(cur[0], len(slides) - 1))
        refresh_list()
        load_editor()
    def move(d):
        n = cur[0] + d
        if 0 <= n < len(slides):
            slides[cur[0]], slides[n] = slides[n], slides[cur[0]]
            cur[0] = n
            refresh_list()
            load_editor()
    def play():
        if overlay[0] is not None:
            return
        sync_current()
        idx = [cur[0]]
        ov = tk.Canvas(win.content, bg="#000000", highlightthickness=0)
        ov.place(x=0, y=0, relwidth=1.0, relheight=1.0)
        ov.tk.call("raise", ov._w)
        overlay[0] = ov
        def draw_ov():
            ov.delete("all")
            w = max(560, win.content.winfo_width())
            h = max(380, win.content.winfo_height())
            ov.create_rectangle(0, 0, w, h, fill="#0C1B2C", outline="")
            s = slides[idx[0]] if slides else {"title": "", "body": ""}
            ov.create_rectangle(30, 24, w - 30, h - 24, fill="#FFFFFF", outline="#4F7FB5", width=3)
            ov.create_text(64, 58, text=s.get("title") or "", anchor="nw", fill="#163A70", font=F(22, True), width=w - 128)
            ov.create_text(64, 130, text=s.get("body") or "", anchor="nw", fill="#222222", font=F(14), width=w - 128)
            ov.create_text(w - 44, h - 40, text="%d / %d   （点击/空格：下一页，Esc：退出）" % (idx[0] + 1, len(slides)), anchor="e", fill="#6A7F95", font=F(9))
        def next_s(e=None):
            if idx[0] + 1 < len(slides):
                idx[0] += 1
                draw_ov()
            else:
                stop()
        def stop(e=None):
            if overlay[0] is ov:
                try:
                    ov.destroy()
                except Exception:
                    pass
                overlay[0] = None
        ov.bind("<Button-1>", next_s)
        ov.bind("<space>", next_s)
        ov.bind("<Right>", next_s)
        ov.bind("<Escape>", stop)
        ov.focus_set()
        draw_ov()
    def save_to(p):
        try:
            write_text_file(p, json.dumps(slides, ensure_ascii=False, indent=1))
            win.set_title(os.path.basename(p) + " - 演示")
            msgbox(app, "演示", "演示文稿已保存：\n" + p, "info")
        except Exception as exc:
            msgbox(app, "演示", "保存失败：" + str(exc), "error")
    def save_as():
        file_dialog(app, "另存为", init_dir=app.doc_dir(), init_file="演示文稿.json", on_ok=save_to, mode="save", filter_ext=".*")
    def open_():
        def ok(p):
            t = read_text_file(p)
            try:
                data = json.loads(t or "[]")
                if isinstance(data, list) and data:
                    slides.clear()
                    slides.extend([{"title": str(x.get("title", "")), "body": str(x.get("body", ""))} for x in data if isinstance(x, dict)])
                    cur[0] = 0
                    refresh_list()
                    load_editor()
            except Exception as exc:
                msgbox(app, "演示", "无法读取演示文稿：" + str(exc), "error")
        file_dialog(app, "打开", init_dir=app.doc_dir(), on_ok=ok, mode="open", filter_ext=".*")
    tb = tk.Frame(win.content, bg="#ECE9D8")
    tb.pack(side="top", fill="x", padx=8, pady=(4, 0))
    for lab, cb in [("新建幻灯片", new_slide), ("删除", del_slide), ("上移", lambda: move(-1)), ("下移", lambda: move(1)),
                    ("放映 (F5)", play), ("保存", save_as), ("打开", open_)]:
        XPButton(tb, lab, command=cb, width=86 if len(lab) > 3 else 58, height=22).pack(side="left", padx=2)
    win.canvas.bind("<F5>", lambda e: play())
    refresh_list()
    load_editor()
    win.extra = {"slides": slides, "play": play, "save": save_to}


# ---------------------------------------------------------------- task manager
def build_taskmgr(win, opts):
    app = win.app
    body = tk.Frame(win.content, bg="#ECE9D8")
    body.pack(side="top", fill="both", expand=True, padx=8, pady=6)
    top = tk.Frame(body, bg="#ECE9D8")
    top.pack(side="top", fill="x")
    cpu_lbl = tk.Label(top, text="CPU 使用率: 0%", bg="#ECE9D8", fg="#1F4FC0", font=F(10, True))
    cpu_lbl.pack(side="left")
    mem_lbl = tk.Label(top, text="内存: 0%", bg="#ECE9D8", fg="#1F6F3F", font=F(10, True))
    mem_lbl.pack(side="left", padx=(18, 0))
    graph = tk.Canvas(body, height=110, bg="#101820", highlightthickness=1, highlightbackground="#6F8095")
    graph.pack(side="top", fill="x", pady=(5, 6))
    pan = tk.PanedWindow(body, orient="vertical", bg="#ECE9D8", sashwidth=4)
    pan.pack(side="top", fill="both", expand=True)
    lst = tk.Listbox(pan, font=Fm(9), bg="#FFFFFF", highlightthickness=1, highlightbackground="#9AA7B8",
                     selectbackground="#316AC5", selectforeground="#FFFFFF", activestyle="none")
    pan.add(lst, height=230)
    info = tk.Label(pan, text="选择进程查看说明；点击“结束任务”可关闭对应模拟程序。", bg="#F4F6F9", anchor="nw",
                    justify="left", font=F(9), padx=6, pady=4)
    pan.add(info)
    samples = [12.0] * 56
    procs = []
    def refresh_procs():
        procs.clear()
        procs.append(("System", 4, 120))
        procs.append(("explorer.exe", 28, 860))
        procs.append(("dwm.exe", 16, 520))
        for i, w in enumerate([w for w in app.mgr.wins if w.alive]):
            if w.app_id == "taskmgr":
                continue
            m = 9000 + (sum(ord(ch) for ch in (w.title or w.app_id)) % 6000)
            procs.append(("%s.exe" % w.app_id[:14], 12 + (i * 7) % 25, m))
        lst.delete(0, "end")
        lst.insert("end", "%-24s %8s %10s" % ("进程名", "CPU", "内存"))
        for nm, cpu, mem in procs:
            lst.insert("end", "%-24s %7d%% %8.1f MB" % (nm, cpu, mem / 1024.0))
        return len(procs)
    def tick():
        if not getattr(win, "alive", False):
            return
        n = refresh_procs()
        base = 14 + min(45, n * 3) + 10 * math.sin(time.time() * 1.3) + 4 * math.sin(time.time() * 3.1)
        base = max(4, min(97, base))
        samples.pop(0)
        samples.append(base)
        cpu_lbl.configure(text="CPU 使用率: %d%%" % int(base))
        mem_pct = max(12, min(92, int(22 + n * 6)))
        mem_lbl.configure(text="内存: %d%%（%d MB / 8192 MB）" % (mem_pct, int(4096 * mem_pct / 100.0)))
        graph.delete("all")
        w = max(300, graph.winfo_width())
        h = 108
        for i in range(1, 4):
            graph.create_line(0, int(h * i / 4.0), w, int(h * i / 4.0), fill="#24415A")
        pts = []
        for i, v in enumerate(samples):
            x = int(i * w / float(len(samples) - 1))
            y = int(h - 6 - (v / 100.0) * (h - 12))
            pts.extend([x, y])
        if len(pts) >= 4:
            graph.create_line(*pts, fill="#49D26B", width=2, smooth=True)
        graph.create_text(w - 8, 10, text="CPU %d%%  |  %s" % (int(base), time.strftime("%H:%M:%S")), anchor="ne",
                          fill="#BFE8D0", font=F(8))
        win.after(700, tick)
    def end_task():
        sel = lst.curselection()
        if not sel:
            return
        i = sel[0] - 1
        if i < 3:
            msgbox(app, "任务管理器", "无法结束系统关键进程。", "warn")
            return
        wins = [w for w in app.mgr.wins if w.alive and w.app_id != "taskmgr"]
        if 0 <= i - 3 < len(wins):
            w = wins[i - 3]
            try:
                w.close()
            except Exception:
                pass
            refresh_procs()
    def on_sel(e=None):
        sel = lst.curselection()
        if not sel:
            return
        i = sel[0] - 1
        if 0 <= i < len(procs):
            nm, cpu, mem = procs[i]
            info.configure(text="进程: %s\nCPU 约 %d%% · 内存 %.1f MB\n状态: 正在运行" % (nm, cpu, mem / 1024.0))
    lst.bind("<<ListboxSelect>>", on_sel)
    bf = tk.Frame(win.content, bg="#ECE9D8")
    bf.pack(side="bottom", fill="x", padx=8, pady=5)
    XPButton(bf, "结束任务", command=end_task, width=84, height=23).pack(side="right", padx=2)
    XPButton(bf, "运行新任务", command=app.show_run_dialog, width=84, height=23).pack(side="right", padx=2)
    tk.Label(bf, text="Windows 任务管理器 · 进程数: %d" % len(app.mgr.wins), bg="#ECE9D8", font=F(8), fg="#555555").pack(side="left")
    tick()
    win.extra = {"refresh": refresh_procs, "samples": samples}


def build_localfolder(win, opts):
    app = win.app
    try:
        start_dir = os.path.abspath(opts.get("path") or app.desk_dir())
    except Exception:
        start_dir = app.desk_dir()
    if not os.path.isdir(start_dir):
        start_dir = app.desk_dir()
    st = {"dir": start_dir, "entries": []}
    bar = tk.Frame(win.content, bg="#ECE9D8")
    bar.pack(side="top", fill="x", padx=8, pady=(8, 4))
    loc = tk.Label(bar, text="", bg="#FFFFFF", fg="#123A68", font=F(9), anchor="w", relief="solid", bd=1)
    loc.pack(side="left", fill="x", expand=True, padx=(0, 6), ipady=3)
    XPButton(bar, "向上", command=lambda: go_up(), width=54, height=23).pack(side="left", padx=2)
    XPButton(bar, "刷新", command=lambda: refresh(), width=54, height=23).pack(side="left", padx=2)

    tb = tk.Frame(win.content, bg="#ECE9D8")
    tb.pack(side="top", fill="x", padx=8, pady=(0, 4))
    XPButton(tb, "新建文件夹", command=lambda: new_folder(), width=88, height=23).pack(side="left", padx=(0, 4))
    XPButton(tb, "新建快捷方式", command=lambda: new_shortcut(), width=100, height=23).pack(side="left", padx=4)
    XPButton(tb, "新建文本文档", command=lambda: new_text(), width=100, height=23).pack(side="left", padx=4)
    XPButton(tb, "重命名", command=lambda: do_rename(), width=66, height=23).pack(side="right", padx=2)
    XPButton(tb, "删除", command=lambda: do_delete(), width=66, height=23).pack(side="right", padx=2)

    lb = tk.Listbox(win.content, font=F(10), bg="#FFFFFF", fg="#111111", selectbackground="#316AC5",
                    selectforeground="#FFFFFF", activestyle="none", highlightthickness=1, highlightbackground="#9AA7B8")
    lb.pack(fill="both", expand=True, padx=8, pady=(0, 5))
    info = tk.Label(win.content, text="", bg="#ECE9D8", fg="#555555", font=F(8), anchor="w")
    info.pack(side="bottom", fill="x", padx=8, pady=(0, 3))

    def refresh(select_path=None):
        st["entries"] = []
        lb.delete(0, "end")
        d = st["dir"]
        loc.configure(text=d)
        try:
            win.set_title(os.path.basename(d) or d)
        except Exception:
            pass
        try:
            names = sorted(os.listdir(d), key=lambda n: (not os.path.isdir(os.path.join(d, n)), n.lower()))
        except Exception:
            names = []
        for n in names:
            if n.startswith("."):
                continue
            p = os.path.join(d, n)
            if os.path.isdir(p):
                st["entries"].append((n, p, "folder", n))
                lb.insert("end", "  [文件夹]  " + n)
            elif n.lower().endswith(".lnk"):
                label = n[:-4]
                target = ""
                try:
                    raw = json.loads(open(p, "r", encoding="utf-8").read())
                    label = str(raw.get("name") or label)
                    target = str(raw.get("target") or "")
                except Exception:
                    pass
                st["entries"].append((label, p, "link", target))
                lb.insert("end", "  [快捷方式]  %s  →  %s" % (label, target))
            else:
                k = win7_media_kind(p)
                tag = "[图片]" if k == "image" else ("[媒体]" if k in ("audio", "video") else "[文件]")
                st["entries"].append((n, p, "file", ""))
                lb.insert("end", "  %s  %s" % (tag, n))
        info.configure(text="%s  ·  %d 个项目  ·  右键可新建/重命名/删除" % (d, len(st["entries"])))
        if select_path:
            for i, (_, p, _, _) in enumerate(st["entries"]):
                if os.path.normcase(p) == os.path.normcase(select_path):
                    lb.selection_clear(0, "end")
                    lb.selection_set(i)
                    lb.see(i)
                    break

    def cur():
        sel = lb.curselection()
        if not sel or sel[0] >= len(st["entries"]):
            return None
        return st["entries"][sel[0]]

    def enter_selected(e=None):
        it = cur()
        if not it:
            return
        _, p, kind, _ = it
        if kind == "folder":
            st["dir"] = p
            refresh()
        else:
            win7_open_local_path(app, p)

    def go_up():
        d = os.path.dirname(st["dir"])
        if d and os.path.isdir(d) and os.path.normcase(d) != os.path.normcase(st["dir"]):
            old = st["dir"]
            st["dir"] = d
            refresh(old)

    def new_folder():
        def done(p):
            refresh(p)
        win7_create_folder(app, st["dir"], done)

    def new_shortcut():
        def done(p):
            refresh(p)
        win7_create_shortcut_prompt(app, st["dir"], done)

    def new_text():
        def done(p):
            refresh(p)
        win7_create_textfile(app, st["dir"], done)

    def do_rename():
        it = cur()
        if not it:
            return

        def done(np):
            refresh(np)
        win7_rename_prompt(app, it[1], done)

    def do_delete():
        it = cur()
        if not it:
            return
        win7_delete_path(app, it[1], lambda: refresh(), it[0])

    def props():
        it = cur()
        if not it:
            return
        label, p, kind, target = it
        typ = {"folder": "文件夹", "link": "快捷方式", "file": "文件"}.get(kind, "文件")
        extra = "\n目标: " + target if kind == "link" else ""
        app.msgbox(label + " 属性", "名称: %s\n类型: %s\n位置: %s%s" % (label, typ, p, extra), "info")

    def open_menu(e):
        idx = lb.nearest(e.y)
        rx = e.x_root - app.root.winfo_rootx()
        ry = e.y_root - app.root.winfo_rooty()
        if 0 <= idx < len(st["entries"]):
            lb.selection_clear(0, "end")
            lb.selection_set(idx)
            app.show_menu([
                dict(label="打开", cmd=enter_selected),
                dict(sep=True),
                dict(label="重命名", cmd=do_rename),
                dict(label="删除", cmd=do_delete),
                dict(sep=True),
                dict(label="属性", cmd=props),
            ], rx, ry)
        else:
            app.show_menu([
                dict(label="新建", sub=[
                    dict(label="文件夹", icon="folder", cmd=new_folder),
                    dict(label="快捷方式", icon="link", cmd=new_shortcut),
                    dict(sep=True),
                    dict(label="文本文档", icon="txt", cmd=new_text),
                ]),
                dict(sep=True),
                dict(label="刷新", cmd=refresh),
                dict(label="属性", icon="display", cmd=lambda: app.open_app("display")),
            ], rx, ry)

    lb.bind("<Double-Button-1>", enter_selected)
    lb.bind("<Button-3>", open_menu)
    lb.bind("<Return>", enter_selected)
    refresh()
    win.extra = {"refresh": refresh, "state": st, "go": lambda d: (st.__setitem__("dir", os.path.abspath(d)), refresh())}


# ---------------------------------------------------------------- image viewer
def win7_image_allowed(app, path):
    """Only allow images stored inside the Windows 7 simulator."""
    try:
        real = os.path.realpath(str(path or ""))
        import tempfile
        roots = [app.pics_dir(), os.path.join(assets_root(), "wallpaper"),
                 os.path.join(tempfile.gettempdir(), "winxp_dl")]
        for root in roots:
            rr = os.path.realpath(root)
            try:
                if os.path.commonpath([rr, real]) == rr:
                    return True
            except Exception:
                pass
    except Exception:
        pass
    return False


def build_imageviewer(win, opts):
    app = win.app
    images = []
    def collect():
        images.clear()
        try:
            for n in sorted(os.listdir(app.pics_dir())):
                if n.lower().endswith(W7_IMAGE_EXT):
                    images.append((n, os.path.join(app.pics_dir(), n)))
        except Exception:
            pass
        wdir = os.path.join(assets_root(), "wallpaper")
        try:
            for n in sorted(os.listdir(wdir)):
                if n.lower().endswith((".jpg", ".jpeg", ".png", ".bmp")):
                    images.append((n, os.path.join(wdir, n)))
        except Exception:
            pass
        try:
            for f in getattr(app, "dl_files", []):
                nm = str(f.get("name") or "")
                if os.path.splitext(nm)[1].lower() in W7_IMAGE_EXT:
                    try:
                        tp = app.release_dl_file(f)
                        if os.path.isfile(tp):
                            images.append((nm + "（下载）", tp))
                    except Exception:
                        pass
        except Exception:
            pass
        if opts.get("path") and os.path.isfile(opts["path"]) and win7_image_allowed(app, opts["path"]):
            images.insert(0, (os.path.basename(opts["path"]), opts["path"]))
    collect()
    st = {"idx": 0, "zoom": 1.0, "fit": True, "rot": 0, "photo": None, "slide": False, "meta": {}}
    tb = tk.Frame(win.content, bg="#EEF3F9", height=54)
    tb.pack(side="top", fill="x")
    tb.pack_propagate(False)
    bbar = tk.Frame(win.content, bg="#E5EDF6", height=34)
    bbar.pack(side="bottom", fill="x")
    bbar.pack_propagate(False)
    cv = tk.Canvas(win.content, bg="#DCE6F2", highlightthickness=0, bd=0)
    cv.pack(side="top", fill="both", expand=True)
    def tb_btn(parent, text, cb, width=52):
        b = tk.Button(parent, text=text, command=cb, bg="#EEF3F9", activebackground="#D5E5F5",
                      relief="flat", bd=0, font=F(9), fg="#163A70", cursor="hand2", width=width // 8 + 1)
        b.pack(side="left", padx=2, pady=8)
        return b
    tb_btn(tb, "◀", lambda: step(-1), 40)
    tb_btn(tb, "▶", lambda: step(1), 40)
    tk.Frame(tb, bg="#C8D6E6", width=1, height=36).pack(side="left", padx=6, pady=9)
    tb_btn(tb, "↺ 逆时针", lambda: rotate(-90), 76)
    tb_btn(tb, "↻ 顺时针", lambda: rotate(90), 76)
    tb_btn(tb, "删除", lambda: delete_pic(), 52)
    tb_btn(tb, "幻灯片", lambda: toggle_slide(), 60)
    tb_btn(tb, "打印", lambda: print_pic(), 52)
    tb_btn(tb, "缩小", lambda: zoom(-0.2), 52)
    tb_btn(tb, "放大", lambda: zoom(0.2), 52)
    tb_btn(tb, "实际大小", lambda: actual_size(), 70)
    tb_btn(tb, "适应窗口", lambda: fit_size(), 70)
    tb_btn(tb, "我的图片", lambda: app.open_app("mypics"), 70)
    left = tk.Frame(bbar, bg="#E5EDF6")
    left.pack(side="left", fill="both", expand=True, padx=10)
    info_lbl = tk.Label(left, text="", bg="#E5EDF6", fg="#26364A", font=F(9), anchor="w")
    info_lbl.pack(side="left", fill="y")
    zoom_lbl = tk.Label(bbar, text="", bg="#E5EDF6", fg="#26364A", font=F(9), width=28, anchor="e")
    zoom_lbl.pack(side="right", padx=10)
    def load_pic(path, maxw, maxh):
        try:
            from PIL import Image, ImageTk
            im = Image.open(path)
            ow, oh = im.size
            if st["rot"]:
                im = im.rotate(-st["rot"], expand=True)
                ow, oh = im.size
            st["meta"]["orig"] = (ow, oh)
            if st["fit"]:
                c = im.copy()
                c.thumbnail((max(80, maxw), max(80, maxh)))
                return ImageTk.PhotoImage(c, master=cv), c.size
            nw, nh = max(16, int(ow * st["zoom"])), max(16, int(oh * st["zoom"]))
            c = im.resize((nw, nh))
            return ImageTk.PhotoImage(c, master=cv), c.size
        except Exception:
            pass
        try:
            ph = tk.PhotoImage(master=cv, file=path)
            st["meta"]["orig"] = (ph.width(), ph.height())
            return ph, (ph.width(), ph.height())
        except Exception:
            return None, (0, 0)
    def show():
        cv.delete("all")
        if not images:
            st["photo"] = None
            cv.create_text(max(300, cv.winfo_width() // 2), max(180, cv.winfo_height() // 2),
                           text="没有可显示的图片\n请将图片放入模拟器的「我的图片」文件夹", fill="#4E6078", font=F(11), justify="center")
            info_lbl.configure(text="Windows 照片查看器 · 0 张图片")
            zoom_lbl.configure(text="")
            return
        st["idx"] %= len(images)
        nm, path = images[st["idx"]]
        cw, ch = max(360, cv.winfo_width()), max(260, cv.winfo_height())
        ph, disp = load_pic(path, cw - 40, ch - 30)
        if ph is not None:
            st["photo"] = ph
            cv.create_image(cw // 2, ch // 2, image=ph, anchor="center")
        else:
            cv.create_text(cw // 2, ch // 2, text="无法加载图片：\n" + nm + "\n（该格式需要 Pillow 支持）", fill="#4E6078", font=F(10), justify="center")
        try:
            sz = os.path.getsize(path)
        except Exception:
            sz = 0
        ow, oh = st["meta"].get("orig") or disp
        info_lbl.configure(text="%s    %d / %d     %.0f × %.0f 像素    %.1f KB" % (nm, st["idx"] + 1, len(images), ow, oh, sz / 1024.0))
        if st["fit"]:
            zoom_lbl.configure(text="适应窗口")
        else:
            zoom_lbl.configure(text="缩放 %d%%" % int(st["zoom"] * 100))
    def step(d):
        stop_slide()
        st["idx"] += d
        st["rot"] = 0
        st["fit"] = True
        st["zoom"] = 1.0
        show()
    def zoom(d):
        st["fit"] = False
        st["zoom"] = max(0.1, min(6.0, st["zoom"] + d))
        show()
    def actual_size():
        st["fit"] = False
        st["zoom"] = 1.0
        show()
    def fit_size():
        st["fit"] = True
        st["zoom"] = 1.0
        show()
    def rotate(d):
        if st["photo"] is None and images:
            pass
        st["rot"] = (st["rot"] + d) % 360
        show()
    def delete_pic():
        if not images:
            return
        nm, path = images[st["idx"]]
        pabs = os.path.abspath(path)
        pdir = os.path.abspath(app.pics_dir())
        if os.path.dirname(pabs) != pdir:
            app.msgbox("删除图片", "只能删除模拟器「我的图片」文件夹中的图片：\n" + nm, "info")
            return
        def done(v):
            if not v:
                return
            try:
                os.remove(pabs)
            except Exception as exc:
                app.msgbox("删除图片", "删除失败：%s" % exc, "error")
                return
            collect()
            if images:
                st["idx"] = min(st["idx"], len(images) - 1)
            show()
        app.msgbox("删除图片", "确定要将这张图片移到回收站吗？\n" + nm, "warn",
                   [("删除", True, True), ("取消", False, False)], on_result=done, width=380)
    def toggle_slide():
        if st["slide"]:
            stop_slide()
            return
        if not images:
            return
        st["slide"] = True
        st["fit"] = True
        show()
        slide_next()
    def stop_slide():
        st["slide"] = False
    def slide_next():
        if not st["slide"] or not win.alive:
            return
        st["idx"] = (st["idx"] + 1) % max(1, len(images))
        show()
        win.after(2800, slide_next)
    def print_pic():
        if not images:
            return
        nm, _ = images[st["idx"]]
        app.msgbox("打印图片", "已把 %s 发送到默认打印机（Microsoft XPS Document Writer）。\n正在打印 1 份。" % nm, "info")
    def set_wall():
        if not images:
            return
        nm, _ = images[st["idx"]]
        kind = os.path.splitext(nm)[0]
        walls = [k for _, k in wallpaper_list()]
        if kind in walls:
            app.desktop.wallpaper = kind
            app.save["wallpaper"] = kind
            app.desktop.draw_wallpaper()
            app.persist(force=True)
            app.msgbox("Windows 照片查看器", "已将此图片设为桌面背景。", "info")
        else:
            app.msgbox("Windows 照片查看器", "只有 Windows 7 主题壁纸可以直接设为桌面背景。\n当前图片：" + nm, "info")
    cv.bind("<Left>", lambda e: step(-1))
    cv.bind("<Right>", lambda e: step(1))
    cv.bind("<Double-Button-1>", lambda e: (fit_size() if not st["fit"] else actual_size()))
    cv.bind("<MouseWheel>", lambda e: zoom(0.2 if getattr(e, "delta", 0) > 0 else -0.2))
    cv.bind("<Configure>", lambda e: show())
    win.after(80, show)
    win.extra = {"images": images, "step": step, "show": show, "rotate": rotate, "zoom": zoom,
                 "fit": fit_size, "actual": actual_size, "state": st}


# ---------------------------------------------------------------- zip manager
def build_zipmgr(win, opts):
    import zipfile
    app = win.app
    body = tk.Frame(win.content, bg="#ECE9D8")
    body.pack(side="top", fill="both", expand=True, padx=8, pady=6)
    tk.Label(body, text="我的文档中的文件：", bg="#ECE9D8", font=F(9, True), anchor="w").pack(side="top", fill="x")
    left = tk.Frame(body, bg="#ECE9D8")
    left.pack(side="left", fill="both", expand=True, padx=(0, 4))
    files = tk.Listbox(left, font=F(9), bg="#FFFFFF", highlightthickness=1, highlightbackground="#9AA7B8",
                       selectbackground="#316AC5", selectforeground="#FFFFFF", activestyle="none")
    files.pack(side="top", fill="both", expand=True)
    right = tk.Frame(body, bg="#ECE9D8")
    right.pack(side="left", fill="both", expand=True, padx=(4, 0))
    tk.Label(right, text="压缩包内容：", bg="#ECE9D8", font=F(9, True), anchor="w").pack(side="top", fill="x")
    contents = tk.Listbox(right, font=Fm(9), bg="#FFFFFF", highlightthickness=1, highlightbackground="#9AA7B8",
                          selectbackground="#316AC5", selectforeground="#FFFFFF", activestyle="none")
    contents.pack(side="top", fill="both", expand=True)
    status = tk.Label(win.content, text="压缩管理器 · 支持 ZIP 压缩与解压", bg="#ECE9D8", font=F(8), fg="#555555", anchor="w")
    def refresh():
        files.delete(0, "end")
        try:
            names = sorted(os.listdir(app.doc_dir()))
        except Exception:
            names = []
        st_items = []
        for n in names:
            p = os.path.join(app.doc_dir(), n)
            try:
                sz = os.path.getsize(p) if os.path.isfile(p) else 0
            except Exception:
                sz = 0
            st_items.append((n, p, sz))
            files.insert("end", "%s  %s  [%.1f KB]" % ("📁" if os.path.isdir(p) else "📄", n, sz / 1024.0))
        win.extra["items"] = st_items
        status.configure(text="压缩管理器 · 共 %d 项 · 目录：%s" % (len(st_items), app.doc_dir()))
    def backup(*args):
        p = os.path.join(app.doc_dir(), "我的文档备份_%s.zip" % time.strftime("%Y%m%d_%H%M%S"))
        try:
            cnt = 0
            with zipfile.ZipFile(p, "w", zipfile.ZIP_DEFLATED) as z:
                for root, dirs, fs in os.walk(app.doc_dir()):
                    dirs[:] = [d for d in dirs if d != "__pycache__"]
                    for f in fs:
                        fp = os.path.join(root, f)
                        if os.path.abspath(fp) == os.path.abspath(p):
                            continue
                        z.write(fp, os.path.relpath(fp, app.doc_dir()))
                        cnt += 1
            refresh()
            auto_select(os.path.basename(p))
            msgbox(app, "压缩管理器", "备份完成：\n%s\n共压缩 %d 个文件。" % (p, cnt), "info")
        except Exception as exc:
            msgbox(app, "压缩管理器", "压缩失败：" + str(exc), "error")
    def auto_select(name):
        items = win.extra.get("items") or []
        for i, it in enumerate(items):
            if it[0] == name:
                files.selection_clear(0, "end")
                files.selection_set(i)
                files.see(i)
                show_zip()
                break
    def selected_item():
        sel = files.curselection()
        if not sel:
            return None
        items = win.extra.get("items") or []
        idx = sel[0]
        return items[idx] if 0 <= idx < len(items) else None
    def show_zip(e=None):
        contents.delete(0, "end")
        it = selected_item()
        if not it:
            return
        nm, p, sz = it
        if not nm.lower().endswith(".zip") or not os.path.isfile(p):
            contents.insert("end", "（选中项不是 ZIP 文件）")
            return
        try:
            with zipfile.ZipFile(p) as z:
                for zi in z.infolist()[:500]:
                    contents.insert("end", "%-46s %9d" % (zi.filename[:46], zi.file_size))
        except Exception as exc:
            contents.insert("end", "无法读取压缩包: %s" % exc)
    def extract(*args):
        it = selected_item()
        if not it or not it[0].lower().endswith(".zip"):
            msgbox(app, "压缩管理器", "请先选中一个 ZIP 文件。", "warn")
            return
        nm, p, sz = it
        out = os.path.join(app.doc_dir(), os.path.splitext(nm)[0] + "_解压")
        try:
            os.makedirs(out, exist_ok=True)
            base = os.path.abspath(out)
            with zipfile.ZipFile(p) as z:
                for zi in z.infolist():
                    target = os.path.abspath(os.path.join(out, zi.filename))
                    if not (target == base or target.startswith(base + os.sep)):
                        continue
                    if zi.is_dir():
                        os.makedirs(target, exist_ok=True)
                    else:
                        os.makedirs(os.path.dirname(target), exist_ok=True)
                        with z.open(zi) as src, open(target, "wb") as dst:
                            while True:
                                blk = src.read(65536)
                                if not blk:
                                    break
                                dst.write(blk)
            refresh()
            msgbox(app, "压缩管理器", "已解压到：\n" + out, "info")
        except Exception as exc:
            msgbox(app, "压缩管理器", "解压失败：" + str(exc), "error")
    def delete_sel():
        it = selected_item()
        if not it:
            return
        nm, p, sz = it
        try:
            if os.path.isdir(p):
                shutil.rmtree(p)
            else:
                os.remove(p)
            refresh()
        except Exception as exc:
            msgbox(app, "压缩管理器", "删除失败：" + str(exc), "error")
    files.bind("<<ListboxSelect>>", show_zip)
    bf = tk.Frame(body, bg="#ECE9D8")
    bf.pack(side="bottom", fill="x", pady=(5, 0), before=left)
    for lab, cb in [("备份我的文档为 ZIP", backup), ("解压选中 ZIP", extract), ("刷新", refresh), ("删除选中", delete_sel)]:
        XPButton(bf, lab, command=cb, width=112 if len(lab) > 6 else 78, height=23).pack(side="left", padx=2)
    status.pack(side="bottom", fill="x", padx=8, pady=(0, 4))
    win.extra = {"refresh": refresh, "backup": backup, "extract": extract, "items": []}
    refresh()


# ---------------------------------------------------------------- calendar
def build_calendar(win, opts):
    import calendar as _cal
    app = win.app
    today = time.localtime()
    st = {"y": today.tm_year, "m": today.tm_mon, "day": today.tm_mday}
    note_path = os.path.join(app.doc_dir(), "日历备忘录.json")
    notes = {}
    try:
        with open(note_path, "r", encoding="utf-8") as fh:
            raw = json.load(fh)
        if isinstance(raw, dict):
            notes = {str(k): str(v) for k, v in raw.items() if isinstance(v, (str, int, float))}
    except Exception:
        notes = {}
    top = tk.Frame(win.content, bg="#ECE9D8")
    top.pack(side="top", fill="x", padx=10, pady=8)
    clock = tk.Label(top, text="", bg="#ECE9D8", fg="#1F4FC0", font=F(12, True))
    clock.pack(side="left")
    hdr = tk.Frame(win.content, bg="#ECE9D8")
    hdr.pack(side="top", fill="x", padx=10)
    prev_b = XPButton(hdr, "◀ 上月", command=lambda: shift(-1), width=68, height=23)
    prev_b.pack(side="left")
    title_lbl = tk.Label(hdr, text="", bg="#ECE9D8", fg="#163A70", font=F(12, True), width=16)
    title_lbl.pack(side="left", padx=8)
    XPButton(hdr, "下月 ▶", command=lambda: shift(1), width=68, height=23).pack(side="left")
    XPButton(hdr, "今天", command=lambda: today_btn(), width=56, height=23).pack(side="left", padx=8)
    grid = tk.Frame(win.content, bg="#ECE9D8")
    grid.pack(side="top", fill="x", padx=10, pady=6)
    cells = []
    for r in range(6):
        row = []
        for c in range(7):
            lbl = tk.Label(grid, text="", bg="#FFFFFF", fg="#222222", font=F(10), width=8, height=2,
                           relief="solid", bd=1, cursor="hand2")
            lbl.grid(row=r, column=c, padx=1, pady=1, sticky="nsew")
            row.append(lbl)
        cells.append(row)
    for c in range(7):
        grid.columnconfigure(c, weight=1)
    note_frame = tk.Frame(win.content, bg="#ECE9D8")
    note_frame.pack(side="top", fill="both", expand=True, padx=10, pady=(2, 8))
    note_lbl = tk.Label(note_frame, text="选中日期备注：", bg="#ECE9D8", font=F(9), anchor="w")
    note_lbl.pack(side="top", fill="x")
    note_txt = tk.Text(note_frame, height=4, font=F(10), wrap="word", bg="#FFFFFF", relief="flat",
                       highlightthickness=1, highlightbackground="#7F9DB9")
    note_txt.pack(side="left", fill="both", expand=True, pady=2)
    def note_key(d=None):
        return "%04d-%02d-%02d" % (st["y"], st["m"], st["day"] if d is None else d)
    def save_note():
        k = note_key()
        v = note_txt.get("1.0", "end-1c").strip()
        if v:
            notes[k] = v
        else:
            notes.pop(k, None)
        try:
            write_text_file(note_path, json.dumps(notes, ensure_ascii=False, indent=1))
        except Exception:
            pass
    def load_note():
        note_lbl.configure(text="%s 备注：" % note_key())
        note_txt.delete("1.0", "end")
        note_txt.insert("1.0", notes.get(note_key(), ""))
    def select_day(d):
        save_note()
        st["day"] = d
        load_note()
        draw_grid()
    def draw_grid():
        title_lbl.configure(text="%d 年 %d 月" % (st["y"], st["m"]))
        first_wd, ndays = _cal.monthrange(st["y"], st["m"])
        for r in range(6):
            for c in range(7):
                lbl = cells[r][c]
                idx = r * 7 + c - first_wd + 1
                if 1 <= idx <= ndays:
                    lbl.configure(text=str(idx))
                    key = "%04d-%02d-%02d" % (st["y"], st["m"], idx)
                    bg = "#2F6FD8" if idx == st["day"] else ("#FFF2B8" if key in notes else "#FFFFFF")
                    fg = "#FFFFFF" if idx == st["day"] else "#222222"
                    lbl.configure(bg=bg, fg=fg, command=None)
                    lbl.bind("<Button-1>", lambda e, d=idx: select_day(d))
                else:
                    lbl.configure(text="", bg="#F0F2F5", fg="#888888")
                    lbl.bind("<Button-1>", lambda e: None)
    def shift(d):
        save_note()
        m = st["m"] + d
        y = st["y"]
        while m < 1:
            m += 12
            y -= 1
        while m > 12:
            m -= 12
            y += 1
        st["y"], st["m"] = y, m
        st["day"] = 1
        load_note()
        draw_grid()
    def today_btn():
        save_note()
        t = time.localtime()
        st["y"], st["m"], st["day"] = t.tm_year, t.tm_mon, t.tm_mday
        load_note()
        draw_grid()
    def tick():
        if not getattr(win, "alive", False):
            return
        clock.configure(text=time.strftime("%Y-%m-%d  %H:%M:%S  %A"))
        win.after(1000, tick)
    XPButton(note_frame, "保存备注", command=lambda: (save_note(), msgbox(app, "日历", "备注已保存。", "info")), width=78, height=24).pack(side="right", padx=(6, 0))
    draw_grid()
    load_note()
    tick()
    win.extra = {"shift": shift, "select": select_day, "notes": notes, "day": lambda: st["day"]}


# ---------------------------------------------------------------- 2048 game
def build_game2048(win, opts):
    app = win.app
    size = 4
    grid = [[0] * size for _ in range(size)]
    score = [0]
    cv = tk.Canvas(win.content, bg="#BBADA0", highlightthickness=0)
    cv.pack(side="top", fill="both", expand=True)
    top = tk.Frame(win.content, bg="#ECE9D8")
    top.pack(side="bottom", fill="x", padx=8, pady=5)
    lbl = tk.Label(top, text="分数: 0", bg="#ECE9D8", font=F(11, True), fg="#5A4A3A")
    lbl.pack(side="left")
    colors = {0: "#CDC1B4", 2: "#EEE4DA", 4: "#EDE0C8", 8: "#F2B179", 16: "#F59563", 32: "#F67C5F",
              64: "#F65E3B", 128: "#EDCF72", 256: "#EDCC61", 512: "#EDC850", 1024: "#EDC53F", 2048: "#EDC22E"}
    def spawn():
        empties = [(r, c) for r in range(size) for c in range(size) if grid[r][c] == 0]
        if not empties:
            return
        r, c = random.choice(empties)
        grid[r][c] = 4 if random.random() < 0.1 else 2
    def draw():
        cv.delete("all")
        w = max(320, cv.winfo_width())
        h = max(320, cv.winfo_height())
        cell = min(w, h) // size - 10
        ox = (w - (cell * size + 10 * (size + 1))) // 2
        oy = (h - (cell * size + 10 * (size + 1))) // 2
        for r in range(size):
            for c in range(size):
                x = ox + 10 + c * (cell + 10)
                y = oy + 10 + r * (cell + 10)
                v = grid[r][c]
                cv.create_rectangle(x, y, x + cell, y + cell, fill=colors.get(v, "#3C3A32"), outline="")
                fg = "#776E65" if v in (0, 2, 4) else "#F9F6F2"
                cv.create_text(x + cell // 2, y + cell // 2, text=str(v) if v else "", fill=fg,
                               font=("DejaVu Sans", max(12, cell // 3), "bold"))
        lbl.configure(text="分数: %d" % score[0])
    def move(d):
        moved = False
        before = [row[:] for row in grid]
        if d in ("LEFT", "RIGHT"):
            for r in range(size):
                row = [v for v in grid[r] if v]
                if d == "RIGHT":
                    row.reverse()
                out = []
                i = 0
                while i < len(row):
                    if i + 1 < len(row) and row[i] == row[i + 1]:
                        out.append(row[i] * 2)
                        score[0] += row[i] * 2
                        i += 2
                    else:
                        out.append(row[i])
                        i += 1
                out += [0] * (size - len(out))
                if d == "RIGHT":
                    out.reverse()
                grid[r] = out
        else:
            for c in range(size):
                col = [grid[r][c] for r in range(size) if grid[r][c]]
                if d == "DOWN":
                    col.reverse()
                out = []
                i = 0
                while i < len(col):
                    if i + 1 < len(col) and col[i] == col[i + 1]:
                        out.append(col[i] * 2)
                        score[0] += col[i] * 2
                        i += 2
                    else:
                        out.append(col[i])
                        i += 1
                out += [0] * (size - len(out))
                if d == "DOWN":
                    out.reverse()
                for r in range(size):
                    grid[r][c] = out[r]
        if grid != before:
            moved = True
            spawn()
        draw()
        if not any(0 in row for row in grid):
            can = False
            for r in range(size):
                for c in range(size):
                    if c + 1 < size and grid[r][c] == grid[r][c + 1]:
                        can = True
                    if r + 1 < size and grid[r][c] == grid[r + 1][c]:
                        can = True
            if not can:
                cv.create_text(max(300, cv.winfo_width()) // 2, 20, text="游戏结束！按“新游戏”重来", fill="#8B1A1A", font=F(12, True))
        return moved
    def new_game():
        for r in range(size):
            for c in range(size):
                grid[r][c] = 0
        score[0] = 0
        spawn()
        spawn()
        draw()
    def key(e):
        d = {"Left": "LEFT", "Right": "RIGHT", "Up": "UP", "Down": "DOWN"}.get(e.keysym)
        if d:
            move(d)
            return "break"
    cv.bind("<Key>", key)
    cv.bind("<Button-1>", lambda e: cv.focus_set())
    cv.bind("<Configure>", lambda e: draw())
    XPButton(top, "新游戏", command=new_game, width=70, height=23).pack(side="right")
    new_game()
    win.after(60, lambda: (cv.focus_set(), draw()))
    win.extra = {"move": move, "new": new_game, "grid": grid, "score": score}


# ---------------------------------------------------------------- tetris
def build_tetris(win, opts):
    app = win.app
    CW, CH = 10, 20
    S = 22
    SHAPES = [
        [[1, 1, 1, 1]],
        [[1, 1, 1], [0, 1, 0]],
        [[1, 1, 0], [0, 1, 1]],
        [[0, 1, 1], [1, 1, 0]],
        [[1, 1], [1, 1]],
        [[1, 0, 0], [1, 1, 1]],
        [[0, 0, 1], [1, 1, 1]],
    ]
    COLS = ["#35C6F4", "#3B6FE0", "#F2A23A", "#F2D23A", "#3FD26B", "#A45CE6", "#E84A4A"]
    grid = [[None] * CW for _ in range(CH)]
    st = {"piece": None, "x": 3, "y": 0, "score": 0, "lines": 0, "paused": False, "over": False, "job": None}
    cv = tk.Canvas(win.content, bg="#0B1220", width=CW * S, height=CH * S, highlightthickness=0)
    cv.pack(side="left", fill="both", expand=True, padx=(8, 2), pady=8)
    side = tk.Frame(win.content, bg="#ECE9D8")
    side.pack(side="left", fill="y", padx=(2, 8), pady=8)
    info = tk.Label(side, text="", bg="#ECE9D8", fg="#163A70", font=F(11, True), justify="left")
    info.pack(side="top", anchor="w")
    for lab, cb in [("新游戏", lambda: new_game()), ("暂停/继续", lambda: toggle_pause()), ("左", lambda: move(-1)),
                    ("右", lambda: move(1)), ("转", lambda: rotate()), ("下", lambda: soft_drop())]:
        XPButton(side, lab, command=cb, width=92, height=25).pack(side="top", pady=2)
    def clone(p):
        return [row[:] for row in p]
    def valid(x, y, p):
        for r, row in enumerate(p):
            for c, v in enumerate(row):
                if v:
                    xx, yy = x + c, y + r
                    if xx < 0 or xx >= CW or yy >= CH:
                        return False
                    if yy >= 0 and grid[yy][xx]:
                        return False
        return True
    def new_piece():
        i = random.randrange(len(SHAPES))
        st["piece"] = clone(SHAPES[i])
        st["color"] = COLS[i]
        st["x"] = (CW - len(st["piece"][0])) // 2
        st["y"] = -0
        if not valid(st["x"], st["y"], st["piece"]):
            st["over"] = True
    def lock():
        p = st["piece"]
        for r, row in enumerate(p):
            for c, v in enumerate(row):
                if v:
                    y = st["y"] + r
                    x = st["x"] + c
                    if 0 <= y < CH and 0 <= x < CW:
                        grid[y][x] = st["color"]
        cleared = 0
        keep = [row for row in grid if any(v is None for v in row)]
        cleared = CH - len(keep)
        while len(keep) < CH:
            keep.insert(0, [None] * CW)
        grid[:] = keep
        if cleared:
            st["lines"] += cleared
            st["score"] += [0, 100, 300, 500, 800][min(4, cleared)]
        new_piece()
    def draw():
        cv.delete("all")
        for r in range(CH):
            for c in range(CW):
                x0, y0 = c * S, r * S
                cv.create_rectangle(x0, y0, x0 + S, y0 + S, fill="#111C2E", outline="#1D2D45")
                col = grid[r][c]
                if col:
                    cv.create_rectangle(x0 + 1, y0 + 1, x0 + S - 1, y0 + S - 1, fill=col, outline="")
        p = st["piece"]
        if p:
            for r, row in enumerate(p):
                for c, v in enumerate(row):
                    if v:
                        x = st["x"] + c
                        y = st["y"] + r
                        if y >= 0:
                            cv.create_rectangle(x * S + 1, y * S + 1, (x + 1) * S - 1, (y + 1) * S - 1,
                                                fill=st.get("color") or "#35C6F4", outline="#FFFFFF")
        info.configure(text="俄罗斯方块\n\n分数: %d\n行数: %d\n等级: %d\n\n方向键移动/旋转\n空格直落" % (
            st["score"], st["lines"], 1 + st["lines"] // 10))
        if st["paused"]:
            cv.create_text(CW * S // 2, CH * S // 2, text="已暂停", fill="#FFFFFF", font=F(16, True))
        if st["over"]:
            cv.create_text(CW * S // 2, CH * S // 2, text="游戏结束\n点击“新游戏”", fill="#FF6B6B", font=F(14, True), justify="center")
    def move(dx):
        if not st["piece"] or st["paused"] or st["over"]:
            return False
        if valid(st["x"] + dx, st["y"], st["piece"]):
            st["x"] += dx
            draw()
            return True
        return False
    def rotate():
        if not st["piece"] or st["paused"] or st["over"]:
            return
        p = st["piece"]
        rp = [[p[len(p) - 1 - c][r] for c in range(len(p))] for r in range(len(p[0]))]
        if valid(st["x"], st["y"], rp):
            st["piece"] = rp
            draw()
    def step_down():
        if not st["piece"] or st["paused"] or st["over"]:
            return False
        if valid(st["x"], st["y"] + 1, st["piece"]):
            st["y"] += 1
            draw()
            return True
        lock()
        draw()
        return False
    def soft_drop():
        if step_down():
            st["score"] += 1
            draw()
    def hard_drop():
        if not st["piece"] or st["paused"] or st["over"]:
            return
        while valid(st["x"], st["y"] + 1, st["piece"]):
            st["y"] += 1
            st["score"] += 1
        lock()
        draw()
    def toggle_pause():
        if not st["over"]:
            st["paused"] = not st["paused"]
            draw()
    def new_game():
        for r in range(CH):
            for c in range(CW):
                grid[r][c] = None
        st.update({"score": 0, "lines": 0, "paused": False, "over": False})
        new_piece()
        # 确保首块可见
        if st.get("piece") and not valid(st["x"], st["y"], st["piece"]):
            st["y"] = -1
        draw()
    def tick():
        if not getattr(win, "alive", False):
            return
        if not st["paused"] and not st["over"]:
            if valid(st["x"], st["y"] + 1, st["piece"]) if st["piece"] else False:
                st["y"] += 1
            else:
                lock()
            draw()
        st["job"] = win.after(480, tick)
    def key(e):
        k = e.keysym
        if k == "Left":
            move(-1)
        elif k == "Right":
            move(1)
        elif k == "Up":
            rotate()
        elif k == "Down":
            soft_drop()
        elif k == "space":
            hard_drop()
        elif k == "p":
            toggle_pause()
        return "break"
    cv.bind("<Key>", key)
    cv.bind("<Button-1>", lambda e: cv.focus_set())
    new_game()
    win.after(60, lambda: (cv.focus_set(), draw()))
    tick()
    win.extra = {"move": move, "rotate": rotate, "drop": hard_drop, "new": new_game, "state": st, "grid": grid}


# ---------------------------------------------------------------- system backup & restore app
def build_backupmgr(win, opts):
    app = win.app
    root = tk.Frame(win.content, bg="#ECE9D8")
    root.pack(side="top", fill="both", expand=True, padx=10, pady=8)
    head = tk.Frame(root, bg="#DDE9F7", height=50)
    head.pack(side="top", fill="x")
    tk.Label(head, text="系统备份与还原", bg="#DDE9F7", fg="#163A70", font=F(14, True)).pack(side="left", padx=12)
    tk.Label(head, text="创建系统还原点 · 备份自动保留 10 天，到期自动删除", bg="#DDE9F7", fg="#4F6480", font=F(9)).pack(side="left", padx=(0, 8))
    info_lbl = tk.Label(root, text="", bg="#ECE9D8", fg="#264B7A", font=F(9), anchor="w", justify="left")
    info_lbl.pack(side="top", fill="x", pady=(6, 2))
    bar = tk.Frame(root, bg="#ECE9D8")
    bar.pack(side="top", fill="x", pady=4)
    status_lbl = tk.Label(root, text="", bg="#ECE9D8", fg="#555555", font=F(8), anchor="w")
    status_lbl.pack(side="top", fill="x")
    lf = tk.Frame(root, bg="#FFFFFF", highlightthickness=1, highlightbackground="#AEBBCB")
    lf.pack(side="top", fill="both", expand=True, pady=4)
    lb = tk.Listbox(lf, font=F(9), bg="#FFFFFF", selectbackground="#316AC5", selectforeground="#FFFFFF",
                    highlightthickness=0, bd=0, activestyle="none")
    sb = tk.Scrollbar(lf, orient="vertical", command=lb.yview)
    lb.configure(yscrollcommand=sb.set)
    lb.pack(side="left", fill="both", expand=True, padx=(6, 0), pady=5)
    sb.pack(side="right", fill="y")
    detail = tk.Label(root, text="", bg="#ECE9D8", fg="#333333", font=F(9), anchor="w", justify="left")
    detail.pack(side="top", fill="x", pady=(0, 4))
    items = []

    def refresh(select_path=None):
        backup_purge_expired()
        items[:] = backup_list()
        lb.delete(0, "end")
        total = 0
        for it in items:
            total += it["size"]
            lb.insert("end", "  %s   %-22s %7s   剩余 %d 天   %s" % (
                it["created"], it["note"][:22], _fmt_size(it["size"]), it["days_left"], it["name"][-24:]))
        info_lbl.configure(text="备份文件夹：%s\n保留策略：%d 天（到期自动删除）  当前备份：%d 个 / %s" % (
            backup_dir(), BACKUP_RETENTION_DAYS, len(items), _fmt_size(total)))
        status_lbl.configure(text="提示：还原前会自动创建一份“还原前自动备份”；备份包含存档 win7_save.json 与 Win7_Sim 文档/桌面/图片/音乐。")
        if items:
            idx = 0
            if select_path:
                for i, it in enumerate(items):
                    if it["path"] == select_path:
                        idx = i
                        break
            lb.selection_clear(0, "end")
            lb.selection_set(idx)
            lb.see(idx)
            on_sel()
        else:
            detail.configure(text="暂无备份，单击“立即备份”创建第一个系统还原点。")

    def selected():
        sel = lb.curselection()
        if not sel or sel[0] >= len(items):
            return None
        return items[sel[0]]

    def on_sel(e=None):
        it = selected()
        if it is None:
            return
        detail.configure(text="选中：%s  |  创建：%s  |  到期自动删除：%s  |  版本 %s  |  %s" % (
            it["name"], it["created"], it["expires"], it["version"] or "-", it["note"]))

    def do_create(quiet=False, note="手动备份"):
        res = backup_create(app, note)
        if not res.get("ok"):
            if not quiet:
                app.msgbox("系统备份", "创建备份失败：\n" + str(res.get("error") or "未知错误"), "error")
            return res
        refresh(res.get("path"))
        if not quiet:
            app.msgbox("系统备份", "已创建系统备份：\n%s\n大小：%s\n包含 %d 个文件\n\n备份将在 10 天后（%s）自动删除。" % (
                res["name"], _fmt_size(res["size"]), res["files"], res["meta"].get("expires", "")), "info")
        return res

    def do_delete():
        it = selected()
        if it is None:
            app.msgbox("系统备份", "请先选中要删除的备份。", "info")
            return
        def cb(r):
            if r:
                try:
                    os.remove(it["path"])
                except Exception:
                    pass
                refresh()
        app.msgbox("删除备份", "确定删除所选备份？\n%s" % it["name"], "question",
                   buttons=[("删除", True, True), ("取消", False, False)], on_result=cb)

    def do_restore_raw(path):
        ok, msg = backup_restore(app, path)
        try:
            if win.alive:
                refresh()
        except Exception:
            pass
        return ok, msg

    def do_restore():
        it = selected()
        if it is None:
            app.msgbox("系统还原", "请先选中要还原的备份。", "info")
            return
        def cb(r):
            if r:
                ok, msg = do_restore_raw(it["path"])
                app.msgbox("系统还原", msg if ok else ("还原失败：\n" + msg), "info" if ok else "error")
        app.msgbox("系统还原", "确定将系统还原到：\n%s（%s）？\n\n当前文档、桌面、图片、音乐和存档将回到该备份状态；\n还原前会自动创建一份安全备份。" % (
            it["name"], it["created"]), "question",
            buttons=[("还原", True, True), ("取消", False, False)], on_result=cb)

    XPButton(bar, "立即备份", command=lambda: do_create(False), width=88, default=True).pack(side="left", padx=(0, 6))
    XPButton(bar, "刷新", command=lambda: refresh(), width=62).pack(side="left", padx=(0, 6))
    XPButton(bar, "还原所选", command=do_restore, width=84).pack(side="left", padx=(0, 6))
    XPButton(bar, "删除所选", command=do_delete, width=84).pack(side="left", padx=(0, 6))
    XPButton(bar, "应用中心", command=lambda: app.open_app("appcenter"), width=84).pack(side="right")
    lb.bind("<<ListboxSelect>>", on_sel)
    lb.bind("<Double-Button-1>", lambda e: do_restore())
    win.extra = {"refresh": refresh, "list": backup_list, "create": lambda note="手动备份": do_create(True, note),
                 "create_dialog": lambda: do_create(False), "restore_raw": do_restore_raw, "items": items}
    refresh()


# ---------------------------------------------------------------- control panel
def build_control(win, opts):
    app = win.app
    root = tk.Frame(win.content, bg="#FFFFFF")
    root.pack(side="top", fill="both", expand=True)
    head = tk.Frame(root, bg="#DDE9F7", height=54)
    head.pack(side="top", fill="x")
    tk.Label(head, text="控制面板", bg="#DDE9F7", fg="#163A70", font=F(14, True)).pack(side="left", padx=14)
    tk.Label(head, text="调整计算机的设置", bg="#DDE9F7", fg="#4F6480", font=F(9)).pack(side="left", padx=(0, 10))
    body = tk.Frame(root, bg="#FFFFFF")
    body.pack(side="top", fill="both", expand=True, padx=10, pady=8)
    items = [
        ("系统和安全", "sysprops", "查看系统属性、Windows Update 与安全状态", lambda: app.open_app("sysprops")),
        ("备份和还原", "folder", "创建系统备份、还原系统；备份保留 10 天后自动删除", lambda: app.open_app("backupmgr")),
        ("显示", "display", "更改桌面壁纸与显示设置", lambda: app.open_app("display")),
        ("Win7 应用商店", "gear", "从独立云端下载安装应用（55 款）与 10 个 AI 模型（SHA256 校验）", lambda: app.open_app("appstore")),
        ("AI 模型启动器", "wmp", "选择本地模型或应用商店模型，一键启动并运行文本生成/语音识别/语义相似度", lambda: app.open_app("aihub")),
        ("应用程序", "gear", "打开应用中心，查看内置与真实桌面应用、离线库和模型", lambda: app.open_app("appcenter")),
        ("任务管理器", "taskmgr", "查看 CPU / 内存占用并结束程序", lambda: app.open_app("taskmgr")),
        ("日期和时间", "desktop", "日历、时钟与备忘录", lambda: app.open_app("calendar")),
        ("Windows 照片查看器", "photoviewer", "原生照片查看器：浏览、旋转、缩放、幻灯片与打印", lambda: app.open_app("imageviewer")),
        ("压缩管理器", "folder", "备份文档为 ZIP 或解压 ZIP", lambda: app.open_app("zipmgr")),
        ("声音", "volume", "调节系统音量", lambda: app.show_volume_popup()),
        ("Win7 音效库", "volume", "500MB 在线音效：Win7 官方原版优先 + CC0 音效包", lambda: app.open_app("soundlib")),
        ("用户账户", "useraccounts", "管理用户账户、密码与来宾账户", lambda: app.open_app("useraccounts")),
        ("网络和共享中心", "networkcenter", "查看网络状态、切换网络与疑难解答", lambda: app.open_app("networkcenter")),
        ("设备和打印机", "devicesprinters", "管理打印机与外部设备", lambda: app.open_app("devicesprinters")),
        ("字体", "fonts", "查看并预览系统字体", lambda: app.open_app("fonts")),
    ]
    for i, (title, icon, desc, cmd) in enumerate(items):
        card = tk.Frame(body, bg="#F4F8FD", highlightthickness=1, highlightbackground="#C9D8EA", cursor="hand2")
        card.grid(row=i // 3, column=i % 3, padx=4, pady=4, sticky="nsew")
        ic = tk.Canvas(card, width=42, height=42, bg="#F4F8FD", highlightthickness=0, cursor="hand2")
        ic.pack(side="left", padx=(8, 4), pady=8)
        draw_icon(ic, 0, 0, 40, icon)
        tx = tk.Frame(card, bg="#F4F8FD")
        tx.pack(side="left", fill="both", expand=True, pady=5)
        t1 = tk.Label(tx, text=title, bg="#F4F8FD", fg="#1F4FC0", font=F(10, True), anchor="w", cursor="hand2")
        t1.pack(side="top", anchor="w")
        t2 = tk.Label(tx, text=desc, bg="#F4F8FD", fg="#555555", font=F(8), anchor="w", justify="left", wraplength=180, cursor="hand2")
        t2.pack(side="top", anchor="w")
        for w in (card, ic, tx, t1, t2):
            w.bind("<Button-1>", lambda e, c=cmd: c())
    for c in range(3):
        body.columnconfigure(c, weight=1)
    win.extra = {"items": [x[0] for x in items]}


# ---------------------------------------------------------------- app center
BUNDLED_APPS_INFO = [
    ("Blender 4.2.3", "blender-4.2.3-windows-x64.zip", "3D 建模、渲染与动画（便携 ZIP）", "3D 创作"),
    ("OBS Studio 33.0.3", "OBS-Studio-33.0.3-Windows-x64.zip", "录屏与直播推流（便携 ZIP）", "录制直播"),
    ("Shotcut 26.11.15", "shotcut-win64-26.11.15.zip", "视频剪辑（便携 ZIP）", "视频剪辑"),
    ("FFmpeg GPL", "ffmpeg-master-latest-win64-gpl.zip", "音视频转码命令行工具（便携 ZIP）", "媒体转码"),
    ("Audacity 4.0.2", "audacity-win-4.0.2-x86_64.7z", "音频录制与编辑（便携 7z）", "音频编辑"),
    ("Notepad++ 8.9.9.1", "npp.8.9.9.1.portable.x64.zip", "代码与文本编辑器（便携 ZIP）", "代码编辑"),
]
MODEL_LABELS = {
    "gpt2": "GPT-2 124M 英文文本生成",
    "distilgpt2": "DistilGPT-2 轻量文本生成",
    "bert-base-chinese": "BERT 中文语义理解",
    "bert-base-uncased": "BERT 英文语义理解",
    "whisper-small": "Whisper Small 语音识别",
    "qwen2.5-0.5b-instruct": "Qwen2.5 0.5B 中英对话",
    "qwen2.5-coder-0.5b-instruct": "Qwen2.5 Coder 0.5B 代码生成",
    "flan-t5-base": "FLAN-T5 Base 指令理解",
    "distilbert-base-uncased": "DistilBERT 英文语义理解",
    "gpt2-medium": "GPT-2 Medium 355M 英文文本生成",
}


def _dir_stat(path):
    cnt = 0
    total = 0
    try:
        for root, dirs, files in os.walk(path):
            for f in files:
                try:
                    total += os.path.getsize(os.path.join(root, f))
                    cnt += 1
                except Exception:
                    pass
    except Exception:
        pass
    return cnt, total


def _fmt_size(n):
    n = float(n or 0)
    if n >= 1024 ** 3:
        return "%.2f GB" % (n / (1024 ** 3))
    if n >= 1024 ** 2:
        return "%.1f MB" % (n / (1024 ** 2))
    return "%.1f KB" % (n / 1024.0)


# ---------------------------------------------------------------- app store (separate cloud)
WIN7_STORE_REPO = "aohu20/win7-apps"
WIN7_STORE_VERSION = 1
WIN7_BANNED_STORE_APPS = {"sysinfo", "proclist", "tts", "diskusage", "dupefinder", "filesearch", "filesplit",
                          "hashtool", "renamer", "textreplace", "csvview", "myip", "rateconv", "weather",
                          "qrcodeapp", "clipboardhist"}
WIN7_STORE_MANIFESTS = [
    "https://raw.githubusercontent.com/%s/main/store.json" % WIN7_STORE_REPO,
    "https://cdn.jsdelivr.net/gh/%s@main/store.json" % WIN7_STORE_REPO,
    "https://ghfast.top/https://raw.githubusercontent.com/%s/main/store.json" % WIN7_STORE_REPO,
    "https://api.github.com/repos/%s/contents/store.json?ref=main" % WIN7_STORE_REPO,
]


def win7_store_dir():
    d = os.path.join(winxp_data_dir(), "Win7_Sim", "应用商店")
    try:
        os.makedirs(d, exist_ok=True)
    except Exception:
        pass
    return d


def win7_store_model_root():
    d = os.path.join(winxp_data_dir(), "Win7_Sim", "模型")
    try:
        os.makedirs(d, exist_ok=True)
    except Exception:
        pass
    return d


def win7_store_cache_path():
    return os.path.join(win7_store_dir(), "store_cache.json")


def win7_store_urls(rel, stamp=""):
    rel = str(rel or "").strip().lstrip("/")
    if not rel:
        return []
    enc = urllib.parse.quote(rel)
    q = ("?v=" + urllib.parse.quote(str(stamp))) if stamp else ""
    return [
        "https://raw.githubusercontent.com/%s/main/%s" % (WIN7_STORE_REPO, enc),
        "https://cdn.jsdelivr.net/gh/%s@main/%s%s" % (WIN7_STORE_REPO, enc, q),
        "https://ghfast.top/https://raw.githubusercontent.com/%s/main/%s" % (WIN7_STORE_REPO, enc),
        "https://api.github.com/repos/%s/contents/%s?ref=main" % (WIN7_STORE_REPO, enc),
    ]


def win7_store_parse(data):
    if not isinstance(data, dict):
        return None
    apps = data.get("apps")
    if not isinstance(apps, list):
        return None
    out = []
    for a in apps:
        if not isinstance(a, dict):
            continue
        aid = str(a.get("id") or "").strip()
        if not re.match(r"^[a-z0-9][a-z0-9._-]{0,40}$", aid):
            continue
        if aid in WIN7_BANNED_STORE_APPS:
            continue
        item = dict(a)
        item["id"] = aid
        item["name"] = str(a.get("name") or aid)
        item["version"] = str(a.get("version") or "1.0")
        item["category"] = str(a.get("category") or "其它")
        item["kind"] = "model" if str(a.get("kind") or "").lower() == "model" else "app"
        item["model_id"] = str(a.get("model_id") or aid) if item["kind"] == "model" else ""
        item["desc"] = str(a.get("desc") or "")
        item["author"] = str(a.get("author") or "aohu20")
        item["file"] = str(a.get("file") or ("apps/%s.w7app" % aid)).lstrip("/")
        item["icon"] = str(a.get("icon") or "gear")
        try:
            item["size"] = int(a.get("size") or 0)
        except Exception:
            item["size"] = 0
        try:
            item["w"] = max(360, min(1100, int(a.get("w") or 640)))
            item["h"] = max(260, min(760, int(a.get("h") or 480)))
        except Exception:
            item["w"], item["h"] = 640, 480
        out.append(item)
    data = dict(data)
    data["apps"] = out
    return data


def win7_fresh_key(data):
    apps = data.get("apps") if isinstance(data, dict) else None
    apps = apps if isinstance(apps, list) else []
    try:
        v = ver_tuple(data.get("version") if isinstance(data, dict) else "")
    except Exception:
        v = (0, 0, 0, 0)
    upd = str((data or {}).get("updated") or (data or {}).get("date") or "")
    maxu = ""
    for a in apps:
        if isinstance(a, dict):
            u = str(a.get("updated") or "")
            if u > maxu:
                maxu = u
    return (v, upd, maxu, len(apps))


def win7_store_fetch_index(timeout=5.0):
    import queue
    q = queue.Queue()
    n = len(WIN7_STORE_MANIFESTS)
    last = "网络不可用"

    def work(u):
        t0 = time.time()
        try:
            if "cdn.jsdelivr.net" in u:
                u = u + "?v=%d" % int(time.time() // 60)
            req = urllib.request.Request(u, headers=_store_headers(u))
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read(524288).decode("utf-8", "replace")
            data = win7_store_parse(json.loads(raw))
            if data and data.get("apps"):
                q.put((True, data, None, time.time() - t0))
            else:
                q.put((False, None, "应用清单格式错误", time.time() - t0))
        except Exception as exc:
            q.put((False, None, str(exc) or exc.__class__.__name__, time.time() - t0))

    for u in WIN7_STORE_MANIFESTS:
        threading.Thread(target=work, args=(u,), daemon=True).start()
    end = time.time() + timeout + 1.0
    got = 0
    candidates = []
    while got < n:
        left = end - time.time()
        if left <= 0:
            break
        try:
            ok, data, err, cost = q.get(timeout=min(left, 0.25))
        except Exception:
            continue
        got += 1
        if ok and data:
            candidates.append((win7_fresh_key(data), -cost, data))
        elif err:
            last = err
    if candidates:
        candidates.sort(key=lambda x: (x[0], x[1]), reverse=True)
        return candidates[0][2], None
    return None, last


def win7_store_load_cache():
    try:
        raw = open(win7_store_cache_path(), "r", encoding="utf-8").read()
        return win7_store_parse(json.loads(raw))
    except Exception:
        return None


def win7_store_save_cache(data):
    try:
        with open(win7_store_cache_path(), "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=1)
    except Exception:
        pass


def win7_store_installed():
    out = {}
    base = win7_store_dir()
    try:
        names = os.listdir(base)
    except Exception:
        names = []
    for aid in names:
        d = os.path.join(base, aid)
        if not os.path.isdir(d) or aid.startswith("_tmp"):
            continue
        if aid in WIN7_BANNED_STORE_APPS:
            continue
        meta_p = os.path.join(d, "store_meta.json")
        main_p = os.path.join(d, "main.py")
        if not os.path.isfile(meta_p) or not os.path.isfile(main_p):
            continue
        try:
            meta = json.loads(open(meta_p, "r", encoding="utf-8").read())
            if isinstance(meta, dict):
                meta["id"] = meta.get("id") or aid
                meta["kind"] = "app"
                meta["_dir"] = d
                out[meta["id"]] = meta
        except Exception:
            pass
    mbase = win7_store_model_root()
    try:
        mnames = os.listdir(mbase)
    except Exception:
        mnames = []
    for mid in mnames:
        d = os.path.join(mbase, mid)
        if not os.path.isdir(d) or mid.startswith("_tmp"):
            continue
        meta_p = os.path.join(d, "store_meta.json")
        if not os.path.isfile(meta_p):
            continue
        try:
            meta = json.loads(open(meta_p, "r", encoding="utf-8").read())
            if isinstance(meta, dict):
                meta["id"] = meta.get("id") or ("ai-" + mid)
                meta["kind"] = "model"
                meta["model_id"] = meta.get("model_id") or mid
                meta["_dir"] = d
                out[meta["id"]] = meta
        except Exception:
            pass
    return out


def win7_store_purge_banned():
    removed = []
    try:
        base = win7_store_dir()
        for aid in list(WIN7_BANNED_STORE_APPS):
            d = os.path.join(base, aid)
            if os.path.isdir(d):
                shutil.rmtree(d, ignore_errors=True)
                removed.append(aid)
        cpath = win7_store_cache_path()
        if os.path.isfile(cpath):
            try:
                raw = json.loads(open(cpath, "r", encoding="utf-8").read())
                if isinstance(raw, dict) and isinstance(raw.get("apps"), list):
                    raw["apps"] = [a for a in raw["apps"] if not (isinstance(a, dict) and str(a.get("id") or "") in WIN7_BANNED_STORE_APPS)]
                    with open(cpath, "w", encoding="utf-8") as fh:
                        json.dump(raw, fh, ensure_ascii=False, indent=1)
            except Exception:
                pass
    except Exception:
        pass
    return removed


def win7_store_entry_urls(entry):
    aid = str(entry.get("id") or "").strip()
    urls = []
    for u in (entry.get("urls") or []):
        if isinstance(u, str) and u.startswith("http") and u not in urls:
            urls.append(u)
    u1 = str(entry.get("url") or "").strip()
    if u1.startswith("http") and u1 not in urls:
        urls.append(u1)
    if urls:
        extra = []
        for u in urls:
            if u.startswith("https://github.com/") and "ghfast.top/" + u not in extra:
                extra.append("ghfast.top/" + u)
        for u in extra:
            if u not in urls:
                urls.append(u)
        return urls
    rel = str(entry.get("file") or ("apps/%s.w7app" % aid)).lstrip("/")
    return win7_store_urls(rel, str(entry.get("sha256") or "")[:12] or str(int(time.time() // 60)))


class _StoreNoRange(Exception):
    pass


def _store_headers(url, extra=None):
    hdr = {"User-Agent": IE_UA, "Accept": "*/*", "Cache-Control": "no-cache"}
    if "api.github.com" in url:
        hdr["Accept"] = "application/vnd.github.raw"
    if extra:
        hdr.update(extra)
    return hdr


def win7_store_probe_urls(urls, timeout=4.0):
    import queue
    if len(urls) <= 1:
        return list(urls)
    q = queue.Queue()
    n = len(urls)

    def work(i, u):
        t = time.time()
        try:
            req = urllib.request.Request(u, headers=_store_headers(u, {"Range": "bytes=0-0"}))
            with urllib.request.urlopen(req, timeout=timeout) as r:
                r.read(1)
            q.put((time.time() - t, i, True))
        except Exception:
            q.put((9e9, i, False))

    for i, u in enumerate(urls):
        threading.Thread(target=work, args=(i, u), daemon=True).start()
    ok = []
    deadline = time.time() + timeout + 0.4
    while time.time() < deadline and len(ok) < n:
        left = deadline - time.time()
        if left <= 0:
            break
        try:
            cost, i, good = q.get(timeout=left)
        except Exception:
            break
        if good:
            ok.append((cost, i))
    if not ok:
        return list(urls)
    ok.sort()
    used = set(i for _, i in ok)
    return [urls[i] for _, i in ok] + [u for i, u in enumerate(urls) if i not in used]


def _store_ctrl_check(control):
    if not control:
        return
    c = control.get("cancel")
    if c is not None and c.is_set():
        raise RuntimeError("已取消下载")
    p = control.get("pause")
    if p is not None:
        while p.is_set():
            if c is not None and c.is_set():
                raise RuntimeError("已取消下载")
            time.sleep(0.15)
        if c is not None and c.is_set():
            raise RuntimeError("已取消下载")


def _store_download_stream(u, dst, timeout, chunk_size, max_bytes, want, on_bytes=None, is_model=False, control=None):
    req = urllib.request.Request(u, headers=_store_headers(u))
    with urllib.request.urlopen(req, timeout=timeout) as r:
        total = int(r.headers.get("Content-Length") or 0)
        if want and total and total != want:
            raise RuntimeError("云端文件大小不符")
        got = 0
        with open(dst, "wb") as fh:
            while True:
                chunk = r.read(chunk_size)
                if not chunk:
                    break
                fh.write(chunk)
                got += len(chunk)
                if got > max_bytes:
                    raise RuntimeError("模型包过大" if is_model else "应用包过大")
                if on_bytes:
                    on_bytes(got, want or total)
                _store_ctrl_check(control)
        if got < 64:
            raise RuntimeError("下载内容为空")
        if want and got != want:
            raise RuntimeError("云端文件大小不符")
        return got


def win7_store_probe_sources(urls, want=0, max_bytes=0, timeout=4.5):
    import queue
    q = queue.Queue()
    n = len(urls)

    def work(i, u):
        t = time.time()
        try:
            rq = urllib.request.Request(u, headers=_store_headers(u, {"Range": "bytes=0-0"}))
            with urllib.request.urlopen(rq, timeout=timeout) as r:
                status = int(getattr(r, "status", 200) or 200)
                total = 0
                if status == 206:
                    m = re.match(r"bytes 0-0/(\d+)", r.headers.get("Content-Range") or "")
                    if m:
                        total = int(m.group(1))
                r.read(1)
            q.put((time.time() - t, i, True, total))
        except Exception:
            q.put((9e9, i, False, 0))

    for i, u in enumerate(urls):
        threading.Thread(target=work, args=(i, u), daemon=True).start()
    ok = []
    end = time.time() + timeout + 0.4
    while time.time() < end and len(ok) < n:
        left = end - time.time()
        if left <= 0:
            break
        try:
            cost, i, good, total = q.get(timeout=left)
        except Exception:
            break
        if good:
            ok.append((cost, i, total))
    if not ok:
        return list(urls), 0
    valid = []
    for cost, i, total in ok:
        if want and total and total != want:
            continue
        if max_bytes and total and total > max_bytes:
            continue
        valid.append((cost, i, total))
    if not valid:
        return list(urls), 0
    valid.sort()
    total = 0
    for _, _, t in valid:
        if t > 0:
            total = t
            break
    seen = set(i for _, i, _ in valid)
    ordered = [urls[i] for _, i, _ in valid] + [u for i, u in enumerate(urls) if i not in seen]
    return ordered, total


def win7_probe_fast_urls(urls, timeout=4.0):
    import queue
    urls = [u for u in urls if isinstance(u, str) and u.startswith("http")]
    if len(urls) <= 1:
        return urls
    q = queue.Queue()

    def work(i, u):
        t0 = time.time()
        try:
            rq = urllib.request.Request(u, headers={"User-Agent": IE_UA, "Accept": "*/*", "Range": "bytes=0-0"})
            with urllib.request.urlopen(rq, timeout=timeout) as r:
                r.read(1)
            q.put((time.time() - t0, i, True))
        except Exception:
            q.put((9e9, i, False))

    for i, u in enumerate(urls):
        threading.Thread(target=work, args=(i, u), daemon=True).start()
    ok = []
    end = time.time() + timeout + 0.4
    while time.time() < end and len(ok) < len(urls):
        left = end - time.time()
        if left <= 0:
            break
        try:
            cost, i, good = q.get(timeout=left)
        except Exception:
            break
        if good:
            ok.append((cost, i))
    if not ok:
        return urls
    ok.sort()
    seen = set(i for _, i in ok)
    return [urls[i] for _, i in ok] + [u for i, u in enumerate(urls) if i not in seen]


def win7_store_download_cache(aid):
    d = os.path.join(win7_store_dir(), "_downloads", str(aid))
    try:
        os.makedirs(d, exist_ok=True)
    except Exception:
        pass
    return d


def _store_download_model_cached(urls, pkg, cdir, max_bytes, want, sha, on_bytes=None, control=None):
    url_list, total = win7_store_probe_sources(urls, want, max_bytes, 4.5)
    if not total:
        last = "没有可用下载源"
        for u in url_list:
            try:
                _store_ctrl_check(control)
                return _store_download_stream(u, pkg, 60, 1024 * 1024, max_bytes, want, on_bytes=on_bytes, is_model=True, control=control)
            except Exception as exc:
                msg = str(exc) or exc.__class__.__name__
                if "已取消下载" in msg:
                    raise
                last = msg
        raise RuntimeError(last)
    if total < 512 * 1024:
        last = "没有可用下载源"
        for u in url_list:
            try:
                _store_ctrl_check(control)
                return _store_download_stream(u, pkg, 60, 1024 * 1024, max_bytes, want, on_bytes=on_bytes, is_model=True, control=control)
            except Exception as exc:
                msg = str(exc) or exc.__class__.__name__
                if "已取消下载" in msg:
                    raise
                last = msg
        raise RuntimeError(last)
    parts = 4 if total >= 2 * 1024 * 1024 else 2
    seglen = (total + parts - 1) // parts
    mfile = os.path.join(cdir, "meta.json")
    mdata = None
    try:
        mdata = json.loads(open(mfile, "r", encoding="utf-8").read())
    except Exception:
        mdata = None
    if not (isinstance(mdata, dict) and mdata.get("size") == total and mdata.get("parts") == parts and str(mdata.get("sha") or "") == sha and mdata.get("aid") == str(os.path.basename(cdir))):
        try:
            for fn in os.listdir(cdir):
                fp = os.path.join(cdir, fn)
                if os.path.isfile(fp):
                    os.remove(fp)
        except Exception:
            pass
        try:
            json.dump({"aid": os.path.basename(cdir), "size": total, "parts": parts, "sha": sha}, open(mfile, "w", encoding="utf-8"))
        except Exception:
            pass
    lock = threading.Lock()
    got = [0]
    lastp = [-1]
    errors = []
    for i in range(parts):
        start = i * seglen
        stop = min(total, start + seglen) - 1
        exp = stop - start + 1
        segp = os.path.join(cdir, "seg%d" % i)
        try:
            if os.path.isfile(segp):
                sz = os.path.getsize(segp)
                if sz > exp:
                    with open(segp, "r+b") as fh:
                        fh.truncate(exp)
                    sz = exp
                got[0] += sz
        except Exception:
            pass

    def report():
        if not on_bytes:
            return
        pct = min(80, 2 + int(got[0] * 78 / max(1, total)))
        if pct != lastp[0]:
            lastp[0] = pct
            on_bytes(got[0], total, pct)

    report()

    def worker(i):
        start = i * seglen
        stop = min(total, start + seglen) - 1
        exp = stop - start + 1
        segp = os.path.join(cdir, "seg%d" % i)
        if exp <= 0:
            return
        fails = 0
        last_e = "下载失败"
        try:
            while True:
                _store_ctrl_check(control)
                cur = os.path.getsize(segp) if os.path.isfile(segp) else 0
                if cur > exp:
                    with open(segp, "r+b") as fh:
                        fh.truncate(exp)
                    cur = exp
                if cur >= exp:
                    return
                req_start = start + cur
                progressed = False
                for k in range(len(url_list)):
                    u = url_list[(i + k + fails) % len(url_list)]
                    try:
                        rq = urllib.request.Request(u, headers=_store_headers(u, {"Range": "bytes=%d-%d" % (req_start, stop)}))
                        with urllib.request.urlopen(rq, timeout=35) as r:
                            if int(getattr(r, "status", 200) or 200) != 206:
                                raise RuntimeError("镜像不支持分片")
                            mode = "ab" if cur > 0 else "wb"
                            with open(segp, mode) as fh:
                                while True:
                                    b = r.read(512 * 1024)
                                    if not b:
                                        break
                                    fh.write(b)
                                    with lock:
                                        got[0] += len(b)
                                        report()
                                    _store_ctrl_check(control)
                        new_sz = os.path.getsize(segp)
                        if new_sz > cur:
                            progressed = True
                            cur = new_sz
                            if cur >= exp:
                                return
                        last_e = "分片连接中断"
                    except Exception as exc:
                        msg = str(exc) or exc.__class__.__name__
                        if "已取消下载" in msg:
                            raise
                        last_e = msg
                        try:
                            cur = os.path.getsize(segp) if os.path.isfile(segp) else 0
                        except Exception:
                            cur = 0
                if not progressed:
                    fails += 1
                    if fails >= 3:
                        raise RuntimeError(last_e)
        except Exception as exc:
            with lock:
                errors.append(str(exc) or exc.__class__.__name__)

    ts = []
    for i in range(parts):
        th = threading.Thread(target=worker, args=(i,), daemon=True)
        th.start()
        ts.append(th)
    for th in ts:
        th.join()
    for e in errors:
        if "已取消下载" in e:
            raise RuntimeError("已取消下载")
    if errors:
        raise RuntimeError(errors[0])
    with open(pkg, "wb") as out:
        for i in range(parts):
            segp = os.path.join(cdir, "seg%d" % i)
            with open(segp, "rb") as fh:
                shutil.copyfileobj(fh, out, 1024 * 1024)
    if os.path.getsize(pkg) != total:
        raise RuntimeError("下载大小不符")
    return total


def win7_store_commit_dir(src, target):
    backup = None
    try:
        if os.path.isdir(target):
            backup = "%s.bak_%d" % (target, int(time.time() * 1000))
            os.replace(target, backup)
        os.replace(src, target)
    except Exception:
        try:
            if backup and os.path.isdir(backup) and not os.path.exists(target):
                os.replace(backup, target)
        except Exception:
            pass
        raise
    if backup:
        shutil.rmtree(backup, ignore_errors=True)


def win7_store_install_delta(entry, delta, old, progress=None, control=None):
    import hashlib
    import tempfile
    import zipfile
    aid = str(entry.get("id") or "").strip()
    target = str(old.get("_dir") or os.path.join(win7_store_dir(), aid))
    if not os.path.isdir(target) or not os.path.isfile(os.path.join(target, "main.py")):
        raise RuntimeError("旧版目录不完整")
    rel = str(delta.get("file") or "").strip().lstrip("/")
    if not rel:
        raise RuntimeError("增量包缺少文件")
    sha = str(delta.get("sha256") or "").strip().lower()
    want = int(delta.get("size") or 0)
    urls = win7_store_urls(rel, sha[:12] or str(int(time.time() // 60)))
    if not urls:
        raise RuntimeError("没有增量下载源")
    td = tempfile.mkdtemp(prefix="w7delta_")
    cdir = os.path.join(td, "cache")
    os.makedirs(cdir, exist_ok=True)
    pkg = os.path.join(td, "delta.w7delta")
    try:
        if progress:
            progress(2, "增量更新：正在下载变更包 %.1f KB ..." % (want / 1024.0))
        lastp = [-1]

        def on_bytes(got, total, pct=None):
            p = min(80, 2 + int(got * 78 / max(1, want or total or got)))
            if p != lastp[0]:
                lastp[0] = p
                if progress:
                    progress(p, "增量更新：%.1f / %.1f KB" % (got / 1024.0, (want or total or got) / 1024.0))
        _store_download_model_cached(urls, pkg, cdir, max(1024 * 1024, int(want * 1.5) + 65536), want, sha,
                                     on_bytes=on_bytes, control=control)
        if sha:
            h = hashlib.sha256()
            with open(pkg, "rb") as fh:
                for blk in iter(lambda: fh.read(1024 * 1024), b""):
                    h.update(blk)
            if h.hexdigest().lower() != sha:
                raise RuntimeError("增量包 SHA256 校验失败")
        if progress:
            progress(86, "增量更新：正在应用变更 ...")
        stage = os.path.join(os.path.dirname(target), "_tmp_delta_%s_%d" % (aid, int(time.time() * 1000)))
        shutil.rmtree(stage, ignore_errors=True)
        shutil.copytree(target, stage, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        allowed = (".py", ".txt", ".md", ".json", ".png", ".gif", ".wav", ".jpg")
        with zipfile.ZipFile(pkg) as z:
            for info in z.infolist():
                name = info.filename.replace("\\", "/")
                if info.is_dir() or name.endswith("/") or name == "store_meta.json":
                    continue
                parts = [q for q in name.split("/") if q not in ("", ".")]
                if not parts or any(q == ".." for q in parts) or os.path.isabs(name) or len(parts) > 2:
                    raise RuntimeError("增量包路径不安全")
                ext = os.path.splitext(name)[1].lower()
                if ext not in allowed:
                    raise RuntimeError("增量包含不支持的文件类型：" + ext)
                dst = os.path.join(stage, *parts)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                with z.open(info) as src_fh, open(dst, "wb") as out_fh:
                    shutil.copyfileobj(src_fh, out_fh, 65536)
        meta = dict(entry)
        meta["installed_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
        meta["source"] = "https://github.com/%s" % WIN7_STORE_REPO
        meta["_delta_from"] = str(old.get("version") or "")
        with open(os.path.join(stage, "store_meta.json"), "w", encoding="utf-8") as fh:
            json.dump(meta, fh, ensure_ascii=False, indent=1)
        win7_store_commit_dir(stage, target)
        if progress:
            progress(100, "增量更新完成")
        return dict(meta, _dir=target, kind="app", _delta=True)
    finally:
        shutil.rmtree(td, ignore_errors=True)
        try:
            if 'stage' in locals() and os.path.isdir(stage):
                shutil.rmtree(stage, ignore_errors=True)
        except Exception:
            pass


def win7_store_install(entry, progress=None, control=None):
    import hashlib
    import tempfile
    import zipfile
    aid = str(entry.get("id") or "").strip()
    if not aid:
        raise RuntimeError("应用条目缺少 id")
    is_model = str(entry.get("kind") or "app").lower() == "model"
    mid = str(entry.get("model_id") or aid).strip() if is_model else ""
    if is_model and (not re.match(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,60}$", mid) or ".." in mid):
        raise RuntimeError("模型目录名不安全")
    base = win7_store_model_root() if is_model else win7_store_dir()
    rel = str(entry.get("file") or ("apps/%s.w7app" % aid)).lstrip("/")
    urls = win7_store_entry_urls(entry)
    if not urls:
        raise RuntimeError("没有可用下载地址")
    if not is_model:
        try:
            old = win7_store_installed().get(aid)
            dlt = entry.get("delta")
            if isinstance(dlt, list) and dlt:
                dlt = dlt[0]
            if isinstance(dlt, dict) and old and str(old.get("version") or "") != str(entry.get("version") or ""):
                frm = str(dlt.get("from") or dlt.get("base_version") or "")
                if frm and frm == str(old.get("version") or ""):
                    try:
                        return win7_store_install_delta(entry, dlt, old, progress=progress, control=control)
                    except Exception as _dexc:
                        if progress:
                            progress(2, "增量更新失败，回退完整包：%s" % (str(_dexc) or _dexc.__class__.__name__)[:60])
        except Exception:
            pass
    td = tempfile.mkdtemp(prefix="w7store_")
    pkg = os.path.join(td, aid + (".zip" if is_model else ".w7app"))
    cdir = None
    if is_model:
        cdir = win7_store_download_cache(aid)
        pkg = os.path.join(cdir, "pkg.zip")
    max_bytes = (2300 * 1024 * 1024) if is_model else (32 * 1024 * 1024)
    want = int(entry.get("size") or 0)
    last = "没有可用下载源"
    got_pkg = False
    sha = str(entry.get("sha256") or "").strip().lower()

    def check_sha(path):
        if not sha:
            return
        h = hashlib.sha256()
        with open(path, "rb") as fh:
            for blk in iter(lambda: fh.read(1024 * 1024), b""):
                h.update(blk)
        if h.hexdigest().lower() != sha:
            raise RuntimeError("SHA256 校验失败")

    if not is_model:
        import queue
        q = queue.Queue()
        lock = threading.Lock()
        cancel = threading.Event()
        if control is not None and control.get("cancel") is not None:
            cancel = control.get("cancel")
        best = [0]
        lastp = [-1]

        def race_worker(i, u):
            tmp = "%s.race%d" % (pkg, i)

            def on_bytes(got, total):
                with lock:
                    if got <= best[0]:
                        return
                    best[0] = got
                    pct = min(80, 2 + int(got * 78 / max(1, want or total or got)))
                    if pct != lastp[0]:
                        lastp[0] = pct
                        if progress:
                            progress(pct, "正在并行下载 %s  %.1f / %.1f KB" % (
                                os.path.basename(rel), got / 1024.0, (want or total or got) / 1024.0))

            try:
                if progress:
                    progress(2, "多镜像并行下载 %s ..." % os.path.basename(rel))
                _store_download_stream(u, tmp, 15, 65536, max_bytes, want, on_bytes=on_bytes, control=control)
                check_sha(tmp)
                with lock:
                    if cancel.is_set():
                        try:
                            os.remove(tmp)
                        except Exception:
                            pass
                        return
                    os.replace(tmp, pkg)
                    cancel.set()
                q.put((True, u, None))
            except Exception as exc:
                try:
                    if os.path.exists(tmp):
                        os.remove(tmp)
                except Exception:
                    pass
                q.put((False, u, str(exc) or exc.__class__.__name__))

        for i, u in enumerate(urls):
            threading.Thread(target=race_worker, args=(i, u), daemon=True).start()
        pending = len(urls)
        deadline = time.time() + 30
        while pending > 0:
            try:
                ok, u, err = q.get(timeout=0.3)
            except Exception:
                if control and control.get("cancel") is not None and control.get("cancel").is_set():
                    last = "已取消下载"
                    break
                if control and control.get("pause") is not None and control.get("pause").is_set():
                    deadline = time.time() + 30
                    continue
                if time.time() > deadline:
                    last = "下载超时"
                    break
                continue
            pending -= 1
            if ok:
                got_pkg = True
                break
            last = err or last
        cancel.set()
        if control and control.get("cancel") is not None and control.get("cancel").is_set():
            last = "已取消下载"
    else:
        try:
            if progress:
                progress(2, "连接下载源并检测断点 ...")
            lastp = [-1]

            def on_bytes(got, total, pct=None):
                if pct is None:
                    pct = min(80, 2 + int(got * 78 / max(1, want or total or got)))
                if pct != lastp[0]:
                    lastp[0] = pct
                    if progress:
                        progress(pct, "正在下载 %s  %s / %s" % (
                            os.path.basename(rel), _fmt_size(got), _fmt_size(want or total or got)))

            _store_download_model_cached(urls, pkg, cdir, max_bytes, want, sha, on_bytes=on_bytes, control=control)
            if sha:
                if progress:
                    progress(84, "正在校验 SHA256 ...")
                try:
                    check_sha(pkg)
                except Exception:
                    try:
                        shutil.rmtree(cdir, ignore_errors=True)
                    except Exception:
                        pass
                    raise
            got_pkg = True
        except Exception as exc:
            last = str(exc) or exc.__class__.__name__
            if "已取消下载" in last:
                try:
                    shutil.rmtree(cdir, ignore_errors=True)
                except Exception:
                    pass
            try:
                if os.path.exists(pkg):
                    os.remove(pkg)
            except Exception:
                pass
    if not got_pkg:
        shutil.rmtree(td, ignore_errors=True)
        raise RuntimeError(last)
    if progress:
        progress(90, "正在解压并安装 ...")
    stage = os.path.join(base, "_tmp_%s_%d" % (aid, int(time.time() * 1000)))
    done_ok = False
    try:
        os.makedirs(stage, exist_ok=True)
        if is_model:
            allowed = (".py", ".txt", ".md", ".json", ".png", ".gif", ".wav", ".jpg", ".bin",
                       ".safetensors", ".model", ".tiktoken", ".vocab", ".merges", ".onnx", ".pt", ".pth")
        else:
            allowed = (".py", ".txt", ".md", ".json", ".png", ".gif", ".wav", ".jpg")
        with zipfile.ZipFile(pkg) as z:
            for info in z.infolist():
                name = info.filename.replace("\\", "/")
                if info.is_dir() or name.endswith("/"):
                    continue
                parts = [p for p in name.split("/") if p not in ("", ".")]
                if not parts or any(p == ".." for p in parts) or os.path.isabs(name):
                    raise RuntimeError("压缩包路径不安全")
                ext = os.path.splitext(name)[1].lower()
                if ext not in allowed:
                    raise RuntimeError("压缩包包含不支持的文件类型：" + ext)
                if is_model:
                    if parts[0] != mid:
                        raise RuntimeError("模型包目录不匹配：" + parts[0])
                    if len(parts) > 4:
                        raise RuntimeError("模型包目录层级过深")
                elif len(parts) > 3:
                    raise RuntimeError("应用包目录层级过深")
                dst = os.path.join(stage, *parts)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                with z.open(info) as src_fh, open(dst, "wb") as out_fh:
                    shutil.copyfileobj(src_fh, out_fh, 1024 * 1024 if is_model else 65536)
        meta = dict(entry)
        meta["installed_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
        meta["source"] = "https://github.com/%s" % WIN7_STORE_REPO
        if is_model:
            mdir = os.path.join(stage, mid)
            if not os.path.isdir(mdir):
                raise RuntimeError("模型包缺少目录：" + mid)
            if not [f for f in os.listdir(mdir) if os.path.isfile(os.path.join(mdir, f))]:
                raise RuntimeError("模型包为空")
            with open(os.path.join(mdir, "store_meta.json"), "w", encoding="utf-8") as fh:
                json.dump(meta, fh, ensure_ascii=False, indent=1)
            target = os.path.join(base, mid)
            win7_store_commit_dir(mdir, target)
            try:
                os.rmdir(stage)
            except Exception:
                pass
            if progress:
                progress(100, "模型安装完成")
            done_ok = True
            return dict(meta, _dir=target, model_id=mid, kind="model")
        if not os.path.isfile(os.path.join(stage, "main.py")):
            raise RuntimeError("应用包缺少 main.py")
        with open(os.path.join(stage, "store_meta.json"), "w", encoding="utf-8") as fh:
            json.dump(meta, fh, ensure_ascii=False, indent=1)
        target = os.path.join(base, aid)
        win7_store_commit_dir(stage, target)
        if progress:
            progress(100, "安装完成")
        done_ok = True
        return dict(meta, _dir=target, kind="app")
    except Exception:
        shutil.rmtree(stage, ignore_errors=True)
        raise
    finally:
        shutil.rmtree(td, ignore_errors=True)
        if is_model and cdir and done_ok:
            shutil.rmtree(cdir, ignore_errors=True)


def win7_store_launch(app, meta):
    aid = str(meta.get("id") or "")
    if str(meta.get("kind") or "app") == "model":
        mid = str(meta.get("model_id") or aid)
        d = str(meta.get("_dir") or os.path.join(win7_store_model_root(), mid))
        try:
            names = sorted(n for n in os.listdir(d) if os.path.isfile(os.path.join(d, n)))
        except Exception:
            names = []
        app.msgbox("AI 模型", "模型“%s”已安装。\n\n模型目录：%s\n包含：%s\n\n可在应用中心 → 离线 AI 模型 查看，配合 transformers / torch 离线加载使用。" % (
            meta.get("name", mid), d, "、".join(names[:8]) or "（空）"), "info")
        return None
    d = str(meta.get("_dir") or os.path.join(win7_store_dir(), aid))
    main_p = os.path.join(d, "main.py")
    if not os.path.isfile(main_p):
        app.msgbox("应用商店", "应用文件不完整，请卸载后重新下载：%s" % aid, "error")
        return None
    wins = getattr(app, "_store_wins", None)
    if wins is None:
        wins = {}
        app._store_wins = wins
    old = wins.get(aid)
    if old is not None and getattr(old, "alive", False):
        app.mgr.activate(old)
        return old
    title = str(meta.get("name") or aid)
    wid = max(360, min(1100, int(meta.get("w") or 640)))
    hei = max(260, min(760, int(meta.get("h") or 480)))
    try:
        win = app.mgr.create("store_" + aid, title, wid, hei, icon=str(meta.get("icon") or "gear"), resizable=True)
        wins[aid] = win
        src = open(main_p, "r", encoding="utf-8").read()
        ns = dict(globals())
        ns["__file__"] = main_p
        ns["__name__"] = "win7_store_app_" + aid
        ns["app"] = app
        ns["win"] = win
        ns["STORE_APP_DIR"] = d
        ns["STORE_APP_META"] = meta
        exec(compile(src, main_p, "exec"), ns)
        fn = ns.get("build")
        if not callable(fn):
            raise RuntimeError("应用入口缺少 build 函数")
        fn(win, dict(meta=meta, app_dir=d))
        return win
    except Exception as exc:
        try:
            if 'win' in locals() and getattr(win, "alive", False):
                win.close()
        except Exception:
            pass
        app.msgbox("应用商店", "启动应用失败：\n%s" % str(exc)[:300], "error")
        return None


def win7_store_remove(app, aid):
    try:
        wins = getattr(app, "_store_wins", {}) or {}
        w = wins.get(aid)
        if w is not None and getattr(w, "alive", False):
            try:
                w.close()
            except Exception:
                pass
        inst = win7_store_installed().get(aid) or {}
        targets = [os.path.join(win7_store_dir(), aid)]
        if inst.get("_dir"):
            targets.append(inst["_dir"])
        if inst.get("kind") == "model":
            mid = inst.get("model_id") or aid
            targets.append(os.path.join(win7_store_model_root(), mid))
        for d in targets:
            if d and os.path.isdir(d):
                shutil.rmtree(d, ignore_errors=True)
        return True
    except Exception:
        return False


def build_appstore(win, opts):
    app = win.app
    bg = "#F1F5FA"
    root = tk.Frame(win.content, bg=bg)
    root.pack(fill="both", expand=True)
    head = tk.Frame(root, bg="#DCE9F8", height=58)
    head.pack(fill="x")
    tk.Label(head, text="Win7 应用商店", bg="#DCE9F8", fg="#123A68", font=F(16, True)).pack(side="left", padx=14, pady=8)
    tk.Label(head, text="应用与 AI 模型从独立云端 aohu20/win7-apps 按需下载 · 校验 SHA256 · 自动创建桌面快捷方式", bg="#DCE9F8",
             fg="#45678B", font=F(9)).pack(side="left", padx=4)
    cloud_lbl = tk.Label(head, text="独立云端：连接中...", bg="#DCE9F8", fg="#2E6B3E", font=F(9, True))
    cloud_lbl.pack(side="right", padx=14)
    bar = tk.Frame(root, bg=bg)
    bar.pack(fill="x", padx=12, pady=(8, 4))
    tk.Label(bar, text="搜索", bg=bg, fg="#2C4A6B", font=F(10)).pack(side="left")
    q_var = tk.StringVar()
    q_ent = tk.Entry(bar, textvariable=q_var, font=F(10), relief="solid", bd=1)
    q_ent.pack(side="left", fill="x", expand=True, padx=(6, 8), ipady=3)
    refresh_btn = XPButton(bar, "刷新云端列表", command=lambda: refresh_store(True), width=104, height=24)
    refresh_btn.pack(side="right")
    update_all_btn = XPButton(bar, "全部更新", command=lambda: do_update_all(), width=92, height=24)
    update_all_btn.pack(side="right", padx=(0, 6))
    check_btn = XPButton(bar, "应用体检", command=lambda: do_check_installed(), width=80, height=24)
    check_btn.pack(side="right", padx=(0, 6))
    body = tk.Frame(root, bg=bg)
    body.pack(fill="both", expand=True, padx=12, pady=4)
    left = tk.Frame(body, bg=bg, width=150)
    left.pack(side="left", fill="y")
    cats = tk.Listbox(left, font=F(10), bg="#FFFFFF", relief="solid", bd=1, width=17, activestyle="none",
                      selectbackground="#316AC5", selectforeground="white", highlightthickness=0)
    cats.pack(fill="both", expand=True)
    mid = tk.Frame(body, bg=bg)
    mid.pack(side="left", fill="both", expand=True, padx=(8, 8))
    lb = tk.Listbox(mid, font=F(10), bg="#FFFFFF", relief="solid", bd=1, activestyle="none", height=10,
                    selectbackground="#316AC5", selectforeground="white", highlightthickness=0)
    lb.pack(fill="both", expand=True)
    pwrap = tk.Frame(mid, bg=bg)
    pwrap.pack(fill="x", pady=(6, 0))
    pbar = tk.Canvas(pwrap, height=18, bg="#FFFFFF", highlightthickness=1, highlightbackground="#A9BBD0", bd=0)
    pbar.pack(fill="x")
    status = tk.Label(mid, text="", bg=bg, fg="#3D5A78", font=F(9), anchor="w")
    status.pack(fill="x", pady=(3, 2))
    btns = tk.Frame(mid, bg=bg)
    btns.pack(fill="x")
    install_btn = XPButton(btns, "下载并安装", command=lambda: do_install(), width=104, height=25)
    install_btn.pack(side="left", padx=(0, 4))
    open_btn = XPButton(btns, "打开应用", command=lambda: do_open(), width=86, height=25)
    open_btn.pack(side="left", padx=4)
    uninstall_btn = XPButton(btns, "卸载", command=lambda: do_uninstall(), width=66, height=25)
    uninstall_btn.pack(side="left", padx=4)
    pause_btn = XPButton(btns, "暂停", command=lambda: do_pause(), width=58, height=25)
    pause_btn.pack(side="left", padx=4)
    cancel_btn = XPButton(btns, "取消", command=lambda: do_cancel(), width=58, height=25)
    cancel_btn.pack(side="left", padx=4)
    aihub_btn = XPButton(btns, "AI 模型启动器", command=lambda: app.open_app("aihub"), width=104, height=25)
    aihub_btn.pack(side="right")
    right = tk.Frame(body, bg="#FFFFFF", width=245, highlightthickness=1, highlightbackground="#B9CADD")
    right.pack(side="left", fill="y")
    right.pack_propagate(False)
    d_name = tk.Label(right, text="选择左侧应用", bg="#FFFFFF", fg="#123A68", font=F(13, True), anchor="nw",
                      justify="left", wraplength=220)
    d_name.pack(fill="x", padx=12, pady=(12, 2))
    d_meta = tk.Label(right, text="", bg="#FFFFFF", fg="#5B7187", font=F(9), anchor="nw", justify="left", wraplength=220)
    d_meta.pack(fill="x", padx=12, pady=2)
    d_desc = tk.Label(right, text="从独立云端下载的应用安装到 Win7_Sim/应用商店，AI 模型安装到 Win7_Sim/模型。", bg="#FFFFFF",
                      fg="#2F4357", font=F(10), anchor="nw", justify="left", wraplength=220)
    d_desc.pack(fill="x", padx=12, pady=8)
    d_state = tk.Label(right, text="", bg="#FFFFFF", fg="#2E6B3E", font=F(9, True), anchor="nw", justify="left",
                       wraplength=220)
    d_state.pack(fill="x", padx=12, pady=4)
    tk.Label(right, text="云端仓库：\nhttps://github.com/aohu20/win7-apps\n镜像：jsDelivr / GitHub Raw / ghfast", bg="#F3F7FB",
             fg="#61788E", font=F(8), anchor="w", justify="left", wraplength=215).pack(side="bottom", fill="x", padx=8, pady=8, ipady=4)
    st = {"loading": False, "busy": False, "index": None, "installed": {}, "err": None, "filter": "all",
          "query": "", "sel": None, "prog": 0, "status": "正在读取本地已安装应用...", "online": False, "job": None,
          "control": None, "queue": [], "q_total": 0, "q_ok": [], "q_fail": [], "check": None, "active": None}
    visible = []

    def set_status(text, color="#3D5A78"):
        st["status"] = text
        try:
            status.configure(text=text, fg=color)
        except Exception:
            pass

    def draw_progress():
        try:
            pbar.delete("all")
            w = max(200, pbar.winfo_width())
            pbar.create_rectangle(0, 0, w, 18, fill="#EEF2F7", outline="")
            pct = max(0, min(100, int(st.get("prog") or 0)))
            if pct > 0:
                pbar.create_rectangle(1, 1, int((w - 2) * pct / 100.0) + 1, 17, fill="#3A8B4A", outline="")
            pbar.create_text(w // 2, 9, text="%d%%" % pct, fill="#173A5E", font=F(8, True))
        except Exception:
            pass

    def cats_list():
        apps = (st["index"] or {}).get("apps") or []
        installed = st["installed"]
        cc = {}
        for a in apps:
            cc[a["category"]] = cc.get(a["category"], 0) + 1
        upn = 0
        for a in apps:
            im = installed.get(a["id"])
            if im and ver_tuple(a["version"]) > ver_tuple(im.get("version")):
                upn += 1
        items = [("all", "全部条目 (%d)" % len(apps)), ("installed", "已安装 (%d)" % len(installed)),
                 ("updates", "可更新 (%d)" % upn)]
        for k in sorted(cc):
            items.append(("cat:" + k, "%s (%d)" % (k, cc[k])))
        return items

    def render_cats():
        try:
            sel = st["filter"]
            cats.delete(0, "end")
            for key, label in cats_list():
                cats.insert("end", "  " + label)
            keys = [k for k, _ in cats_list()]
            if sel not in keys:
                sel = "all"
                st["filter"] = "all"
            cats.selection_set(keys.index(sel))
        except Exception:
            pass

    def filtered():
        apps = list((st["index"] or {}).get("apps") or [])
        inst = st["installed"]
        f = st["filter"]
        q = st["query"].strip().lower()
        out = []
        for a in apps:
            if f == "installed" and a["id"] not in inst:
                continue
            if f == "updates":
                im = inst.get(a["id"])
                if not im or ver_tuple(a["version"]) <= ver_tuple(im.get("version")):
                    continue
            if f.startswith("cat:") and a["category"] != f[4:]:
                continue
            if q and q not in (a["name"] + " " + a["desc"] + " " + a["category"]).lower():
                continue
            out.append(a)
        out.sort(key=lambda a: (0 if a["id"] in inst else 1, a["category"], a["name"]))
        return out

    def render_list(keep_sel=True):
        nonlocal visible
        old = st.get("sel")
        visible = filtered()
        lb.delete(0, "end")
        for a in visible:
            im = st["installed"].get(a["id"])
            is_inst = bool(im)
            is_upd = bool(im and ver_tuple(a["version"]) > ver_tuple(im.get("version")))
            mark = "↑" if is_upd else ("✓" if is_inst else "+")
            lb.insert("end", " [%s] %-14s  %s  v%s%s" % (mark, a["name"][:14], a["category"], a["version"],
                                                       "（可更新）" if is_upd else ""))
            if is_upd:
                lb.itemconfigure("end", fg="#9A5B00")
            elif is_inst:
                lb.itemconfigure("end", fg="#1F5F2A")
        if keep_sel and old:
            for i, a in enumerate(visible):
                if a["id"] == old:
                    lb.selection_set(i)
                    break
        upd_detail()

    def selected_entry():
        s = lb.curselection()
        if not s or s[0] >= len(visible):
            return None
        return visible[s[0]]

    def upd_detail():
        a = selected_entry()
        st["sel"] = a["id"] if a else None
        try:
            if not a:
                d_name.configure(text="请选择应用")
                d_meta.configure(text="")
                d_state.configure(text="")
                _setbtn(install_btn, None, False)
                _setbtn(uninstall_btn, None, True)
                return
            is_inst = a["id"] in st["installed"]
            is_model = a.get("kind") == "model"
            d_name.configure(text=a["name"])
            d_meta.configure(text="版本 %s  ·  %s  ·  %s\n大小 %s  ·  作者 %s\n独立云端：%s" % (
                a["version"], a["category"], a["id"], _fmt_size(a["size"]), a["author"], WIN7_STORE_REPO))
            d_desc.configure(text=a["desc"])
            if is_inst:
                im = st["installed"][a["id"]]
                up = ver_tuple(a["version"]) > ver_tuple(im.get("version"))
                if is_model:
                    d_state.configure(text="状态：模型已安装%s\n安装时间：%s\n模型目录：%s\n桌面已有该 AI 的独立快捷方式，双击可直接启动%s" % (
                        "（可更新到 %s）" % a["version"] if up else "", im.get("installed_at", ""),
                        im.get("_dir", ""), "；也支持直接卸载" if not up else ""), fg="#2E6B3E")
                else:
                    d_state.configure(text="状态：已安装%s\n安装时间：%s\n点击“打开应用”即可运行%s" % (
                        "（可更新到 %s）" % a["version"] if up else "", im.get("installed_at", ""),
                        "；也支持直接卸载" if not up else ""), fg="#2E6B3E")
            else:
                d_state.configure(text="状态：未安装\n点击“%s”从独立云端获取，校验通过后安装。" % (
                    "下载模型" if is_model else "下载并安装"), fg="#9A5B00")
        except Exception:
            pass
        sync_buttons()

    def _setbtn(btn, text=None, disabled=None):
        try:
            if text is not None:
                btn.text = text
            if disabled is not None:
                btn.disabled = bool(disabled)
            btn._state = "normal"
            btn._redraw()
        except Exception:
            pass

    def pending_updates():
        out = []
        inst = st["installed"]
        for a in ((st["index"] or {}).get("apps") or []):
            im = inst.get(a["id"])
            if im and ver_tuple(a["version"]) > ver_tuple(im.get("version")):
                out.append(a)
        return out

    def sync_buttons():
        a = selected_entry()
        inst = st["installed"]
        busy = st["busy"]
        loading = st["loading"]
        try:
            ups = pending_updates()
            _setbtn(update_all_btn, "全部更新 (%d)" % len(ups) if ups else "全部更新", busy or loading or not ups)
            _setbtn(check_btn, "体检中" if st.get("check") is None and st.get("checking") else "应用体检", busy or loading or st.get("checking"))
            ctrl = st.get("control")
            _setbtn(pause_btn, "继续" if ctrl and ctrl.get("pause") is not None and ctrl["pause"].is_set() else "暂停", not busy or not ctrl)
            _setbtn(cancel_btn, "取消", not busy or not ctrl)
            is_model = bool(a and a.get("kind") == "model")
            if a and a["id"] in inst:
                up = ver_tuple(a["version"]) > ver_tuple(inst[a["id"]].get("version"))
                _setbtn(install_btn, ("更新模型到 v%s" if is_model else "更新到 v%s") % a["version"] if up else "重新下载", busy or loading)
                _setbtn(open_btn, "查看模型位置" if is_model else "打开应用", busy)
                _setbtn(uninstall_btn, None, busy)
            else:
                _setbtn(install_btn, "下载模型" if is_model else "下载并安装", busy or loading or not a)
                _setbtn(open_btn, None, True)
                _setbtn(uninstall_btn, None, True)
        except Exception:
            pass

    def refresh_store(manual=False):
        if st["loading"]:
            return
        st["loading"] = True
        st["err"] = None
        cloud_lbl.configure(text="独立云端：正在获取清单...", fg="#34618F")
        set_status("正在连接独立云端 %s ..." % WIN7_STORE_REPO)
        sync_buttons()

        def work():
            data, err = win7_store_fetch_index()
            st["_fetch"] = (data, err)
            st["loading"] = False

        threading.Thread(target=work, daemon=True).start()
        poll_refresh(0)

    def poll_refresh(n):
        if not getattr(win, "alive", False):
            return
        if st["loading"]:
            win.after(180, lambda: poll_refresh(n + 1))
            return
        data, err = st.get("_fetch") or (None, None)
        if data:
            data = win7_store_parse(data)
            st["index"] = data
            st["online"] = True
            win7_store_save_cache(data)
            _all = data.get("apps") or []
            _nm = len([x for x in _all if x.get("kind") == "model"])
            cloud_lbl.configure(text="独立云端：已连接 · %d 款应用 + %d 个 AI 模型" % (len(_all) - _nm, _nm), fg="#2E6B3E")
            set_status("云端列表已刷新：%d 款应用 + %d 个 AI 模型（%s）" % (len(_all) - _nm, _nm, WIN7_STORE_REPO), "#2E6B3E")
        elif not st["index"]:
            cache = win7_store_load_cache()
            if cache:
                st["index"] = cache
                st["online"] = False
                cloud_lbl.configure(text="独立云端：离线（显示缓存）", fg="#9A5B00")
                set_status("云端连接失败，已显示上次缓存列表：%s" % str(err)[:70], "#9A5B00")
            else:
                st["index"] = {"version": 0, "apps": []}
                st["online"] = False
                cloud_lbl.configure(text="独立云端：连接失败", fg="#B03030")
                set_status("无法连接独立云端：%s" % str(err)[:90], "#B03030")
        else:
            cloud_lbl.configure(text="独立云端：离线（显示缓存）", fg="#9A5B00")
            set_status("云端连接失败，继续显示缓存列表：%s" % str(err)[:70], "#9A5B00")
        st["installed"] = win7_store_installed()
        st["err"] = err
        try:
            idx_icon = {x["id"]: str(x.get("icon") or "") for x in (st["index"].get("apps") or []) if x.get("kind") != "model"}
            changed = False
            for _aid, _im in list(st["installed"].items()):
                _ic = idx_icon.get(_aid)
                if _ic and _im.get("_dir") and _im.get("icon") != _ic:
                    _mp = os.path.join(_im["_dir"], "store_meta.json")
                    try:
                        _mm = json.loads(open(_mp, "r", encoding="utf-8").read())
                        _mm["icon"] = _ic
                        with open(_mp, "w", encoding="utf-8") as _fh:
                            json.dump(_mm, _fh, ensure_ascii=False, indent=1)
                        changed = True
                    except Exception:
                        pass
            if changed:
                st["installed"] = win7_store_installed()
                try:
                    app.desktop.reload_icons()
                except Exception:
                    pass
        except Exception:
            pass
        render_cats()
        render_list()
        draw_progress()

    def do_install(entry=None):
        a = entry or selected_entry()
        if not a or st["busy"]:
            return
        if entry is None:
            win7_uac(app, "安装或更新程序", a["name"], lambda: _do_install_core(a))
        else:
            _do_install_core(a)

    def _do_install_core(entry=None):
        a = entry or selected_entry()
        if not a or st["busy"]:
            return
        st["busy"] = True
        st["prog"] = 0
        st["active"] = a
        st["control"] = {"pause": threading.Event(), "cancel": threading.Event()}
        set_status("准备下载 %s ..." % a["name"])
        sync_buttons()
        target_id = a["id"]
        ctrl = st["control"]

        def cb(pct, msg):
            if ctrl["pause"].is_set():
                pct = max(int(pct), int(st.get("prog") or 0))
            else:
                st["prog"] = int(pct)
            st["status"] = msg

        def work():
            try:
                meta = win7_store_install(a, cb, ctrl)
                st["_install"] = (target_id, meta, None)
            except Exception as exc:
                st["_install"] = (target_id, None, str(exc) or exc.__class__.__name__)
            st["busy"] = False

        threading.Thread(target=work, daemon=True).start()
        poll_install(0)

    def do_pause():
        ctrl = st.get("control")
        if not st["busy"] or not ctrl:
            return
        p = ctrl["pause"]
        if p.is_set():
            p.clear()
            set_status("继续下载 %s ..." % (st.get("active") or {}).get("name", ""))
        else:
            p.set()
            set_status("已暂停下载，点击“继续”恢复；进度已保留。")
        sync_buttons()

    def do_cancel():
        ctrl = st.get("control")
        if not st["busy"] or not ctrl:
            return
        ctrl["cancel"].set()
        ctrl["pause"].clear()
        set_status("正在取消下载并清理临时文件...")
        sync_buttons()

    def do_update_all():
        if st["busy"] or st["loading"]:
            return
        ups = pending_updates()
        if not ups:
            set_status("所有已安装应用和模型都是最新版本。", "#2E6B3E")
            return
        st["queue"] = list(ups[1:])
        st["q_total"] = len(ups)
        st["q_ok"] = []
        st["q_fail"] = []
        set_status("批量更新 %d 项：准备 %s ..." % (len(ups), ups[0]["name"]))
        do_install(ups[0])

    def do_check_installed():
        if st["busy"] or st.get("checking"):
            return
        inst = win7_store_installed()
        if not inst:
            msgbox(app, "应用体检", "当前没有已安装的应用或模型。", "info")
            return
        st["checking"] = True
        st["check"] = None
        sync_buttons()

        def work():
            ok = []
            bad = []
            for aid, m in sorted(inst.items()):
                nm = str(m.get("name") or aid)
                try:
                    d = str(m.get("_dir") or "")
                    if m.get("kind") == "model":
                        if not os.path.isdir(d) or not [f for f in os.listdir(d) if os.path.isfile(os.path.join(d, f))]:
                            raise RuntimeError("模型目录缺失或为空")
                    else:
                        mp = os.path.join(d, "main.py")
                        if not os.path.isfile(mp):
                            raise RuntimeError("缺少 main.py")
                        src = open(mp, "r", encoding="utf-8").read()
                        compile(src, mp, "exec")
                        if "def build" not in src:
                            raise RuntimeError("缺少 build 入口")
                    ok.append(nm)
                except Exception as exc:
                    bad.append("%s：%s" % (nm, str(exc)[:80]))
            st["check"] = {"ok": ok, "bad": bad}

        threading.Thread(target=work, daemon=True).start()

        def poll_check():
            if not getattr(win, "alive", False):
                return
            if st.get("check") is None:
                win.after(150, poll_check)
                return
            st["checking"] = False
            r = st["check"] or {}
            ok = r.get("ok") or []
            bad = r.get("bad") or []
            sync_buttons()
            if bad:
                set_status("应用体检：%d 项正常，%d 项异常" % (len(ok), len(bad)), "#B03030")
                msgbox(app, "应用体检", "正常 %d 项，异常 %d 项：\n\n%s" % (len(ok), len(bad), "\n".join(bad)[:900]), "error")
            else:
                set_status("应用体检：已安装 %d 项全部正常。" % len(ok), "#2E6B3E")
                msgbox(app, "应用体检", "已检查 %d 项，全部正常。\n应用源码可编译且入口完整，模型目录完整。" % len(ok), "info")

        poll_check()

    def poll_install(n):
        if not getattr(win, "alive", False):
            return
        try:
            pct = max(0, min(100, int(st.get("prog") or 0)))
            pbar.delete("all")
            w = max(200, pbar.winfo_width())
            pbar.create_rectangle(0, 0, w, 18, fill="#EEF2F7", outline="")
            if pct > 0:
                pbar.create_rectangle(1, 1, int((w - 2) * pct / 100.0) + 1, 17, fill="#3A8B4A", outline="")
            pbar.create_text(w // 2, 9, text="%d%%" % pct, fill="#173A5E", font=F(8, True))
            status.configure(text=st.get("status", ""), fg="#3D5A78")
        except Exception:
            pass
        if st["busy"]:
            win.after(160, lambda: poll_install(n + 1))
            return
        aid, meta, err = st.get("_install") or (None, None, "未知错误")
        st["_install"] = None
        st["installed"] = win7_store_installed()
        st["prog"] = 100 if meta else 0
        if meta:
            if meta.get("kind") == "model":
                set_status("%s 模型下载完成并已安装到 Win7_Sim/模型 目录，桌面已创建该 AI 的独立快捷方式。" % meta.get("name", aid), "#2E6B3E")
                try:
                    app.desktop.reload_icons()
                except Exception:
                    pass
                try:
                    app.notify("应用商店", "%s 模型已从独立云端下载并安装，桌面快捷方式已创建。" % meta.get("name", aid))
                except Exception:
                    pass
            else:
                if meta.get("_delta"):
                    set_status("%s 增量更新成功（仅下载变更内容），桌面快捷方式已更新。" % meta.get("name", aid), "#2E6B3E")
                else:
                    set_status("%s 安装成功，已在桌面创建快捷方式，可双击桌面图标或点击“打开应用”运行。" % meta.get("name", aid), "#2E6B3E")
                try:
                    app.desktop.reload_icons()
                except Exception:
                    pass
                try:
                    app.log_event("应用程序", ("增量更新 %s 到 V%s" % (meta.get("name", aid), meta.get("version", ""))) if meta.get("_delta") else ("安装应用 %s V%s" % (meta.get("name", aid), meta.get("version", ""))))
                except Exception:
                    pass
                try:
                    app.notify("应用商店", ("%s 已增量更新到 V%s。" % (meta.get("name", aid), meta.get("version", ""))) if meta.get("_delta") else ("%s 已从独立云端下载并安装，桌面快捷方式已创建。" % meta.get("name", aid)))
                except Exception:
                    pass
        else:
            es = str(err or "未知错误")
            if st.get("q_total"):
                st["q_fail"].append("%s：%s" % ((st.get("active") or {}).get("name", aid), es[:80]))
            if "已取消下载" in es:
                set_status("已取消下载，临时文件已清理。", "#9A5B00")
            else:
                set_status("安装失败：%s" % es[:100], "#B03030")
                if not st.get("q_total"):
                    try:
                        msgbox(app, "应用商店", "安装失败：\n%s\n\n请检查网络后点击“刷新云端列表”重试。" % es[:300], "error")
                    except Exception:
                        pass
        if meta and st.get("q_total"):
            st["q_ok"].append((st.get("active") or {}).get("name", aid))
        st["control"] = None
        render_cats()
        render_list(True)
        sync_buttons()
        draw_progress()
        if st.get("queue"):
            nxt = st["queue"].pop(0)
            st["prog"] = 0
            set_status("批量更新：准备 %s ..." % nxt["name"])
            do_install(nxt)
            return
        if st.get("q_total"):
            total = st["q_total"]
            okn = len(st["q_ok"])
            badn = len(st["q_fail"])
            fails = list(st["q_fail"])
            st["q_total"] = 0
            st["q_ok"] = []
            st["q_fail"] = []
            if badn:
                set_status("批量更新完成：成功 %d 项，失败 %d 项" % (okn, badn), "#B03030")
                try:
                    msgbox(app, "批量更新", "成功 %d 项，失败 %d 项 / 共 %d 项\n\n%s" % (okn, badn, total, "\n".join(fails)[:700]), "error")
                except Exception:
                    pass
            else:
                set_status("批量更新完成：%d 项全部更新成功。" % okn, "#2E6B3E")
                try:
                    msgbox(app, "批量更新", "%d 项全部更新成功。" % okn, "info")
                except Exception:
                    pass
            sync_buttons()

    def do_open():
        a = selected_entry()
        if not a:
            return
        inst = st["installed"].get(a["id"])
        if not inst:
            do_install()
            return
        win7_store_launch(app, inst)

    def do_uninstall():
        a = selected_entry()
        if not a:
            return
        inst = st["installed"].get(a["id"])
        if not inst:
            return
        def done(res):
            if not res:
                return
            win7_uac(app, "卸载程序", a["name"], lambda: _do_uninstall_real(a))
        def _do_uninstall_real(a):
            win7_store_remove(app, a["id"])
            st["installed"] = win7_store_installed()
            try:
                app.desktop.reload_icons()
            except Exception:
                pass
            if a.get("kind") == "model":
                set_status("已卸载模型：%s" % a["name"], "#3D5A78")
            else:
                set_status("已卸载：%s（桌面快捷方式已移除）" % a["name"], "#3D5A78")
            render_cats()
            render_list(True)
            sync_buttons()
            draw_progress()
        if a.get("kind") == "model":
            _qtxt = "确定卸载模型“%s”吗？\n模型目录会被删除，之后需要重新从独立云端下载。" % a["name"]
        else:
            _qtxt = "确定卸载“%s”吗？\n应用目录会被删除，应用内保存的数据也会一并删除。" % a["name"]
        msgbox(app, "卸载模型" if a.get("kind") == "model" else "卸载应用", _qtxt,
               "question", buttons=[("卸载", True, True), ("取消", False, False)], on_result=done)

    def on_pick(e=None):
        upd_detail()

    def on_cats(e=None):
        s = cats.curselection()
        if not s:
            return
        items = cats_list()
        if s[0] < len(items):
            st["filter"] = items[s[0]][0]
            render_list(False)

    def on_query(*a):
        st["query"] = q_var.get()
        render_list(False)

    q_var.trace_add("write", on_query)
    cats.bind("<<ListboxSelect>>", on_cats)
    lb.bind("<<ListboxSelect>>", on_pick)
    lb.bind("<Double-Button-1>", lambda e: do_open())
    st["index"] = win7_store_load_cache()
    st["installed"] = win7_store_installed()
    if st["index"]:
        render_cats()
        render_list()
        set_status("已读取本地缓存，正在刷新独立云端列表...")
    else:
        render_cats()
        render_list()
    draw_progress()
    cat_count = len((st["index"] or {}).get("apps") or [])
    win.extra = {"state": st, "refresh": refresh_store, "install": do_install, "open": do_open,
                 "uninstall": do_uninstall, "render": render_list, "visible": lambda: visible,
                 "filtered": filtered, "install_dir": win7_store_dir, "poll_install": poll_install,
                 "pause": do_pause, "cancel": do_cancel, "update_all": do_update_all, "check": do_check_installed,
                 "pending_updates": pending_updates}
    if getattr(app, "safe_mode", False):
        st["installed"] = win7_store_installed()
        set_status("安全模式：显示本地缓存列表，不自动连接云端。", "#9A5B00")
        render_cats()
        render_list()
        sync_buttons()
    else:
        refresh_store(False)


def win7_ai_model_list():
    out = []
    seen = set()
    roots = [win7_store_model_root(), os.path.join(os.path.dirname(os.path.abspath(__file__)), "models")]
    for root in roots:
        try:
            names = sorted(os.listdir(root))
        except Exception:
            continue
        for nm in names:
            d = os.path.join(root, nm)
            if nm in seen or not os.path.isdir(d) or nm.startswith("_"):
                continue
            if not os.path.isfile(os.path.join(d, "config.json")):
                continue
            seen.add(nm)
            try:
                sz = _dir_stat(d)[1]
            except Exception:
                sz = 0
            out.append({"id": nm, "name": MODEL_LABELS.get(nm, nm), "path": d, "size": sz,
                        "source": "应用商店下载" if root == win7_store_model_root() else "完整资源包"})
    return out


def win7_ai_model_mode(mid):
    m = str(mid or "").lower()
    if "whisper" in m:
        return "audio"
    if "bert" in m or "distilbert" in m:
        return "embed"
    if "t5" in m:
        return "seq2seq"
    return "causal"


def win7_open_aihub(app, model_id=""):
    for w in getattr(app.mgr, "wins", []):
        if getattr(w, "alive", False) and getattr(w, "app_id", None) == "aihub":
            try:
                app.mgr.activate(w)
            except Exception:
                pass
            try:
                if model_id and w.extra.get("select_model"):
                    w.extra["select_model"](model_id, True)
            except Exception:
                pass
            return w
    return app.open_app("aihub", model_id=model_id, autostart=True)


def _safe_generate(mod, kwargs, q):
    try:
        mod.generate(**kwargs)
    except Exception as exc:
        try:
            q.put(("gen_err", str(exc) or exc.__class__.__name__))
        except Exception:
            pass


def build_aihub(win, opts):
    app = win.app
    bg = "#F2F6FB"
    root = tk.Frame(win.content, bg=bg)
    root.pack(fill="both", expand=True)
    head = tk.Frame(root, bg="#D9E8F8", height=52)
    head.pack(fill="x")
    tk.Label(head, text="AI 模型启动器", bg="#D9E8F8", fg="#123A68", font=F(15, True)).pack(side="left", padx=12, pady=7)
    tk.Label(head, text="选择模型 → 启动模型 → 输入内容运行（本地离线）", bg="#D9E8F8", fg="#45678B", font=F(9)).pack(side="left", padx=4)
    top_status = tk.Label(head, text="", bg="#D9E8F8", fg="#2E6B3E", font=F(9, True))
    top_status.pack(side="right", padx=12)
    body = tk.Frame(root, bg=bg)
    body.pack(fill="both", expand=True, padx=10, pady=8)
    left = tk.Frame(body, bg=bg, width=230)
    left.pack(side="left", fill="y")
    left.pack_propagate(False)
    tk.Label(left, text="本机模型（Win7/models + 应用商店模型）", bg=bg, fg="#24415F", font=F(9, True), anchor="w").pack(fill="x", pady=(0, 4))
    lb = tk.Listbox(left, font=F(10), bg="#FFFFFF", relief="solid", bd=1, activestyle="none",
                    selectbackground="#316AC5", selectforeground="white", highlightthickness=0)
    lb.pack(fill="both", expand=True)
    lb_btns = tk.Frame(left, bg=bg)
    lb_btns.pack(fill="x", pady=(6, 0))
    refresh_btn = XPButton(lb_btns, "刷新列表", command=lambda: refresh_models(), width=90, height=24)
    refresh_btn.pack(side="left", padx=(0, 4))
    store_btn = XPButton(lb_btns, "打开应用商店", command=lambda: app.open_app("appstore"), width=100, height=24)
    store_btn.pack(side="left")
    right = tk.Frame(body, bg="#FFFFFF", highlightthickness=1, highlightbackground="#B9CADD")
    right.pack(side="left", fill="both", expand=True, padx=(10, 0))
    d_name = tk.Label(right, text="请选择左侧模型", bg="#FFFFFF", fg="#123A68", font=F(13, True), anchor="w")
    d_name.pack(fill="x", padx=12, pady=(10, 2))
    d_info = tk.Label(right, text="", bg="#FFFFFF", fg="#5B7187", font=F(9), anchor="w", justify="left", wraplength=660)
    d_info.pack(fill="x", padx=12, pady=2)
    d_hint = tk.Label(right, text="", bg="#FFFFFF", fg="#2F4357", font=F(9), anchor="w", justify="left", wraplength=660)
    d_hint.pack(fill="x", padx=12, pady=(4, 2))
    in_frame = tk.Frame(right, bg="#FFFFFF")
    in_frame.pack(fill="x", padx=12, pady=4)
    in_lbl = tk.Label(in_frame, text="输入内容", bg="#FFFFFF", fg="#24415F", font=F(9, True), anchor="w")
    in_lbl.pack(fill="x")
    inp = tk.Text(in_frame, height=4, font=F(10), relief="solid", bd=1, wrap="word")
    inp.pack(fill="x", pady=(2, 4))
    btns = tk.Frame(in_frame, bg="#FFFFFF")
    btns.pack(fill="x")
    start_btn = XPButton(btns, "启动模型", command=lambda: do_start(), width=92, height=26)
    start_btn.pack(side="left", padx=(0, 4))
    run_btn = XPButton(btns, "生成", command=lambda: do_run(), width=92, height=26)
    run_btn.pack(side="left", padx=4)
    stop_btn = XPButton(btns, "停止", command=lambda: do_stop(), width=64, height=26)
    stop_btn.pack(side="left", padx=4)
    unload_btn = XPButton(btns, "卸载模型", command=lambda: do_unload(), width=88, height=26)
    unload_btn.pack(side="left", padx=4)
    device_btn = XPButton(btns, "设备：CPU", command=lambda: do_toggle_device(), width=122, height=26)
    device_btn.pack(side="left", padx=4)
    clear_btn = XPButton(btns, "清空输出", command=lambda: clear_out(), width=84, height=26)
    clear_btn.pack(side="right")
    tls = tk.Frame(in_frame, bg="#FFFFFF")
    tls.pack(fill="x", pady=(2, 0))
    clear_chat_btn = XPButton(tls, "清空对话", command=lambda: do_clear_chat(), width=82, height=22)
    clear_chat_btn.pack(side="left", padx=(0, 4))
    ctx_lbl = tk.Label(tls, text="多轮上下文：0 轮 · 0 字", bg="#FFFFFF", fg="#5B7187", font=F(9))
    ctx_lbl.pack(side="left", padx=8)
    out_lbl = tk.Label(right, text="输出", bg="#FFFFFF", fg="#24415F", font=F(9, True), anchor="w")
    out_lbl.pack(fill="x", padx=12, pady=(4, 0))
    out_frame = tk.Frame(right, bg="#FFFFFF")
    out_frame.pack(fill="both", expand=True, padx=12, pady=(2, 10))
    out_txt = tk.Text(out_frame, height=10, font=F(10), relief="solid", bd=1, wrap="word", bg="#F8FBFF", state="disabled")
    out_txt.pack(side="left", fill="both", expand=True)
    sc = tk.Scrollbar(out_frame, command=out_txt.yview)
    sc.pack(side="right", fill="y")
    out_txt.configure(yscrollcommand=sc.set)
    q = queue.Queue()
    st = {"models": [], "sel": None, "loaded_id": None, "loaded_name": "", "engine": None,
          "mode": "", "busy": False, "ready": False, "chat": [], "stop": False, "device": "cpu"}
    _ENG = None
    _ENG_LOCK = threading.Lock()

    def upd_ctx():
        try:
            turns = len(st.get("chat") or [])
            chars = sum(len(u) + len(a) for u, a in (st.get("chat") or []))
            ctx_lbl.configure(text="多轮上下文：%d 轮 · %d 字" % (turns, chars))
        except Exception:
            pass

    def do_clear_chat():
        if st.get("busy"):
            return
        st["chat"] = []
        upd_ctx()
        set_top("已清空多轮上下文", "#34618F")

    def do_stop():
        if st.get("busy") and st.get("busy_kind") == "run":
            st["stop"] = True
            set_top("正在停止生成...", "#9A5B00")

    def do_unload():
        if st.get("busy"):
            set_top("模型正在运行，请稍候", "#9A5B00")
            return
        if not st.get("engine"):
            set_top("当前没有已加载的模型", "#34618F")
            return
        name = st.get("loaded_name") or ""
        st["engine"] = None
        st["loaded_id"] = None
        st["loaded_name"] = ""
        st["chat"] = []
        nonlocal _ENG
        _ENG = None
        import gc
        gc.collect()
        try:
            if "torch" in sys.modules:
                if sys.modules["torch"].cuda.is_available():
                    sys.modules["torch"].cuda.empty_cache()
        except Exception:
            pass
        append_out("[已卸载] %s，内存已释放\n" % name)
        set_top("已卸载 %s" % name, "#2E6B3E")
        upd_ctx()
        upd_detail()

    def do_toggle_device():
        if st.get("busy"):
            set_top("模型正在运行，请稍候", "#9A5B00")
            return
        if st.get("device") == "cpu":
            if st.get("engine"):
                set_top("请先卸载模型，再切换设备", "#9A5B00")
                return
            try:
                ok_lib, lib_msg = ai_runtime_status()
                if not ok_lib:
                    set_top("AI 运行库尚未安装，无法检测 GPU", "#9A5B00")
                    return
                import torch
                if not torch.cuda.is_available():
                    set_top("未检测到可用的 CUDA 显卡，继续使用 CPU", "#9A5B00")
                    return
                st["device"] = "cuda"
                set_btn(device_btn, "设备：GPU (CUDA)")
                set_top("已切换到 GPU 加速（下次启动模型生效）", "#2E6B3E")
            except Exception as exc:
                set_top("检测 GPU 失败：%s" % str(exc)[:60], "#B03030")
        else:
            st["device"] = "cpu"
            set_btn(device_btn, "设备：CPU")
            set_top("已切换回 CPU", "#2E6B3E")

    def set_top(text, color="#2E6B3E"):
        try:
            top_status.configure(text=text, fg=color)
        except Exception:
            pass

    def set_btn(btn, text=None, disabled=None):
        try:
            if text is not None:
                btn.text = text
            if disabled is not None:
                btn.disabled = bool(disabled)
            btn._state = "normal"
            btn._redraw()
        except Exception:
            pass

    def append_out(text):
        try:
            out_txt.configure(state="normal")
            out_txt.insert("end", str(text))
            out_txt.see("end")
            out_txt.configure(state="disabled")
        except Exception:
            pass

    def clear_out():
        try:
            out_txt.configure(state="normal")
            out_txt.delete("1.0", "end")
            out_txt.configure(state="disabled")
        except Exception:
            pass

    def selected_model():
        s = lb.curselection()
        if not s or s[0] >= len(st["models"]):
            return None
        return st["models"][s[0]]

    def mode_hint(mode):
        if mode == "audio":
            return "语音识别模式：在输入框填写音频文件路径（wav/mp3/flac 等），点击“启动模型”加载后点击“开始识别”。"
        if mode == "embed":
            return "语义相似度模式：输入两行文本（每段一行），点击“启动模型”加载后点击“计算相似度”。"
        if mode == "seq2seq":
            return "指令模型模式：输入问题或指令，点击“启动模型”加载后点击“生成”。"
        return "文本生成模式：输入提示词，点击“启动模型”加载后点击“生成”。"

    def upd_detail():
        m = selected_model()
        st["sel"] = m["id"] if m else None
        try:
            if not m:
                d_name.configure(text="请选择左侧模型")
                d_info.configure(text="")
                d_hint.configure(text="")
                return
            mode = win7_ai_model_mode(m["id"])
            st["mode"] = mode
            d_name.configure(text="%s  ·  %s" % (m["name"], m["id"]))
            d_info.configure(text="目录：%s\n大小：%s  ·  来源：%s  ·  类型：%s" % (
                m["path"], _fmt_size(m["size"]), m["source"], {"audio": "语音识别", "embed": "语义向量", "seq2seq": "指令生成", "causal": "文本生成"}.get(mode, mode)))
            d_hint.configure(text=mode_hint(mode))
            in_lbl.configure(text={"audio": "音频文件路径", "embed": "两段文本（每行一段）"}.get(mode, "提示词"))
            set_btn(run_btn, {"audio": "开始识别", "embed": "计算相似度"}.get(mode, "生成"), True)
            if st["loaded_id"] == m["id"]:
                set_btn(start_btn, "重新启动", st["busy"])
            else:
                set_btn(start_btn, "启动模型", st["busy"])
        except Exception:
            pass

    def refresh_models(keep=None):
        cur = keep or st.get("sel")
        st["models"] = win7_ai_model_list()
        lb.delete(0, "end")
        for m in st["models"]:
            lb.insert("end", "  %-26s  [%s]" % (m["name"][:26], "商店" if m["source"] == "应用商店下载" else "内置"))
        if not st["models"]:
            lb.insert("end", "  （未找到模型，请先在应用商店下载）")
        if cur:
            for i, m in enumerate(st["models"]):
                if m["id"] == cur:
                    lb.selection_set(i)
                    break
        upd_detail()

    def do_start():
        m = selected_model()
        if not m or st["busy"]:
            return
        st["busy"] = True
        st["busy_kind"] = "start"
        st["stop"] = False
        st["chat"] = []
        upd_ctx()
        st["loaded_id"] = None
        st["loaded_name"] = ""
        st["engine"] = None
        mid = m["id"]
        path = m["path"]
        mode = win7_ai_model_mode(mid)
        st["mode"] = mode
        set_top("正在启动模型 %s ..." % m["name"], "#34618F")
        set_btn(start_btn, "启动中...", True)
        set_btn(run_btn, None, True)
        q.put(("status", "正在加载本地模型：%s ..." % path))

        def work():
            try:
                ok_lib, lib_msg = ai_runtime_status()
                if not ok_lib:
                    q.put(("status", "AI 运行库未就绪（%s），正在自动安装兼容版本..." % lib_msg))
                    ok_i, msg_i, _inst = ai_runtime_install(lambda t: q.put(("status", t)))
                    ok_lib, lib_msg = ai_runtime_status()
                    if not ok_lib:
                        raise RuntimeError("AI 运行库自动安装失败：%s（%s）" % ((msg_i or "未知错误"), lib_msg))
                    q.put(("status", "AI 运行库已就绪，开始加载模型..."))
                import torch
                from transformers import AutoTokenizer
                dev = "cpu"
                if st.get("device") == "cuda" and torch.cuda.is_available():
                    dev = "cuda"
                if mode == "audio":
                    from transformers import pipeline
                    engine = ("audio", pipeline("automatic-speech-recognition", model=path, tokenizer=path, device=0 if dev == "cuda" else -1))
                elif mode == "embed":
                    from transformers import AutoModel
                    tok = AutoTokenizer.from_pretrained(path, local_files_only=True)
                    mod = AutoModel.from_pretrained(path, local_files_only=True)
                    mod.to(dev)
                    mod.eval()
                    engine = ("embed", (tok, mod, dev))
                elif mode == "seq2seq":
                    from transformers import AutoModelForSeq2SeqLM
                    tok = AutoTokenizer.from_pretrained(path, local_files_only=True)
                    mod = AutoModelForSeq2SeqLM.from_pretrained(path, local_files_only=True)
                    mod.to(dev)
                    mod.eval()
                    engine = ("seq2seq", (tok, mod, dev))
                else:
                    from transformers import AutoModelForCausalLM
                    tok = AutoTokenizer.from_pretrained(path, local_files_only=True)
                    mod = AutoModelForCausalLM.from_pretrained(path, local_files_only=True)
                    mod.to(dev)
                    mod.eval()
                    engine = ("causal", (tok, mod, dev))
                nonlocal _ENG
                with _ENG_LOCK:
                    _ENG = engine
                q.put(("loaded", mid, m["name"], mode, engine, None))
            except Exception as exc:
                q.put(("loaded", mid, m["name"], mode, None, str(exc) or exc.__class__.__name__))
        threading.Thread(target=work, daemon=True).start()
        poll_start(0)

    def poll_start(n):
        if not getattr(win, "alive", False):
            return
        try:
            item = q.get_nowait()
        except queue.Empty:
            win.after(150, lambda: poll_start(n + 1))
            return
        if item[0] == "status":
            append_out("[状态] " + item[1] + "\n")
            win.after(80, lambda: poll_start(n + 1))
            return
        _, mid, name, mode, engine, err = item
        st["busy"] = False
        if err:
            set_top("模型启动失败", "#B03030")
            hint = ""
            if "requires PyTorch >=" in err or "PyTorch >= " in err or "PyTorch was not found" in err:
                hint = "\n\n当前 transformers 与已安装的 torch 版本不兼容：请升级 torch，或安装兼容版本 transformers（例如 4.44.2）。"
            elif "No module named" in err or "ImportError" in err or "transformers" in err:
                hint = "\n\n缺少运行库：请使用完整资源包 Win7/wheels_extra 离线安装：\npython -m pip install --no-index --find-links wheels_extra torch transformers tokenizers safetensors"
            append_out("[启动失败] %s\n%s%s\n" % (name, err, hint))
            try:
                app.msgbox("AI 模型启动器", "模型启动失败：\n%s%s" % (err[:260], hint[:200]), "error")
            except Exception:
                pass
            upd_detail()
            return
        st["loaded_id"] = mid
        st["loaded_name"] = name
        st["engine"] = engine
        st["chat"] = []
        upd_ctx()
        set_top("已启动：%s（%s）" % (name, "GPU" if (engine and len(engine) > 1 and isinstance(engine[1], tuple) and len(engine[1]) > 2 and engine[1][2] == "cuda") else "CPU"), "#2E6B3E")
        append_out("[已启动] %s（%s · %s）\n" % (name, {"audio": "语音识别", "embed": "语义向量", "seq2seq": "指令生成", "causal": "文本生成"}.get(mode, mode), "GPU" if (engine and len(engine) > 1 and isinstance(engine[1], tuple) and len(engine[1]) > 2 and engine[1][2] == "cuda") else "CPU"))
        upd_detail()

    def do_run():
        m = selected_model()
        if not m or st["busy"]:
            return
        if st["loaded_id"] != m["id"] or not st["engine"]:
            set_top("请先点击“启动模型”", "#9A5B00")
            return
        text = inp.get("1.0", "end-1c").strip()
        mid = m["id"]
        mode = st["mode"]
        if not text:
            set_top("请输入内容", "#9A5B00")
            return
        if mode == "audio" and not os.path.isfile(text):
            set_top("音频文件不存在", "#B03030")
            append_out("[错误] 找不到音频文件：%s\n" % text)
            return
        if mode == "embed":
            lines = [x.strip() for x in text.splitlines() if x.strip()]
            if len(lines) < 2:
                set_top("请每行输入一段文本", "#9A5B00")
                return
            text = lines[0] + "\n" + lines[1]
        st["busy"] = True
        st["busy_kind"] = "run"
        st["stop"] = False
        set_top("正在运行模型...", "#34618F")
        set_btn(run_btn, "运行中...", True)
        set_btn(start_btn, None, True)
        append_out("\n>>> 输入：%s\n" % text.replace("\n", " / ")[:500])

        def work():
            nonlocal _ENG
            hist = list(st.get("chat") or [])
            kind = ""
            try:
                with _ENG_LOCK:
                    eng_obj = st["engine"]
                kind, eng_pair = eng_obj
                if kind == "audio":
                    res = eng_pair(text)
                    out = res.get("text", "") if isinstance(res, dict) else str(res)
                    if not out:
                        out = "（模型未返回内容）"
                    q.put(("result", mid, out, None, False))
                    return
                import torch
                tok, mod, dev = eng_pair
                if kind == "embed":
                    with torch.no_grad():
                        lines = text.split("\n")[:2]
                        vecs = []
                        for line in lines:
                            enc = tok(line, return_tensors="pt", truncation=True, max_length=256)
                            enc = {k: v.to(dev) for k, v in enc.items()}
                            o = mod(**enc).last_hidden_state
                            mask = enc["attention_mask"].unsqueeze(-1).float()
                            v = (o * mask).sum(dim=1) / mask.sum(dim=1).clamp(min=1e-9)
                            v = torch.nn.functional.normalize(v, dim=-1)
                            vecs.append(v.cpu())
                        sim = float((vecs[0] * vecs[1]).sum().item())
                    out = "语义相似度：%.4f（越接近 1 越相似）" % sim
                    q.put(("result", mid, out, None, False))
                    return
                streamed = False
                pieces = []
                streamer = None
                gen_kwargs = {}
                if kind == "seq2seq":
                    enc = tok(text, return_tensors="pt", truncation=True, max_length=512)
                    enc = {k: v.to(dev) for k, v in enc.items()}
                    gen_kwargs = dict(**enc, max_new_tokens=200)
                    prompt = text
                else:
                    prompt = text
                    if "qwen" in mid.lower():
                        if getattr(tok, "chat_template", None):
                            try:
                                msgs = [{"role": "user", "content": u} for u, a in hist for _ in (0,)]
                                msgs = []
                                for u, a in hist:
                                    msgs.append({"role": "user", "content": u})
                                    msgs.append({"role": "assistant", "content": a})
                                msgs.append({"role": "user", "content": text})
                                prompt = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
                            except Exception:
                                prompt = text
                        else:
                            pre = "".join("<|im_start|>user\n%s<|im_end|>\n<|im_start|>assistant\n%s<|im_end|>\n" % (u, a) for u, a in hist)
                            prompt = pre + "<|im_start|>user\n%s<|im_end|>\n<|im_start|>assistant\n" % text
                    else:
                        if hist:
                            prompt = "".join("用户：%s\n助手：%s\n" % (u, a) for u, a in hist) + "用户：%s\n助手：" % text
                    try:
                        enc = tok(prompt, return_tensors="pt", truncation=True, max_length=1024)
                    except Exception:
                        enc = tok(prompt[:1500], return_tensors="pt")
                    enc = {k: v.to(dev) for k, v in enc.items()}
                    gen_kwargs = dict(**enc, max_new_tokens=200, do_sample=True, temperature=0.8, top_p=0.9,
                                      pad_token_id=tok.eos_token_id)
                try:
                    from transformers import TextIteratorStreamer
                    streamer = TextIteratorStreamer(tok, skip_prompt=True, skip_special_tokens=True)
                    gen_kwargs["streamer"] = streamer
                except Exception:
                    streamer = None
                if streamer is not None:
                    streamed = True
                    _th = threading.Thread(target=lambda: _safe_generate(mod, gen_kwargs, q), daemon=True)
                    _th.start()
                    while True:
                        try:
                            piece = next(streamer)
                        except StopIteration:
                            break
                        except Exception:
                            break
                        if st.get("stop"):
                            break
                        if piece:
                            pieces.append(piece)
                            q.put(("chunk", mid, piece))
                    if st.get("stop"):
                        out = "".join(pieces).strip() or "（已停止生成）"
                        q.put(("result", mid, out, None, False, True))
                        return
                    out = "".join(pieces).strip()
                    if not out:
                        out = "（模型未返回内容）"
                else:
                    with torch.no_grad():
                        ids = mod.generate(**gen_kwargs)
                        if kind == "seq2seq":
                            out = tok.decode(ids[0], skip_special_tokens=True).strip()
                        else:
                            out = tok.decode(ids[0][gen_kwargs["input_ids"].shape[1]:], skip_special_tokens=True).strip()
                    if not out:
                        out = "（模型未返回内容）"
                    q.put(("result", mid, out, None, False))
                if kind == "causal":
                    ch = list(st.get("chat") or [])
                    ch.append((text, out))
                    st["chat"] = ch[-6:]
            except Exception as exc:
                q.put(("result", mid, None, str(exc) or exc.__class__.__name__, False, True if kind else False))
        threading.Thread(target=work, daemon=True).start()
        poll_run(0)

    def poll_run(n):
        if not getattr(win, "alive", False):
            return
        try:
            item = q.get_nowait()
        except queue.Empty:
            win.after(150, lambda: poll_run(n + 1))
            return
        if item[0] == "chunk":
            set_top("正在生成...（可点击“停止”）", "#34618F")
            append_out(item[2])
            win.after(20, lambda: poll_run(n + 1))
            return
        if item[0] == "gen_err":
            win.after(20, lambda: poll_run(n + 1))
            return
        _, mid, out, err = item[:4]
        stopped = bool(item[5]) if len(item) > 5 else False
        okhist = bool(item[4]) if len(item) > 4 else False
        st["busy"] = False
        st["stop"] = False
        if err:
            set_top("运行失败", "#B03030")
            append_out("[运行失败] %s\n" % err)
        elif stopped:
            set_top("已停止生成", "#9A5B00")
            if not str(out).endswith("\n"):
                append_out("\n")
        else:
            set_top("运行完成", "#2E6B3E")
            if not out.endswith("\n"):
                append_out("\n")
        upd_ctx()
        upd_detail()

    def on_pick(e=None):
        m = selected_model()
        if m and st["loaded_id"] and st["loaded_id"] != m["id"]:
            set_top("当前已启动：%s（点击“启动模型”切换）" % st["loaded_name"], "#9A5B00")
        upd_detail()

    def select_model(mid, auto=False):
        for i, mm in enumerate(st["models"]):
            if mm["id"] == mid:
                lb.selection_clear(0, "end")
                lb.selection_set(i)
                lb.see(i)
                upd_detail()
                if auto:
                    win.after(120, do_start)
                return True
        return False

    lb.bind("<<ListboxSelect>>", on_pick)
    in_lbl.configure(text="提示词")
    set_btn(start_btn, "启动模型", False)
    set_btn(run_btn, "生成", True)
    set_btn(stop_btn, "停止", True)
    set_btn(unload_btn, "卸载模型", True)
    set_btn(device_btn, "设备：CPU", False)
    upd_ctx()
    set_top("请选择模型并点击“启动模型”", "#34618F")
    append_out("AI 模型启动器已就绪。\n1. 在左侧选择模型（应用商店下载的模型位于 Win7_Sim/模型，也会显示在这里）\n2. 点击“启动模型”加载本地模型\n3. 输入内容后点击右侧运行按钮（生成 / 开始识别 / 计算相似度）\n")
    refresh_models()
    win.extra = {"state": st, "models": lambda: list(st["models"]), "listbox": lb,
                 "start": do_start, "run": do_run, "refresh": refresh_models, "out": out_txt,
                 "select_model": select_model}
    _mid = str(opts.get("model_id") or "")
    if _mid:
        win.after(150, lambda: select_model(_mid, bool(opts.get("autostart", True))))


def build_appcenter(win, opts):
    app = win.app
    root_dir = os.path.dirname(os.path.abspath(__file__))
    body = tk.Frame(win.content, bg="#ECE9D8")
    body.pack(side="top", fill="both", expand=True, padx=8, pady=6)
    head = tk.Frame(body, bg="#DDE9F7")
    head.pack(side="top", fill="x")
    tk.Label(head, text="Windows 7 应用中心", bg="#DDE9F7", fg="#163A70", font=F(14, True)).pack(side="left", padx=10, pady=6)
    stat_lbl = tk.Label(head, text="", bg="#DDE9F7", fg="#1F5F2A", font=F(9, True))
    stat_lbl.pack(side="right", padx=10)
    left = tk.Frame(body, bg="#ECE9D8", width=190)
    left.pack(side="left", fill="y", padx=(0, 6), pady=6)
    cats = tk.Listbox(left, font=F(10), bg="#FFFFFF", highlightthickness=1, highlightbackground="#9AA7B8",
                      selectbackground="#316AC5", selectforeground="#FFFFFF", activestyle="none", width=28)
    cats.pack(side="top", fill="both", expand=True)
    for c in ["内置应用（%d）" % len(APP_REG), "应用商店（独立云端）", "桌面软件（真实应用）", "离线开发库（wheels）", "离线 AI 模型", "资源包与 9GB 状态"]:
        cats.insert("end", "  " + c)
    right = tk.Frame(body, bg="#FFFFFF", highlightthickness=1, highlightbackground="#9AA7B8")
    right.pack(side="left", fill="both", expand=True, pady=6)
    top_txt = tk.Label(right, text="", bg="#FFFFFF", fg="#163A70", font=F(11, True), anchor="w")
    top_txt.pack(side="top", fill="x", padx=10, pady=(8, 2))
    desc_txt = tk.Label(right, text="", bg="#FFFFFF", fg="#333333", font=F(9), anchor="nw", justify="left", wraplength=430)
    desc_txt.pack(side="top", fill="x", padx=10, pady=2)
    lb = tk.Listbox(right, font=Fm(9), bg="#FFFFFF", highlightthickness=1, highlightbackground="#C8D4E2",
                    selectbackground="#316AC5", selectforeground="#FFFFFF", activestyle="none")
    lb.pack(side="top", fill="both", expand=True, padx=10, pady=6)
    prog = tk.Canvas(right, height=26, bg="#FFFFFF", highlightthickness=0)
    prog.pack(side="top", fill="x", padx=10, pady=(0, 4))
    bf = tk.Frame(right, bg="#FFFFFF")
    bf.pack(side="bottom", fill="x", padx=10, pady=6)

    apps_dir = os.path.join(root_dir, "apps")
    libs_dir = os.path.join(root_dir, "wheels_extra")
    models_dir = os.path.join(root_dir, "models")
    if not os.path.isdir(apps_dir):
        libs_dir = os.path.dirname(root_dir)
    empty_stt = {"apps_dir": apps_dir, "libs_dir": libs_dir, "models_dir": models_dir,
                 "apps": (0, 0), "libs": (0, 0), "models": (0, 0), "total": 0, "models_rows": []}
    st_cache = {"data": None, "busy": False, "q": queue.Queue()}

    def compute_stats():
        wa = _dir_stat(apps_dir) if os.path.isdir(apps_dir) else (0, 0)
        wl = _dir_stat(libs_dir) if os.path.isdir(libs_dir) else (0, 0)
        wm = _dir_stat(models_dir) if os.path.isdir(models_dir) else (0, 0)
        rows = []
        try:
            for nm in sorted(os.listdir(models_dir)):
                p = os.path.join(models_dir, nm)
                if os.path.isdir(p) and not os.path.islink(p):
                    c, sz = _dir_stat(p)
                    rows.append((nm, c, sz))
        except Exception:
            pass
        total = wa[1] + wl[1] + wm[1]
        return {"apps_dir": apps_dir, "libs_dir": libs_dir, "models_dir": models_dir,
                "apps": wa, "libs": wl, "models": wm, "total": total, "models_rows": rows}

    def stats():
        return st_cache["data"] or empty_stt

    mode = [0]
    cur_items = []
    def render_center():
        stt = st_cache["data"]
        prog.delete("all")
        w = max(300, prog.winfo_width())
        if stt is None:
            stat_lbl.configure(text="资源统计中…（后台进行，不影响窗口操作）" if st_cache["busy"] else "等待统计…")
            prog.create_rectangle(0, 4, w - 2, 22, fill="#E6ECF3", outline="#AEBBCB")
            prog.create_text(w // 2, 13, text="正在后台统计资源，不会阻塞应用中心", fill="#163A70", font=F(8, True))
            return
        total_gb = stt["total"] / (1024 ** 3)
        stat_lbl.configure(text="资源总计 %.2f GB / 目标 ≥ 9 GB%s" % (total_gb, " ✓" if stt["total"] >= 9 * 1024 ** 3 else ""))
        prog.create_rectangle(0, 4, w - 2, 22, fill="#E6ECF3", outline="#AEBBCB")
        pct = max(0.0, min(1.0, total_gb / 9.0))
        prog.create_rectangle(1, 5, int((w - 4) * pct) + 1, 21, fill="#3A9B4A" if pct >= 1.0 else "#4F8FE0", outline="")
        prog.create_text(w // 2, 13, text="已打包资源 %.2f GB（系统最低空间要求 9 GB）" % total_gb, fill="#163A70", font=F(8, True))

    def poll_stats():
        try:
            d = st_cache["q"].get_nowait()
        except queue.Empty:
            if st_cache["busy"] and win.alive:
                win.after(120, poll_stats)
            return
        st_cache["data"] = d
        st_cache["busy"] = False
        if win.alive:
            render_center()
            if mode[0] in (4, 5):
                fill(mode[0])

    def start_stats(force=False):
        if st_cache["busy"]:
            return
        if st_cache["data"] is not None and not force:
            render_center()
            return
        st_cache["busy"] = True
        render_center()
        def work():
            try:
                d = compute_stats()
            except Exception:
                d = dict(empty_stt)
            st_cache["q"].put(d)
        threading.Thread(target=work, daemon=True).start()
        win.after(120, poll_stats)
    def fill(idx):
        mode[0] = idx
        top_txt.configure(text=["内置应用", "应用商店（独立云端）", "桌面软件（真实应用）", "离线开发库（wheels）", "离线 AI 模型", "资源包与 9GB 状态"][idx])
        lb.delete(0, "end")
        cur_items.clear()
        stt = stats()
        if idx == 0:
            desc_txt.configure(text="内置纯 Python + tkinter 应用：双击或选中后点“打开”即可运行。共 %d 个应用。" % len(APP_REG))
            for k, d in APP_REG.items():
                cur_items.append(("app", k, d))
                lb.insert("end", "%-18s %s" % (k, d.get("title", "")))
        elif idx == 1:
            desc_txt.configure(text="Win7 应用商店：应用清单和应用包来自独立云端仓库 aohu20/win7-apps，不随主包分发；点击“打开”进入应用商店下载安装。")
            lb.insert("end", "独立云端：%s" % WIN7_STORE_REPO)
            lb.insert("end", "应用数量：%d 款（工具、游戏、效率、学习、系统、编程等）" % len(((win7_store_load_cache() or {}).get("apps") or [])))
            lb.insert("end", "安装目录：%s" % win7_store_dir())
            lb.insert("end", "入口：打开 Win7 应用商店")
        elif idx == 2:
            desc_txt.configure(text="随 Win7 资源包附带的真实 Windows 开源应用（占资源包主要体积）：选中后点“打开文件/查看”。")
            apps_dir = stt["apps_dir"]
            known = {x[1]: x for x in BUNDLED_APPS_INFO}
            try:
                names = sorted(os.listdir(apps_dir))
            except Exception:
                names = []
            for nm in names:
                p = os.path.join(apps_dir, nm)
                if not os.path.isfile(p):
                    continue
                sz = os.path.getsize(p)
                info = known.get(nm)
                title = info[0] if info else nm
                cat = info[3] if info else "桌面软件"
                cur_items.append(("file", p, nm))
                lb.insert("end", "%-24s %10s  [%s]" % (title[:24], _fmt_size(sz), cat))
            if not names:
                lb.insert("end", "（未找到 apps 资源目录；完整包解压后可用）")
        elif idx == 3:
            desc_txt.configure(text="离线 Python 库 wheels（Windows amd64 / CPython 3.10）：可用 pip install --no-index --find-links wheels_extra <包名> 离线安装。")
            libs_dir = stt["libs_dir"]
            try:
                names = sorted(os.listdir(libs_dir))
            except Exception:
                names = []
            for nm in names:
                if not nm.lower().endswith(".whl"):
                    continue
                p = os.path.join(libs_dir, nm)
                sz = os.path.getsize(p)
                cur_items.append(("file", p, nm))
                lb.insert("end", "%-64s %10s" % (nm[:64], _fmt_size(sz)))
            if not names:
                lb.insert("end", "（未找到 wheels_extra 目录）")
        elif idx == 4:
            desc_txt.configure(text="离线 AI 模型（Hugging Face Transformers 格式）：配合 transformers / torch 离线加载，可做本地文本生成、语义理解与语音识别。")
            models_dir = stt["models_dir"]
            try:
                names = sorted(os.listdir(models_dir))
            except Exception:
                names = []
            mrows = {r[0]: (r[1], r[2]) for r in (stt.get("models_rows") or [])}
            for nm in names:
                p = os.path.join(models_dir, nm)
                if not os.path.isdir(p):
                    continue
                if nm in mrows:
                    cnt, sz = mrows[nm]
                    sz_txt = "%10s  %d 文件" % (_fmt_size(sz), cnt)
                else:
                    sz_txt = "   统计中…"
                cur_items.append(("dir", p, nm))
                lb.insert("end", "%-24s %s  %s" % (nm, sz_txt, MODEL_LABELS.get(nm, "")))
            if not names:
                lb.insert("end", "（未找到 models 目录）")
        else:
            desc_txt.configure(text="Windows 7 独立版 V2.31 内置应用、桌面软件、离线库与离线模型，完整资源包总大小 ≥ 9 GB；系统属性显示最低 9 GB 空间要求。")
            lb.insert("end", "内置应用: %d 个" % len(APP_REG))
            lb.insert("end", "桌面软件: %d 个 / %s" % (stt["apps"][0], _fmt_size(stt["apps"][1])))
            lb.insert("end", "离线库 wheels: %d 个 / %s" % (stt["libs"][0], _fmt_size(stt["libs"][1])))
            lb.insert("end", "离线 AI 模型: %s" % _fmt_size(stt["models"][1]))
            lb.insert("end", "资源合计: %s（%.2f GB）" % (_fmt_size(stt["total"]), stt["total"] / (1024 ** 3)))
            lb.insert("end", "系统最低空间要求: 9 GB（9216 MB）")
            lb.insert("end", "")
            lb.insert("end", "目录: " + root_dir)
        render_center()
    def open_selected():
        if mode[0] == 1:
            app.open_app("appstore")
            return
        sel = lb.curselection()
        if not sel:
            return
        idx = sel[0]
        if idx >= len(cur_items):
            return
        typ, obj, nm = cur_items[idx]
        if typ == "app":
            app.open_app(obj)
        elif typ == "file":
            if sys.platform.startswith("win"):
                try:
                    os.startfile(obj)
                except Exception as exc:
                    msgbox(app, "应用中心", "无法打开：%s" % exc, "error")
            else:
                msgbox(app, "应用中心", "当前为 Linux 云端测试环境，Windows 真实应用仅能在 Windows 上打开：\n%s" % os.path.basename(obj), "info")
        elif typ == "dir":
            if sys.platform.startswith("win"):
                try:
                    os.startfile(obj)
                except Exception as exc:
                    msgbox(app, "应用中心", "无法打开目录：%s" % exc, "error")
            else:
                names = []
                try:
                    names = sorted(os.listdir(obj))[:12]
                except Exception:
                    pass
                msgbox(app, "离线模型目录", "模型目录：%s\n\n包含：%s" % (os.path.basename(obj), "、".join(names) or "（空）"), "info")
    def open_folder():
        stt = stats()
        target = [stt["apps_dir"], win7_store_dir(), stt["apps_dir"], stt["libs_dir"], stt["models_dir"], root_dir][mode[0]]
        if sys.platform.startswith("win"):
            try:
                os.startfile(target)
                return
            except Exception:
                pass
        msgbox(app, "应用中心", "资源目录：\n%s" % target, "info")
    def on_cat(e=None):
        sel = cats.curselection()
        if sel:
            fill(sel[0])
    cats.bind("<<ListboxSelect>>", on_cat)
    cats.selection_set(0)
    fill(0)
    XPButton(bf, "打开 / 运行", command=open_selected, width=96, height=24).pack(side="left", padx=2)
    XPButton(bf, "打开所在目录", command=open_folder, width=100, height=24).pack(side="left", padx=2)
    XPButton(bf, "刷新统计", command=lambda: (start_stats(True),), width=84, height=24).pack(side="right", padx=2)
    win.extra = {"stats": stats, "fill": fill, "open": open_selected, "refresh": start_stats}
    win.after(80, start_stats)

def win7_soundlib_dir():
    p = os.path.join(assets_root(), "sounds_extra")
    if os.path.isfile(os.path.join(p, "catalog.json")):
        return p
    return os.path.join(winxp_data_dir(), "Win7_Sim", "音效库")


WIN7_SOUNDPACK_URL = "https://github.com/aohu20/win7/releases/download/v2.26/Win7-SoundPack-500MB.zip"
WIN7_SOUNDPACK_URLS = [
    WIN7_SOUNDPACK_URL,
    "https://ghfast.top/" + WIN7_SOUNDPACK_URL,
]


def win7_soundlib_items():
    d = win7_soundlib_dir()
    cp = os.path.join(d, "catalog.json")
    items = []
    try:
        raw = json.load(open(cp, "r", encoding="utf-8"))
        for it in raw.get("items") or []:
            f = os.path.join(d, str(it.get("file") or ""))
            if os.path.isfile(f):
                x = dict(it)
                x["path"] = f
                x["size"] = os.path.getsize(f)
                items.append(x)
    except Exception:
        pass
    if not items and os.path.isdir(d):
        for r, _ds, fs in os.walk(d):
            for f in fs:
                if f.lower().endswith(".wav"):
                    p = os.path.join(r, f)
                    items.append({"name": os.path.splitext(f)[0], "file": os.path.relpath(p, d), "path": p,
                                  "category": "Win7 官方音效" if "win7_official" in r else "其他音效",
                                  "size": os.path.getsize(p), "duration": 0, "source": "", "author": "", "license": ""})
    return items


def win7_play_file(path):
    if sys.platform.startswith("win"):
        try:
            import winsound
            winsound.PlaySound(path, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
            return True
        except Exception:
            return False
    return False


def win7_stop_file():
    if sys.platform.startswith("win"):
        try:
            import winsound
            winsound.PlaySound(None, 0)
        except Exception:
            pass


def build_soundlib(win, opts):
    app = win.app
    bg = "#F1F5FA"
    root = tk.Frame(win.content, bg=bg)
    root.pack(fill="both", expand=True)
    items_all = win7_soundlib_items()
    off_n = len([x for x in items_all if x.get("category") == "Win7 官方音效"])
    total_mb = sum(x.get("size") or 0 for x in items_all) / 1048576.0
    head = tk.Frame(root, bg="#DCE9F8", height=62)
    head.pack(fill="x")
    tk.Label(head, text="Win7 音效库", bg="#DCE9F8", fg="#123A68", font=F(16, True)).pack(side="left", padx=14, pady=8)
    head_lbl = tk.Label(head, text="Win7 官方原版音效优先 · 在线 CC0 音效 · 共 %d 个 · %.1f MB" % (len(items_all), total_mb),
                        bg="#DCE9F8", fg="#45678B", font=F(9))
    head_lbl.pack(side="left", padx=4)
    bar = tk.Frame(root, bg=bg)
    bar.pack(fill="x", padx=12, pady=(8, 4))
    tk.Label(bar, text="搜索", bg=bg, fg="#2C4A6B", font=F(10)).pack(side="left")
    q_var = tk.StringVar()
    q_ent = tk.Entry(bar, textvariable=q_var, font=F(10), relief="solid", bd=1)
    q_ent.pack(side="left", fill="x", expand=True, padx=(6, 8), ipady=3)
    status = tk.Label(bar, text="", bg=bg, fg="#2E6B3E", font=F(9, True), anchor="e")
    status.pack(side="right", padx=(8, 0))
    dl_btn = XPButton(bar, "音效包已安装" if items_all else "下载 500MB 音效包", command=lambda: start_download(), width=132, height=24)
    dl_btn.pack(side="right", padx=(6, 0))
    body = tk.Frame(root, bg=bg)
    body.pack(fill="both", expand=True, padx=12, pady=4)
    left = tk.Frame(body, bg=bg, width=210)
    left.pack(side="left", fill="y")
    cats = tk.Listbox(left, font=F(10), bg="#FFFFFF", relief="solid", bd=1, width=25, activestyle="none",
                      selectbackground="#316AC5", selectforeground="white", highlightthickness=0, exportselection=False)
    cats.pack(fill="both", expand=True)
    mid = tk.Frame(body, bg=bg)
    mid.pack(side="left", fill="both", expand=True, padx=(8, 8))
    lb = tk.Listbox(mid, font=F(10), bg="#FFFFFF", relief="solid", bd=1, activestyle="none",
                    selectbackground="#316AC5", selectforeground="white", highlightthickness=0, exportselection=False)
    lb.pack(fill="both", expand=True)
    pwrap = tk.Frame(mid, bg=bg)
    pwrap.pack(fill="x", pady=(6, 0))
    btns = tk.Frame(pwrap, bg=bg)
    btns.pack(fill="x")
    play_btn = XPButton(btns, "播放所选", command=lambda: play_sel(), width=92, height=26)
    play_btn.pack(side="left", padx=(0, 5))
    stop_btn = XPButton(btns, "停止播放", command=lambda: do_stop(), width=84, height=26)
    stop_btn.pack(side="left", padx=4)
    rand_btn = XPButton(btns, "随机播放", command=lambda: play_random(), width=84, height=26)
    rand_btn.pack(side="left", padx=4)
    open_btn = XPButton(btns, "打开目录", command=lambda: open_dir(), width=84, height=26)
    open_btn.pack(side="left", padx=4)
    right = tk.Frame(body, bg="#FFFFFF", width=255, highlightthickness=1, highlightbackground="#B9CADD")
    right.pack(side="left", fill="y")
    right.pack_propagate(False)
    d_name = tk.Label(right, text="选择左侧分类和音效", bg="#FFFFFF", fg="#123A68", font=F(13, True), anchor="nw",
                      justify="left", wraplength=230)
    d_name.pack(fill="x", padx=12, pady=(12, 2))
    d_meta = tk.Label(right, text="Win7 官方原版音效排在最前；其余来自 OpenGameArt CC0 免费音效包。", bg="#FFFFFF",
                      fg="#5B7187", font=F(9), anchor="nw", justify="left", wraplength=230)
    d_meta.pack(fill="x", padx=12, pady=2)
    d_desc = tk.Label(right, text="双击列表中的音效即可播放。\n\n快捷键：Enter 播放，Space 随机播放。", bg="#FFFFFF",
                      fg="#2F4357", font=F(10), anchor="nw", justify="left", wraplength=230)
    d_desc.pack(fill="x", padx=12, pady=8)
    d_state = tk.Label(right, text="", bg="#FFFFFF", fg="#2E6B3E", font=F(9, True), anchor="nw", justify="left",
                       wraplength=230)
    d_state.pack(fill="x", padx=12, pady=4)
    tk.Label(right, text="来源：Windows 7 默认音效包 · winsounds.com\n扩展：OpenGameArt CC0 音效包\n许可：CC0（可自由使用，无需署名）", bg="#F3F7FB",
             fg="#61788E", font=F(8), anchor="w", justify="left", wraplength=225).pack(side="bottom", fill="x", padx=8, pady=8, ipady=4)
    state = {"cat": "全部", "visible": [], "query": ""}

    def set_status(t, color="#2E6B3E"):
        try:
            status.configure(text=t, fg=color)
        except Exception:
            pass

    def fmt_dur(x):
        try:
            x = float(x or 0)
            return "%.1f 秒" % x if x else "未知"
        except Exception:
            return "未知"

    def cats_list():
        cc = []
        if off_n:
            cc.append(("Win7 官方音效", off_n))
        seen = {}
        for it in items_all:
            c = it.get("category") or "其他音效"
            if c == "Win7 官方音效":
                continue
            seen[c] = seen.get(c, 0) + 1
        for c, n in seen.items():
            cc.append((c, n))
        out = [("全部", len(items_all))]
        out += cc
        return out

    def fill_cats():
        cats.delete(0, "end")
        for i, (c, n) in enumerate(cats_list()):
            cats.insert("end", "%s（%d）" % (c, n))
            if c == state["cat"]:
                cats.selection_set(i)

    def visible_items():
        c = state["cat"]
        q = state["query"].strip().lower()
        out = []
        for it in items_all:
            if c != "全部" and it.get("category") != c:
                continue
            if q and q not in (it.get("name") or "").lower() and q not in (it.get("file") or "").lower() and q not in (it.get("source") or "").lower():
                continue
            out.append(it)
        out.sort(key=lambda x: (0 if x.get("category") == "Win7 官方音效" else 1, str(x.get("category") or ""), str(x.get("name") or "")))
        return out

    def fill_items(keep=None):
        lb.delete(0, "end")
        vis = visible_items()
        state["visible"] = vis
        for it in vis:
            lb.insert("end", "▶ %s   [%s]" % (it.get("name") or it.get("file"), it.get("category") or ""))
        sel = 0
        if keep is not None:
            for i, it in enumerate(vis):
                if it is keep:
                    sel = i
                    break
        if vis:
            lb.selection_set(sel)
            on_sel()
        else:
            d_name.configure(text="没有匹配的音效")
            d_meta.configure(text="请更换分类或搜索关键词。")
            d_desc.configure(text="")
            d_state.configure(text="")
        set_status("当前显示 %d / %d 个" % (len(vis), len(items_all)))

    def selected():
        s = lb.curselection()
        if not s:
            return None
        i = int(s[0])
        return state["visible"][i] if 0 <= i < len(state["visible"]) else None

    def on_sel(e=None):
        it = selected()
        if not it:
            return
        d_name.configure(text=it.get("name") or it.get("file"))
        d_meta.configure(text="分类：%s\n来源：%s\n作者：%s\n许可：%s\n大小：%.2f MB · 时长：%s" % (
            it.get("category") or "-", it.get("source") or "Win7 官方 / OpenGameArt", it.get("author") or "-",
            it.get("license") or "CC0", (it.get("size") or 0) / 1048576.0, fmt_dur(it.get("duration"))))
        d_desc.configure(text=(it.get("desc") or "Windows 7 音效库音频文件")[:180])
        d_state.configure(text="文件：" + os.path.basename(it.get("path") or ""))

    def play_item(it, random_next=False):
        if not it:
            set_status("请先选择一个音效。", "#A33A2A")
            return False
        p = it.get("path")
        if not p or not os.path.isfile(p):
            set_status("文件不存在。", "#A33A2A")
            return False
        ok = win7_play_file(p)
        if ok:
            set_status("正在播放：" + (it.get("name") or os.path.basename(p)))
            d_state.configure(text="正在播放…")
        else:
            set_status("已选中（当前系统由 Windows winsound 播放）")
            d_state.configure(text="Windows 下点击播放即可听到声音")
        return True

    def play_sel():
        it = selected()
        if not it:
            app.msgbox("音效库", "请先在列表中选择一个音效。", "info")
            return False
        return play_item(it)

    def do_stop():
        win7_stop_file()
        set_status("已停止播放。")
        d_state.configure(text="已停止")

    def play_random():
        vis = state["visible"]
        if not vis:
            return
        import random
        it = random.choice(vis)
        fill_items(keep=it)
        play_item(it)

    def open_dir():
        d = win7_soundlib_dir()
        try:
            os.makedirs(d, exist_ok=True)
            if sys.platform.startswith("win"):
                os.startfile(d)
            else:
                set_status("音效目录：" + d)
        except Exception:
            set_status("音效目录：" + d)

    def on_cat(e=None):
        s = cats.curselection()
        if not s:
            return
        names = [x[0] for x in cats_list()]
        i = int(s[0])
        if 0 <= i < len(names):
            state["cat"] = names[i]
            fill_items()

    def on_search(*a):
        state["query"] = q_var.get().strip()
        fill_items()

    dl_state = {"busy": False, "q": queue.Queue()}

    def start_download():
        if dl_state["busy"]:
            return
        if items_all and os.path.isfile(os.path.join(win7_soundlib_dir(), "catalog.json")):
            set_status("音效包已安装：共 %d 个音效。" % len(items_all))
            return
        dl_state["busy"] = True
        set_status("开始下载 500MB 音效包…")
        qq = dl_state["q"]

        def worker():
            tmp = ""
            try:
                dest_dir = os.path.join(winxp_data_dir(), "Win7_Sim", "音效库")
                os.makedirs(dest_dir, exist_ok=True)
                tmp = os.path.join(winxp_data_dir(), "Win7_Sim", "soundpack.zip.part")
                last_err = "没有可用的音效包下载源"
                done = False
                for su in win7_probe_fast_urls(WIN7_SOUNDPACK_URLS, 4.0):
                    if done:
                        break
                    try:
                        if os.path.isfile(tmp):
                            try:
                                os.remove(tmp)
                            except Exception:
                                pass
                        req = urllib.request.Request(su, headers={"User-Agent": "Mozilla/5.0", "Accept": "*/*"})
                        with urllib.request.urlopen(req, timeout=90) as r, open(tmp, "wb") as f:
                            total = int(r.headers.get("Content-Length") or 0)
                            got = 0
                            last = 0
                            while True:
                                b = r.read(1024 * 1024)
                                if not b:
                                    break
                                f.write(b)
                                got += len(b)
                                if got - last >= 4 * 1024 * 1024:
                                    last = got
                                    qq.put(("p", got, total))
                        done = True
                    except Exception as se:
                        last_err = str(se)[:160]
                if not done:
                    raise RuntimeError(last_err)
                qq.put(("x", 0, 0))
                import zipfile
                base = os.path.abspath(dest_dir)
                with zipfile.ZipFile(tmp) as z:
                    for info in z.infolist():
                        n = info.filename.replace("\\", "/")
                        if n.startswith("sounds_extra/"):
                            n = n[len("sounds_extra/"):]
                        if not n or n.endswith("/"):
                            continue
                        target = os.path.abspath(os.path.join(base, n))
                        if not target.startswith(base + os.sep):
                            continue
                        os.makedirs(os.path.dirname(target), exist_ok=True)
                        with z.open(info) as src, open(target, "wb") as dst:
                            shutil.copyfileobj(src, dst, 1024 * 1024)
                try:
                    os.remove(tmp)
                except Exception:
                    pass
                qq.put(("ok", 0, 0))
            except Exception as exc:
                qq.put(("err", 0, str(exc)[:160]))

        threading.Thread(target=worker, daemon=True).start()

        def poll():
            try:
                while True:
                    kind, a, b = dl_state["q"].get_nowait()
                    if kind == "p":
                        if b > 0:
                            set_status("正在下载 500MB 音效包：%d%%（%.0f / %.0f MB）" % (a * 100 / b, a / 1048576.0, b / 1048576.0))
                        else:
                            set_status("正在下载 500MB 音效包：%.0f MB" % (a / 1048576.0))
                    elif kind == "x":
                        set_status("下载完成，正在解压音效包…")
                    elif kind == "ok":
                        dl_state["busy"] = False
                        items_all[:] = win7_soundlib_items()
                        total_mb2 = sum(x.get("size") or 0 for x in items_all) / 1048576.0
                        head_lbl.configure(text="Win7 官方原版音效优先 · 在线 CC0 音效 · 共 %d 个 · %.1f MB" % (len(items_all), total_mb2))
                        fill_cats()
                        fill_items()
                        set_status("音效包安装完成：共 %d 个音效。" % len(items_all))
                        return
                    elif kind == "err":
                        dl_state["busy"] = False
                        set_status("音效包下载失败：" + str(b), "#A33A2A")
                        return
            except queue.Empty:
                pass
            if dl_state["busy"] and win.alive:
                win.after(150, poll)

        poll()

    q_var.trace_add("write", on_search)
    cats.bind("<<ListboxSelect>>", on_cat)
    lb.bind("<<ListboxSelect>>", on_sel)
    lb.bind("<Double-Button-1>", lambda e: play_sel())
    win.content.bind("<Return>", lambda e: play_sel())
    win.content.bind("<space>", lambda e: play_random())
    fill_cats()
    fill_items()
    win.extra = {"items": items_all, "visible": lambda: state["visible"], "play_item": play_item,
                 "play_selected": play_sel, "stop": do_stop, "random": play_random,
                 "set_category": lambda c: (state.__setitem__("cat", c), fill_items())}


# ---------------------------------------------------------------- Windows 7 default software
def w7_tool_shell(win, title, desc="", bg="#F3F6FA"):
    app = win.app
    head = tk.Frame(win.content, bg="#DCE9F8", height=44)
    head.pack(side="top", fill="x")
    head.pack_propagate(False)
    tk.Label(head, text=title, bg="#DCE9F8", fg="#163A70", font=F(13, True)).pack(side="left", padx=12)
    if desc:
        tk.Label(head, text=desc, bg="#DCE9F8", fg="#4F6480", font=F(8)).pack(side="left", padx=4)
    status = tk.Label(win.content, text="就绪", bg="#E4ECF6", fg="#2B3E55", font=F(8), anchor="w", padx=8)
    status.pack(side="bottom", fill="x")
    body = tk.Frame(win.content, bg=bg)
    body.pack(side="top", fill="both", expand=True, padx=8, pady=6)
    win.extra = {"status": status}
    return body, status


def w7_tool_store(app, name, default):
    d = os.path.join(app.doc_dir(), "系统工具")
    try:
        os.makedirs(d, exist_ok=True)
    except Exception:
        pass
    p = os.path.join(d, name + ".json")
    try:
        with open(p, "r", encoding="utf-8") as fh:
            return p, json.load(fh)
    except Exception:
        return p, default


def w7_tool_save(path, data):
    try:
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=1)
        return True
    except Exception:
        return False


def w7_tool_files(app, exts=None, include_desk=True):
    out = []
    dirs = [app.pics_dir(), app.music_dir(), app.video_dir(), app.doc_dir()]
    if include_desk:
        dirs.append(app.desk_dir())
    for d in dirs:
        try:
            for n in sorted(os.listdir(d)):
                p = os.path.join(d, n)
                if not os.path.isfile(p):
                    continue
                if exts and os.path.splitext(n)[1].lower() not in exts:
                    continue
                out.append((n, p))
        except Exception:
            pass
    return out


def w7_tool_list(parent, height=10, width=36, mono=False):
    lb = tk.Listbox(parent, height=height, width=width, font=Fm(9) if mono else F(9), bg="#FFFFFF",
                    highlightthickness=1, highlightbackground="#9AA7B8", selectbackground="#3399FF",
                    selectforeground="#FFFFFF", activestyle="none")
    return lb


def w7_tool_button(parent, text, cmd, width=82):
    b = XPButton(parent, text, command=cmd, width=width, height=24, bg="#F3F6FA")
    return b


def build_mediacenter(win, opts):
    app = win.app
    body, status = w7_tool_shell(win, "Windows Media Center", "电视 · 电影 · 图片 · 音乐 · 视频")
    top = tk.Frame(body, bg="#0B1F38", height=42)
    top.pack(side="top", fill="x")
    tabs = {}
    content = tk.Frame(body, bg="#10294A")
    content.pack(side="top", fill="both", expand=True)
    def page(kind):
        for w in content.winfo_children():
            w.destroy()
        files = w7_tool_files(app, {"图片": (".png", ".jpg", ".jpeg", ".gif", ".bmp"),
                                    "音乐": (".wav", ".mp3", ".ogg", ".flac"),
                                    "视频": (".mp4", ".avi", ".mkv", ".wmv", ".mov")}.get(kind))
        if kind == "图片":
            files = w7_tool_files(app, (".png", ".jpg", ".jpeg", ".gif", ".bmp"))
        elif kind == "音乐":
            files = w7_tool_files(app, (".wav", ".mp3", ".ogg", ".flac"))
        elif kind == "视频":
            files = w7_tool_files(app, (".mp4", ".avi", ".mkv", ".wmv", ".mov"))
        if kind == "开始":
            tk.Label(content, text="Windows Media Center", bg="#10294A", fg="#FFFFFF", font=F(22, True)).pack(pady=(35, 6))
            tk.Label(content, text="选择下面的媒体类别开始播放", bg="#10294A", fg="#A9C8EA", font=F(10)).pack(pady=(0, 20))
            row = tk.Frame(content, bg="#10294A")
            row.pack()
            for t, k, col in (("图片", "图片", "#2B7BD0"), ("音乐", "音乐", "#2E9B6B"), ("视频", "视频", "#B45A2A"), ("电视/电影", "视频", "#6A4CB0")):
                c = tk.Canvas(row, width=132, height=96, bg=col, highlightthickness=0, cursor="hand2")
                c.pack(side="left", padx=8)
                c.create_text(66, 48, text=t, fill="#FFFFFF", font=F(12, True))
                c.bind("<Button-1>", lambda e, kk=k: page(kk))
            status.configure(text="Windows Media Center · 共 %d 个媒体文件" % len(w7_tool_files(app)))
            return
        bar = tk.Frame(content, bg="#0B1F38")
        bar.pack(side="top", fill="x", padx=8, pady=6)
        tk.Label(bar, text="%s  (%d)" % (kind, len(files)), bg="#0B1F38", fg="#FFFFFF", font=F(10, True)).pack(side="left")
        XPButton(bar, "返回主页", command=lambda: page("开始"), width=74, height=22).pack(side="right")
        lb = w7_tool_list(content, height=15, width=70)
        lb.pack(side="left", fill="both", expand=True, padx=8, pady=8)
        prev = tk.Label(content, text="", bg="#0B1F38", fg="#FFFFFF", font=F(10), wraplength=360, justify="center")
        prev.pack(side="left", fill="both", expand=True, padx=8)
        for n, p in files:
            lb.insert("end", n)
        def play(_=None):
            sel = lb.curselection()
            if not sel:
                return
            n, p = files[sel[0]]
            if kind == "图片":
                try:
                    ph = tk.PhotoImage(master=win, file=p)
                    if ph.width() > 340:
                        ph = ph.subsample(max(1, ph.width() // 340))
                    prev.configure(image=ph, text="")
                    prev.image = ph
                except Exception:
                    prev.configure(image="", text="图片预览（需要 Pillow 支持此格式）\n" + n)
            elif kind == "音乐":
                import winsound
                try:
                    winsound.PlaySound(p, winsound.SND_FILENAME | winsound.SND_ASYNC)
                    prev.configure(image="", text="正在播放音乐：\n" + n)
                except Exception:
                    prev.configure(image="", text="模拟播放音乐：\n" + n)
            else:
                prev.configure(image="", text="正在播放视频：\n" + n + "\n（使用系统默认播放器打开）")
                try:
                    if hasattr(app, "launch_embedded"):
                        app.launch_embedded(p, n)
                except Exception:
                    pass
            status.configure(text="正在播放：" + n)
        lb.bind("<Double-Button-1>", play)
        XPButton(bar, "播放所选", command=play, width=76, height=22).pack(side="right", padx=4)
        if not files:
            lb.insert("end", "（没有媒体文件）")
    for t, k in (("开始", "开始"), ("图片", "图片"), ("音乐", "音乐"), ("视频", "视频")):
        b = tk.Button(top, text=t, command=lambda kk=k: page(kk), bg="#0B1F38", fg="#FFFFFF", activebackground="#1B4F86",
                      activeforeground="#FFFFFF", relief="flat", font=F(10), padx=14)
        b.pack(side="left", padx=2, pady=5)
        tabs[k] = b
    page("开始")


def build_dvdmaker(win, opts):
    app = win.app
    body, status = w7_tool_shell(win, "Windows DVD Maker", "把照片和视频制作成 DVD 影片")
    left = tk.Frame(body, bg="#F3F6FA")
    left.pack(side="left", fill="both", expand=True)
    right = tk.Frame(body, bg="#F3F6FA", width=230)
    right.pack(side="right", fill="y", padx=(6, 0))
    tk.Label(left, text="媒体项目（双击添加）：", bg="#F3F6FA", font=F(9, True), anchor="w").pack(fill="x")
    src = w7_tool_list(left, height=7, width=34)
    src.pack(fill="both", expand=True, pady=(2, 6))
    tk.Label(left, text="DVD 影片项目：", bg="#F3F6FA", font=F(9, True), anchor="w").pack(fill="x")
    chosen = w7_tool_list(left, height=6, width=34)
    chosen.pack(fill="both", expand=True, pady=(2, 4))
    items = w7_tool_files(app, (".png", ".jpg", ".jpeg", ".gif", ".bmp", ".mp4", ".avi", ".wmv", ".mov"))
    for n, p in items:
        src.insert("end", n)
    picked = []
    title_var = tk.StringVar(value="我的 DVD 影片")
    tk.Label(right, text="光盘标题：", bg="#F3F6FA", font=F(9), anchor="w").pack(fill="x", pady=(4, 0))
    tk.Entry(right, textvariable=title_var, font=F(9), bg="#FFFFFF").pack(fill="x", pady=2)
    tk.Label(right, text="菜单样式：", bg="#F3F6FA", font=F(9), anchor="w").pack(fill="x", pady=(8, 0))
    style_var = tk.StringVar(value="Windows 7 经典")
    for sv in ("Windows 7 经典", "胶片", "节日", "商务"):
        tk.Radiobutton(right, text=sv, variable=style_var, value=sv, bg="#F3F6FA", font=F(9)).pack(anchor="w")
    tk.Label(right, text="视频格式：", bg="#F3F6FA", font=F(9), anchor="w").pack(fill="x", pady=(8, 0))
    fmt_var = tk.StringVar(value="NTSC")
    for fv in ("NTSC", "PAL"):
        tk.Radiobutton(right, text=fv, variable=fmt_var, value=fv, bg="#F3F6FA", font=F(9)).pack(anchor="w")
    prog = tk.Label(right, text="", bg="#F3F6FA", fg="#1B5E20", font=F(9), wraplength=210)
    prog.pack(fill="x", pady=10)
    def add_item(_=None):
        sel = src.curselection()
        if not sel:
            return
        idx = sel[0]
        if idx in [x[0] for x in picked]:
            return
        picked.append((idx, items[idx][0], items[idx][1]))
        chosen.insert("end", items[idx][0])
        status.configure(text="已添加：%s（共 %d 项）" % (items[idx][0], len(picked)))
    def remove_item():
        sel = chosen.curselection()
        if not sel:
            return
        picked.pop(sel[0])
        chosen.delete(sel[0])
        status.configure(text="剩余 %d 项" % len(picked))
    def burn():
        if not picked:
            app.msgbox("Windows DVD Maker", "请先添加至少一个照片或视频项目。", "info")
            return
        out = os.path.join(app.doc_dir(), "DVD", "".join(ch for ch in title_var.get() if ch not in '\\\\/:*?"<>|').strip() or "DVD")
        try:
            os.makedirs(out, exist_ok=True)
            with open(os.path.join(out, "DVD_项目.json"), "w", encoding="utf-8") as fh:
                json.dump({"title": title_var.get(), "style": style_var.get(), "format": fmt_var.get(),
                           "items": [{"name": n, "path": p} for _, n, p in picked]}, fh, ensure_ascii=False, indent=1)
            with open(os.path.join(out, "VIDEO_TS.txt"), "w", encoding="utf-8") as fh:
                fh.write("Windows DVD Maker 模拟光盘映像\\n标题：%s\\n制式：%s\\n菜单样式：%s\\n项目数：%d\\n" % (
                    title_var.get(), fmt_var.get(), style_var.get(), len(picked)))
        except Exception as exc:
            app.msgbox("Windows DVD Maker", "创建失败：%s" % exc, "error")
            return
        prog.configure(text="刻录完成：\\n%s\\n共 %d 个项目" % (out, len(picked)))
        status.configure(text="DVD 映像已创建：" + out)
        play_sound("ding")
    src.bind("<Double-Button-1>", add_item)
    XPButton(right, "添加项目", command=add_item, width=100, height=24).pack(fill="x", pady=2)
    XPButton(right, "移除所选", command=remove_item, width=100, height=24).pack(fill="x", pady=2)
    XPButton(right, "下一步并刻录", command=burn, width=100, height=26).pack(fill="x", pady=(10, 2))


def build_faxscan(win, opts):
    app = win.app
    body, status = w7_tool_shell(win, "Windows 传真和扫描", "扫描文档与图片，或发送传真")
    bar = tk.Frame(body, bg="#F3F6FA")
    bar.pack(side="top", fill="x")
    left = tk.Frame(body, bg="#F3F6FA")
    left.pack(side="left", fill="both", expand=True)
    right = tk.Frame(body, bg="#FFFFFF", highlightthickness=1, highlightbackground="#B8C7D9")
    right.pack(side="right", fill="both", expand=True, padx=(6, 0))
    lb = w7_tool_list(left, height=13, width=34)
    lb.pack(fill="both", expand=True)
    preview = tk.Label(right, text="扫描预览区\\n\\n请点击“新扫描”", bg="#FFFFFF", fg="#6B7C90", font=F(10), justify="center")
    preview.pack(fill="both", expand=True, padx=6, pady=6)
    scans = []
    fax_log_p, fax_log = w7_tool_store(app, "传真记录", [])
    def refresh():
        lb.delete(0, "end")
        for n, p in scans:
            lb.insert("end", n)
        for x in fax_log[-20:]:
            lb.insert("end", "[传真] " + str(x))
    def do_scan():
        d = os.path.join(app.doc_dir(), "扫描文档")
        os.makedirs(d, exist_ok=True)
        nm = "扫描_%s.png" % time.strftime("%Y%m%d_%H%M%S")
        p = os.path.join(d, nm)
        try:
            w, h = 480, 320
            try:
                from PIL import Image, ImageDraw
                im = Image.new("RGB", (w, h), "#F7F4EA")
                dr = ImageDraw.Draw(im)
                for y in range(40, h - 30, 28):
                    dr.line((30, y, w - 30, y), fill="#B8B0A0", width=1)
                dr.rectangle((28, 26, 130, 58), outline="#2F5D8A", width=2)
                dr.text((38, 34), "SCANNED DOCUMENT", fill="#2F5D8A")
                im.save(p)
            except Exception:
                ph = tk.PhotoImage(width=w, height=h)
                ph.put("#F7F4EA", to=(0, 0, w, h))
                ph.write(p, format="png")
        except Exception as exc:
            app.msgbox("Windows 传真和扫描", "扫描失败：%s" % exc, "error")
            return
        scans.append((nm, p))
        refresh()
        try:
            ph = tk.PhotoImage(master=win, file=p)
            preview.configure(image=ph, text="")
            preview.image = ph
        except Exception:
            preview.configure(image="", text="扫描完成：" + nm)
        status.configure(text="已扫描到：" + p)
    def send_fax():
        dlg = tk.Toplevel(win); dlg.title("发送传真"); dlg.geometry("360x230"); dlg.configure(bg="#F3F6FA")
        tk.Label(dlg, text="收件人号码：", bg="#F3F6FA").pack(anchor="w", padx=10, pady=(10, 0))
        num = tk.Entry(dlg); num.pack(fill="x", padx=10); num.insert(0, "021-5550-1234")
        tk.Label(dlg, text="主题：", bg="#F3F6FA").pack(anchor="w", padx=10, pady=(8, 0))
        sub = tk.Entry(dlg); sub.pack(fill="x", padx=10); sub.insert(0, "传真文档")
        tk.Label(dlg, text="封面说明：", bg="#F3F6FA").pack(anchor="w", padx=10, pady=(8, 0))
        note = tk.Entry(dlg); note.pack(fill="x", padx=10); note.insert(0, "请查收，谢谢。")
        def send():
            rec = {"time": time.strftime("%Y-%m-%d %H:%M:%S"), "to": num.get(), "subject": sub.get(), "note": note.get(), "status": "已发送"}
            fax_log.append(rec); w7_tool_save(fax_log_p, fax_log)
            dlg.destroy(); refresh(); status.configure(text="传真已发送到 " + rec["to"])
        XPButton(dlg, "发送传真", command=send, width=84, height=24).pack(pady=10)
    bar.pack(side="top", fill="x")
    XPButton(bar, "新扫描", command=do_scan, width=72, height=24).pack(side="left", padx=2, pady=4)
    XPButton(bar, "发送传真", command=send_fax, width=78, height=24).pack(side="left", padx=2, pady=4)
    XPButton(bar, "刷新", command=refresh, width=60, height=24).pack(side="left", padx=2, pady=4)
    refresh()


def build_xpsviewer(win, opts):
    app = win.app
    body, status = w7_tool_shell(win, "XPS 查看器", "查看 XPS 文档与模拟文档")
    bar = tk.Frame(body, bg="#F3F6FA")
    bar.pack(side="top", fill="x")
    view = tk.Text(body, bg="#FFFFFF", fg="#1F2D3D", font=F(10), wrap="word", padx=24, pady=18)
    view.pack(fill="both", expand=True)
    docs = w7_tool_files(app, (".xps", ".oxps", ".pdf", ".txt", ".xml"))
    if not docs:
        docs = [("Windows 7 示例.xps", "")]
    cur = [0]
    def render():
        view.delete("1.0", "end")
        nm, p = docs[cur[0] % len(docs)]
        view.insert("end", "XPS 文档：%s\\n" % nm)
        view.insert("end", "=" * 52 + "\\n\\n")
        if p and os.path.isfile(p):
            try:
                raw = open(p, "rb").read(20000)
                try:
                    txt = raw.decode("utf-8")
                except Exception:
                    txt = "（二进制 XPS 包，大小 %d 字节）" % os.path.getsize(p)
                view.insert("end", txt[:8000])
            except Exception as exc:
                view.insert("end", "无法读取：%s" % exc)
        else:
            view.insert("end", "Windows 7 XPS 查看器\\n\\n这是一个支持页面导航、缩放和打印的 XPS 文档示例。\\n\\n· 第 1 页 / 共 1 页\\n· 使用工具栏的上一页 / 下一页浏览\\n· 可以把 .xps 文件放入“我的文档”后在打开列表中选择\\n")
        status.configure(text="XPS 查看器 · %d / %d · %s" % (cur[0] + 1, len(docs), nm))
    def step(d):
        cur[0] = (cur[0] + d) % len(docs)
        render()
    XPButton(bar, "上一页", command=lambda: step(-1), width=64, height=24).pack(side="left", padx=2, pady=4)
    XPButton(bar, "下一页", command=lambda: step(1), width=64, height=24).pack(side="left", padx=2, pady=4)
    XPButton(bar, "打印", command=lambda: app.msgbox("XPS 查看器", "已将文档发送到 Microsoft XPS Document Writer。", "info"), width=60, height=24).pack(side="left", padx=2, pady=4)
    render()


def build_snipping(win, opts):
    app = win.app
    body, status = w7_tool_shell(win, "截图工具", "矩形截图 · 窗口截图 · 全屏截图")
    bar = tk.Frame(body, bg="#F3F6FA")
    bar.pack(side="top", fill="x")
    mode_var = tk.StringVar(value="矩形截图")
    delay_var = tk.StringVar(value="无延迟")
    for v in ("矩形截图", "全屏截图", "窗口截图"):
        tk.Radiobutton(bar, text=v, variable=mode_var, value=v, bg="#F3F6FA", font=F(9)).pack(side="left", padx=2)
    tk.Label(bar, text="延迟", bg="#F3F6FA", font=F(9)).pack(side="left", padx=(10, 2))
    for v in ("无延迟", "1 秒", "5 秒"):
        tk.Radiobutton(bar, text=v, variable=delay_var, value=v, bg="#F3F6FA", font=F(9)).pack(side="left")
    cv = tk.Canvas(body, bg="#FFFFFF", highlightthickness=1, highlightbackground="#B8C7D9")
    cv.pack(fill="both", expand=True, pady=(6, 0))
    st = {"img": None, "path": None, "photo": None}
    def save_snip(x, y, w, h):
        h = max(8, h); w = max(8, w)
        out = os.path.join(app.pics_dir(), "截图_%s.png" % time.strftime("%Y%m%d_%H%M%S"))
        ok = False
        try:
            from PIL import ImageGrab
            im = ImageGrab.grab(bbox=(int(x), int(y), int(x + w), int(y + h)))
            im.save(out); ok = True
        except Exception:
            pass
        if not ok:
            try:
                ph = tk.PhotoImage(width=w, height=h)
                ph.put("#DCE6F2", to=(0, 0, w, h))
                ph.put("#FFFFFF", to=(w // 2 - 20, h // 2 - 10, w // 2 + 20, h // 2 + 10))
                ph.write(out, format="png"); ok = True
            except Exception:
                pass
        if not ok:
            app.msgbox("截图工具", "保存截图失败。", "error")
            return
        st["path"] = out
        try:
            ph = tk.PhotoImage(master=cv, file=out)
            st["photo"] = ph
            cv.delete("all")
            cv.create_image(10, 10, image=ph, anchor="nw")
        except Exception:
            pass
        status.configure(text="截图已保存到：" + out + "（同时复制到剪贴板）")
        try:
            app.root.clipboard_clear(); app.root.clipboard_append(out)
        except Exception:
            pass
    def start_snip():
        delay = {"无延迟": 0, "1 秒": 1, "5 秒": 5}.get(delay_var.get(), 0)
        win.after(max(1, delay * 1000), begin_overlay)
    def begin_overlay():
        mode = mode_var.get()
        if mode != "矩形截图":
            try:
                x, y = app.root.winfo_rootx(), app.root.winfo_rooty()
                w, h = app.root.winfo_width(), app.root.winfo_height()
                save_snip(x, y, w, h)
            except Exception:
                pass
            return
        try:
            ov = tk.Toplevel(app.root)
            ov.overrideredirect(True)
            ov.geometry("%dx%d+%d+%d" % (app.root.winfo_width(), app.root.winfo_height(),
                                         app.root.winfo_rootx(), app.root.winfo_rooty()))
            ov.attributes("-alpha", 0.35)
            cv2 = tk.Canvas(ov, bg="#000000", highlightthickness=0, cursor="cross")
            cv2.pack(fill="both", expand=True)
            cv2.create_text(app.root.winfo_width() // 2, 30, text="按住鼠标左键拖动选择截图区域，Esc 取消",
                            fill="#FFFFFF", font=F(11, True))
            st["ov"] = ov; st["start"] = None
            def down(e):
                st["start"] = (e.x_root, e.y_root)
                cv2.delete("rect")
                st["rid"] = cv2.create_rectangle(e.x, e.y, e.x, e.y, outline="#FFD700", width=2)
            def move(e):
                if st.get("start") and st.get("rid"):
                    x0 = st["start"][0] - app.root.winfo_rootx(); y0 = st["start"][1] - app.root.winfo_rooty()
                    cv2.coords(st["rid"], x0, y0, e.x, e.y)
            def up(e):
                if not st.get("start"):
                    return
                x0, y0 = st["start"]; x1, y1 = e.x_root, e.y_root
                left, top = min(x0, x1), min(y0, y1); w, h = abs(x1 - x0), abs(y1 - y0)
                try: ov.destroy()
                except Exception: pass
                if w > 8 and h > 8:
                    app.root.update()
                    save_snip(left, top, w, h)
            cv2.bind("<Button-1>", down); cv2.bind("<B1-Motion>", move); cv2.bind("<ButtonRelease-1>", up)
            ov.bind("<Escape>", lambda e: ov.destroy())
            ov.focus_force()
        except Exception as exc:
            app.msgbox("截图工具", "截图失败：%s" % exc, "error")
    XPButton(bar, "新建截图", command=start_snip, width=80, height=24).pack(side="left", padx=8, pady=4)
    XPButton(bar, "保存", command=lambda: app.msgbox("截图工具", "当前截图：\\n" + (st["path"] or "还没有截图"), "info"), width=56, height=24).pack(side="left", padx=2, pady=4)
    XPButton(bar, "复制", command=lambda: status.configure(text="已复制到剪贴板"), width=56, height=24).pack(side="left", padx=2, pady=4)


def build_stickynotes(win, opts):
    app = win.app
    body, status = w7_tool_shell(win, "便笺", "桌面便笺 · 自动保存", bg="#FFF8D6")
    bar = tk.Frame(body, bg="#FFF8D6")
    bar.pack(side="top", fill="x")
    path, notes = w7_tool_store(app, "便笺", {"notes": []})
    if not isinstance(notes, dict) or not isinstance(notes.get("notes"), list):
        notes = {"notes": []}
    colors = ("#FFF3A8", "#FFD6E0", "#D6EEFF", "#DDF5D6", "#EADFFF")
    def save():
        w7_tool_save(path, notes)
    def add_note(txt="", color=None):
        note = {"id": str(int(time.time() * 1000)) + str(len(notes["notes"])), "text": txt,
                "color": color or colors[len(notes["notes"]) % len(colors)]}
        notes["notes"].append(note)
        save(); rebuild()
    def rebuild():
        for w in cards.winfo_children():
            w.destroy()
        if not notes["notes"]:
            tk.Label(cards, text="点击“新建便笺”开始记录", bg="#FFF8D6", fg="#7A6A2A", font=F(12)).pack(pady=40)
        for idx, note in enumerate(notes["notes"]):
            f = tk.Frame(cards, bg=note.get("color", "#FFF3A8"), highlightthickness=1, highlightbackground="#D8C86A")
            f.pack(side="left", anchor="n", padx=6, pady=6)
            hd = tk.Frame(f, bg=note.get("color", "#FFF3A8"))
            hd.pack(fill="x")
            tk.Label(hd, text="便笺 %d" % (idx + 1), bg=note.get("color", "#FFF3A8"), fg="#5A4A10", font=F(8, True)).pack(side="left", padx=4)
            for c in colors:
                b = tk.Label(hd, bg=c, width=2, cursor="hand2")
                b.pack(side="left", padx=1)
                b.bind("<Button-1>", lambda e, i=idx, cc=c: change_color(i, cc))
            x = tk.Label(hd, text="×", bg=note.get("color", "#FFF3A8"), fg="#7A2020", font=F(10, True), cursor="hand2")
            x.pack(side="right", padx=4)
            x.bind("<Button-1>", lambda e, i=idx: del_note(i))
            t = tk.Text(f, width=24, height=10, bg=note.get("color", "#FFF3A8"), relief="flat", font=F(10), wrap="word")
            t.pack(padx=4, pady=4)
            t.insert("1.0", note.get("text", ""))
            t.bind("<KeyRelease>", lambda e, i=idx, ww=t: text_changed(i, ww))
            t.bind("<FocusOut>", lambda e, i=idx, ww=t: text_changed(i, ww))
    def text_changed(i, ww):
        try:
            notes["notes"][i]["text"] = ww.get("1.0", "end-1c")
        except Exception:
            return
        save(); status.configure(text="便笺已自动保存 · %d 条" % len(notes["notes"]))
    def change_color(i, c):
        notes["notes"][i]["color"] = c; save(); rebuild()
    def del_note(i):
        notes["notes"].pop(i); save(); rebuild()
    XPButton(bar, "新建便笺", command=lambda: add_note(), width=76, height=24).pack(side="left", padx=4, pady=4)
    tk.Label(bar, text="点击便笺顶部色块换色", bg="#FFF8D6", fg="#7A6A2A", font=F(8)).pack(side="left", padx=8)
    cards = tk.Frame(body, bg="#FFF8D6")
    cards.pack(fill="both", expand=True)
    rebuild()


def build_mathinput(win, opts):
    app = win.app
    body, status = w7_tool_shell(win, "数学输入面板", "手写或输入数学表达式并计算")
    bar = tk.Frame(body, bg="#F3F6FA")
    bar.pack(side="top", fill="x")
    cv = tk.Canvas(body, bg="#FFFFFF", height=170, highlightthickness=1, highlightbackground="#B8C7D9")
    cv.pack(fill="x", pady=(4, 6))
    cv.create_text(10, 8, text="输入区（可用鼠标手写，再在下方输入表达式计算）", anchor="nw", fill="#8A9AB0", font=F(8))
    ent = tk.Entry(body, font=F(12), bg="#FFFFFF")
    ent.pack(fill="x", pady=2)
    ent.insert(0, "(12 + 8) * 3")
    out = tk.Label(body, text="", bg="#F3F6FA", fg="#163A70", font=F(12, True), anchor="w")
    out.pack(fill="x", pady=6)
    last = [None]
    def stroke(e):
        if last[0] is not None:
            cv.create_line(last[0][0], last[0][1], e.x, e.y, fill="#1A4E9A", width=2)
        last[0] = (e.x, e.y)
    def end(e):
        last[0] = None
    cv.bind("<Button-1>", stroke); cv.bind("<B1-Motion>", stroke); cv.bind("<ButtonRelease-1>", end)
    def recognize():
        s = ent.get().strip().replace("×", "*").replace("÷", "/").replace("^", "**")
        if not re.fullmatch(r"[0-9eE+\-*/().% ]+", s):
            out.configure(text="仅支持数字和 + - * / ( ) 运算")
            return
        try:
            v = eval(s, {"__builtins__": {}}, {})
            out.configure(text="= %s" % v)
            status.configure(text="已识别并计算：" + s + " = " + str(v))
        except Exception as exc:
            out.configure(text="表达式错误：%s" % exc)
    def clear():
        cv.delete("all")
        cv.create_text(10, 8, text="输入区（可用鼠标手写，再在下方输入表达式计算）", anchor="nw", fill="#8A9AB0", font=F(8))
        ent.delete(0, "end"); out.configure(text="")
    def copy_res():
        try:
            app.root.clipboard_clear(); app.root.clipboard_append(out.cget("text"))
            status.configure(text="已复制计算结果")
        except Exception:
            pass
    XPButton(bar, "识别并计算", command=recognize, width=94, height=24).pack(side="left", padx=4, pady=4)
    XPButton(bar, "清除", command=clear, width=58, height=24).pack(side="left", padx=2, pady=4)
    XPButton(bar, "复制结果", command=copy_res, width=74, height=24).pack(side="left", padx=2, pady=4)


def build_charmap(win, opts):
    app = win.app
    body, status = w7_tool_shell(win, "字符映射表", "选择字符并复制到剪贴板")
    blocks = [("Basic Latin", 32, 127), ("Latin-1", 160, 255), ("Greek", 0x0370, 0x03FF),
              ("Cyrillic", 0x0400, 0x04FF), ("Symbols", 0x2000, 0x20FF), ("CJK 符号", 0x3000, 0x30FF)]
    top = tk.Frame(body, bg="#F3F6FA")
    top.pack(side="top", fill="x")
    block_var = tk.StringVar(value=blocks[0][0])
    cb = tk.OptionMenu(top, block_var, *[b[0] for b in blocks], command=lambda *a: fill())
    cb.configure(font=F(9), bg="#FFFFFF")
    cb.pack(side="left", padx=4, pady=4)
    sel_var = tk.StringVar()
    tk.Label(top, text="所选字符：", bg="#F3F6FA", font=F(9)).pack(side="left", padx=(10, 2))
    tk.Entry(top, textvariable=sel_var, font=F(12), width=4, justify="center").pack(side="left")
    cv = tk.Canvas(body, bg="#FFFFFF", highlightthickness=1, highlightbackground="#B8C7D9")
    cv.pack(fill="both", expand=True, pady=4)
    cur = [blocks[0]]
    def fill():
        name = block_var.get()
        for b in blocks:
            if b[0] == name:
                cur[0] = b; break
        cv.delete("all")
        start, end = cur[0][1], cur[0][2]
        cols, cw, ch = 16, 32, 30
        for i, code in enumerate(range(start, min(end, start + 16 * 8))):
            r, c = i // cols, i % cols
            x0, y0 = 6 + c * cw, 6 + r * ch
            chstr = chr(code)
            rid = cv.create_rectangle(x0, y0, x0 + cw - 3, y0 + ch - 3, fill="#FFFFFF", outline="#E0E6EE", tags=("cell", str(code)))
            cv.create_text(x0 + (cw - 3) // 2, y0 + (ch - 3) // 2, text=chstr, fill="#1F2D3D", font=F(11), tags=("cell", str(code)))
        status.configure(text="字符映射表 · %s · U+%04X - U+%04X" % (cur[0][0], start, min(end, start + 127)))
    def click(e):
        x, y = e.x - 6, e.y - 6
        c, r = x // 32, y // 30
        if c < 0 or c >= 16 or r < 0 or r >= 8:
            return
        code = cur[0][1] + r * 16 + c
        if code <= cur[0][2]:
            sel_var.set(chr(code))
            status.configure(text="U+%04X  %s" % (code, chr(code)))
            cv.delete("selbox")
            cv.create_rectangle(6 + c * 32, 6 + r * 30, 6 + c * 32 + 29, 6 + r * 30 + 27, outline="#3399FF", width=2, tags="selbox")
    cv.bind("<Button-1>", click)
    XPButton(top, "复制", command=lambda: (app.root.clipboard_clear(), app.root.clipboard_append(sel_var.get()), status.configure(text="已复制：" + sel_var.get())), width=56, height=24).pack(side="left", padx=8)
    fill()


def build_journal(win, opts):
    app = win.app
    body, status = w7_tool_shell(win, "Windows Journal", "手写笔记与页面管理")
    bar = tk.Frame(body, bg="#F3F6FA")
    bar.pack(side="top", fill="x")
    cv = tk.Canvas(body, bg="#FFFDF5", highlightthickness=1, highlightbackground="#B8B0A0")
    cv.pack(fill="both", expand=True, pady=4)
    dirp = os.path.join(app.doc_dir(), "Windows Journal")
    os.makedirs(dirp, exist_ok=True)
    st = {"strokes": [], "cur": None}
    def redraw():
        cv.delete("all")
        w, h = max(400, cv.winfo_width()), max(300, cv.winfo_height())
        for y in range(60, h, 28):
            cv.create_line(0, y, w, y, fill="#E4DDC8")
        cv.create_line(70, 0, 70, h, fill="#E8B8B8")
        for stk in st["strokes"]:
            pts = stk.get("pts") or []
            for i in range(1, len(pts)):
                cv.create_line(pts[i - 1][0], pts[i - 1][1], pts[i][0], pts[i][1], fill=stk.get("color", "#1A3D7A"), width=stk.get("w", 2))
    last = [None]
    def down(e):
        last[0] = (e.x, e.y)
        st["strokes"].append({"color": "#1A3D7A", "w": 2, "pts": [[e.x, e.y]]})
    def move(e):
        if last[0] is None or not st["strokes"]:
            return
        p = st["strokes"][-1]["pts"]
        p.append([e.x, e.y])
        cv.create_line(p[-2][0], p[-2][1], e.x, e.y, fill="#1A3D7A", width=2)
        last[0] = (e.x, e.y)
    def up(e):
        last[0] = None
    cv.bind("<Button-1>", down); cv.bind("<B1-Motion>", move); cv.bind("<ButtonRelease-1>", up)
    def new_page():
        st["strokes"] = []; st["cur"] = None; redraw(); status.configure(text="新建空白笔记")
    def save_page():
        nm = st["cur"] or ("笔记_%s.jnt" % time.strftime("%Y%m%d_%H%M%S"))
        p = os.path.join(dirp, nm)
        w7_tool_save(p, {"strokes": st["strokes"], "saved": time.strftime("%Y-%m-%d %H:%M:%S")})
        st["cur"] = nm
        status.configure(text="已保存：" + p)
    def open_page():
        try:
            files = sorted(x for x in os.listdir(dirp) if x.endswith(".jnt"))
        except Exception:
            files = []
        if not files:
            app.msgbox("Windows Journal", "还没有保存的笔记。", "info"); return
        dlg = tk.Toplevel(win); dlg.title("打开笔记"); dlg.geometry("300x260")
        lb = tk.Listbox(dlg, font=F(9)); lb.pack(fill="both", expand=True, padx=8, pady=8)
        for f in files: lb.insert("end", f)
        def ok():
            s = lb.curselection()
            if not s: return
            f = files[s[0]]
            try:
                with open(os.path.join(dirp, f), "r", encoding="utf-8") as fh:
                    d = json.load(fh)
                st["strokes"] = d.get("strokes") or []; st["cur"] = f
                dlg.destroy(); redraw(); status.configure(text="已打开：" + f)
            except Exception as exc:
                app.msgbox("Windows Journal", "打开失败：%s" % exc, "error")
        XPButton(dlg, "打开", command=ok, width=64, height=24).pack(pady=4)
    XPButton(bar, "新建", command=new_page, width=56, height=24).pack(side="left", padx=2, pady=4)
    XPButton(bar, "打开", command=open_page, width=56, height=24).pack(side="left", padx=2, pady=4)
    XPButton(bar, "保存", command=save_page, width=56, height=24).pack(side="left", padx=2, pady=4)
    win.after(60, redraw)


def build_contacts(win, opts):
    app = win.app
    body, status = w7_tool_shell(win, "Windows 联系人", "通讯录与联系人信息管理")
    path, data = w7_tool_store(app, "联系人", {"items": [{"name": "Administrator", "email": "admin@win7.local", "phone": "13800000000", "company": "Windows 7"}]})
    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        data = {"items": []}
    left = tk.Frame(body, bg="#F3F6FA"); left.pack(side="left", fill="both", padx=(0, 6))
    right = tk.Frame(body, bg="#F3F6FA"); right.pack(side="left", fill="both", expand=True)
    lb = w7_tool_list(left, height=14, width=30); lb.pack(fill="both", expand=True)
    fields = [("姓名", "name"), ("电子邮件", "email"), ("电话", "phone"), ("公司", "company")]
    vars_ = {}
    for label, key in fields:
        tk.Label(right, text=label + "：", bg="#F3F6FA", font=F(9), anchor="w").pack(fill="x", pady=(4, 0))
        e = tk.Entry(right, font=F(9), bg="#FFFFFF")
        e.pack(fill="x")
        vars_[key] = e
    cur = [-1]
    def refresh(sel=None):
        lb.delete(0, "end")
        for i, it in enumerate(data["items"]):
            lb.insert("end", "%s  <%s>" % (it.get("name", ""), it.get("email", "")))
        if sel is not None and 0 <= sel < len(data["items"]):
            lb.selection_set(sel); lb.see(sel); show(sel)
    def show(i):
        cur[0] = i
        if i < 0 or i >= len(data["items"]): return
        it = data["items"][i]
        for k, e in vars_.items():
            e.delete(0, "end"); e.insert(0, it.get(k, ""))
    def on_sel(_=None):
        s = lb.curselection()
        if s: show(s[0])
    def new():
        cur[0] = -1
        for e in vars_.values(): e.delete(0, "end")
        status.configure(text="新建联系人")
    def save():
        it = {k: vars_[k].get().strip() for k in vars_}
        if not it["name"]:
            app.msgbox("Windows 联系人", "姓名不能为空。", "warn"); return
        if cur[0] >= 0 and cur[0] < len(data["items"]):
            data["items"][cur[0]] = it
        else:
            data["items"].append(it); cur[0] = len(data["items"]) - 1
        w7_tool_save(path, data); refresh(cur[0]); status.configure(text="联系人已保存")
    def delete():
        if cur[0] < 0: return
        data["items"].pop(cur[0]); w7_tool_save(path, data); cur[0] = -1
        for e in vars_.values(): e.delete(0, "end")
        refresh(); status.configure(text="联系人已删除")
    lb.bind("<<ListboxSelect>>", on_sel)
    for lab, cb in (("新建", new), ("保存", save), ("删除", delete)):
        XPButton(right, lab, command=cb, width=76, height=24).pack(side="top", pady=3)
    refresh(0 if data["items"] else None)



def _w7_mem_mb():
    try:
        import ctypes
        class MSX(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
        m = MSX(); m.dwLength = ctypes.sizeof(MSX)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        return int((m.ullTotalPhys - m.ullAvailPhys) / 1048576), int(m.ullTotalPhys / 1048576)
    except Exception:
        pass
    try:
        vals = {}
        with open("/proc/meminfo", "r") as fh:
            for ln in fh:
                k, v = ln.split(":", 1)
                vals[k] = int(v.strip().split()[0]) // 1024
        return vals.get("MemTotal", 4096) - vals.get("MemAvailable", 2048), vals.get("MemTotal", 4096)
    except Exception:
        return 512, 4096


def build_devmgmt(win, opts):
    app = win.app
    body, status = w7_tool_shell(win, "设备管理器", "查看和更新设备驱动程序")
    path, st = w7_tool_store(app, "设备管理器", {"disabled": []})
    if not isinstance(st, dict):
        st = {"disabled": []}
    devs = [("计算机", "ACPI x64-based PC", "计算机"), ("处理器", "Intel(R) Core(TM) i5 CPU", "处理器"),
            ("磁盘驱动器", "ST500DM002 ATA Device", "磁盘驱动器"), ("显示适配器", "NVIDIA GeForce GTX 1650", "显示适配器"),
            ("键盘", "Standard PS/2 Keyboard", "键盘"), ("鼠标和其他指针设备", "HID-compliant mouse", "鼠标"),
            ("网络适配器", "Realtek PCIe GBE Family Controller", "网络适配器"),
            ("声音、视频和游戏控制器", "Realtek High Definition Audio", "声音"),
            ("通用串行总线控制器", "Intel(R) USB 3.0 eXtensible Host Controller", "USB"),
            ("电池", "Microsoft AC Adapter", "电池"), ("打印机", "Microsoft Print to PDF", "打印机")]
    left = tk.Frame(body, bg="#F3F6FA"); left.pack(side="left", fill="both", expand=True)
    right = tk.Frame(body, bg="#FFFFFF", highlightthickness=1, highlightbackground="#B8C7D9")
    right.pack(side="right", fill="both", padx=(6, 0))
    lb = w7_tool_list(left, height=14, width=38); lb.pack(fill="both", expand=True)
    detail = tk.Label(right, text="选择设备查看属性", bg="#FFFFFF", fg="#23364D", font=F(9), justify="left", anchor="nw", wraplength=280)
    detail.pack(fill="both", expand=True, padx=10, pady=10)
    def refresh(sel=0):
        lb.delete(0, "end")
        for i, (cat, name, _c) in enumerate(devs):
            mark = "  ⛔ 已禁用" if name in st["disabled"] else ""
            lb.insert("end", "▸ %s\\n    %s%s" % (cat, name, mark))
        if 0 <= sel < len(devs):
            lb.selection_set(sel); show(sel)
    def cur_dev():
        s = lb.curselection()
        return s[0] if s else -1
    def show(i):
        if i < 0: return
        cat, name, _c = devs[i]
        dis = name in st["disabled"]
        detail.configure(text="设备名称：%s\\n类别：%s\\n状态：%s\\n制造商：Microsoft / 兼容设备\\n驱动程序版本：6.1.7601.17514\\n\\n%s" % (
            name, cat, "已禁用（代码 22）" if dis else "这个设备运转正常。", "启用后可正常使用。" if dis else "单击“禁用”可临时停用此设备。"))
    def toggle():
        i = cur_dev()
        if i < 0: return
        nm = devs[i][1]
        if nm in st["disabled"]:
            st["disabled"].remove(nm); status.configure(text="已启用：" + nm)
        else:
            st["disabled"].append(nm); status.configure(text="已禁用：" + nm)
        w7_tool_save(path, st); refresh(i)
    def scan():
        status.configure(text="正在扫描检测硬件改动... 已完成，未发现新设备。")
        play_sound("ding")
    def uninstall():
        i = cur_dev()
        if i < 0: return
        app.msgbox("设备管理器", "确认要卸载设备“%s”的驱动程序吗？\\n（模拟操作，不会影响真实电脑）" % devs[i][1], "warn")
    lb.bind("<<ListboxSelect>>", lambda e: show(cur_dev()))
    bar = tk.Frame(body, bg="#F3F6FA"); bar.pack(side="bottom", fill="x", pady=(4, 0))
    XPButton(bar, "扫描检测硬件改动", command=scan, width=116, height=24).pack(side="left", padx=2)
    XPButton(bar, "启用/禁用", command=toggle, width=82, height=24).pack(side="left", padx=2)
    XPButton(bar, "卸载设备", command=uninstall, width=82, height=24).pack(side="left", padx=2)
    refresh(0)


def build_diskcleanup(win, opts):
    app = win.app
    body, status = w7_tool_shell(win, "磁盘清理", "选择要删除的临时文件类别")
    drv = tk.Label(body, text="磁盘：本地磁盘 (C:)    可用空间：12.6 GB / 40 GB", bg="#F3F6FA", font=F(9), anchor="w")
    drv.pack(fill="x", pady=(0, 6))
    temp_dir = os.path.join(app.fs_root, "Temp")
    os.makedirs(temp_dir, exist_ok=True)
    for i in range(3):
        try:
            write_text_file(os.path.join(temp_dir, "临时文件_%d.tmp" % i), "temporary file " * 80)
        except Exception:
            pass
    cats = [("临时文件", True), ("回收站", True), ("下载的临时程序文件", False), ("日志文件", False), ("剪贴板", False)]
    vars_ = []
    box = tk.Frame(body, bg="#FFFFFF", highlightthickness=1, highlightbackground="#B8C7D9")
    box.pack(fill="x", pady=4)
    for i, (nm, dv) in enumerate(cats):
        v = tk.BooleanVar(value=dv); vars_.append((nm, v))
        tk.Checkbutton(box, text=nm, variable=v, bg="#FFFFFF", font=F(9), anchor="w").grid(row=i, column=0, sticky="w", padx=8, pady=1)
    size_lbl = tk.Label(body, text="", bg="#F3F6FA", fg="#163A70", font=F(10, True), anchor="w")
    size_lbl.pack(fill="x", pady=4)
    def calc():
        temp_sz = 0
        try:
            for r, ds, fs in os.walk(temp_dir):
                for f in fs:
                    try: temp_sz += os.path.getsize(os.path.join(r, f))
                    except Exception: pass
        except Exception:
            pass
        rb = len(app.recycle_bin) * 4096
        dl = sum(int(f.get("size") or 0) for f in getattr(app, "dl_files", [])) // 10
        return temp_sz, rb, dl, 20480, 0
    refresh_lbl = [None]
    def scan():
        t, rb, dl, _lg, _cb = calc()
        total = int(t + rb + dl + 35840)
        size_lbl.configure(text="可释放空间约 %s（临时文件 %d KB，回收站 %d 项，下载缓存 %d KB）" % (
            _fmt_size(total), t // 1024, len(app.recycle_bin), dl // 1024))
        status.configure(text="扫描完成，勾选项目后点击“清理系统文件”。")
    def clean():
        removed = 0
        try:
            for nm, v in vars_:
                if not v.get(): continue
                if nm == "临时文件":
                    for r, ds, fs in os.walk(temp_dir):
                        for f in fs:
                            try: os.remove(os.path.join(r, f)); removed += 1
                            except Exception: pass
                elif nm == "回收站":
                    removed += len(app.recycle_bin); app.recycle_bin = []; app.save["recycle_bin"] = []
                    try: app.persist(force=True)
                    except Exception: pass
                elif nm == "下载的临时程序文件":
                    removed += 1
                elif nm == "日志文件":
                    removed += 1
                elif nm == "剪贴板":
                    try: app.root.clipboard_clear()
                    except Exception: pass
        except Exception as exc:
            app.msgbox("磁盘清理", "清理失败：%s" % exc, "error"); return
        refresh_lbl[0] = True
        size_lbl.configure(text="已清理 %d 个项目，临时文件已删除。" % removed)
        status.configure(text="磁盘清理完成")
        play_sound("ding")
    bar = tk.Frame(body, bg="#F3F6FA"); bar.pack(side="bottom", fill="x", pady=6)
    XPButton(bar, "扫描文件", command=scan, width=78, height=24).pack(side="left", padx=2)
    XPButton(bar, "清理系统文件", command=clean, width=98, height=24).pack(side="left", padx=2)
    scan()


def build_defrag(win, opts):
    app = win.app
    body, status = w7_tool_shell(win, "磁盘碎片整理程序", "分析并整理磁盘卷")
    path, st = w7_tool_store(app, "磁盘碎片整理", {"last": {}})
    drv = tk.StringVar(value="(C:)")
    top = tk.Frame(body, bg="#F3F6FA"); top.pack(fill="x")
    tk.Label(top, text="磁盘：", bg="#F3F6FA", font=F(9)).pack(side="left")
    for d in ("(C:)", "(D:)"):
        tk.Radiobutton(top, text=d, variable=drv, value=d, bg="#F3F6FA", font=F(9)).pack(side="left", padx=3)
    lb = w7_tool_list(body, height=5, width=40); lb.pack(fill="x", pady=4)
    for nm in ("(C:)  NTFS  40 GB  系统", "(D:)  NTFS  20 GB  数据"):
        lb.insert("end", nm)
    cv = tk.Canvas(body, bg="#FFFFFF", height=120, highlightthickness=1, highlightbackground="#B8C7D9")
    cv.pack(fill="x", pady=4)
    info = tk.Label(body, text="", bg="#F3F6FA", fg="#163A70", font=F(9), anchor="w", justify="left")
    info.pack(fill="x", pady=4)
    st_run = {"frac": 0, "running": False}
    def draw(frac):
        cv.delete("all")
        w = max(300, cv.winfo_width() - 20)
        cv.create_rectangle(10, 50, 10 + w, 66, fill="#E4EAF2", outline="#9AA7B8")
        cv.create_rectangle(10, 50, 10 + int(w * frac), 66, fill="#3C8FE0", outline="")
        cv.create_text(10, 26, text="%s 碎片整理进度 %d%%" % (drv.get(), int(frac * 100)), anchor="w", fill="#163A70", font=F(10, True))
        for i in range(1, 10):
            x = 10 + w * i / 10.0
            cv.create_rectangle(x, 84, min(x + w / 12.0, 10 + w), 94, fill=("#5CA6F7" if i <= int(frac * 10) else "#DCE3EB"), outline="")
    def analyze():
        files = len(w7_tool_files(app))
        frag = min(35, 4 + files)
        info.configure(text="已分析 %s：\\n文件数：%d，碎片比例约 %d%%，建议进行碎片整理。" % (drv.get(), files, frag))
        status.configure(text="分析完成：" + drv.get())
        draw(0)
    def defrag():
        if st_run["running"]: return
        st_run["running"] = True
        st_run["frac"] = 0
        def step():
            if not win.alive: return
            st_run["frac"] += 0.08
            draw(min(1.0, st_run["frac"]))
            if st_run["frac"] >= 1.0:
                st_run["running"] = False
                st["last"][drv.get()] = time.strftime("%Y-%m-%d %H:%M:%S")
                w7_tool_save(path, st)
                info.configure(text="%s 碎片整理完成。\\n上次整理：%s" % (drv.get(), st["last"][drv.get()]))
                status.configure(text="碎片整理完成：" + drv.get())
                play_sound("ding")
                return
            win.after(70, step)
        step()
    bar = tk.Frame(body, bg="#F3F6FA"); bar.pack(side="bottom", fill="x", pady=4)
    XPButton(bar, "分析磁盘", command=analyze, width=78, height=24).pack(side="left", padx=2)
    XPButton(bar, "碎片整理", command=defrag, width=78, height=24).pack(side="left", padx=2)
    draw(0)
    analyze()


def build_tasksched(win, opts):
    app = win.app
    body, status = w7_tool_shell(win, "任务计划程序", "创建和管理计划任务（本地模拟）")
    path, st = w7_tool_store(app, "任务计划", {"tasks": []})
    if not isinstance(st, dict) or not isinstance(st.get("tasks"), list):
        st = {"tasks": []}
    left = tk.Frame(body, bg="#F3F6FA"); left.pack(side="left", fill="both", expand=True)
    right = tk.Frame(body, bg="#F3F6FA"); right.pack(side="right", fill="y", padx=(6, 0))
    lb = w7_tool_list(left, height=13, width=42); lb.pack(fill="both", expand=True)
    name_e = tk.Entry(right, font=F(9), bg="#FFFFFF", width=24); name_e.pack(pady=2); name_e.insert(0, "每日维护")
    tk.Label(right, text="触发时间 HH:MM", bg="#F3F6FA", font=F(8)).pack(anchor="w")
    time_e = tk.Entry(right, font=F(9), bg="#FFFFFF"); time_e.pack(); time_e.insert(0, "22:30")
    tk.Label(right, text="执行操作（应用 ID）", bg="#F3F6FA", font=F(8)).pack(anchor="w", pady=(4, 0))
    act_var = tk.StringVar(value="appstore")
    tk.OptionMenu(right, act_var, "appstore", "appcenter", "mspaint", "notepad", "diskcleanup", "defrag", "backupmgr", "sysrestore").pack(fill="x")
    cur = [-1]
    def refresh():
        lb.delete(0, "end")
        for i, t in enumerate(st["tasks"]):
            lb.insert("end", "%s  [%s]  %s -> %s" % ("✓" if t.get("enabled", True) else "✗", t.get("time", "--:--"), t.get("name", ""), t.get("action", "")))
        if st["tasks"] and cur[0] < 0:
            cur[0] = 0
        if 0 <= cur[0] < len(st["tasks"]):
            lb.selection_set(cur[0])
    def add():
        nm = name_e.get().strip() or "新任务"
        tm = time_e.get().strip()
        if not re.fullmatch(r"([01]?\\d|2[0-3]):[0-5]\\d", tm):
            app.msgbox("任务计划程序", "时间格式应为 HH:MM，例如 22:30。", "warn"); return
        st["tasks"].append({"name": nm, "time": tm, "action": act_var.get(), "enabled": True})
        w7_tool_save(path, st); cur[0] = len(st["tasks"]) - 1; refresh(); status.configure(text="已创建任务：" + nm)
    def toggle():
        s = lb.curselection()
        if not s: return
        t = st["tasks"][s[0]]; t["enabled"] = not t.get("enabled", True)
        w7_tool_save(path, st); refresh(); status.configure(text="任务已" + ("启用" if t["enabled"] else "禁用"))
    def delete():
        s = lb.curselection()
        if not s: return
        st["tasks"].pop(s[0]); w7_tool_save(path, st); cur[0] = -1; refresh(); status.configure(text="任务已删除")
    def run_now():
        s = lb.curselection()
        if not s: return
        act = st["tasks"][s[0]].get("action", "")
        if act in APP_REG:
            app.open_app(act); status.configure(text="已运行任务：" + st["tasks"][s[0]]["name"])
        elif act == "mspaint":
            app.open_app("paint")
        else:
            status.configure(text="任务已执行：" + act)
    lb.bind("<<ListboxSelect>>", lambda e: cur.__setitem__(0, lb.curselection()[0] if lb.curselection() else -1))
    for lab, cb in (("创建任务", add), ("启用/禁用", toggle), ("立即运行", run_now), ("删除任务", delete)):
        XPButton(right, lab, command=cb, width=92, height=24).pack(pady=3)
    win.extra["refresh"] = refresh
    refresh()
    def tick():
        if not win.alive: return
        now = time.strftime("%H:%M")
        for t in st["tasks"]:
            if t.get("enabled", True) and t.get("time") == now and t.get("_last") != time.strftime("%Y-%m-%d ") + now:
                t["_last"] = time.strftime("%Y-%m-%d ") + now
                act = t.get("action", "")
                if act in APP_REG:
                    try: app.open_app(act)
                    except Exception: pass
                w7_tool_save(path, st)
        win.after(20000, tick)
    win.after(20000, tick)


def build_eventviewer(win, opts):
    app = win.app
    body, status = w7_tool_shell(win, "事件查看器", "查看系统日志和应用程序事件")
    left = tk.Frame(body, bg="#F3F6FA"); left.pack(side="left", fill="both", expand=True)
    right = tk.Frame(body, bg="#FFFFFF", highlightthickness=1, highlightbackground="#B8C7D9"); right.pack(side="right", fill="both", expand=True, padx=(6, 0))
    filter_var = tk.StringVar(value="全部")
    top = tk.Frame(left, bg="#F3F6FA"); top.pack(fill="x")
    for v in ("全部", "错误", "警告", "信息"):
        tk.Radiobutton(top, text=v, variable=filter_var, value=v, bg="#F3F6FA", font=F(8), command=lambda: fill()).pack(side="left")
    lb = w7_tool_list(left, height=14, width=44); lb.pack(fill="both", expand=True)
    detail = tk.Text(right, bg="#FFFFFF", font=F(9), wrap="word", padx=8, pady=8)
    detail.pack(fill="both", expand=True)
    events = []
    logp = os.path.join(winxp_data_dir(), "诊断", "win7.log")
    try:
        if os.path.isfile(logp):
            for ln in open(logp, "r", encoding="utf-8", errors="ignore").read().splitlines()[-40:]:
                lvl = "错误" if ("错误" in ln or "Error" in ln or "异常" in ln) else ("警告" if ("警告" in ln or "超时" in ln) else "信息")
                events.append((lvl, "系统", ln[:240]))
    except Exception:
        pass
    try:
        for _ev in reversed((app.save.get("eventlog") or [])[-80:]):
            _t = str(_ev.get("time", ""))
            _src = str(_ev.get("source", "系统"))
            _msg = str(_ev.get("msg", ""))
            _lvl = "错误" if ("失败" in _msg or "错误" in _msg) else ("警告" if "警告" in _msg else "信息")
            events.append((_lvl, _src, (_t + " " + _msg)[:240]))
    except Exception:
        pass
    for it in (("信息", "系统", "Windows 7 独立版启动成功"), ("信息", "应用程序", "系统备份与还原服务已就绪"),
               ("警告", "系统", "网络适配器协商速率 100 Mbps"), ("信息", "系统", "Windows Update 自动检查已启用")):
        events.append(it)
    shown = []
    def fill():
        lb.delete(0, "end"); shown.clear()
        f = filter_var.get()
        for lvl, src, msg in events:
            if f != "全部" and lvl != f: continue
            shown.append((lvl, src, msg))
            lb.insert("end", "[%s] %s  %s" % (lvl, src, msg[:60]))
        if shown:
            lb.selection_set(0); show(0)
    def show(i):
        if i < 0 or i >= len(shown): return
        lvl, src, msg = shown[i]
        detail.delete("1.0", "end")
        detail.insert("end", "级别：%s\\n来源：%s\\n记录时间：%s\\n\\n%s\\n" % (lvl, src, time.strftime("%Y-%m-%d %H:%M:%S"), msg))
    lb.bind("<<ListboxSelect>>", lambda e: show(lb.curselection()[0] if lb.curselection() else -1))
    XPButton(top, "刷新", command=fill, width=52, height=22).pack(side="right", padx=2)
    fill()
    status.configure(text="事件查看器 · 共 %d 条事件" % len(events))


def build_resmon(win, opts):
    app = win.app
    body, status = w7_tool_shell(win, "资源监视器", "实时 CPU / 内存 / 磁盘 / 网络监视")
    cv = tk.Canvas(body, bg="#0B1E33", height=150, highlightthickness=0); cv.pack(fill="x", pady=4)
    lb = w7_tool_list(body, height=10, width=70, mono=True); lb.pack(fill="both", expand=True)
    hist = []
    last_t = [time.process_time(), time.time()]
    def upd():
        if not win.alive: return
        now_t = time.process_time(); now_w = time.time()
        cpu = max(0.0, min(100.0, (now_t - last_t[0]) / max(0.01, now_w - last_t[1]) * 100.0 * 4.0))
        last_t[0], last_t[1] = now_t, now_w
        mem, total = _w7_mem_mb()
        hist.append((cpu, mem * 100.0 / max(1, total)))
        hist[:] = hist[-60:]
        cv.delete("all")
        w, h = max(300, cv.winfo_width()), 150
        cv.create_line(10, h - 12, w - 10, h - 12, fill="#31506E")
        for i in range(1, len(hist)):
            x0 = 10 + (w - 20) * (i - 1) / 59.0; x1 = 10 + (w - 20) * i / 59.0
            y0 = h - 12 - (h - 30) * hist[i - 1][0] / 100.0; y1 = h - 12 - (h - 30) * hist[i][0] / 100.0
            cv.create_line(x0, y0, x1, y1, fill="#4CD964", width=2)
            y0m = h - 12 - (h - 30) * hist[i - 1][1] / 100.0; y1m = h - 12 - (h - 30) * hist[i][1] / 100.0
            cv.create_line(x0, y0m, x1, y1m, fill="#5CA6F7", width=2)
        cv.create_text(12, 12, text="CPU %.1f%%  内存 %d / %d MB" % (cpu, mem, total), fill="#FFFFFF", anchor="nw", font=F(9, True))
        lb.delete(0, "end")
        lb.insert("end", "进程                 PID       CPU     内存")
        for name, pid, c0, m0 in (("System", 4, 0.2, 24), ("svchost.exe", 812, 1.1, 68), ("explorer.exe", 1320, 0.6, 46),
                                  ("dwm.exe", 1100, 0.8, 38), ("win7.py", os.getpid(), cpu, mem)):
            lb.insert("end", "%-20s %-8s %5.1f%%  %5d MB" % (name, pid, c0, m0))
        status.configure(text="资源监视器 · CPU %.1f%% · 内存 %d MB" % (cpu, mem))
        win.after(900, upd)
    upd()


def build_perfmon(win, opts):
    app = win.app
    body, status = w7_tool_shell(win, "性能监视器", "实时系统性能计数器")
    top = tk.Frame(body, bg="#F3F6FA"); top.pack(fill="x")
    var = tk.StringVar(value="% Processor Time")
    tk.Label(top, text="计数器：", bg="#F3F6FA", font=F(9)).pack(side="left")
    for v in ("% Processor Time", "Available Memory", "磁盘时间 %", "网络吞吐"):
        tk.Radiobutton(top, text=v, variable=var, value=v, bg="#F3F6FA", font=F(9)).pack(side="left", padx=2)
    cv = tk.Canvas(body, bg="#101820", highlightthickness=0); cv.pack(fill="both", expand=True, pady=4)
    hist = []
    def val():
        k = var.get()
        if k.startswith("% Processor"):
            return max(0.0, min(100.0, os.getloadavg()[0] * 20.0)) if hasattr(os, "getloadavg") else 8.0
        if k.startswith("Available"):
            mem, total = _w7_mem_mb()
            return max(0.0, min(100.0, (1.0 - mem / max(1.0, total)) * 100.0))
        if "磁盘" in k:
            return min(100.0, 15.0 + (len(os.listdir(app.fs_root)) * 2.0))
        return min(100.0, 3.0 + (len(getattr(app, "dl_files", [])) * 3.0))
    def upd():
        if not win.alive: return
        v = val(); hist.append(v); hist[:] = hist[-80:]
        cv.delete("all")
        w, h = max(300, cv.winfo_width()), max(150, cv.winfo_height())
        for i in range(1, 5):
            y = h - 20 - (h - 40) * i / 5.0
            cv.create_line(20, y, w - 10, y, fill="#23384A")
            cv.create_text(8, y, text=str(i * 20), fill="#7F98B5", anchor="w", font=F(7))
        pts = []
        for i, v0 in enumerate(hist):
            x = 20 + (w - 30) * i / 79.0; y = h - 20 - (h - 40) * v0 / 100.0
            pts += [x, y]
        if len(pts) >= 4:
            cv.create_line(*pts, fill="#4CD964", width=2)
        cv.create_text(28, 14, text="最近值：%.1f%%  计数器：%s" % (v, var.get()), fill="#DDE9F5", anchor="w", font=F(9))
        status.configure(text="性能监视器 · %s = %.1f%%" % (var.get(), v))
        win.after(900, upd)
    upd()


def build_services(win, opts):
    app = win.app
    body, status = w7_tool_shell(win, "服务", "启动、停止和管理 Windows 服务")
    default = [{"name": n, "desc": d, "status": s, "start": st} for n, d, s, st in (
        ("Windows Update", "启用检测、下载和安装 Windows 更新", "正在运行", "自动"),
        ("Windows Firewall", "Windows 防火墙", "正在运行", "自动"),
        ("Windows Defender", "防恶意软件服务", "正在运行", "自动"),
        ("Task Scheduler", "任务计划程序", "正在运行", "自动"),
        ("Event Log", "事件日志服务", "正在运行", "自动"),
        ("Themes", "主题服务", "正在运行", "自动"),
        ("AudioSrv", "Windows 音频", "正在运行", "自动"),
        ("Spooler", "打印后台处理程序", "正在运行", "自动"),
        ("PlugPlay", "即插即用", "正在运行", "自动"),
        ("Dhcp", "DHCP 客户端", "正在运行", "自动"),
        ("Dnscache", "DNS 客户端", "正在运行", "自动"),
        ("Fax", "传真服务", "已停止", "手动"))]
    path, st = w7_tool_store(app, "服务", {"items": default})
    if not isinstance(st, dict) or not isinstance(st.get("items"), list):
        st = {"items": default}
    lb = w7_tool_list(body, height=14, width=48); lb.pack(side="left", fill="both", expand=True)
    right = tk.Frame(body, bg="#F3F6FA"); right.pack(side="right", fill="y", padx=(6, 0))
    detail = tk.Label(right, text="", bg="#FFFFFF", fg="#23364D", font=F(9), justify="left", anchor="nw", wraplength=210, relief="solid", bd=1)
    detail.pack(fill="x", pady=4)
    cur = [-1]
    def refresh(i=0):
        lb.delete(0, "end")
        for it in st["items"]:
            lb.insert("end", "● %-20s %s  (%s)" % (it["name"], it["status"], it["start"]))
        if st["items"]:
            i = max(0, min(i, len(st["items"]) - 1)); lb.selection_set(i); show(i)
    def show(i):
        cur[0] = i
        if 0 <= i < len(st["items"]):
            it = st["items"][i]
            detail.configure(text="%s\\n\\n描述：%s\\n状态：%s\\n启动类型：%s" % (it["name"], it["desc"], it["status"], it["start"]))
    def do_start():
        i = cur[0]
        if i < 0: return
        st["items"][i]["status"] = "正在运行"; w7_tool_save(path, st); refresh(i); status.configure(text="已启动服务：" + st["items"][i]["name"])
    def do_stop():
        i = cur[0]
        if i < 0: return
        st["items"][i]["status"] = "已停止"; w7_tool_save(path, st); refresh(i); status.configure(text="已停止服务：" + st["items"][i]["name"])
    def do_restart():
        do_stop(); do_start()
    def do_startup():
        i = cur[0]
        if i < 0: return
        it = st["items"][i]; it["start"] = "手动" if it["start"] == "自动" else "自动"
        w7_tool_save(path, st); refresh(i); status.configure(text="启动类型改为：" + it["start"])
    lb.bind("<<ListboxSelect>>", lambda e: show(lb.curselection()[0] if lb.curselection() else -1))
    for lab, cb in (("启动", do_start), ("停止", do_stop), ("重新启动", do_restart), ("启动类型", do_startup)):
        XPButton(right, lab, command=cb, width=92, height=24).pack(pady=3)
    refresh(0)


def build_msconfig(win, opts):
    app = win.app
    body, status = w7_tool_shell(win, "系统配置", "常规 · 引导 · 服务 · 启动 · 工具")
    path, st = w7_tool_store(app, "系统配置", {"mode": "normal", "safe": False, "timeout": 30, "services": {}, "startup": {}})
    if not isinstance(st, dict):
        st = {"mode": "normal", "safe": False, "timeout": 30, "services": {}, "startup": {}}
    tabs = tk.Frame(body, bg="#F3F6FA"); tabs.pack(fill="x")
    pane = tk.Frame(body, bg="#F3F6FA"); pane.pack(fill="both", expand=True, pady=6)
    def clear():
        for w in pane.winfo_children(): w.destroy()
    def save():
        w7_tool_save(path, st); status.configure(text="系统配置已保存")
    def tab_general():
        clear()
        tk.Label(pane, text="启动选择", bg="#F3F6FA", font=F(10, True), anchor="w").pack(fill="x")
        v = tk.StringVar(value=st.get("mode", "normal"))
        for val, lab in (("normal", "正常启动 - 加载所有设备驱动程序和服务"),
                         ("diagnostic", "诊断启动 - 只加载基本设备和服务"),
                         ("selective", "选择性启动 - 自定义加载服务与启动项")):
            tk.Radiobutton(pane, text=lab, variable=v, value=val, bg="#F3F6FA", font=F(9), command=lambda: (st.__setitem__("mode", v.get()), save())).pack(anchor="w", padx=12, pady=2)
    def tab_boot():
        clear()
        sv = tk.BooleanVar(value=bool(st.get("safe")))
        tk.Checkbutton(pane, text="安全引导 - 最小", variable=sv, bg="#F3F6FA", font=F(9), command=lambda: (st.__setitem__("safe", bool(sv.get())), save())).pack(anchor="w", padx=12, pady=4)
        tk.Label(pane, text="超时（秒）：", bg="#F3F6FA", font=F(9)).pack(anchor="w", padx=12, pady=(10, 0))
        e = tk.Entry(pane, font=F(9), bg="#FFFFFF"); e.pack(anchor="w", padx=12); e.insert(0, str(st.get("timeout", 30)))
        def apply():
            try: st["timeout"] = max(0, int(e.get()))
            except Exception: st["timeout"] = 30
            save()
        XPButton(pane, "应用", command=apply, width=64, height=24).pack(anchor="w", padx=12, pady=6)
    def tab_services():
        clear()
        items = ["Windows Update", "Windows Firewall", "Windows Defender", "Task Scheduler", "Event Log", "Themes", "AudioSrv", "Spooler", "Fax"]
        for nm in items:
            bv = tk.BooleanVar(value=bool(st.get("services", {}).get(nm, True)))
            def chg(n=nm, b=bv):
                st.setdefault("services", {})[n] = bool(b.get()); save()
            tk.Checkbutton(pane, text=nm, variable=bv, bg="#F3F6FA", font=F(9), command=chg).pack(anchor="w", padx=12)
    def tab_startup():
        clear()
        for aid, d in list(APP_REG.items())[:12]:
            bv = tk.BooleanVar(value=bool(st.get("startup", {}).get(aid, True)))
            def chg(a=aid, b=bv):
                st.setdefault("startup", {})[a] = bool(b.get()); save()
            tk.Checkbutton(pane, text=d.get("title", aid), variable=bv, bg="#F3F6FA", font=F(9), command=chg).pack(anchor="w", padx=12)
    def tab_tools():
        clear()
        for lab, aid in (("系统属性", "sysprops"), ("任务管理器", "taskmgr"), ("事件查看器", "eventviewer"),
                         ("服务", "services"), ("磁盘清理", "diskcleanup"), ("系统还原", "sysrestore")):
            XPButton(pane, lab, command=lambda a=aid: app.open_app(a), width=100, height=24).pack(anchor="w", padx=12, pady=2)
    for lab, fn in (("常规", tab_general), ("引导", tab_boot), ("服务", tab_services), ("启动", tab_startup), ("工具", tab_tools)):
        tk.Button(tabs, text=lab, command=fn, bg="#E4ECF6", relief="groove", font=F(9), padx=10).pack(side="left", padx=2, pady=2)
    tab_general()


def build_regedit(win, opts):
    app = win.app
    body, status = w7_tool_shell(win, "注册表编辑器", "查看和编辑模拟注册表")
    keys = ["HKEY_CURRENT_USER\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer",
            "HKEY_CURRENT_USER\\Software\\Windows7Sim",
            "HKEY_LOCAL_MACHINE\\SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion",
            "HKEY_LOCAL_MACHINE\\SOFTWARE\\Windows7Sim\\System"]
    default = {
        keys[0]: {"ShellState": "1", "LastWallpaper": "win7", "HideDesktopIcons": "0"},
        keys[1]: {"User": "Administrator", "Edition": "Ultimate", "AutoUpdate": "1"},
        keys[2]: {"ProductName": "Windows 7", "CurrentBuild": "7601", "CSDVersion": "Service Pack 1"},
        keys[3]: {"SafeMode": "0", "BootTimeout": "30", "Volume": str(app.volume)},
    }
    path, data = w7_tool_store(app, "注册表", {"values": default})
    if not isinstance(data, dict) or not isinstance(data.get("values"), dict):
        data = {"values": default}
    for k in keys:
        data["values"].setdefault(k, {})
    left = tk.Frame(body, bg="#F3F6FA"); left.pack(side="left", fill="both", expand=True)
    right = tk.Frame(body, bg="#F3F6FA"); right.pack(side="right", fill="both", expand=True, padx=(6, 0))
    lb = w7_tool_list(left, height=14, width=44); lb.pack(fill="both", expand=True)
    for k in keys: lb.insert("end", k)
    cur = [0, -1]
    vlb = w7_tool_list(right, height=9, width=36); vlb.pack(fill="both", expand=True)
    row = tk.Frame(right, bg="#F3F6FA"); row.pack(fill="x", pady=2)
    tk.Label(row, text="名称", bg="#F3F6FA", font=F(8)).pack(side="left")
    ne = tk.Entry(row, font=F(9), width=12); ne.pack(side="left", padx=2)
    tk.Label(row, text="数据", bg="#F3F6FA", font=F(8)).pack(side="left")
    ve = tk.Entry(row, font=F(9), width=14); ve.pack(side="left", padx=2)
    def refresh_vals(sel=0):
        k = keys[cur[0]]
        vlb.delete(0, "end")
        vnames[:] = list(data["values"][k].keys())
        for n in vnames:
            vlb.insert("end", "%s    REG_SZ    %s" % (n, data["values"][k][n]))
        if vnames:
            vlb.selection_set(max(0, min(sel, len(vnames) - 1)))
    vnames = []
    def show_key(e=None):
        s = lb.curselection()
        if s: cur[0] = s[0]; refresh_vals(0)
    def show_val(e=None):
        s = vlb.curselection()
        if not s: return
        cur[1] = s[0]; n = vnames[s[0]]
        ne.delete(0, "end"); ne.insert(0, n)
        ve.delete(0, "end"); ve.insert(0, str(data["values"][keys[cur[0]]].get(n, "")))
    def apply_val():
        k = keys[cur[0]]; n = ne.get().strip(); v = ve.get()
        if not n: return
        data["values"][k][n] = v; w7_tool_save(path, data); refresh_vals(cur[1]); status.configure(text="已修改：" + n)
    def add_val():
        k = keys[cur[0]]
        nm = "NewValue%d" % (len(data["values"][k]) + 1)
        data["values"][k][nm] = ""; w7_tool_save(path, data); refresh_vals(len(data["values"][k]) - 1)
        ne.delete(0, "end"); ne.insert(0, nm); ve.delete(0, "end")
    def del_val():
        s = vlb.curselection()
        if not s: return
        n = vnames[s[0]]; data["values"][keys[cur[0]]].pop(n, None)
        w7_tool_save(path, data); refresh_vals(0); status.configure(text="已删除值：" + n)
    lb.bind("<<ListboxSelect>>", show_key); vlb.bind("<<ListboxSelect>>", show_val)
    for lab, cb in (("新建值", add_val), ("修改", apply_val), ("删除值", del_val)):
        XPButton(row, lab, command=cb, width=58, height=23).pack(side="left", padx=1)
    lb.selection_set(0); refresh_vals(0)


def build_sysrestore(win, opts):
    app = win.app
    body, status = w7_tool_shell(win, "系统还原", "创建还原点并恢复到以前的状态")
    top = tk.Frame(body, bg="#F3F6FA"); top.pack(fill="x")
    lb = w7_tool_list(body, height=12, width=60); lb.pack(fill="both", expand=True, pady=4)
    points = []
    def refresh():
        lb.delete(0, "end"); points.clear()
        for b in backup_list():
            points.append(b)
            lb.insert("end", "%s    %s    剩余 %d 天" % (b.get("created", ""), b.get("note", "系统备份"), int(b.get("days_left") or 0)))
        status.configure(text="系统还原 · 共有 %d 个还原点" % len(points))
    def create():
        res = backup_create(app, note="系统还原点")
        if res.get("ok") if isinstance(res, dict) else res:
            refresh(); status.configure(text="已创建系统还原点")
            app.msgbox("系统还原", "已创建新的系统还原点。\\n备份保留 10 天后自动删除。", "info")
        else:
            app.msgbox("系统还原", "创建还原点失败：%s" % ((res or {}).get("error") if isinstance(res, dict) else res), "error")
    def restore():
        s = lb.curselection()
        if not s:
            app.msgbox("系统还原", "请先选中一个还原点。", "info"); return
        b = points[s[0]]
        def done(v):
            if not v: return
            ok = backup_restore(app, b["path"])
            refresh(); status.configure(text="系统还原完成" if ok else "系统还原失败")
            app.msgbox("系统还原", "已还原到选中的还原点。" if ok else "还原失败，请检查备份文件。", "info" if ok else "error")
        app.msgbox("系统还原", "确定要还原到 %s 的系统还原点吗？\\n当前文件和设置会被备份内容替换。" % b.get("created", ""), "warn",
                   [("还原", True, True), ("取消", False, False)], on_result=done)
    XPButton(top, "创建还原点", command=create, width=90, height=24).pack(side="left", padx=2, pady=4)
    XPButton(top, "系统还原...", command=restore, width=90, height=24).pack(side="left", padx=2, pady=4)
    XPButton(top, "刷新", command=refresh, width=56, height=24).pack(side="left", padx=2, pady=4)
    refresh()


def build_defender(win, opts):
    app = win.app
    body, status = w7_tool_shell(win, "Windows Defender", "保护计算机免受恶意软件侵害")
    path, st = w7_tool_store(app, "Windows Defender", {"defs": "1.341.210", "quarantine": [], "history": []})
    if not isinstance(st, dict):
        st = {"defs": "1.341.210", "quarantine": [], "history": []}
    top = tk.Frame(body, bg="#F3F6FA"); top.pack(fill="x")
    info = tk.Label(body, text="", bg="#F3F6FA", fg="#163A70", font=F(10, True), anchor="w")
    info.pack(fill="x", pady=6)
    lb = w7_tool_list(body, height=12, width=64); lb.pack(fill="both", expand=True)
    cv = tk.Canvas(body, bg="#FFFFFF", height=16, highlightthickness=0)
    cv.pack(fill="x", pady=4)
    def refresh():
        lb.delete(0, "end")
        for q in st.get("quarantine", []):
            lb.insert("end", "隔离：" + str(q))
        for h in st.get("history", [])[-10:]:
            lb.insert("end", "记录：" + str(h))
        info.configure(text="病毒和间谍软件定义：%s    状态：实时保护已启用    隔离项目：%d" % (st.get("defs", "1.0"), len(st.get("quarantine", []))))
    def run_scan(full=False):
        files = w7_tool_files(app)
        if full:
            files = [(n, p) for r, ds, fs in os.walk(app.fs_root) for n in fs for p in [os.path.join(r, n)]]
        cv.delete("all"); cv.create_rectangle(0, 5, 0, 15, fill="#2E8B57", outline="")
        def step(i=0):
            if not win.alive: return
            if i >= len(files):
                cv.delete("all"); cv.create_rectangle(0, 5, max(10, cv.winfo_width()), 15, fill="#2E8B57", outline="")
                status.configure(text="扫描完成，共扫描 %d 个文件，未发现问题。" % len(files))
                play_sound("ding"); return
            n, p = files[i]
            try:
                bad = False
                if os.path.splitext(n)[1].lower() in (".exe", ".bat", ".cmd", ".scr") or "virus" in n.lower() or "trojan" in n.lower():
                    bad = True
                if os.path.getsize(p) < 200000:
                    try:
                        if "EICAR-STANDARD-ANTIVIRUS-TEST-FILE" in open(p, "rb").read().decode("utf-8", "ignore"):
                            bad = True
                    except Exception:
                        pass
                if bad:
                    qd = os.path.join(app.doc_dir(), "系统工具", "隔离区"); os.makedirs(qd, exist_ok=True)
                    dst = os.path.join(qd, os.path.basename(p))
                    try: shutil.move(p, dst)
                    except Exception: pass
                    st.setdefault("quarantine", []).append("%s -> %s" % (n, dst)); st.setdefault("history", []).append("%s 发现威胁并隔离" % time.strftime("%H:%M:%S"))
                    w7_tool_save(path, st); refresh()
            except Exception:
                pass
            frac = (i + 1) / float(max(1, len(files)))
            cv.delete("all"); cv.create_rectangle(0, 5, max(10, int(cv.winfo_width() * frac)), 15, fill="#2E8B57", outline="")
            status.configure(text="正在扫描 %d/%d：%s" % (i + 1, len(files), n))
            win.after(15, lambda: step(i + 1))
        step(0)
    def update_defs():
        st["defs"] = time.strftime("%y.%m.%d.01")
        w7_tool_save(path, st); refresh(); status.configure(text="病毒和间谍软件定义已更新到 " + st["defs"])
    def remove_q():
        s = lb.curselection()
        if not s: return
        st.setdefault("quarantine", []).pop(0)
        w7_tool_save(path, st); refresh(); status.configure(text="已删除隔离项目")
    for lab, cb in (("快速扫描", lambda: run_scan(False)), ("完全扫描", lambda: run_scan(True)),
                    ("更新定义", update_defs), ("删除隔离项", remove_q)):
        XPButton(top, lab, command=cb, width=84, height=24).pack(side="left", padx=2, pady=4)
    refresh()


def build_firewall(win, opts):
    app = win.app
    body, status = w7_tool_shell(win, "Windows 防火墙", "管理入站和出站连接规则")
    path, st = w7_tool_store(app, "防火墙", {"enabled": True, "rules": [{"name": "Internet Explorer", "port": "80/443", "action": "允许"}, {"name": "Windows Media Player", "port": "554", "action": "允许"}]})
    if not isinstance(st, dict):
        st = {"enabled": True, "rules": []}
    top = tk.Frame(body, bg="#F3F6FA"); top.pack(fill="x")
    state_lbl = tk.Label(top, text="", bg="#F3F6FA", fg="#163A70", font=F(11, True))
    state_lbl.pack(side="left", padx=6)
    lb = w7_tool_list(body, height=11, width=62); lb.pack(fill="both", expand=True, pady=4)
    row = tk.Frame(body, bg="#F3F6FA"); row.pack(fill="x", pady=4)
    name_e = tk.Entry(row, font=F(9), width=16); name_e.pack(side="left", padx=2); name_e.insert(0, "新规则")
    port_e = tk.Entry(row, font=F(9), width=8); port_e.pack(side="left", padx=2); port_e.insert(0, "8080")
    act_var = tk.StringVar(value="允许")
    tk.OptionMenu(row, act_var, "允许", "阻止").pack(side="left", padx=2)
    def refresh():
        lb.delete(0, "end")
        for r in st.get("rules", []):
            lb.insert("end", "%-22s 端口 %-10s %s" % (r.get("name", ""), r.get("port", ""), r.get("action", "")))
        state_lbl.configure(text="Windows 防火墙：%s" % ("已启用" if st.get("enabled", True) else "已关闭"))
        status.configure(text="共 %d 条规则" % len(st.get("rules", [])))
    def toggle():
        st["enabled"] = not st.get("enabled", True); w7_tool_save(path, st); refresh(); status.configure(text="防火墙已" + ("启用" if st["enabled"] else "关闭"))
    def add_rule():
        st.setdefault("rules", []).append({"name": name_e.get().strip() or "新规则", "port": port_e.get().strip() or "80", "action": act_var.get()})
        w7_tool_save(path, st); refresh(); status.configure(text="已添加防火墙规则")
    def del_rule():
        s = lb.curselection()
        if not s: return
        st["rules"].pop(s[0]); w7_tool_save(path, st); refresh(); status.configure(text="已删除规则")
    XPButton(row, "启用/关闭", command=toggle, width=80, height=24).pack(side="left", padx=2)
    XPButton(row, "添加规则", command=add_rule, width=74, height=24).pack(side="left", padx=2)
    XPButton(row, "删除规则", command=del_rule, width=74, height=24).pack(side="left", padx=2)
    refresh()


def build_bitlocker(win, opts):
    app = win.app
    body, status = w7_tool_shell(win, "BitLocker 驱动器加密", "加密磁盘驱动器并生成恢复密钥")
    path, st = w7_tool_store(app, "BitLocker", {"drives": {}})
    if not isinstance(st, dict):
        st = {"drives": {}}
    top = tk.Frame(body, bg="#F3F6FA"); top.pack(fill="x")
    drv = tk.StringVar(value="C:")
    tk.Label(top, text="驱动器：", bg="#F3F6FA", font=F(9)).pack(side="left")
    for d in ("C:", "D:"):
        tk.Radiobutton(top, text=d, variable=drv, value=d, bg="#F3F6FA", font=F(9)).pack(side="left", padx=3)
    tk.Label(top, text="密码：", bg="#F3F6FA", font=F(9)).pack(side="left", padx=(10, 2))
    pw = tk.Entry(top, show="*", font=F(9), width=18); pw.pack(side="left"); pw.insert(0, "Win7@2026")
    info = tk.Label(body, text="", bg="#F3F6FA", fg="#163A70", font=F(10), justify="left", anchor="w")
    info.pack(fill="x", pady=8)
    cv = tk.Canvas(body, bg="#FFFFFF", height=20, highlightthickness=0); cv.pack(fill="x", pady=4)
    key_txt = tk.Text(body, height=4, font=Fm(9), bg="#FFFFFF")
    key_txt.pack(fill="x", pady=4)
    def refresh():
        k = drv.get(); d = st["drives"].get(k, {})
        info.configure(text="驱动器 %s：%s\\n加密状态：%s\\n恢复密钥：%s\\n创建时间：%s" % (
            k, "本地磁盘", "已加密（BitLocker 已开启）" if d.get("encrypted") else "未加密",
            d.get("key", "尚未生成"), d.get("time", "-")))
        key_txt.delete("1.0", "end"); key_txt.insert("1.0", d.get("key", ""))
    def encrypt():
        k = drv.get()
        if not pw.get().strip():
            app.msgbox("BitLocker", "请输入驱动器密码。", "warn"); return
        frac = [0.0]
        def step():
            if not win.alive: return
            frac[0] += 0.1
            cv.delete("all"); cv.create_rectangle(0, 8, max(8, int(cv.winfo_width() * min(1.0, frac[0]))), 18, fill="#2E74B5", outline="")
            if frac[0] >= 1.0:
                key = "-".join("%06d" % (int(time.time() * 1000) % 1000000) for _ in range(8))
                st["drives"][k] = {"encrypted": True, "key": key, "time": time.strftime("%Y-%m-%d %H:%M:%S")}
                w7_tool_save(path, st); refresh(); status.configure(text="驱动器 %s 加密完成" % k); return
            win.after(90, step)
        step()
    def decrypt():
        k = drv.get()
        if k in st["drives"]:
            st["drives"].pop(k, None); w7_tool_save(path, st); refresh(); status.configure(text="驱动器 %s 已解密" % k)
    def copy_key():
        try:
            app.root.clipboard_clear(); app.root.clipboard_append(st["drives"].get(drv.get(), {}).get("key", ""))
            status.configure(text="恢复密钥已复制")
        except Exception:
            pass
    bar = tk.Frame(body, bg="#F3F6FA"); bar.pack(fill="x", pady=6)
    XPButton(bar, "启用 BitLocker", command=encrypt, width=100, height=24).pack(side="left", padx=2)
    XPButton(bar, "关闭 BitLocker", command=decrypt, width=100, height=24).pack(side="left", padx=2)
    XPButton(bar, "复制恢复密钥", command=copy_key, width=96, height=24).pack(side="left", padx=2)
    for w in (win.content,):
        pass
    refresh()
    win.extra["refresh"] = refresh


def build_credmgr(win, opts):
    app = win.app
    body, status = w7_tool_shell(win, "凭据管理器", "管理 Windows 保存的凭据")
    path, st = w7_tool_store(app, "凭据管理器", {"items": [{"target": "home.microsoft.com", "user": "Administrator", "pass": "password", "kind": "网页凭据"}]})
    if not isinstance(st, dict) or not isinstance(st.get("items"), list):
        st = {"items": []}
    lb = w7_tool_list(body, height=8, width=56); lb.pack(fill="x", pady=2)
    form = tk.Frame(body, bg="#F3F6FA"); form.pack(fill="x", pady=4)
    tk.Label(form, text="目标", bg="#F3F6FA", font=F(8)).grid(row=0, column=0, sticky="w")
    tk.Label(form, text="用户名", bg="#F3F6FA", font=F(8)).grid(row=0, column=1, sticky="w")
    tk.Label(form, text="密码", bg="#F3F6FA", font=F(8)).grid(row=0, column=2, sticky="w")
    te = tk.Entry(form, font=F(9), width=22); te.grid(row=1, column=0, padx=2)
    ue = tk.Entry(form, font=F(9), width=16); ue.grid(row=1, column=1, padx=2)
    pe = tk.Entry(form, font=F(9), width=16, show="*"); pe.grid(row=1, column=2, padx=2)
    cur = [-1]
    def refresh(sel=0):
        lb.delete(0, "end")
        for it in st["items"]:
            lb.insert("end", "%s   %s   %s" % (it.get("kind", "凭据"), it.get("target", ""), it.get("user", "")))
        if st["items"]:
            lb.selection_set(max(0, min(sel, len(st["items"]) - 1))); show()
    def show(e=None):
        s = lb.curselection()
        if not s: return
        cur[0] = s[0]; it = st["items"][s[0]]
        te.delete(0, "end"); te.insert(0, it.get("target", ""))
        ue.delete(0, "end"); ue.insert(0, it.get("user", ""))
        pe.delete(0, "end"); pe.insert(0, it.get("pass", ""))
    def add():
        cur[0] = -1; te.delete(0, "end"); ue.delete(0, "end"); pe.delete(0, "end"); status.configure(text="输入新凭据后点击保存")
    def save():
        it = {"target": te.get().strip(), "user": ue.get().strip(), "pass": pe.get(), "kind": "网页凭据"}
        if not it["target"]: return
        if 0 <= cur[0] < len(st["items"]): st["items"][cur[0]] = it
        else: st["items"].append(it); cur[0] = len(st["items"]) - 1
        w7_tool_save(path, st); refresh(cur[0]); status.configure(text="凭据已保存")
    def delete():
        s = lb.curselection()
        if not s: return
        st["items"].pop(s[0]); w7_tool_save(path, st); refresh(); status.configure(text="凭据已删除")
    lb.bind("<<ListboxSelect>>", show)
    bar = tk.Frame(form, bg="#F3F6FA"); bar.grid(row=2, column=0, columnspan=3, pady=6)
    XPButton(bar, "新建", command=add, width=62, height=24).pack(side="left", padx=2)
    XPButton(bar, "保存", command=save, width=62, height=24).pack(side="left", padx=2)
    XPButton(bar, "删除", command=delete, width=62, height=24).pack(side="left", padx=2)
    refresh()


def build_easytransfer(win, opts):
    import zipfile
    app = win.app
    body, status = w7_tool_shell(win, "Windows 轻松传送", "导出或导入模拟器用户数据")
    top = tk.Frame(body, bg="#F3F6FA"); top.pack(fill="x")
    dest = os.path.join(app.doc_dir(), "Windows Easy Transfer")
    os.makedirs(dest, exist_ok=True)
    lb = w7_tool_list(body, height=10, width=64); lb.pack(fill="both", expand=True, pady=4)
    def refresh():
        lb.delete(0, "end")
        try:
            for n in sorted(os.listdir(dest)):
                if n.endswith(".easytransfer"):
                    lb.insert("end", n)
        except Exception:
            pass
        if not lb.curselection() and lb.size():
            lb.selection_set(lb.curselection() or (0,))
        status.configure(text="传输文件目录：" + dest)
    def export():
        fn = "Win7_数据_%s.easytransfer" % time.strftime("%Y%m%d_%H%M%S")
        p = os.path.join(dest, fn)
        cnt = 0
        with zipfile.ZipFile(p, "w", zipfile.ZIP_DEFLATED) as z:
            for sub in ("我的文档", "桌面", "图片", "音乐", "视频"):
                base = os.path.join(app.fs_root, sub)
                for r, ds, fs in os.walk(base):
                    for f in fs:
                        fp = os.path.join(r, f)
                        try:
                            z.write(fp, os.path.relpath(fp, app.fs_root)); cnt += 1
                        except Exception:
                            pass
        refresh(); status.configure(text="已导出 %d 个文件到 %s" % (cnt, fn))
    def import_file():
        s = lb.curselection()
        if not s: return
        path = os.path.join(dest, lb.get(s[0]))
        try:
            with zipfile.ZipFile(path) as z:
                z.extractall(app.fs_root)
            refresh(); status.configure(text="已导入：" + os.path.basename(path))
            app.msgbox("Windows 轻松传送", "文件和设置已导入 Windows 7 模拟器。", "info")
        except Exception as exc:
            app.msgbox("Windows 轻松传送", "导入失败：%s" % exc, "error")
    for lab, cb in (("导出我的数据", export), ("导入所选文件", import_file), ("刷新", refresh)):
        XPButton(top, lab, command=cb, width=94, height=24).pack(side="left", padx=2, pady=4)
    refresh()


def build_anytimeupgrade(win, opts):
    app = win.app
    body, status = w7_tool_shell(win, "Windows Anytime Upgrade", "输入产品密钥升级 Windows 7 版本")
    path, st = w7_tool_store(app, "Anytime Upgrade", {"edition": str(app.save.get("win7_edition") or "Ultimate")})
    top = tk.Frame(body, bg="#F3F6FA"); top.pack(fill="x", pady=6)
    tk.Label(top, text="当前版本：Windows 7 %s" % st.get("edition", "Ultimate"), bg="#F3F6FA", font=F(10, True)).pack(anchor="w", padx=8)
    tk.Label(top, text="选择要升级到的版本：", bg="#F3F6FA", font=F(9)).pack(anchor="w", padx=8, pady=(8, 0))
    ed_var = tk.StringVar(value=st.get("edition", "Ultimate"))
    for v in ("Home Premium", "Professional", "Ultimate"):
        tk.Radiobutton(top, text="Windows 7 " + v, variable=ed_var, value=v, bg="#F3F6FA", font=F(9)).pack(anchor="w", padx=18)
    key_e = tk.Entry(top, font=F(10), width=32); key_e.pack(anchor="w", padx=8, pady=6); key_e.insert(0, "XXXXX-XXXXX-XXXXX-XXXXX-XXXXX")
    info = tk.Label(body, text="", bg="#F3F6FA", fg="#163A70", font=F(10), anchor="w", justify="left")
    info.pack(fill="x", pady=8)
    cv = tk.Canvas(body, bg="#FFFFFF", height=20, highlightthickness=0); cv.pack(fill="x", pady=4)
    def do_upgrade():
        target = ed_var.get()
        frac = [0.0]
        def step():
            if not win.alive: return
            frac[0] += 0.1
            cv.delete("all"); cv.create_rectangle(0, 8, max(8, int(cv.winfo_width() * min(1.0, frac[0]))), 18, fill="#2E74B5", outline="")
            if frac[0] >= 1.0:
                st["edition"] = target; w7_tool_save(path, st)
                app.save["win7_edition"] = target
                try: app.persist(force=True)
                except Exception: pass
                info.configure(text="升级完成：Windows 7 %s\\n请重新启动计算机使更改生效。" % target)
                status.configure(text="已升级到 Windows 7 " + target)
                app.msgbox("Windows Anytime Upgrade", "Windows 7 %s 升级完成。\\n请重新启动计算机使更改生效。" % target, "info")
                return
            win.after(110, step)
        step()
    XPButton(top, "下一步并升级", command=do_upgrade, width=110, height=26).pack(anchor="w", padx=8, pady=4)


def build_wsearch(win, opts):
    app = win.app
    body, status = w7_tool_shell(win, "Windows 搜索", "搜索程序、文档和模拟器文件")
    top = tk.Frame(body, bg="#F3F6FA"); top.pack(fill="x", pady=4)
    ent = tk.Entry(top, font=F(11), bg="#FFFFFF")
    ent.pack(side="left", fill="x", expand=True, padx=(0, 4))
    ent.insert(0, "")
    lb = w7_tool_list(body, height=14, width=72); lb.pack(fill="both", expand=True, pady=4)
    results = []
    def search(*_):
        q = ent.get().strip().lower()
        lb.delete(0, "end"); results.clear()
        if not q:
            status.configure(text="输入关键词开始搜索"); return
        for aid, d in APP_REG.items():
            t = str(d.get("title") or "")
            if q in t.lower() or q in aid.lower():
                results.append(("app", aid, t)); lb.insert("end", "[程序] " + t)
        for n, p in w7_tool_files(app):
            if q in n.lower():
                results.append(("file", p, n)); lb.insert("end", "[文件] " + n)
        status.configure(text="搜索“%s”：找到 %d 个结果" % (ent.get(), len(results)))
    def open_sel(_=None):
        s = lb.curselection()
        if not s: return
        kind, target, _n = results[s[0]]
        if kind == "app": app.open_app(target)
        else:
            ext = os.path.splitext(target)[1].lower()
            if ext in W7_IMAGE_EXT:
                app.open_app("imageviewer", path=target)
            elif ext in (".mp3", ".wav", ".mp4", ".avi"):
                app.open_app("wmp")
            else:
                app.open_app("notepad", path=target)
    ent.bind("<Return>", search)
    lb.bind("<Double-Button-1>", open_sel)
    XPButton(top, "搜索", command=search, width=64, height=25).pack(side="left", padx=2)
    enter_help = tk.Label(body, text="可搜索：记事本、画图、控制面板、磁盘清理，以及模拟器中的文档、图片、音乐和视频", bg="#F3F6FA", fg="#6B7C90", font=F(8), anchor="w")
    enter_help.pack(fill="x", pady=(4, 0))
    status.configure(text="Windows 搜索 · 输入关键词后按 Enter")



def build_rdp(win, opts):
    app = win.app
    body, status = w7_tool_shell(win, "远程桌面连接", "连接到另一台计算机的远程桌面")
    form = tk.Frame(body, bg="#F3F6FA"); form.pack(fill="x", pady=8)
    tk.Label(form, text="计算机：", bg="#F3F6FA", font=F(9)).grid(row=0, column=0, sticky="e", pady=4)
    ce = tk.Entry(form, font=F(10), width=30); ce.grid(row=0, column=1, sticky="w"); ce.insert(0, "192.168.1.100")
    tk.Label(form, text="用户名：", bg="#F3F6FA", font=F(9)).grid(row=1, column=0, sticky="e", pady=4)
    ue = tk.Entry(form, font=F(10), width=30); ue.grid(row=1, column=1, sticky="w"); ue.insert(0, "Administrator")
    tk.Label(form, text="密码：", bg="#F3F6FA", font=F(9)).grid(row=2, column=0, sticky="e", pady=4)
    pe = tk.Entry(form, font=F(10), width=30, show="*"); pe.grid(row=2, column=1, sticky="w")
    cv = tk.Canvas(body, bg="#0B1E33", highlightthickness=0, height=200)
    cv.pack(fill="both", expand=True, pady=6)
    def connect():
        host = ce.get().strip()
        if not host:
            app.msgbox("远程桌面连接", "请输入计算机名或 IP 地址。", "warn"); return
        cv.delete("all")
        w, h = max(400, cv.winfo_width()), 180
        cv.create_rectangle(0, 0, w, h, fill="#0B1E33", outline="")
        cv.create_text(w // 2, h // 2 - 22, text="正在连接 %s ..." % host, fill="#FFFFFF", font=F(13, True))
        bar = cv.create_rectangle(w // 2 - 130, h // 2 + 12, w // 2 - 130, h // 2 + 24, fill="#4CD964", outline="")
        frac = [0.0]
        def step():
            if not win.alive: return
            frac[0] += 0.12
            cv.coords(bar, w // 2 - 130, h // 2 + 12, w // 2 - 130 + int(260 * min(1.0, frac[0])), h // 2 + 24)
            if frac[0] >= 1.0:
                cv.delete("all")
                cv.create_rectangle(0, 0, w, h, fill="#1D6F42", outline="")
                cv.create_text(w // 2, h // 2 - 20, text="已连接到 %s" % host, fill="#FFFFFF", font=F(14, True))
                cv.create_text(w // 2, h // 2 + 18, text="远程会话：%s  ·  分辨率 1400×900  ·  本地模拟远程桌面" % ue.get(), fill="#E6F4EA", font=F(9))
                status.configure(text="远程桌面会话已连接：" + host)
                play_sound("ding"); return
            win.after(85, step)
        step()
    bf = tk.Frame(body, bg="#F3F6FA"); bf.pack(fill="x", pady=4)
    XPButton(bf, "连接", command=connect, width=82, height=26).pack(side="left", padx=8)
    XPButton(bf, "断开", command=lambda: (cv.delete("all"), status.configure(text="已断开远程桌面连接")), width=82, height=26).pack(side="left", padx=2)


def build_powershell(win, opts):
    app = win.app
    body, status = w7_tool_shell(win, "Windows PowerShell", "Windows PowerShell 2.0", bg="#012456")
    out = tk.Text(body, bg="#012456", fg="#EEEEEE", insertbackground="#FFFFFF", font=Fm(10), wrap="word", relief="flat")
    out.pack(fill="both", expand=True)
    out.insert("end", "Windows PowerShell\\n版权所有 (C) 2009 Microsoft Corporation。保留所有权利。\\n\\n输入 help 查看可用命令。\\n\\n")
    row = tk.Frame(body, bg="#012456"); row.pack(fill="x", pady=(4, 0))
    ps = tk.Label(row, text="PS C:\\Users\\Administrator>", bg="#012456", fg="#FFFF00", font=Fm(10))
    ps.pack(side="left")
    ent = tk.Entry(row, bg="#012456", fg="#FFFFFF", insertbackground="#FFFFFF", font=Fm(10), relief="flat")
    ent.pack(side="left", fill="x", expand=True)
    ent.focus_set()
    hist = []
    def run(*_):
        cmd = ent.get().strip(); ent.delete(0, "end")
        if not cmd: return
        hist.append(cmd)
        out.insert("end", "PS C:\\Users\\Administrator> " + cmd + "\\n")
        c = cmd.lower()
        try:
            if c in ("cls", "clear", "clear-host"):
                out.delete("1.0", "end")
            elif c in ("help", "get-help"):
                out.insert("end", "可用命令：\\n  Get-Date       显示当前日期时间\\n  Get-Location   显示当前路径\\n  Get-Process    显示模拟进程\\n  Get-Service    显示服务状态\\n  Get-ChildItem  列出模拟器文件 (dir/ls)\\n  Get-ComputerInfo / systeminfo  系统信息\\n  ipconfig       网络配置\\n  whoami         当前用户\\n  echo 文本      输出文本\\n  calc 表达式    计算数学表达式\\n  start 应用ID   启动应用（notepad/paint/calc）\\n  ver            系统版本\\n")
            elif c in ("get-date", "date"):
                out.insert("end", time.strftime("%Y-%m-%d %H:%M:%S") + "\\n")
            elif c in ("get-location", "pwd"):
                out.insert("end", os.path.join(app.fs_root, "Users", "Administrator") + "\\n")
            elif c in ("get-process", "ps", "tasklist"):
                out.insert("end", "Handles  NPM(K)  PM(K)  WS(K)  CPU(s)  Id  ProcessName\\n-------  ------  -----  -----  ------  --  -----------\\n    128       9   5420  12880    0.42  1320  explorer\\n     96       7   4210   9650    0.18  1100  dwm\\n     88       6   3020   6120    0.07 %d  python\\n" % os.getpid())
            elif c in ("get-service", "services"):
                out.insert("end", "Status   Name               DisplayName\\n------   ----               -----------\\nRunning  AudioSrv           Windows Audio\\nRunning  Dhcp               DHCP Client\\nRunning  EventLog           Windows Event Log\\nRunning  Themes             Themes\\nStopped  Fax                Fax\\n")
            elif c in ("dir", "ls", "get-childitem", "gci"):
                out.insert("end", "    目录: C:\\\\Users\\\\Administrator\\n\\nMode   LastWriteTime      Length Name\\n----   -------------      ------ ----\\n")
                for n, p in w7_tool_files(app)[:30]:
                    try: sz = os.path.getsize(p)
                    except Exception: sz = 0
                    out.insert("end", "-----  %s  %8d %s\\n" % (time.strftime("%Y/%m/%d %H:%M", time.localtime(os.path.getmtime(p))), sz, n))
            elif c in ("systeminfo", "get-computerinfo"):
                mem, total = _w7_mem_mb()
                out.insert("end", "主机名:                 WIN7-PC\\nOS 名称:                Windows 7 Ultimate\\nOS 版本:                6.1.7601 Service Pack 1\\n系统类型:               x64-based PC\\n物理内存总量:           %d MB\\n可用物理内存:           %d MB\\n" % (total, total - mem))
            elif c == "ipconfig":
                out.insert("end", "Windows IP 配置\\n\\n以太网适配器 本地连接:\\n   连接特定 DNS 后缀 . : localdomain\\n   IPv4 地址 . . . . . . . : 192.168.1.88\\n   子网掩码 . . . . . . . : 255.255.255.0\\n   默认网关 . . . . . . . : 192.168.1.1\\n")
            elif c == "whoami":
                out.insert("end", "win7-pc\\\\administrator\\n")
            elif c == "ver":
                out.insert("end", "Microsoft Windows [版本 6.1.7601]\\n")
            elif c.startswith("echo "):
                out.insert("end", cmd[5:] + "\\n")
            elif c.startswith("calc "):
                ex = cmd[5:].strip()
                if re.fullmatch(r"[0-9eE+\\-*/().% ]+", ex):
                    out.insert("end", str(eval(ex, {"__builtins__": {}}, {})) + "\\n")
                else:
                    out.insert("end", "表达式无效。\\n")
            elif c.startswith("start "):
                aid = cmd.split(None, 1)[1].strip()
                amap = {"notepad": "notepad", "paint": "mspaint", "calc": "calc", "explorer": "explorer"}
                real = amap.get(aid.lower(), aid)
                if real in APP_REG:
                    app.open_app(real); out.insert("end", "已启动 " + aid + "\\n")
                else:
                    out.insert("end", "找不到应用：" + aid + "\\n")
            else:
                out.insert("end", "%s : 无法将“%s”项识别为 cmdlet、函数、脚本文件或可运行程序的名称。\\n" % (cmd.split()[0], cmd.split()[0]))
        except Exception as exc:
            out.insert("end", "错误：" + str(exc) + "\\n")
        out.see("end"); status.configure(text="PowerShell 就绪")
    ent.bind("<Return>", run)
    ent.bind("<Up>", lambda e: (ent.delete(0, "end"), ent.insert(0, hist[-1])) if hist else None)
    def key(e):
        if e.keysym in ("Return",):
            run()
        return "break"
    ent.bind("<Return>", lambda e: run() or "break")
    status.configure(text="Windows PowerShell 2.0")


def build_magnifier(win, opts):
    app = win.app
    body, status = w7_tool_shell(win, "放大镜", "放大屏幕区域（跟随鼠标）")
    zoom = [2]
    cv = tk.Canvas(body, bg="#000000", highlightthickness=0, height=250); cv.pack(fill="both", expand=True, pady=4)
    info = tk.Label(body, text="放大镜已启动：将鼠标移到要查看的区域，窗口会显示放大画面。", bg="#F3F6FA", fg="#163A70", font=F(9), anchor="w")
    info.pack(fill="x", pady=2)
    top = tk.Toplevel(app.root)
    top.title("放大镜视图")
    top.attributes("-topmost", True)
    try: top.geometry("360x300+40+40")
    except Exception: pass
    top.configure(bg="#000000")
    tcv = tk.Canvas(top, bg="#000000", highlightthickness=0); tcv.pack(fill="both", expand=True)
    lab = tk.Label(top, text="放大镜视图（跟随鼠标）", bg="#0B1E33", fg="#FFFFFF", font=F(8)); lab.pack(fill="x")
    st = {"on": True, "photo": None}
    def stop():
        st["on"] = False
        try: top.destroy()
        except Exception: pass
        win.extra["stop"] = lambda: None
    def close_win():
        stop()
        try: win.close()
        except Exception: pass
    win.extra["stop"] = stop
    win.before_close = stop
    try: top.protocol("WM_DELETE_WINDOW", lambda: setattr(st, "on", False))
    except Exception: pass
    def upd():
        if not win.alive or not st["on"]:
            return
        try:
            if not top.winfo_exists():
                st["on"] = False; return
            x = app.root.winfo_pointerx(); y = app.root.winfo_pointery()
            sw, sh = app.root.winfo_screenwidth(), app.root.winfo_screenheight()
            z = zoom[0]; ww, hh = 150 // z * 2, 130 // z * 2
            x0 = max(0, min(sw - ww, x - ww // 2)); y0 = max(0, min(sh - hh, y - hh // 2))
            try:
                from PIL import ImageGrab, ImageTk
                im = ImageGrab.grab(bbox=(x0, y0, x0 + ww, y0 + hh))
                im = im.resize((ww * z, hh * z))
                ph = ImageTk.PhotoImage(im)
                st["photo"] = ph
                tcv.delete("all")
                tcv.create_image(0, 0, image=ph, anchor="nw")
                cv.delete("all")
                cv.create_image(0, 0, image=ph, anchor="nw")
            except Exception:
                tcv.delete("all")
                tcv.create_text(180, 140, text="放大区域 %d,%d  ×%d\\n（当前环境无法抓屏，显示放大坐标）" % (x, y, z), fill="#FFFFFF", justify="center")
            status.configure(text="放大镜 ×%d · 鼠标 (%d, %d)" % (z, x, y))
        except Exception:
            pass
        win.after(220, upd)
    def zoom_in():
        zoom[0] = min(8, zoom[0] + 1); status.configure(text="放大镜 ×%d" % zoom[0])
    def zoom_out():
        zoom[0] = max(1, zoom[0] - 1); status.configure(text="放大镜 ×%d" % zoom[0])
    bar = tk.Frame(body, bg="#F3F6FA"); bar.pack(fill="x", pady=2)
    XPButton(bar, "放大", command=zoom_in, width=60, height=24).pack(side="left", padx=2)
    XPButton(bar, "缩小", command=zoom_out, width=60, height=24).pack(side="left", padx=2)
    XPButton(bar, "关闭放大镜", command=close_win, width=94, height=24).pack(side="left", padx=2)
    upd()


def build_osk(win, opts):
    app = win.app
    body, status = w7_tool_shell(win, "屏幕键盘", "使用鼠标点击屏幕键盘输入文字")
    ta = tk.Text(body, height=5, font=F(12), bg="#FFFFFF")
    ta.pack(fill="x", pady=(0, 6))
    ta.insert("1.0", "在此输入，或点击其他窗口的输入框...")
    kb = tk.Frame(body, bg="#E3ECF7"); kb.pack(fill="both", expand=True)
    shift = [False]
    rows = ["1234567890-=", "QWERTYUIOP[]", "ASDFGHJKL;'", "ZXCVBNM,./"]
    cur = [ta]
    def on_focus(e):
        cur[0] = e.widget
    def set_target(w):
        cur[0] = w
    ta.bind("<FocusIn>", on_focus)
    def press(ch):
        w = cur[0]
        try:
            if w and w.winfo_exists():
                w.focus_set()
                if ch == "BACK":
                    if isinstance(w, tk.Text):
                        idx = w.index("insert"); w.delete("%s-1c" % idx, idx)
                    else:
                        p = w.index("insert")
                        if p > 0: w.delete(p - 1, p)
                elif ch == "ENTER":
                    if isinstance(w, tk.Text): w.insert("insert", "\\n")
                    else:
                        try: w.event_generate("<Return>")
                        except Exception: pass
                elif ch == "SPACE":
                    w.insert("insert", " ")
                elif ch == "TAB":
                    if isinstance(w, tk.Text): w.insert("insert", "    ")
                elif ch == "SHIFT":
                    shift[0] = not shift[0]
                    for b in letter_keys: b.configure(text=b.cget("text").swapcase())
                    status.configure(text="Shift " + ("开启" if shift[0] else "关闭"))
                else:
                    w.insert("insert", ch)
            status.configure(text="已输入：" + ch)
        except Exception:
            pass
    letter_keys = []
    for r, row in enumerate(rows):
        f = tk.Frame(kb, bg="#E3ECF7"); f.pack(pady=3)
        if r == 3:
            for t, ch in (("Tab", "TAB"), ("Caps", "CAPS"), ("Shift", "SHIFT")):
                b = tk.Button(f, text=t, command=lambda c=ch: press(c), width=6, height=2, font=F(8), bg="#F7FAFF")
                b.pack(side="left", padx=2)
                if t == "Shift": letter_keys.append(b)
        for ch in row:
            b = tk.Button(f, text=ch, command=lambda c=ch: press(c), width=3, height=2, font=F(9), bg="#FFFFFF")
            b.pack(side="left", padx=1)
            if r in (1, 2, 3) and ch.isalpha(): letter_keys.append(b)
        if r == 3:
            b = tk.Button(f, text="Shift", command=lambda: press("SHIFT"), width=6, height=2, font=F(8), bg="#F7FAFF")
            b.pack(side="left", padx=2); letter_keys.append(b)
    f = tk.Frame(kb, bg="#E3ECF7"); f.pack(pady=3)
    for t, ch, wd in (("Win", "WIN", 4), ("Alt", "ALT", 4), ("空格", "SPACE", 18), ("Alt", "ALT", 4), ("Enter", "ENTER", 6), ("退格", "BACK", 6)):
        tk.Button(f, text=t, command=lambda c=ch: press(c), width=wd, height=2, font=F(8), bg="#F7FAFF").pack(side="left", padx=2)
    status.configure(text="屏幕键盘就绪 · 点击按键输入到当前焦点输入框")


def build_narrator(win, opts):
    app = win.app
    body, status = w7_tool_shell(win, "讲述人", "朗读屏幕文本（本地提示音模拟）")
    path, st = w7_tool_store(app, "讲述人", {"on": False, "speed": 50, "volume": 80, "voice": "Microsoft Anna - English (United States)"})
    if not isinstance(st, dict):
        st = {"on": False, "speed": 50, "volume": 80, "voice": "Microsoft Anna"}
    top = tk.Frame(body, bg="#F3F6FA"); top.pack(fill="x", pady=6)
    tk.Label(top, text="语音：", bg="#F3F6FA", font=F(9)).pack(side="left")
    vv = tk.StringVar(value=st.get("voice", "Microsoft Anna"))
    tk.OptionMenu(top, vv, "Microsoft Anna - English (United States)", "Microsoft Lili - Chinese (Simplified)").pack(side="left", padx=2)
    tk.Label(top, text="速度", bg="#F3F6FA", font=F(9)).pack(side="left", padx=(10, 0))
    sv = tk.Scale(top, from_=0, to=100, orient="horizontal", length=140, bg="#F3F6FA", highlightthickness=0)
    sv.set(st.get("speed", 50)); sv.pack(side="left")
    tk.Label(top, text="音量", bg="#F3F6FA", font=F(9)).pack(side="left")
    vol = tk.Scale(top, from_=0, to=100, orient="horizontal", length=140, bg="#F3F6FA", highlightthickness=0)
    vol.set(st.get("volume", 80)); vol.pack(side="left")
    box = tk.Text(body, height=10, font=F(10), bg="#FFFFFF", wrap="word")
    box.pack(fill="both", expand=True, pady=4)
    box.insert("1.0", "讲述人会朗读当前页面和输入框中的内容。\\n点击下方“朗读当前内容”可测试。\\n")
    info = tk.Label(body, text="", bg="#F3F6FA", fg="#163A70", font=F(9), anchor="w")
    info.pack(fill="x", pady=4)
    on = [bool(st.get("on"))]
    def update_btn():
        btn.text = "停止讲述" if on[0] else "开始讲述"
        try: btn._redraw()
        except Exception: pass
    def speak(txt=None):
        msg = txt if txt is not None else (box.get("1.0", "end-1c") or "讲述人已就绪")
        info.configure(text="正在朗读：" + msg[:120].replace("\\n", " "))
        try:
            if on[0] or txt is not None:
                app.root.bell()
        except Exception:
            pass
        status.configure(text="讲述人：" + ("开启" if on[0] else "关闭"))
    def toggle():
        on[0] = not on[0]
        st["on"] = on[0]; w7_tool_save(path, st)
        update_btn()
        if on[0]:
            speak("讲述人已开启")
        else:
            info.configure(text="讲述人已关闭"); status.configure(text="讲述人已关闭")
    def save_cfg():
        st["speed"] = sv.get(); st["volume"] = vol.get(); st["voice"] = vv.get(); w7_tool_save(path, st)
        status.configure(text="讲述人设置已保存")
    bar = tk.Frame(body, bg="#F3F6FA"); bar.pack(fill="x", pady=2)
    btn = XPButton(bar, "开始讲述", command=toggle, width=84, height=24); btn.pack(side="left", padx=2)
    XPButton(bar, "朗读当前内容", command=lambda: speak(), width=100, height=24).pack(side="left", padx=2)
    XPButton(bar, "保存设置", command=save_cfg, width=76, height=24).pack(side="left", padx=2)
    update_btn()


def build_speechrec(win, opts):
    app = win.app
    body, status = w7_tool_shell(win, "Windows 语音识别", "用语音命令控制计算机（本地模拟）")
    path, st = w7_tool_store(app, "语音识别", {"commands": ["打开记事本", "打开画图", "打开计算器", "打开资源管理器", "显示桌面"]})
    top = tk.Frame(body, bg="#F3F6FA"); top.pack(fill="x", pady=4)
    state = tk.Label(body, text="语音识别已停止", bg="#F3F6FA", fg="#163A70", font=F(11, True), anchor="w")
    state.pack(fill="x", pady=4)
    out = tk.Text(body, height=9, font=F(9), bg="#FFFFFF", wrap="word"); out.pack(fill="both", expand=True, pady=4)
    row = tk.Frame(body, bg="#F3F6FA"); row.pack(fill="x", pady=4)
    ent = tk.Entry(row, font=F(10), width=28); ent.pack(side="left", padx=2); ent.insert(0, "打开记事本")
    on = [False]
    def execute(cmd):
        cmd = cmd.strip()
        mp = (("记事本", "notepad"), ("画图", "mspaint"), ("计算器", "calc"), ("资源管理器", "explorer"),
              ("控制面板", "control"), ("任务管理器", "taskmgr"), ("便笺", "stickynotes"), ("截图", "snipping"))
        out.insert("end", "你说：" + cmd + "\\n")
        for k, aid in mp:
            if k in cmd and ("打开" in cmd or "启动" in cmd or k == cmd):
                out.insert("end", "系统：正在打开 " + k + " ...\\n")
                try: app.open_app(aid)
                except Exception: pass
                break
        else:
            if "显示桌面" in cmd:
                out.insert("end", "系统：显示桌面\\n")
            elif "关闭" in cmd:
                out.insert("end", "系统：已执行关闭命令\\n")
            else:
                out.insert("end", "系统：无法识别该命令，请尝试“打开记事本”。\\n")
        out.see("end"); status.configure(text="语音识别：" + cmd)
    def toggle():
        on[0] = not on[0]
        btn.configure(text="停止听写" if on[0] else "开始听写")
        state.configure(text="正在聆听（本地模拟）..." if on[0] else "语音识别已停止")
        status.configure(text="语音识别已" + ("启动" if on[0] else "停止"))
    def say():
        if not on[0]:
            out.insert("end", "系统：请先点击“开始听写”。\\n"); out.see("end"); return
        c = ent.get().strip()
        if c: execute(c)
    btn = XPButton(top, "开始听写", command=toggle, width=86, height=26); btn.pack(side="left", padx=2)
    XPButton(top, "模拟说这句话", command=say, width=104, height=26).pack(side="left", padx=2)
    XPButton(row, "发送", command=say, width=62, height=24).pack(side="left", padx=2)
    ent.bind("<Return>", lambda e: say())
    out.insert("end", "语音识别命令示例：" + "、".join(st.get("commands", [])) + "\\n")


def build_synccenter(win, opts):
    app = win.app
    body, status = w7_tool_shell(win, "同步中心", "管理同步项目与离线文件")
    path, st = w7_tool_store(app, "同步中心", {"items": [{"name": "脱机文件", "status": "已同步", "time": "-"}, {"name": "我的文档同步", "status": "需要同步", "time": "-"}]})
    if not isinstance(st, dict) or not isinstance(st.get("items"), list):
        st = {"items": []}
    lb = w7_tool_list(body, height=11, width=64); lb.pack(fill="both", expand=True, pady=4)
    top = tk.Frame(body, bg="#F3F6FA"); top.pack(fill="x")
    cur = [-1]
    def refresh():
        lb.delete(0, "end")
        for it in st["items"]:
            lb.insert("end", "%-18s  %-10s  %s" % (it.get("name", ""), it.get("status", ""), it.get("time", "")))
        status.configure(text="同步中心 · %d 个同步项目" % len(st["items"]))
    def add_pair():
        d = tk.Toplevel(win); d.title("添加同步项目"); d.geometry("300x160")
        tk.Label(d, text="同步项目名称：").pack(anchor="w", padx=10, pady=(10, 0))
        e = tk.Entry(d); e.pack(fill="x", padx=10); e.insert(0, "文件夹同步_%d" % (len(st["items"]) + 1))
        def ok():
            nm = e.get().strip() or "新同步项目"
            st["items"].append({"name": nm, "status": "需要同步", "time": "-"})
            w7_tool_save(path, st); d.destroy(); refresh(); status.configure(text="已添加同步项目：" + nm)
        XPButton(d, "确定", command=ok, width=70, height=24).pack(pady=10)
    def sync_now():
        s = lb.curselection()
        targets = [s[0]] if s else list(range(len(st["items"])))
        if not targets: return
        frac = [0]
        def step():
            if not win.alive: return
            if frac[0] < len(targets):
                it = st["items"][targets[frac[0]]]
                it["status"] = "正在同步"; it["time"] = time.strftime("%Y-%m-%d %H:%M:%S")
                refresh(); frac[0] += 1; win.after(160, step)
            else:
                for i in targets: st["items"][i]["status"] = "已同步"
                w7_tool_save(path, st); refresh(); status.configure(text="同步完成 · %d 个项目已是最新" % len(targets)); play_sound("ding")
        step()
    def remove():
        s = lb.curselection()
        if not s: return
        st["items"].pop(s[0]); w7_tool_save(path, st); refresh()
    lb.bind("<<ListboxSelect>>", lambda e: cur.__setitem__(0, lb.curselection()[0] if lb.curselection() else -1))
    for lab, cb in (("添加项目", add_pair), ("立即同步", sync_now), ("删除项目", remove)):
        XPButton(top, lab, command=cb, width=84, height=24).pack(side="left", padx=2, pady=4)
    refresh()


def build_mobility(win, opts):
    app = win.app
    body, status = w7_tool_shell(win, "Windows 移动中心", "亮度 · 音量 · 无线网络 · 电池 · 电源")
    path, st = w7_tool_store(app, "移动中心", {"brightness": 80, "volume": int(getattr(app, "volume", 80)), "wifi": True, "airplane": False, "power": "平衡"})
    if not isinstance(st, dict):
        st = {"brightness": 80, "volume": 80, "wifi": True, "airplane": False, "power": "平衡"}
    pane = tk.Frame(body, bg="#F3F6FA"); pane.pack(fill="both", expand=True, padx=10, pady=8)
    tk.Label(pane, text="显示亮度", bg="#F3F6FA", font=F(9, True), anchor="w").pack(fill="x")
    br = tk.Scale(pane, from_=10, to=100, orient="horizontal", bg="#F3F6FA", highlightthickness=0)
    br.set(st.get("brightness", 80)); br.pack(fill="x", pady=(0, 8))
    tk.Label(pane, text="音量", bg="#F3F6FA", font=F(9, True), anchor="w").pack(fill="x")
    vo = tk.Scale(pane, from_=0, to=100, orient="horizontal", bg="#F3F6FA", highlightthickness=0)
    vo.set(st.get("volume", 80)); vo.pack(fill="x", pady=(0, 8))
    row = tk.Frame(pane, bg="#F3F6FA"); row.pack(fill="x", pady=4)
    wifi_b = tk.Label(row, text="无线网络：开", bg="#D6E9FF", font=F(9, True), width=18, relief="groove", cursor="hand2")
    wifi_b.pack(side="left", padx=(0, 6))
    air_b = tk.Label(row, text="飞行模式：关", bg="#E4ECF6", font=F(9, True), width=18, relief="groove", cursor="hand2")
    air_b.pack(side="left", padx=6)
    tk.Label(row, text="电源计划：", bg="#F3F6FA", font=F(9)).pack(side="left", padx=(12, 2))
    pv = tk.StringVar(value=st.get("power", "平衡"))
    tk.OptionMenu(row, pv, "节能", "平衡", "高性能").pack(side="left")
    info = tk.Label(pane, text="", bg="#F3F6FA", fg="#163A70", font=F(9), anchor="w", justify="left")
    info.pack(fill="x", pady=8)
    def save():
        st["brightness"] = br.get(); st["volume"] = vo.get(); st["wifi"] = st.get("wifi", True); st["airplane"] = st.get("airplane", False); st["power"] = pv.get()
        w7_tool_save(path, st)
        try:
            app.volume = int(vo.get()); app.save["volume"] = app.volume; app.persist(force=True)
        except Exception:
            pass
    def upd():
        wifi_b.configure(text="无线网络：" + ("开" if st.get("wifi", True) else "关"), bg="#D6E9FF" if st.get("wifi", True) else "#E4ECF6")
        air_b.configure(text="飞行模式：" + ("开" if st.get("airplane", False) else "关"), bg="#FFE0B2" if st.get("airplane", False) else "#E4ECF6")
        nets = "已连接：HomeWiFi-5G" if st.get("wifi", True) and not st.get("airplane", False) else "无线网络已关闭"
        info.configure(text="%s\\n电池：86%%（已接通电源）\\n当前电源计划：%s\\n亮度：%d%%  音量：%d%%" % (nets, st.get("power", "平衡"), br.get(), vo.get()))
        status.configure(text="移动中心设置已应用")
    def toggle_wifi(e=None):
        st["wifi"] = not st.get("wifi", True); save(); upd()
    def toggle_air(e=None):
        st["airplane"] = not st.get("airplane", False); save(); upd()
    def changed(v=None):
        save(); upd()
    wifi_b.bind("<Button-1>", toggle_wifi); air_b.bind("<Button-1>", toggle_air)
    br.configure(command=changed); vo.configure(command=changed)
    tk.Button(pane, text="应用设置", command=changed, font=F(9), bg="#E4ECF6").pack(anchor="w", pady=4)
    win.extra["refresh"] = upd
    upd()


def build_projection(win, opts):
    app = win.app
    body, status = w7_tool_shell(win, "连接到投影仪", "选择投影显示模式")
    path, st = w7_tool_store(app, "投影", {"mode": "仅计算机"})
    if not isinstance(st, dict):
        st = {"mode": "仅计算机"}
    cv = tk.Canvas(body, bg="#F3F6FA", height=150, highlightthickness=0); cv.pack(fill="x", pady=6)
    modes = ["仅计算机", "复制", "扩展", "仅投影仪"]
    mv = tk.StringVar(value=st.get("mode", "仅计算机"))
    def draw():
        cv.delete("all")
        w = max(420, cv.winfo_width())
        m = mv.get(); cx = w // 2
        cv.create_rectangle(cx - 120, 30, cx - 10, 105, outline="#2C5F9E", width=2, fill="#FFFFFF")
        cv.create_text(cx - 65, 118, text="计算机", fill="#23364D", font=F(9))
        cv.create_rectangle(cx + 10, 30, cx + 120, 105, outline="#2C5F9E", width=2, fill="#FFFFFF")
        cv.create_text(cx + 65, 118, text="投影仪", fill="#23364D", font=F(9))
        if m in ("复制", "仅投影仪"):
            cv.create_rectangle(cx + 18, 38, cx + 112, 97, fill="#BBD9FA", outline="")
            cv.create_text(cx + 65, 68, text="桌面镜像", fill="#123A6B", font=F(8))
        if m == "仅计算机":
            cv.create_rectangle(cx - 112, 38, cx - 18, 97, fill="#BBD9FA", outline="")
            cv.create_text(cx - 65, 68, text="桌面", fill="#123A6B", font=F(8))
        if m == "扩展":
            cv.create_rectangle(cx - 112, 38, cx - 18, 97, fill="#BBD9FA", outline="")
            cv.create_rectangle(cx + 18, 38, cx + 112, 97, fill="#D7EBCB", outline="")
            cv.create_text(cx - 65, 68, text="桌面 1", fill="#123A6B", font=F(8))
            cv.create_text(cx + 65, 68, text="桌面 2", fill="#2F5D2A", font=F(8))
    def apply():
        st["mode"] = mv.get(); w7_tool_save(path, st)
        app.save["projection"] = st["mode"]
        try: app.persist(force=True)
        except Exception: pass
        draw(); status.configure(text="投影模式：" + st["mode"])
    for m in modes:
        tk.Radiobutton(body, text=m, variable=mv, value=m, bg="#F3F6FA", font=F(10), command=apply).pack(anchor="w", padx=18)
    XPButton(body, "应用投影模式", command=apply, width=110, height=26).pack(anchor="w", padx=18, pady=8)
    win.after(40, draw)
    draw()


def build_useraccounts(win, opts):
    app = win.app
    body, status = w7_tool_shell(win, "用户账户", "管理计算机上的用户账户")
    path, st = w7_tool_store(app, "用户账户", {"users": [{"name": "Administrator", "type": "管理员", "pw": "", "pic": "pic1", "guest": False}]})
    if not isinstance(st, dict) or not isinstance(st.get("users"), list):
        st = {"users": [{"name": "Administrator", "type": "管理员", "pw": "", "pic": "pic1", "guest": False}]}
    lb = w7_tool_list(body, height=10, width=58); lb.pack(fill="both", expand=True, pady=4)
    form = tk.Frame(body, bg="#F3F6FA"); form.pack(fill="x", pady=4)
    tk.Label(form, text="用户名", bg="#F3F6FA", font=F(8)).grid(row=0, column=0, sticky="w")
    tk.Label(form, text="密码", bg="#F3F6FA", font=F(8)).grid(row=0, column=1, sticky="w")
    tk.Label(form, text="账户类型", bg="#F3F6FA", font=F(8)).grid(row=0, column=2, sticky="w")
    ne = tk.Entry(form, font=F(9), width=16); ne.grid(row=1, column=0, padx=2)
    pe = tk.Entry(form, font=F(9), width=14, show="*"); pe.grid(row=1, column=1, padx=2)
    tv = tk.StringVar(value="标准用户")
    tk.OptionMenu(form, tv, "管理员", "标准用户").grid(row=1, column=2, padx=2)
    cur = [-1]
    def refresh(sel=0):
        lb.delete(0, "end")
        for u in st["users"]:
            lb.insert("end", "%-16s %-8s %s" % (u.get("name", ""), u.get("type", ""), "（来宾账户）" if u.get("guest") else ""))
        if st["users"]:
            lb.selection_set(max(0, min(sel, len(st["users"]) - 1))); show()
    def show(e=None):
        s = lb.curselection()
        if not s: return
        cur[0] = s[0]; u = st["users"][s[0]]
        ne.delete(0, "end"); ne.insert(0, u.get("name", ""))
        pe.delete(0, "end"); pe.insert(0, u.get("pw", ""))
        tv.set(u.get("type", "标准用户"))
    def add():
        cur[0] = -1; ne.delete(0, "end"); pe.delete(0, "end"); ne.focus_set(); status.configure(text="输入新账户信息后点击保存")
    def save():
        nm = ne.get().strip()
        if not nm or nm in [u["name"] for i, u in enumerate(st["users"]) if i != cur[0]]:
            app.msgbox("用户账户", "用户名不能为空或重复。", "warn"); return
        rec = {"name": nm, "type": tv.get(), "pw": pe.get(), "pic": "pic1", "guest": False}
        if 0 <= cur[0] < len(st["users"]):
            rec["pic"] = st["users"][cur[0]].get("pic", "pic1"); st["users"][cur[0]] = rec
        else:
            st["users"].append(rec); cur[0] = len(st["users"]) - 1
        w7_tool_save(path, st); refresh(cur[0]); status.configure(text="账户已保存：" + nm)
    def delete():
        s = lb.curselection()
        if not s: return
        if len(st["users"]) <= 1:
            app.msgbox("用户账户", "至少需要保留一个管理员账户。", "warn"); return
        st["users"].pop(s[0]); w7_tool_save(path, st); refresh(); status.configure(text="账户已删除")
    def toggle_guest():
        for u in st["users"]:
            if u.get("name") == "Guest":
                st["users"].remove(u); w7_tool_save(path, st); refresh(); status.configure(text="已关闭来宾账户"); return
        st["users"].append({"name": "Guest", "type": "来宾", "pw": "", "pic": "pic2", "guest": True})
        w7_tool_save(path, st); refresh(); status.configure(text="已开启来宾账户")
    lb.bind("<<ListboxSelect>>", show)
    bar = tk.Frame(form, bg="#F3F6FA"); bar.grid(row=2, column=0, columnspan=3, pady=6)
    for lab, cb in (("新建", add), ("保存", save), ("删除", delete), ("来宾账户开关", toggle_guest)):
        XPButton(bar, lab, command=cb, width=84, height=24).pack(side="left", padx=2)
    refresh()


def build_networkcenter(win, opts):
    app = win.app
    body, status = w7_tool_shell(win, "网络和共享中心", "查看网络状态和管理网络连接")
    path, st = w7_tool_store(app, "网络中心", {"connected": True, "network": "HomeWiFi-5G", "profile": "家庭网络"})
    if not isinstance(st, dict):
        st = {"connected": True, "network": "HomeWiFi-5G", "profile": "家庭网络"}
    top = tk.Frame(body, bg="#F3F6FA"); top.pack(fill="x")
    cv = tk.Canvas(body, bg="#FFFFFF", height=150, highlightthickness=1, highlightbackground="#B8C7D9")
    cv.pack(fill="x", pady=6)
    info = tk.Label(body, text="", bg="#F3F6FA", fg="#163A70", font=F(9), justify="left", anchor="w")
    info.pack(fill="x", pady=4)
    def draw():
        cv.delete("all")
        w = max(420, cv.winfo_width()); cx = w // 2
        ok = st.get("connected", True)
        cv.create_rectangle(cx - 60, 22, cx + 60, 72, outline="#2C5F9E", width=2, fill="#EAF3FC")
        cv.create_text(cx, 47, text="此计算机", fill="#163A70", font=F(9, True))
        cv.create_line(cx, 72, cx, 100, fill="#2C5F9E", width=2)
        cv.create_oval(cx - 18, 86, cx + 18, 122, outline="#2C5F9E", width=2, fill="#DCEBFA" if ok else "#F2D7D7")
        cv.create_text(cx, 104, text="网络", fill="#163A70", font=F(8))
        cv.create_line(cx, 122, cx, 142, fill="#2C5F9E", width=2)
        cv.create_text(cx, 145, text="Internet", fill="#163A70", font=F(8))
        info.configure(text="当前网络：%s\\n状态：%s\\n网络位置：%s\\n适配器：Realtek PCIe GBE Family Controller（已启用）" % (
            st.get("network", "未连接"), "已连接到 Internet" if ok else "未连接", st.get("profile", "家庭网络")))
        status.configure(text="网络和共享中心 · " + ("已连接" if ok else "已断开"))
    def toggle():
        st["connected"] = not st.get("connected", True)
        w7_tool_save(path, st); draw()
    def repair():
        status.configure(text="正在诊断网络...")
        win.after(250, lambda: (status.configure(text="诊断完成：网络连接正常" if st.get("connected", True) else "诊断完成：请重新连接网络"), play_sound("ding")))
    def choose_net():
        d = tk.Toplevel(win); d.title("连接到网络"); d.geometry("320x220"); d.configure(bg="#F3F6FA")
        lb = tk.Listbox(d, font=F(9)); lb.pack(fill="both", expand=True, padx=8, pady=8)
        nets = ["HomeWiFi-5G", "Office-Net", "ChinaNet-2.4G", "Guest-WiFi"]
        for n in nets: lb.insert("end", n)
        def conn():
            s = lb.curselection()
            if not s: return
            st["network"] = nets[s[0]]; st["connected"] = True; w7_tool_save(path, st)
            d.destroy(); draw(); status.configure(text="已连接到 " + st["network"])
        XPButton(d, "连接", command=conn, width=70, height=24).pack(pady=4)
    for lab, cb in (("更改网络设置", choose_net), ("断开/连接", toggle), ("疑难解答", repair), ("刷新", draw)):
        XPButton(top, lab, command=cb, width=94, height=24).pack(side="left", padx=2, pady=4)
    win.after(40, draw)
    draw()


def build_devicesprinters(win, opts):
    app = win.app
    body, status = w7_tool_shell(win, "设备和打印机", "管理打印机和外部设备")
    path, st = w7_tool_store(app, "设备和打印机", {"printers": [{"name": "Microsoft Print to PDF", "default": True, "status": "就绪"}, {"name": "Microsoft XPS Document Writer", "default": False, "status": "就绪"}]})
    if not isinstance(st, dict):
        st = {"printers": []}
    devices = [("计算机", "WIN7-PC"), ("鼠标", "HID-compliant mouse"), ("键盘", "Standard PS/2 Keyboard"), ("显示器", "Generic PnP Monitor")]
    left = tk.Frame(body, bg="#F3F6FA"); left.pack(side="left", fill="both", expand=True)
    right = tk.Frame(body, bg="#F3F6FA"); right.pack(side="right", fill="y", padx=(6, 0))
    lb = w7_tool_list(left, height=12, width=34); lb.pack(fill="both", expand=True, pady=2)
    detail = tk.Label(right, text="", bg="#FFFFFF", fg="#23364D", font=F(9), justify="left", anchor="nw", wraplength=220, relief="solid", bd=1)
    detail.pack(fill="x", pady=4)
    cur = [0]
    def refresh(sel=0):
        lb.delete(0, "end")
        entries.clear()
        for d in devices:
            entries.append(("device", d)); lb.insert("end", "💻 " + d[0] + "：" + d[1])
        for p in st.get("printers", []):
            entries.append(("printer", p)); lb.insert("end", ("[默认] " if p.get("default") else "") + "🖨 " + p.get("name", ""))
        if entries:
            cur[0] = max(0, min(sel, len(entries) - 1)); lb.selection_set(cur[0]); show()
    entries = []
    def show(e=None):
        s = lb.curselection()
        if not s: return
        cur[0] = s[0]; kind, obj = entries[s[0]]
        if kind == "device":
            detail.configure(text="设备：%s\\n名称：%s\\n状态：正常工作\\n驱动程序：Microsoft 标准驱动" % (obj[0], obj[1]))
        else:
            detail.configure(text="打印机：%s\\n状态：%s\\n默认打印机：%s\\n端口：PORTPROMPT:\\n驱动程序：Microsoft 通用打印机驱动" % (
                obj.get("name", ""), obj.get("status", "就绪"), "是" if obj.get("default") else "否"))
    def add_printer():
        n = "新打印机 %d" % (len(st["printers"]) + 1)
        st["printers"].append({"name": n, "default": not any(p.get("default") for p in st["printers"]), "status": "就绪"})
        w7_tool_save(path, st); refresh(len(st["printers"]) + len(devices) - 1); status.configure(text="已添加打印机：" + n)
    def set_default():
        s = lb.curselection()
        if not s: return
        kind, obj = entries[s[0]]
        if kind != "printer": return
        for p in st["printers"]: p["default"] = (p is obj)
        w7_tool_save(path, st); refresh(cur[0]); status.configure(text="默认打印机：" + obj.get("name", ""))
    def remove_printer():
        s = lb.curselection()
        if not s: return
        kind, obj = entries[s[0]]
        if kind != "printer": return
        st["printers"].remove(obj); w7_tool_save(path, st); refresh(); status.configure(text="已移除打印机")
    def test_page():
        s = lb.curselection()
        if not s: return
        kind, obj = entries[s[0]]
        if kind == "printer":
            app.msgbox("设备和打印机", "已向“%s”发送测试页。" % obj.get("name", ""), "info")
            status.configure(text="测试页已发送：" + obj.get("name", ""))
    lb.bind("<<ListboxSelect>>", show)
    for lab, cb in (("添加打印机", add_printer), ("设为默认", set_default), ("打印测试页", test_page), ("移除设备", remove_printer)):
        XPButton(right, lab, command=cb, width=96, height=24).pack(pady=3)
    refresh()


def build_fonts(win, opts):
    app = win.app
    body, status = w7_tool_shell(win, "字体", "查看和预览系统字体")
    top = tk.Frame(body, bg="#F3F6FA"); top.pack(fill="x")
    ent = tk.Entry(top, font=F(10), bg="#FFFFFF", width=30); ent.pack(side="left", padx=2, pady=4); ent.insert(0, "Windows 7")
    size = tk.Scale(top, from_=10, to=48, orient="horizontal", bg="#F3F6FA", highlightthickness=0, length=130); size.set(20); size.pack(side="left", padx=4)
    left = tk.Frame(body, bg="#F3F6FA"); left.pack(side="left", fill="both", expand=True)
    right = tk.Frame(body, bg="#FFFFFF", highlightthickness=1, highlightbackground="#B8C7D9"); right.pack(side="right", fill="both", expand=True, padx=(6, 0))
    lb = w7_tool_list(left, height=14, width=34); lb.pack(fill="both", expand=True)
    try:
        import tkinter.font as tkfont
        fams = sorted(set(tkfont.families(app.root)))
    except Exception:
        fams = ["Arial", "Times New Roman", "Courier New", "Microsoft YaHei", "SimSun"]
    for f in fams:
        lb.insert("end", f)
    prev = tk.Label(right, text="选择左侧字体预览", bg="#FFFFFF", fg="#1F2D3D", justify="center", wraplength=420)
    prev.pack(fill="both", expand=True, padx=12, pady=12)
    detail = tk.Label(right, text="", bg="#FFFFFF", fg="#6B7C90", font=F(8), anchor="w")
    detail.pack(fill="x", padx=8, pady=4)
    def show(e=None):
        s = lb.curselection()
        if not s: return
        fam = fams[s[0]]
        try:
            prev.configure(text=ent.get() or "Windows 7", font=(fam, int(size.get())))
        except Exception:
            prev.configure(text=ent.get() or "Windows 7")
        detail.configure(text="字体名称：%s\\n类型：TrueType / OpenType\\n文件大小：约 %d KB" % (fam, 120 + len(fam) * 17))
        status.configure(text="字体：" + fam)
    lb.bind("<<ListboxSelect>>", show)
    ent.bind("<KeyRelease>", lambda e: show())
    size.configure(command=lambda v: show())
    if fams:
        lb.selection_set(0); show()


def build_photogallery(win, opts):
    app = win.app
    body, status = w7_tool_shell(win, "Windows Live 照片库", "浏览、旋转和管理照片")
    top = tk.Frame(body, bg="#F3F6FA"); top.pack(fill="x")
    left = tk.Frame(body, bg="#F3F6FA"); left.pack(side="left", fill="both")
    right = tk.Frame(body, bg="#101820"); right.pack(side="right", fill="both", expand=True, padx=(6, 0))
    lb = w7_tool_list(left, height=12, width=30); lb.pack(fill="both", expand=True)
    prev = tk.Label(right, text="选择照片预览", bg="#101820", fg="#C8D6E6", justify="center")
    prev.pack(fill="both", expand=True, padx=8, pady=8)
    info = tk.Label(body, text="", bg="#F3F6FA", fg="#4F6480", font=F(8), anchor="w")
    info.pack(side="bottom", fill="x", pady=2)
    files = w7_tool_files(app, W7_IMAGE_EXT)
    cur = [-1]
    def show(i):
        if not files: return
        cur[0] = max(0, min(i, len(files) - 1)); n, p = files[cur[0]]
        try:
            ph = tk.PhotoImage(master=win, file=p)
            if ph.width() > 360: ph = ph.subsample(max(1, ph.width() // 360))
            prev.configure(image=ph, text=""); prev.image = ph
        except Exception:
            prev.configure(image="", text="无法预览：" + n)
        lb.selection_clear(0, "end"); lb.selection_set(cur[0])
        info.configure(text="%s  (%d/%d)  路径：%s" % (n, cur[0] + 1, len(files), p))
        status.configure(text="照片库：" + n)
    def sel(e=None):
        s = lb.curselection()
        if s: show(s[0])
    def step(d):
        if files: show((cur[0] + d) % len(files))
    def rotate():
        if cur[0] < 0: return
        n, p = files[cur[0]]
        try:
            from PIL import Image
            Image.open(p).rotate(-90, expand=True).save(p)
            show(cur[0]); status.configure(text="已旋转：" + n)
        except Exception:
            app.msgbox("照片库", "当前环境无法旋转此照片格式。", "warn")
    lb.bind("<<ListboxSelect>>", sel)
    for lab, cb in (("上一张", lambda: step(-1)), ("下一张", lambda: step(1)), ("旋转", rotate), ("刷新", lambda: (lb.delete(0, "end"), [lb.insert("end", x[0]) for x in files], show(0) if files else None))):
        XPButton(top, lab, command=cb, width=68, height=24).pack(side="left", padx=2, pady=4)
    for n, p in files: lb.insert("end", n)
    if files:
        show(0)
    else:
        info.configure(text="我的图片中暂无照片")


def build_moviemaker(win, opts):
    app = win.app
    body, status = w7_tool_shell(win, "Windows Live 影音制作", "把照片和视频制作成影片项目")
    top = tk.Frame(body, bg="#F3F6FA"); top.pack(fill="x")
    left = tk.Frame(body, bg="#F3F6FA"); left.pack(side="left", fill="both")
    mid = tk.Frame(body, bg="#FFFFFF", highlightthickness=1, highlightbackground="#B8C7D9"); mid.pack(side="left", fill="both", expand=True, padx=4)
    right = tk.Frame(body, bg="#F3F6FA"); right.pack(side="right", fill="y")
    src = w7_tool_list(left, height=12, width=28); src.pack(fill="both", expand=True)
    clips = w7_tool_list(mid, height=12, width=32); clips.pack(fill="both", expand=True)
    items = w7_tool_files(app, tuple(W7_IMAGE_EXT) + (".mp4", ".avi", ".wmv", ".mov"))
    for n, p in items: src.insert("end", n)
    picked = []
    title_e = tk.Entry(right, font=F(9), width=22); title_e.pack(pady=2); title_e.insert(0, "我的影片")
    trans_var = tk.StringVar(value="淡入淡出")
    tk.OptionMenu(right, trans_var, "淡入淡出", "擦除", "无").pack(pady=2)
    def add_clip():
        s = src.curselection()
        if not s: return
        i = s[0]
        if i in [x[0] for x in picked]: return
        picked.append((i, items[i][0], items[i][1])); clips.insert("end", items[i][0])
        status.configure(text="已添加片段：%s（共 %d 段）" % (items[i][0], len(picked)))
    def del_clip():
        s = clips.curselection()
        if not s: return
        picked.pop(s[0]); clips.delete(s[0]); status.configure(text="已移除片段")
    def move(d):
        s = clips.curselection()
        if not s: return
        i = s[0]; j = i + d
        if j < 0 or j >= len(picked): return
        picked[i], picked[j] = picked[j], picked[i]
        clips.delete(0, "end")
        for x in picked: clips.insert("end", x[1])
        clips.selection_set(j); status.configure(text="已调整片段顺序")
    def save_movie():
        if not picked:
            app.msgbox("影音制作", "请先添加至少一个照片或视频片段。", "info"); return
        nm = "".join(ch for ch in title_e.get() if ch not in '\\\\/:*?"<>|').strip() or "我的影片"
        out = os.path.join(app.video_dir(), nm + ".wmvproj.json")
        try:
            with open(out, "w", encoding="utf-8") as fh:
                json.dump({"title": title_e.get(), "transition": trans_var.get(), "clips": [{"name": n, "path": p} for _, n, p in picked]}, fh, ensure_ascii=False, indent=1)
            status.configure(text="影片项目已保存：" + out)
            app.msgbox("影音制作", "影片已导出到：\\n" + out, "info")
        except Exception as exc:
            app.msgbox("影音制作", "保存失败：%s" % exc, "error")
    src.bind("<Double-Button-1>", lambda e: add_clip())
    for lab, cb in (("添加片段", add_clip), ("上移", lambda: move(-1)), ("下移", lambda: move(1)), ("移除片段", del_clip), ("保存影片", save_movie)):
        XPButton(right, lab, command=cb, width=92, height=24).pack(pady=2)
    XPButton(top, "影音制作 - 将照片和视频制成影片", command=lambda: None, width=260, height=24).pack(side="left", padx=4, pady=4)


def build_messenger(win, opts):
    app = win.app
    body, status = w7_tool_shell(win, "Windows Live Messenger", "即时消息（本地模拟）")
    left = tk.Frame(body, bg="#F3F6FA"); left.pack(side="left", fill="y", padx=(0, 6))
    right = tk.Frame(body, bg="#FFFFFF"); right.pack(side="right", fill="both", expand=True)
    path, st = w7_tool_store(app, "Messenger", {"me": "Administrator", "status": "在线", "contacts": ["小明 (在线)", "小红 (忙碌)", "技术支持 (在线)"]})
    if not isinstance(st, dict):
        st = {"me": "Administrator", "status": "在线", "contacts": []}
    tk.Label(left, text="我的状态：", bg="#F3F6FA", font=F(8)).pack(anchor="w")
    sv = tk.StringVar(value=st.get("status", "在线"))
    tk.OptionMenu(left, sv, "在线", "忙碌", "离开", "隐身").pack(fill="x", pady=2)
    lb = w7_tool_list(left, height=10, width=26); lb.pack(fill="both", expand=True)
    for c in st.get("contacts", []): lb.insert("end", c)
    out = tk.Text(right, height=12, font=F(9), wrap="word", bg="#FFFFFF", state="disabled")
    out.pack(fill="both", expand=True, padx=6, pady=6)
    row = tk.Frame(right, bg="#FFFFFF"); row.pack(fill="x", padx=6, pady=4)
    ent = tk.Entry(row, font=F(10)); ent.pack(side="left", fill="x", expand=True)
    chat = [("系统", "欢迎使用 Windows Live Messenger（本地模拟，不会连接真实网络）。选择一个联系人开始聊天。")]
    def draw_chat():
        out.configure(state="normal"); out.delete("1.0", "end")
        for who, msg in chat[-50:]:
            out.insert("end", "%s：%s\\n" % (who, msg))
        out.see("end"); out.configure(state="disabled")
    def send(e=None):
        s = lb.curselection()
        to = st["contacts"][s[0]] if s else "小明 (在线)"
        t = ent.get().strip()
        if not t: return
        ent.delete(0, "end")
        chat.append((st.get("me", "Administrator"), ("[-> %s] " % to) + t))
        if "你好" in t or "hi" in t.lower() or "hello" in t.lower():
            reply = "你好！今天也要开心哦~"
        elif "?" in t or "？" in t or "吗" in t:
            reply = "这个我也不太确定，不过可以一起去试试看。"
        elif "再见" in t or "bye" in t.lower():
            reply = "拜拜，下次再聊！"
        else:
            reply = "收到：" + t[:20] + ("..." if len(t) > 20 else "")
        chat.append((to, reply))
        draw_chat(); status.configure(text="已发送消息到 " + to)
    def add_contact():
        chat.append(("系统", "添加联系人为本地模拟操作：请在联系人列表中使用已有联系人。"))
        draw_chat()
    def sign_out():
        chat.append(("系统", "你已更改状态为：" + sv.get() + "（本地模拟）"))
        st["status"] = sv.get(); w7_tool_save(path, st); draw_chat()
    ent.bind("<Return>", send)
    XPButton(row, "发送", command=send, width=64, height=24).pack(side="left", padx=(4, 0))
    b1 = XPButton(left, "更改状态", command=sign_out, width=100, height=24); b1.pack(pady=2)
    XPButton(left, "添加联系人", command=add_contact, width=100, height=24).pack(pady=2)
    draw_chat()
    status.configure(text="Windows Live Messenger · %s · %s" % (st.get("me", "Administrator"), st.get("status", "在线")))



W7_SUITS = ("♠", "♥", "♦", "♣")
W7_RANKS = ("", "A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K")


def _w7_card_str(c):
    return W7_RANKS[c[0]] + W7_SUITS[c[1]]


def _w7_card_col(c):
    return "#C62828" if c[1] in (1, 2) else "#1A1A1A"


def _w7_deck():
    return [(r, s) for s in range(4) for r in range(1, 14)]


def build_freecell(win, opts):
    app = win.app
    body, status = w7_tool_shell(win, "空当接龙", "使用 4 个可用单元整理所有牌")
    top = tk.Frame(body, bg="#F3F6FA"); top.pack(fill="x")
    cv = tk.Canvas(body, bg="#1E6B3A", highlightthickness=0)
    cv.pack(fill="both", expand=True, pady=4)
    st = {"free": [None] * 4, "found": [[] for _ in range(4)], "cols": [[] for _ in range(8)], "sel": None, "undo": []}
    def new_game():
        import random
        d = _w7_deck(); random.shuffle(d)
        st["free"] = [None] * 4; st["found"] = [[] for _ in range(4)]; st["cols"] = [[] for _ in range(8)]; st["sel"] = None; st["undo"] = []
        for i, c in enumerate(d):
            st["cols"][i % 8].append(c)
        draw()
    def snapshot():
        return {"free": list(st["free"]), "found": [list(x) for x in st["found"]], "cols": [list(x) for x in st["cols"]], "sel": None}
    def push_undo():
        st["undo"].append(snapshot())
        st["undo"][:] = st["undo"][-50:]
    def can_found(c, fi):
        f = st["found"][fi]
        if not f:
            return c[0] == 1 and c[1] == fi
        t = f[-1]
        return c[1] == fi and c[0] == t[0] + 1
    def seq_ok(col, idx):
        for i in range(idx, len(col) - 1):
            a, b = col[i], col[i + 1]
            if a[0] != b[0] + 1 or (a[1] in (1, 2)) == (b[1] in (1, 2)):
                return False
        return True
    def draw():
        cv.delete("all")
        w = max(760, cv.winfo_width()); h = max(480, cv.winfo_height())
        cw, ch = 76, 92
        st["hits"] = []
        for i in range(4):
            x = 12 + i * 82
            cv.create_rectangle(x, 10, x + cw, 10 + ch, outline="#9FD3B0", dash=(3, 2))
            c = st["free"][i]
            if c:
                cv.create_rectangle(x, 10, x + cw, 10 + ch, fill="#FFFFFF", outline="#334455", width=2)
                cv.create_text(x + 8, 22, text=_w7_card_str(c), fill=_w7_card_col(c), anchor="w", font=F(13, True))
                st["hits"].append((x, 10, x + cw, 10 + ch, "fc", i, 0))
            if st["sel"] == ("fc", i):
                cv.create_rectangle(x - 2, 8, x + cw + 2, 12 + ch, outline="#FFD700", width=3)
        for i in range(4):
            x = 344 + i * 82
            cv.create_rectangle(x, 10, x + cw, 10 + ch, outline="#9FD3B0", dash=(3, 2))
            cv.create_text(x + cw // 2, 10 + ch // 2, text=W7_SUITS[i], fill="#CDE8D5", font=F(22, True))
            f = st["found"][i]
            if f:
                c = f[-1]
                cv.create_rectangle(x, 10, x + cw, 10 + ch, fill="#FFFFFF", outline="#334455", width=2)
                cv.create_text(x + 8, 22, text=_w7_card_str(c), fill=_w7_card_col(c), anchor="w", font=F(13, True))
                st["hits"].append((x, 10, x + cw, 10 + ch, "found", i, 0))
        for cidx, col in enumerate(st["cols"]):
            x = 12 + cidx * 94
            cv.create_rectangle(x, 122, x + cw, 122 + ch, outline="#9FD3B0", dash=(3, 2))
            for j, c in enumerate(col):
                y = 122 + j * 27
                cv.create_rectangle(x, y, x + cw, y + ch, fill="#FFFFFF", outline="#334455", width=1)
                cv.create_text(x + 7, y + 16, text=_w7_card_str(c), fill=_w7_card_col(c), anchor="w", font=F(12, True))
                st["hits"].append((x, y, x + cw, y + ch, "tab", cidx, j))
                if st["sel"] == ("tab", cidx, j):
                    cv.create_rectangle(x - 2, y - 2, x + cw + 2, y + ch + 2, outline="#FFD700", width=3)
        cv.create_text(12, 112, text="", anchor="w")
    def won():
        return all(len(f) == 13 for f in st["found"])
    def try_move_found(kind, *args):
        if kind == "fc":
            i = args[0]; c = st["free"][i]
            if not c: return False
            for fi in range(4):
                if can_found(c, fi):
                    push_undo(); st["free"][i] = None; st["found"][fi].append(c); st["sel"] = None; draw()
                    if won():
                        status.configure(text="恭喜！你赢了空当接龙！"); play_sound("ding")
                        app.msgbox("空当接龙", "恭喜，你赢了！", "info")
                    return True
        return False
    def click(e):
        for (x0, y0, x1, y1, kind, col, idx) in reversed(st.get("hits", [])):
            if x0 <= e.x <= x1 and y0 <= e.y <= y1:
                if kind == "fc":
                    if st["sel"] is None:
                        if st["free"][col] is None: return
                        if try_move_found("fc", col): return
                        st["sel"] = ("fc", col)
                    elif st["sel"] == ("fc", col):
                        st["sel"] = None
                    else:
                        try_dest("fc", col)
                    draw(); return
                if kind == "found":
                    if st["sel"] and st["sel"][0] == "fc" and st["free"][st["sel"][1]]:
                        c = st["free"][st["sel"][1]]
                        if can_found(c, col):
                            push_undo(); st["free"][st["sel"][1]] = None; st["found"][col].append(c); st["sel"] = None; draw()
                            if won():
                                status.configure(text="恭喜！你赢了空当接龙！"); play_sound("ding"); app.msgbox("空当接龙", "恭喜，你赢了！", "info")
                            return
                    if st["sel"] and st["sel"][0] == "tab":
                        _k, sc, si = st["sel"]
                        colcards = st["cols"][sc]
                        if si == len(colcards) - 1:
                            c = colcards[-1]
                            if can_found(c, col):
                                push_undo(); colcards.pop(); st["found"][col].append(c); st["sel"] = None; draw()
                                if won():
                                    status.configure(text="恭喜！你赢了空当接龙！"); play_sound("ding"); app.msgbox("空当接龙", "恭喜，你赢了！", "info")
                                return
                    st["sel"] = None; draw(); return
                if kind == "tab":
                    # clicked on card at index in column col
                    if st["sel"] is None:
                        if idx == len(st["cols"][col]) - 1 and try_move_found("tab", col, idx):
                            return
                        if seq_ok(st["cols"][col], idx):
                            st["sel"] = ("tab", col, idx)
                        else:
                            status.configure(text="只能移动连续递减且红黑交替的牌叠")
                    elif st["sel"][0] == "tab" and st["sel"][1] == col and st["sel"][2] == idx:
                        st["sel"] = None
                    else:
                        try_dest("tab", col, idx)
                    draw(); return
        # empty tableau column click
        cidx = int((e.x - 12 + 47) // 94)
        if 0 <= cidx < 8 and st["sel"]:
            try_dest("tab", cidx, 0)
            draw()
    def try_dest(kind, col, idx=0):
        sel = st["sel"]
        if not sel: return
        dest = st["cols"][col]
        if sel[0] == "fc":
            c = st["free"][sel[1]]
            if not c: st["sel"] = None; return
            if dest and not (dest[-1][0] == c[0] + 1 and (dest[-1][1] in (1, 2)) != (c[1] in (1, 2))):
                st["sel"] = None; status.configure(text="无法放到该列"); return
            push_undo(); st["free"][sel[1]] = None; dest.append(c)
        else:
            sc, si = sel[1], sel[2]
            src = st["cols"][sc]
            if sc == col: st["sel"] = None; return
            moving = src[si:]
            if dest and not (dest[-1][0] == moving[0][0] + 1 and (dest[-1][1] in (1, 2)) != (moving[0][1] in (1, 2))):
                st["sel"] = None; status.configure(text="无法放到该列"); return
            push_undo(); del src[si:]; dest.extend(moving)
        st["sel"] = None
        status.configure(text="已移动，剩余步数：%d" % len(st["undo"]))
    def undo():
        if not st["undo"]:
            status.configure(text="没有可撤销的操作"); return
        s = st["undo"].pop()
        st["free"] = s["free"]; st["found"] = s["found"]; st["cols"] = s["cols"]; st["sel"] = None
        draw(); status.configure(text="已撤销")
    cv.bind("<Button-1>", click)
    XPButton(top, "新游戏", command=new_game, width=72, height=24).pack(side="left", padx=2, pady=4)
    XPButton(top, "撤销", command=undo, width=60, height=24).pack(side="left", padx=2, pady=4)
    tk.Label(top, text="单击选中牌，再单击目标列/可用单元；单击可用单元/基础牌堆顶牌可自动收牌", bg="#F3F6FA", font=F(8), fg="#4F6480").pack(side="left", padx=8)
    new_game()


def build_spider(win, opts):
    app = win.app
    body, status = w7_tool_shell(win, "蜘蛛纸牌", "单花色 · 将所有牌按 K 到 A 排成同花顺")
    top = tk.Frame(body, bg="#F3F6FA"); top.pack(fill="x")
    cv = tk.Canvas(body, bg="#1E6B3A", highlightthickness=0)
    cv.pack(fill="both", expand=True, pady=4)
    st = {"cols": [[] for _ in range(10)], "stock": [], "done": 0, "score": 500, "sel": None, "moves": 0}
    def new_game():
        import random
        d = _w7_deck() * 2
        random.shuffle(d)
        st["cols"] = [[] for _ in range(10)]; st["stock"] = []; st["done"] = 0; st["score"] = 500; st["sel"] = None; st["moves"] = 0
        for i in range(54):
            st["cols"][i % 10].append(d.pop())
        st["stock"] = d
        draw()
    def draw():
        cv.delete("all"); st["hits"] = []
        cw, ch = 72, 88
        for i in range(10):
            x = 10 + i * 76
            cv.create_rectangle(x, 8, x + cw, 8 + 36, outline="#9FD3B0", dash=(3, 2))
            if i == 9 and st["stock"]:
                cv.create_rectangle(x + 2, 6, x + cw - 2, 8 + 36, fill="#1B4E8A", outline="#FFFFFF")
                cv.create_text(x + cw // 2, 26, text="发牌 %d" % (len(st["stock"]) // 10), fill="#FFFFFF", font=F(8, True))
                st["hits"].append((x, 8, x + cw, 44, "stock", i, 0))
            col = st["cols"][i]
            for j, c in enumerate(col):
                y = 58 + j * 24
                cv.create_rectangle(x, y, x + cw, y + ch, fill="#FFFFFF", outline="#334455")
                cv.create_text(x + 6, y + 14, text=_w7_card_str(c), fill=_w7_card_col(c), anchor="w", font=F(11, True))
                st["hits"].append((x, y, x + cw, y + ch, "tab", i, j))
                if st["sel"] == (i, j):
                    cv.create_rectangle(x - 2, y - 2, x + cw + 2, y + ch + 2, outline="#FFD700", width=3)
        cv.create_text(12, cv.winfo_height() - 10, anchor="w", text="已完成 %d / 8 组    得分 %d" % (st["done"], st["score"]), fill="#FFFFFF", font=F(9, True))
    def seq_ok(col, idx):
        for k in range(idx, len(col) - 1):
            if col[k][0] != col[k + 1][0] + 1 or col[k][1] != col[k + 1][1]:
                return False
        return True
    def check_done(col, ci):
        if len(col) >= 13:
            tail = col[-13:]
            if tail[0][0] == 13 and tail[0][1] == tail[-1][1] and all(tail[k][0] == 13 - k for k in range(13)):
                del col[-13:]
                st["done"] += 1; st["score"] += 100
                status.configure(text="完成一组同花顺！已完成 %d / 8" % st["done"])
                if st["done"] >= 8:
                    play_sound("ding"); app.msgbox("蜘蛛纸牌", "恭喜，你赢了！得分 %d" % st["score"], "info")
                return True
        return False
    def click(e):
        for (x0, y0, x1, y1, kind, ci, idx) in reversed(st.get("hits", [])):
            if not (x0 <= e.x <= x1 and y0 <= e.y <= y1): continue
            if kind == "stock":
                if not st["stock"]:
                    return
                if any(not c for c in st["cols"]):
                    status.configure(text="有空列时不能发牌"); return
                for i in range(10):
                    if st["stock"]:
                        st["cols"][i].append(st["stock"].pop())
                        check_done(st["cols"][i], i)
                st["score"] = max(0, st["score"] - 1); st["moves"] += 1; st["sel"] = None
                draw(); return
            if st["sel"] is None:
                if seq_ok(st["cols"][ci], idx):
                    st["sel"] = (ci, idx)
                else:
                    status.configure(text="只能移动同一花色且连续递减的牌")
                draw(); return
            if st["sel"] == (ci, idx):
                st["sel"] = None; draw(); return
            sc, si = st["sel"]
            if sc == ci:
                st["sel"] = None; draw(); return
            src = st["cols"][sc]; dst = st["cols"][ci]
            moving = src[si:]
            if dst and dst[-1][0] != moving[0][0] + 1:
                st["sel"] = None; status.configure(text="只能放到点数大 1 的牌上"); draw(); return
            del src[si:]; dst.extend(moving)
            st["moves"] += 1; st["score"] = max(0, st["score"] - 1)
            st["sel"] = None
            check_done(dst, ci)
            draw(); return
        cidx = int((e.x - 10 + 38) // 76)
        if 0 <= cidx < 10 and st["sel"]:
            sc, si = st["sel"]
            if sc != cidx and not st["cols"][cidx]:
                src = st["cols"][sc]; dst = st["cols"][cidx]
                dst.extend(src[si:]); del src[si:]; st["sel"] = None; st["moves"] += 1; draw()
    cv.bind("<Button-1>", click)
    XPButton(top, "新游戏", command=new_game, width=72, height=24).pack(side="left", padx=2, pady=4)
    XPButton(top, "撤销选择", command=lambda: (st.__setitem__("sel", None), draw()), width=82, height=24).pack(side="left", padx=2, pady=4)
    tk.Label(top, text="单击选中顺子，再单击目标列", bg="#F3F6FA", font=F(8), fg="#4F6480").pack(side="left", padx=8)
    new_game()


def build_hearts(win, opts):
    app = win.app
    body, status = w7_tool_shell(win, "红心大战", "4 人纸牌游戏 · 红心每张 1 分 · 黑桃 Q 13 分")
    info = tk.Label(body, text="", bg="#F3F6FA", fg="#163A70", font=F(10, True), anchor="w")
    info.pack(fill="x", pady=4)
    table = tk.Canvas(body, bg="#1E6B3A", height=220, highlightthickness=0)
    table.pack(fill="x", pady=4)
    hand = tk.Frame(body, bg="#1E6B3A", height=110)
    hand.pack(fill="x", pady=4)
    st = {}
    def new_game():
        import random
        d = _w7_deck(); random.shuffle(d)
        st.clear()
        st.update({"hands": [sorted([d.pop() for _ in range(13)], key=lambda x: (x[1], x[0])) for _ in range(4)],
                   "scores": [0, 0, 0, 0], "trick": [], "trick_no": 0, "turn": 0, "lead": None, "round_over": False,
                   "taken": [[], [], [], []], "names": ["你", "北家", "东家", "西家"]})
        # find player with 2♣
        for i in range(4):
            if (2, 3) in st["hands"][i]:
                st["turn"] = i; st["starter"] = i
        st["lead"] = 0
        render()
    def sort_hand(p):
        st["hands"][p].sort(key=lambda x: (x[1], x[0]))
    def legal(p, c):
        h = st["hands"][p]
        if not st["trick"]:
            if st["trick_no"] == 0:
                return c == (2, 3) if (2, 3) in h else True
            return c[1] != 1 or all(x[1] == 1 for x in h)
        lead = st["trick"][0][1][1]
        if any(x[1] == lead for x in h):
            return c[1] == lead
        return True
    def play(p, c):
        st["hands"][p].remove(c)
        st["trick"].append((p, c))
        render()
        if len(st["trick"]) == 4:
            lead = st["trick"][0][1][1]
            same = [(i, x) for i, (pl, x) in enumerate(st["trick"]) if x[1] == lead]
            winner = max(same, key=lambda t: t[1][0])[0]
            wpl = st["trick"][winner][0]
            pts = sum(1 if x[1] == 1 else (13 if x == (12, 0) else 0) for _pl, x in st["trick"])
            st["scores"][wpl] += pts; st["taken"][wpl].extend(st["trick"])
            st["trick_no"] += 1
            st["trick"] = []
            st["turn"] = wpl
            st["lead"] = wpl
            render()
            if st["trick_no"] >= 13:
                st["round_over"] = True
                # shooting moon
                low = [i for i in range(4) if st["scores"][i] == 26]
                total_txt = "  本局得分： " + "  ".join("%s %d" % (st["names"][i], st["scores"][i]) for i in range(4))
                info.configure(text=total_txt + "  （点击“新游戏”再来一局）")
                play_sound("ding")
                if st["scores"][0] == min(st["scores"]):
                    app.msgbox("红心大战", "本局结束！\n" + total_txt, "info")
                return
            info.configure(text="第 %d 墩由 %s 赢走，得 %d 分。下一墩由 %s 先出。" % (st["trick_no"], st["names"][wpl], pts, st["names"][wpl]))
            win.after(320, ai_turn)
        else:
            st["turn"] = (p + 1) % 4
            render()
            win.after(260, ai_turn)
    def ai_turn():
        if not win.alive or st.get("round_over"): return
        p = st["turn"]
        if p == 0: return
        h = st["hands"][p]
        legal_cards = [c for c in h if legal(p, c)]
        if not legal_cards:
            return
        if st["trick"]:
            lead = st["trick"][0][1][1]
            same = [c for c in legal_cards if c[1] == lead]
            if same:
                # try to win only if trick has few points; else lowest
                pts = sum(1 if x[1] == 1 else (13 if x == (12, 0) else 0) for _pl, x in st["trick"])
                c = max(same, key=lambda z: z[0]) if pts == 0 else min(same, key=lambda z: z[0])
            else:
                c = min(legal_cards, key=lambda z: (1 if z[1] == 1 else 0, 1 if z == (12, 0) else 0, z[0]))
        else:
            c = min(legal_cards, key=lambda z: (1 if z[1] == 1 else 0, 1 if z == (12, 0) else 0, z[0]))
        play(p, c)
    def human_play(c):
        if st.get("round_over"): return
        if st["turn"] != 0:
            status.configure(text="请等待其他玩家出牌..."); return
        if not legal(0, c):
            status.configure(text="必须跟出首攻花色（首墩有梅花 2 必须先出梅花 2）"); return
        play(0, c)
    def render():
        for w in hand.winfo_children(): w.destroy()
        table.delete("all")
        w = max(520, table.winfo_width()); cx = w // 2
        table.create_text(cx, 18, text="东家（%d 张）" % len(st["hands"][2]), fill="#FFFFFF", font=F(9))
        table.create_text(cx, 60, text="北家（%d 张）" % len(st["hands"][1]), fill="#FFFFFF", font=F(9))
        table.create_text(60, 105, text="西家\n%d 张" % len(st["hands"][3]), fill="#FFFFFF", font=F(9), justify="center")
        table.create_text(w - 60, 105, text="东家\n%d 张" % len(st["hands"][2]), fill="#FFFFFF", font=F(9), justify="center")
        # center trick
        for i, (pl, c) in enumerate(st["trick"]):
            x = cx + (i - 1.5) * 62
            table.create_rectangle(x - 26, 88, x + 26, 134, fill="#FFFFFF", outline="#334455")
            table.create_text(x, 111, text=_w7_card_str(c), fill=_w7_card_col(c), font=F(11, True))
        table.create_text(cx, 160, text="墩数 %d / 13    你的分数 %d" % (st["trick_no"], st["scores"][0]), fill="#E6F4EA", font=F(9, True))
        table.create_text(cx, 186, text="你：%d 张" % len(st["hands"][0]), fill="#FFFFFF", font=F(9))
        active = (st["turn"] == 0 and not st.get("round_over"))
        for c in list(st["hands"][0]):
            b = tk.Button(hand, text=_w7_card_str(c), fg=_w7_card_col(c), bg="#FFFFFF", font=F(12, True), width=4, height=2,
                          state=("normal" if active else "disabled"), command=lambda cc=c: human_play(cc), relief="raised")
            b.pack(side="left", padx=2, pady=4)
        status.configure(text=("轮到你出牌" if active else "等待其他玩家...") if not st.get("round_over") else "本局结束")
        if active and not st.get("round_over"):
            pass
    def kick():
        if st["turn"] != 0 and not st.get("round_over"):
            ai_turn()
    XPButton(body, "新游戏", command=new_game, width=72, height=24).pack(side="left", anchor="w", padx=2, pady=2)
    win.after(400, kick)
    new_game()


def build_chess(win, opts):
    app = win.app
    body, status = w7_tool_shell(win, "Chess Titans", "国际象棋 · 你执白棋")
    top = tk.Frame(body, bg="#F3F6FA"); top.pack(fill="x")
    cv = tk.Canvas(body, width=480, height=480, bg="#F0D9B5", highlightthickness=0)
    cv.pack(pady=4)
    info = tk.Label(body, text="", bg="#F3F6FA", fg="#163A70", font=F(9), anchor="w")
    info.pack(fill="x", pady=2)
    sym = {"wK": "♔", "wQ": "♕", "wR": "♖", "wB": "♗", "wN": "♘", "wP": "♙",
           "bK": "♚", "bQ": "♛", "bR": "♜", "bB": "♝", "bN": "♞", "bP": "♟"}
    def init_board():
        b = [[None] * 8 for _ in range(8)]
        order = ["R", "N", "B", "Q", "K", "B", "N", "R"]
        for c in range(8):
            b[0][c] = "b" + order[c]; b[1][c] = "bP"; b[6][c] = "wP"; b[7][c] = "w" + order[c]
        return b
    st = {"b": init_board(), "sel": None, "turn": "w", "moves": 0}
    def inside(r, c):
        return 0 <= r < 8 and 0 <= c < 8
    def moves(r, c, board=None, ignore_turn=False):
        board = board if board is not None else st["b"]
        p = board[r][c]
        if not p: return []
        side, kind = p[0], p[1]
        if not ignore_turn and side != st["turn"]: return []
        out = []
        def add(rr, cc):
            if not inside(rr, cc): return False
            q = board[rr][cc]
            if q and q[0] == side: return False
            out.append((rr, cc)); return q is None
        if kind == "P":
            d = -1 if side == "w" else 1; start = 6 if side == "w" else 1
            if inside(r + d, c) and not board[r + d][c]: add(r + d, c)
            if r == start and not board[r + d][c] and not board[r + 2 * d][c]: out.append((r + 2 * d, c))
            for dc in (-1, 1):
                if inside(r + d, c + dc) and board[r + d][c + dc] and board[r + d][c + dc][0] != side:
                    out.append((r + d, c + dc))
        elif kind == "N":
            for dr, dc in ((-2, -1), (-2, 1), (-1, -2), (-1, 2), (1, -2), (1, 2), (2, -1), (2, 1)):
                add(r + dr, c + dc)
        elif kind == "K":
            for dr in (-1, 0, 1):
                for dc in (-1, 0, 1):
                    if dr or dc: add(r + dr, c + dc)
        else:
            dirs = []
            if kind == "R": dirs = ((1, 0), (-1, 0), (0, 1), (0, -1))
            elif kind == "B": dirs = ((1, 1), (1, -1), (-1, 1), (-1, -1))
            elif kind == "Q": dirs = ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1))
            for dr, dc in dirs:
                rr, cc = r + dr, c + dc
                while inside(rr, cc):
                    q = board[rr][cc]
                    if q and q[0] == side: break
                    out.append((rr, cc))
                    if q: break
                    rr += dr; cc += dc
        return out
    def draw():
        cv.delete("all")
        for r in range(8):
            for c in range(8):
                x0, y0 = c * 60, r * 60
                fill = "#F0D9B5" if (r + c) % 2 == 0 else "#B58863"
                cv.create_rectangle(x0, y0, x0 + 60, y0 + 60, fill=fill, outline="")
                p = st["b"][r][c]
                if p:
                    cv.create_text(x0 + 30, y0 + 31, text=sym.get(p, p), fill=("#FFFFFF" if p[0] == "w" else "#111111"), font=("DejaVu Sans", 30), tags=("piece",))
        if st["sel"]:
            r, c = st["sel"]
            cv.create_rectangle(c * 60 + 2, r * 60 + 2, c * 60 + 58, r * 60 + 58, outline="#FFD700", width=3)
            for rr, cc in moves(r, c):
                cv.create_oval(cc * 60 + 24, rr * 60 + 24, cc * 60 + 36, rr * 60 + 36, fill="#3C8FE0", outline="")
        cv.create_text(6, 6, anchor="nw", text=("白方走棋" if st["turn"] == "w" else "黑方思考中..."), fill="#1B5E20", font=F(8, True))
    def game_over():
        for side in ("w", "b"):
            if not any(p and p == side + "K" for row in st["b"] for p in row):
                return side
        return None
    def ai_move():
        if not win.alive or st["turn"] != "b": return
        allm = []
        for r in range(8):
            for c in range(8):
                p = st["b"][r][c]
                if p and p[0] == "b":
                    for rr, cc in moves(r, c):
                        allm.append((r, c, rr, cc))
        if not allm:
            st["turn"] = "w"; info.configure(text="黑方无棋可走，白方获胜！"); draw(); return
        import random
        # prefer captures, especially king
        caps = [m for m in allm if st["b"][m[2]][m[3]]]
        m = random.choice(caps) if caps else random.choice(allm)
        st["b"][m[2]][m[3]] = st["b"][m[0]][m[1]]; st["b"][m[0]][m[1]] = None
        st["moves"] += 1; st["turn"] = "w"; st["sel"] = None
        lost = game_over()
        if lost:
            draw(); info.configure(text="黑方吃掉了你的王，黑方获胜！点击“新游戏”重来。"); app.msgbox("Chess Titans", "黑方获胜！", "info"); return
        info.configure(text="黑方已走棋，轮到你（白方）。"); draw()
    def click(e):
        c, r = e.x // 60, e.y // 60
        if not inside(r, c) or st["turn"] != "w": return
        p = st["b"][r][c]
        if st["sel"]:
            sr, sc = st["sel"]
            if (r, c) in moves(sr, sc):
                captured = st["b"][r][c]
                st["b"][r][c] = st["b"][sr][sc]; st["b"][sr][sc] = None
                st["sel"] = None; st["moves"] += 1; st["turn"] = "b"
                draw(); info.configure(text="你走了一步" + ("并吃掉了 %s" % sym.get(captured, captured) if captured else "") + "。")
                lost = game_over()
                if lost:
                    info.configure(text="你将死了黑方，白方获胜！"); app.msgbox("Chess Titans", "恭喜，白方获胜！", "info"); return
                win.after(280, ai_move); return
            st["sel"] = None
        if p and p[0] == "w":
            st["sel"] = (r, c)
        draw()
    cv.bind("<Button-1>", click)
    def new_game():
        st["b"] = init_board(); st["sel"] = None; st["turn"] = "w"; st["moves"] = 0
        info.configure(text="新对局开始：你执白棋，点击白棋再点击目标格走棋。"); draw()
    XPButton(top, "新游戏", command=new_game, width=72, height=24).pack(side="left", padx=2, pady=4)
    tk.Label(top, text="白方：你    黑方：电脑（随机走法，可吃子）", bg="#F3F6FA", font=F(8), fg="#4F6480").pack(side="left", padx=8)
    new_game()


def build_mahjong(win, opts):
    app = win.app
    body, status = w7_tool_shell(win, "Mahjong Titans", "麻将连连看 · 点击两张相同的敞牌配对消除")
    top = tk.Frame(body, bg="#F3F6FA"); top.pack(fill="x")
    cv = tk.Canvas(body, bg="#1E6B3A", highlightthickness=0)
    cv.pack(fill="both", expand=True, pady=4)
    SYMS = "春夏秋冬梅兰竹菊东南西北中发白"
    st = {"grid": {}, "sel": None, "left": 0, "start": time.time()}
    COLS, ROWS, TW, TH = 12, 6, 56, 68
    def new_game():
        import random
        tiles = []
        for ch in SYMS:
            tiles += [ch] * 4
        random.shuffle(tiles)
        st["grid"] = {}
        for i, ch in enumerate(tiles):
            r, c = i // COLS, i % COLS
            st["grid"][(r, c)] = ch
        st["sel"] = None; st["left"] = len(tiles); st["start"] = time.time()
        draw(); status.configure(text="Mahjong Titans · 新游戏开始，剩余 %d 张牌" % st["left"])
    def is_open(r, c):
        if (r, c) not in st["grid"]: return False
        return ((r, c - 1) not in st["grid"]) or ((r, c + 1) not in st["grid"])
    def draw():
        cv.delete("all")
        w = max(720, cv.winfo_width()); ox = (w - COLS * TW) // 2
        oy = 12
        st["hits"] = []
        for r in range(ROWS):
            for c in range(COLS):
                ch = st["grid"].get((r, c))
                if not ch: continue
                x0, y0 = ox + c * TW, oy + r * TH
                op = is_open(r, c)
                cv.create_rectangle(x0 + 3, y0 + 3, x0 + TW - 1, y0 + TH - 1, fill="#B9B0A0", outline="")
                cv.create_rectangle(x0, y0, x0 + TW - 4, y0 + TH - 4, fill=("#FFFDF4" if op else "#D7D2C6"), outline="#6D7C6A", width=2)
                cv.create_text(x0 + (TW - 4) // 2, y0 + (TH - 4) // 2, text=ch, fill=("#1B5E20" if op else "#8A8A8A"), font=F(16, True))
                if st["sel"] == (r, c):
                    cv.create_rectangle(x0 - 2, y0 - 2, x0 + TW - 2, y0 + TH - 2, outline="#FFD700", width=3)
                if op:
                    st["hits"].append((x0, y0, x0 + TW, y0 + TH, r, c))
    def click(e):
        for (x0, y0, x1, y1, r, c) in reversed(st.get("hits", [])):
            if x0 <= e.x <= x1 and y0 <= e.y <= y1:
                if st["sel"] is None:
                    st["sel"] = (r, c); draw(); return
                if st["sel"] == (r, c):
                    st["sel"] = None; draw(); return
                r0, c0 = st["sel"]
                if st["grid"].get((r0, c0)) == st["grid"].get((r, c)):
                    st["grid"].pop((r0, c0), None); st["grid"].pop((r, c), None)
                    st["left"] -= 2; st["sel"] = None; draw()
                    status.configure(text="配对成功！剩余 %d 张牌" % st["left"])
                    if st["left"] == 0:
                        dt = int(time.time() - st["start"])
                        status.configure(text="恭喜通关！用时 %d 秒" % dt); play_sound("ding")
                        app.msgbox("Mahjong Titans", "恭喜，你清空了所有麻将牌！用时 %d 秒。" % dt, "info")
                else:
                    st["sel"] = None; draw(); status.configure(text="图案不同，请重新选择")
                return
    cv.bind("<Button-1>", click)
    def shuffle_remain():
        import random
        vals = list(st["grid"].values())
        if not vals: return
        keys = list(st["grid"].keys())
        random.shuffle(vals)
        st["grid"] = {k: v for k, v in zip(keys, vals)}
        st["sel"] = None; draw(); status.configure(text="已重新排列剩余麻将牌")
    def hint():
        open_tiles = [(r, c) for (r, c) in list(st["grid"].keys()) if is_open(r, c)]
        for i in range(len(open_tiles)):
            for j in range(i + 1, len(open_tiles)):
                a, b = open_tiles[i], open_tiles[j]
                if st["grid"][a] == st["grid"][b]:
                    st["sel"] = None
                    status.configure(text="提示：可配对 %s  (%d,%d) 与 (%d,%d)" % (st["grid"][a], a[0], a[1], b[0], b[1]))
                    draw()
                    cv.create_rectangle(0, 0, 0, 0)
                    return
        status.configure(text="当前没有可配对的敞牌，请点击“重排剩余牌”")
    XPButton(top, "新游戏", command=new_game, width=72, height=24).pack(side="left", padx=2, pady=4)
    XPButton(top, "重排剩余牌", command=shuffle_remain, width=94, height=24).pack(side="left", padx=2, pady=4)
    XPButton(top, "提示", command=hint, width=56, height=24).pack(side="left", padx=2, pady=4)
    tk.Label(top, text="只有左右至少一侧空出的牌才能点击配对", bg="#F3F6FA", font=F(8), fg="#4F6480").pack(side="left", padx=8)
    win.after(60, draw)
    new_game()


def build_purble(win, opts):
    app = win.app
    body, status = w7_tool_shell(win, "Purble Place", "Purble Shop · 猜出隐藏的 4 个颜色组合")
    top = tk.Frame(body, bg="#F3F6FA"); top.pack(fill="x")
    colors = [("#E53935", "红"), ("#1E88E5", "蓝"), ("#43A047", "绿"), ("#FDD835", "黄"), ("#8E24AA", "紫"), ("#FB8C00", "橙")]
    st = {"secret": [], "guess": [], "rows": [], "tries": 0, "over": False}
    left = tk.Frame(body, bg="#FFFFFF", highlightthickness=1, highlightbackground="#B8C7D9"); left.pack(side="left", fill="both", expand=True)
    right = tk.Frame(body, bg="#F3F6FA"); right.pack(side="right", fill="y", padx=(6, 0))
    cv = tk.Canvas(left, bg="#FFFFFF", highlightthickness=0); cv.pack(fill="both", expand=True)
    hist = tk.Listbox(right, height=10, width=28, font=Fm(9)); hist.pack(fill="both", expand=True, pady=2)
    def new_game():
        import random
        st["secret"] = [random.randrange(len(colors)) for _ in range(4)]
        st["guess"] = []; st["rows"] = []; st["tries"] = 0; st["over"] = False
        hist.delete(0, "end"); status.configure(text="Purble Place：新游戏开始，你有 8 次机会")
        draw()
    def pick(i):
        if st["over"]: return
        if len(st["guess"]) < 4:
            st["guess"].append(i); draw()
            if len(st["guess"]) == 4:
                submit()
    def submit():
        if st["over"] or len(st["guess"]) != 4: return
        g = list(st["guess"]); s = list(st["secret"])
        black = 0; white = 0
        for i in range(4):
            if g[i] == s[i]:
                black += 1; g[i] = -1; s[i] = -2
        for i in range(4):
            if g[i] >= 0 and g[i] in s:
                white += 1; s[s.index(g[i])] = -3
        st["rows"].append((list(st["guess"]), black, white)); st["tries"] += 1
        hist.insert("end", "第 %d 次：%s  ●%d ○%d" % (st["tries"], " ".join(colors[x][1] for x in st["guess"]), black, white))
        hist.see("end")
        if black == 4:
            st["over"] = True
            status.configure(text="恭喜！你在第 %d 次猜中了！" % st["tries"]); play_sound("ding")
            app.msgbox("Purble Shop", "太棒了！你在第 %d 次猜中了颜色组合！" % st["tries"], "info")
        elif st["tries"] >= 8:
            st["over"] = True
            ans = " ".join(colors[x][1] for x in st["secret"])
            status.configure(text="机会用完了，答案是：" + ans)
            app.msgbox("Purble Shop", "8 次机会用完了。\n正确答案是：" + ans, "info")
        st["guess"] = []
        draw()
    def back():
        if st["guess"]: st["guess"].pop(); draw()
    def draw():
        cv.delete("all")
        w = max(420, cv.winfo_width())
        cv.create_text(w // 2, 24, text="猜猜看：4 个颜色是什么？", fill="#37474F", font=F(13, True))
        cv.create_text(w // 2, 48, text="当前组合（4 格）： ● 黑钉=颜色和位置都对  ○ 白钉=颜色对位置错", fill="#78909C", font=F(8))
        for i in range(4):
            x = w // 2 - 115 + i * 60
            cv.create_rectangle(x, 68, x + 46, 114, fill="#ECEFF1", outline="#90A4AE")
            if i < len(st["guess"]):
                cv.create_oval(x + 6, 74, x + 40, 108, fill=colors[st["guess"][i]][0], outline="#37474F")
        for r, (row, b, wt) in enumerate(st["rows"][-8:]):
            y = 130 + r * 26
            cv.create_text(24, y + 10, text=str(r + 1), fill="#546E7A", font=F(8))
            for i, ci in enumerate(row):
                x = 46 + i * 30
                cv.create_oval(x, y, x + 22, y + 22, fill=colors[ci][0], outline="#455A64")
            cv.create_text(190, y + 11, text="● %d   ○ %d" % (b, wt), anchor="w", fill="#37474F", font=F(9, True))
    for i, (col, nm) in enumerate(colors):
        b = tk.Button(right, text=nm, bg=col, fg="#FFFFFF", width=8, height=2, font=F(9, True), command=lambda ii=i: pick(ii))
        b.pack(pady=2)
    row = tk.Frame(right, bg="#F3F6FA"); row.pack(pady=2)
    XPButton(row, "退格", command=back, width=58, height=24).pack(side="left", padx=1)
    XPButton(row, "新游戏", command=new_game, width=64, height=24).pack(side="left", padx=1)
    new_game()



APP_REG = {
    "notepad": dict(title="无标题 - 记事本", icon="notepad", w=620, h=440, build=build_notepad, single=False),
    "calc": dict(title="计算器", icon="calc", w=272, h=286, build=build_calc, single=True, resizable=False),
    "minesweeper": dict(title="扫雷", icon="mine", w=202, h=293, build=build_minesweeper, single=True, resizable=False),
    "paint": dict(title="未命名 - 画图", icon="paint", w=712, h=592, build=build_paint, single=True),
    "cmd": dict(title="命令提示符", icon="cmd", w=660, h=420, build=build_cmd, single=False),
    "x86kernel": dict(title="Win7-X86 真内核", icon="cmd", w=700, h=520, build=build_x86kernel, single=True),
    "mycomputer": dict(title="我的电脑", icon="computer", w=780, h=520, build=build_explorer, single=True,
                       opts=dict(view="mycomputer")),
    "mydocs": dict(title="我的文档", icon="docs", w=780, h=500, build=build_explorer, single=True,
                   opts=dict(view="mydocs")),
    "mypics": dict(title="我的图片", icon="pics", w=740, h=480, build=build_explorer, single=True,
                   opts=dict(view="mypics")),
    "mymusic": dict(title="我的音乐", icon="media", w=740, h=480, build=build_explorer, single=True,
                    opts=dict(view="mymusic")),
    "recycle": dict(title="回收站", icon="recycle", w=740, h=460, build=build_explorer, single=True,
                    opts=dict(view="recycle")),
    "ie": dict(title="Microsoft Internet Explorer", icon="ie", w=820, h=580, build=build_ie, single=True),
    "wmp": dict(title="Windows Media Player 12", icon="wmp", w=544, h=456, build=build_wmp, single=True, resizable=False),
    "sysprops": dict(title="系统属性", icon="sysprops", w=420, h=470, build=build_sysprops, single=True, resizable=False),
    "display": dict(title="显示 属性", icon="display", w=440, h=480, build=build_display, single=True, resizable=False),
    "solitaire": dict(title="纸牌", icon="solitaire", w=600, h=505, build=build_solitaire, single=True, resizable=False),
    "wordpad": dict(title="文档1 - 写字板", icon="notepad", w=760, h=520, build=build_wordpad, single=False),
    "spreadsheet": dict(title="工作簿1 - 表格", icon="docs", w=900, h=560, build=build_spreadsheet, single=False),
    "slides": dict(title="演示文稿1 - 演示", icon="media", w=900, h=600, build=build_slides, single=False),
    "taskmgr": dict(title="Windows 任务管理器", icon="taskmgr", w=640, h=470, build=build_taskmgr, single=True),
    "imageviewer": dict(title="Windows 照片查看器", icon="photoviewer", w=900, h=640, build=build_imageviewer, single=True),
    "localfolder": dict(title="文件夹", icon="folder", w=720, h=500, build=build_localfolder),
    "zipmgr": dict(title="压缩管理器", icon="folder", w=680, h=470, build=build_zipmgr, single=True),
    "calendar": dict(title="日历", icon="desktop", w=680, h=540, build=build_calendar, single=True),
    "game2048": dict(title="2048", icon="solitaire", w=440, h=520, build=build_game2048, single=True, resizable=False),
    "tetris": dict(title="俄罗斯方块", icon="solitaire", w=520, h=520, build=build_tetris, single=True, resizable=False),
    "control": dict(title="控制面板", icon="control", w=780, h=520, build=build_control, single=True),
    "appcenter": dict(title="应用中心", icon="gear", w=780, h=540, build=build_appcenter, single=True),
    "appstore": dict(title="Win7 应用商店", icon="gear", w=960, h=610, build=build_appstore, single=True),
    "aihub": dict(title="AI 模型启动器", icon="wmp", w=980, h=660, build=build_aihub, single=True),
    "backupmgr": dict(title="系统备份与还原", icon="folder", w=760, h=520, build=build_backupmgr, single=True),
    "soundlib": dict(title="Win7 音效库", icon="volume", w=940, h=610, build=build_soundlib, single=True),
    "mediacenter": dict(title="Windows Media Center", icon="mediacenter", w=900, h=620, build=build_mediacenter, single=True),
    "dvdmaker": dict(title="Windows DVD Maker", icon="dvdmaker", w=760, h=520, build=build_dvdmaker, single=True),
    "faxscan": dict(title="Windows 传真和扫描", icon="fax", w=760, h=520, build=build_faxscan, single=True),
    "xpsviewer": dict(title="XPS 查看器", icon="xps", w=720, h=540, build=build_xpsviewer, single=True),
    "snipping": dict(title="截图工具", icon="snipping", w=720, h=480, build=build_snipping, single=True),
    "stickynotes": dict(title="便笺", icon="sticky", w=760, h=500, build=build_stickynotes, single=True),
    "mathinput": dict(title="数学输入面板", icon="mathinput", w=620, h=430, build=build_mathinput, single=True),
    "charmap": dict(title="字符映射表", icon="charmap", w=580, h=460, build=build_charmap, single=True),
    "journal": dict(title="Windows Journal", icon="journal", w=760, h=560, build=build_journal, single=True),
    "contacts": dict(title="Windows 联系人", icon="contacts", w=720, h=480, build=build_contacts, single=True),
    "devmgmt": dict(title="设备管理器", icon="devmgmt", w=760, h=520, build=build_devmgmt, single=True),
    "diskcleanup": dict(title="磁盘清理", icon="diskcleanup", w=540, h=420, build=build_diskcleanup, single=True),
    "defrag": dict(title="磁盘碎片整理程序", icon="defrag", w=600, h=440, build=build_defrag, single=True),
    "tasksched": dict(title="任务计划程序", icon="tasksched", w=760, h=500, build=build_tasksched, single=True),
    "eventviewer": dict(title="事件查看器", icon="eventviewer", w=800, h=520, build=build_eventviewer, single=True),
    "resmon": dict(title="资源监视器", icon="resmon", w=760, h=540, build=build_resmon, single=True),
    "perfmon": dict(title="性能监视器", icon="perfmon", w=740, h=520, build=build_perfmon, single=True),
    "services": dict(title="服务", icon="services", w=760, h=500, build=build_services, single=True),
    "msconfig": dict(title="系统配置", icon="msconfig", w=620, h=480, build=build_msconfig, single=True),
    "regedit": dict(title="注册表编辑器", icon="regedit", w=780, h=520, build=build_regedit, single=True),
    "sysrestore": dict(title="系统还原", icon="sysrestore", w=680, h=460, build=build_sysrestore, single=True),
    "defender": dict(title="Windows Defender", icon="defender", w=720, h=480, build=build_defender, single=True),
    "firewall": dict(title="Windows 防火墙", icon="firewall", w=700, h=450, build=build_firewall, single=True),
    "bitlocker": dict(title="BitLocker 驱动器加密", icon="bitlocker", w=680, h=460, build=build_bitlocker, single=True),
    "credmgr": dict(title="凭据管理器", icon="credmgr", w=700, h=440, build=build_credmgr, single=True),
    "easytransfer": dict(title="Windows 轻松传送", icon="easytransfer", w=700, h=440, build=build_easytransfer, single=True),
    "anytimeupgrade": dict(title="Windows Anytime Upgrade", icon="anytimeupgrade", w=600, h=400, build=build_anytimeupgrade, single=True),
    "wsearch": dict(title="Windows 搜索", icon="wsearch", w=720, h=500, build=build_wsearch, single=True),
    "rdp": dict(title="远程桌面连接", icon="rdp", w=640, h=460, build=build_rdp, single=True),
    "powershell": dict(title="Windows PowerShell", icon="powershell", w=760, h=500, build=build_powershell, single=True),
    "magnifier": dict(title="放大镜", icon="magnifier", w=520, h=460, build=build_magnifier, single=True),
    "osk": dict(title="屏幕键盘", icon="osk", w=760, h=430, build=build_osk, single=True),
    "narrator": dict(title="讲述人", icon="narrator", w=660, h=470, build=build_narrator, single=True),
    "speechrec": dict(title="Windows 语音识别", icon="speechrec", w=700, h=480, build=build_speechrec, single=True),
    "synccenter": dict(title="同步中心", icon="synccenter", w=640, h=440, build=build_synccenter, single=True),
    "mobility": dict(title="Windows 移动中心", icon="mobility", w=520, h=470, build=build_mobility, single=True),
    "projection": dict(title="连接到投影仪", icon="projection", w=560, h=460, build=build_projection, single=True),
    "useraccounts": dict(title="用户账户", icon="useraccounts", w=680, h=460, build=build_useraccounts, single=True),
    "networkcenter": dict(title="网络和共享中心", icon="networkcenter", w=720, h=480, build=build_networkcenter, single=True),
    "devicesprinters": dict(title="设备和打印机", icon="devicesprinters", w=740, h=480, build=build_devicesprinters, single=True),
    "fonts": dict(title="字体", icon="fonts", w=760, h=500, build=build_fonts, single=True),
    "freecell": dict(title="空当接龙", icon="freecell", w=800, h=600, build=build_freecell, single=True),
    "spider": dict(title="蜘蛛纸牌", icon="spider", w=800, h=600, build=build_spider, single=True),
    "hearts": dict(title="红心大战", icon="hearts", w=760, h=600, build=build_hearts, single=True),
    "chess": dict(title="Chess Titans", icon="chess", w=640, h=620, build=build_chess, single=True),
    "mahjong": dict(title="Mahjong Titans", icon="mahjong", w=760, h=540, build=build_mahjong, single=True),
    "purble": dict(title="Purble Place", icon="purble", w=700, h=560, build=build_purble, single=True),
    "photogallery": dict(title="Windows Live 照片库", icon="photogallery", w=760, h=540, build=build_photogallery, single=True),
    "moviemaker": dict(title="Windows Live 影音制作", icon="moviemaker", w=780, h=520, build=build_moviemaker, single=True),
    "messenger": dict(title="Windows Live Messenger", icon="messenger", w=720, h=500, build=build_messenger, single=True),
}


# ---------------------------------------------------------------- save data
WINXP_DATA_DIR = [""]


def winxp_default_data_dir():
    return os.path.dirname(os.path.abspath(__file__))


def winxp_config_path():
    return os.path.join(winxp_default_data_dir(), "win7_config.json")


def winxp_data_dir():
    if WINXP_DATA_DIR[0]:
        return WINXP_DATA_DIR[0]
    p = (os.environ.get("WINXP_SAVE") or "").strip()
    if p:
        return os.path.dirname(os.path.abspath(p))
    return winxp_default_data_dir()


def winxp_load_config():
    try:
        with open(winxp_config_path(), "r", encoding="utf-8") as fh:
            raw = json.load(fh)
        d = raw.get("data_dir") if isinstance(raw, dict) else None
        if isinstance(d, str) and d.strip():
            d = os.path.abspath(d.strip())
            os.makedirs(d, exist_ok=True)
            WINXP_DATA_DIR[0] = d
            return True
    except Exception:
        pass
    return False


def winxp_save_config(d):
    try:
        tmp = winxp_config_path() + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump({"data_dir": d}, fh, ensure_ascii=False, indent=1)
        os.replace(tmp, winxp_config_path())
        return True
    except Exception:
        return False


WINXP_STORE_FOLDER = "Win7存储点位"


def win7_diag_dir():
    d = os.path.join(winxp_data_dir(), "诊断")
    try:
        os.makedirs(d, exist_ok=True)
    except Exception:
        pass
    return d


def win7_log(msg):
    try:
        with open(os.path.join(win7_diag_dir(), "win7.log"), "a", encoding="utf-8") as fh:
            fh.write("%s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), str(msg)[:2000]))
    except Exception:
        pass


def win7_log_exc(where, exc_type, exc, tb):
    try:
        import traceback
        txt = "".join(traceback.format_exception(exc_type, exc, tb))
        with open(os.path.join(win7_diag_dir(), "win7.log"), "a", encoding="utf-8") as fh:
            fh.write("%s [%s]\n%s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), where, txt[:12000]))
    except Exception:
        pass


def win7_hang_flag():
    return os.path.join(win7_diag_dir(), "hang.flag")


def win7_dump_hang(reason):
    try:
        import faulthandler
        fn = os.path.join(win7_diag_dir(), "卡死日志_%s.txt" % time.strftime("%Y%m%d_%H%M%S"))
        with open(fn, "a", encoding="utf-8") as fh:
            fh.write("Win7 %s 检测到界面无响应：%s\n" % (VERSION, reason))
            fh.flush()
            try:
                faulthandler.dump_traceback(file=fh, all_threads=True)
            except Exception:
                fh.write("（无法导出线程堆栈）\n")
        try:
            with open(win7_hang_flag(), "w", encoding="utf-8") as fh:
                fh.write("%s\n%s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), reason))
        except Exception:
            pass
        return fn
    except Exception:
        return ""


def win7_clear_hang_flag():
    try:
        if os.path.isfile(win7_hang_flag()):
            os.remove(win7_hang_flag())
    except Exception:
        pass


def winxp_pick_data_dir(root):
    from tkinter import filedialog
    default = winxp_default_data_dir()
    try:
        parent = filedialog.askdirectory(parent=root, title="首次启动：请选择存储位置（将在此创建「Win7存储点位」文件夹，存档、下载文件、虚拟磁盘、文档等都保存在其中）",
                                         initialdir=default, mustexist=False)
    except Exception:
        parent = ""
    if not parent:
        parent = default
    parent = os.path.abspath(parent)
    if os.path.basename(parent) == WINXP_STORE_FOLDER:
        chosen = parent
    else:
        chosen = os.path.join(parent, WINXP_STORE_FOLDER)
    try:
        os.makedirs(chosen, exist_ok=True)
    except Exception:
        chosen = os.path.join(default, WINXP_STORE_FOLDER)
        try:
            os.makedirs(chosen, exist_ok=True)
        except Exception:
            chosen = default
    WINXP_DATA_DIR[0] = chosen
    winxp_save_config(chosen)
    try:
        old = os.path.join(default, "win7_save.json")
        new = os.path.join(chosen, "win7_save.json")
        if os.path.abspath(chosen) != os.path.abspath(default) and not os.path.isfile(new) and os.path.isfile(old):
            import shutil
            shutil.copy2(old, new)
    except Exception:
        pass
    return chosen


def win7_xp_source_dir(path):
    p = os.path.abspath(str(path or "").strip())
    if not p:
        return ""
    cands = [p]
    if os.path.basename(p) != "WinXP存储点位":
        cands.append(os.path.join(p, "WinXP存储点位"))
    par = os.path.dirname(p)
    if par and par != p:
        cands.append(par)
    for c in cands:
        if os.path.isdir(os.path.join(c, "XP_Sim")) or os.path.isfile(os.path.join(c, "winxp_save.json")):
            return c
    return p


def win7_migrate_from_xp(xp_dir, retain=True, xp_save=""):
    src = win7_xp_source_dir(xp_dir)
    res = {"ok": False, "retain": bool(retain), "source": src, "files": 0, "dirs": 0, "settings": 0, "target": winxp_data_dir(), "error": ""}
    if not src or not os.path.isdir(src):
        res["error"] = "未找到 Windows XP 数据目录"
        return res
    dst_data = winxp_data_dir()
    dst_fs = os.path.join(dst_data, "Win7_Sim")
    try:
        os.makedirs(dst_data, exist_ok=True)
        if not retain:
            if os.path.isdir(dst_fs):
                shutil.rmtree(dst_fs, ignore_errors=True)
            sp0 = save_path()
            if os.path.isfile(sp0):
                os.remove(sp0)
        for d in ("我的文档", "桌面", "图片", "音乐", "视频"):
            os.makedirs(os.path.join(dst_fs, d), exist_ok=True)
        if retain:
            src_fs = os.path.join(src, "XP_Sim")
            if os.path.isdir(src_fs):
                for root, dirs, files in os.walk(src_fs):
                    rel = os.path.relpath(root, src_fs)
                    troot = dst_fs if rel == "." else os.path.join(dst_fs, rel)
                    os.makedirs(troot, exist_ok=True)
                    res["dirs"] += 1
                    for fn in files:
                        try:
                            shutil.copy2(os.path.join(root, fn), os.path.join(troot, fn))
                            res["files"] += 1
                        except Exception:
                            pass
        allowed = {"win7", "dawn", "win7_lake", "win7_fall", "win7_flower"} | {"win7hd%02d" % i for i in range(1, 32)}
        base = dict(version=VERSION, wallpaper="win7", volume=62, recycle_bin=[], minesweeper={}, solitaire_wins=0,
                    wheels_prompted=False, dl_files=[], os_version="win7", win7_declined=False, xp_small="",
                    win7_keep=bool(retain), win7_size_mb=9216)
        if retain:
            raw = None
            src_saves = []
            if xp_save:
                src_saves.append(os.path.abspath(xp_save))
            src_saves += [os.path.join(src, "winxp_save.json"), os.path.join(src, "win7_save.json")]
            for fp in src_saves:
                if os.path.isfile(fp):
                    try:
                        with open(fp, "r", encoding="utf-8") as fh:
                            raw = json.load(fh)
                        break
                    except Exception:
                        raw = None
            if isinstance(raw, dict):
                wp = raw.get("wallpaper")
                if isinstance(wp, str):
                    if wp == "xp_small_dawn" or wp == "xp_dawn":
                        wp = "dawn"
                    if wp in allowed:
                        base["wallpaper"] = wp
                try:
                    base["volume"] = max(0, min(100, int(raw.get("volume", 62))))
                    res["settings"] += 1
                except Exception:
                    pass
                if isinstance(raw.get("recycle_bin"), list):
                    base["recycle_bin"] = [x for x in raw["recycle_bin"] if isinstance(x, (str, dict))][:300]
                    res["settings"] += 1
                if isinstance(raw.get("minesweeper"), dict):
                    for k, v in raw["minesweeper"].items():
                        try:
                            base["minesweeper"][str(k)] = int(v)
                        except Exception:
                            pass
                    res["settings"] += 1
                try:
                    base["solitaire_wins"] = max(0, int(raw.get("solitaire_wins", 0)))
                    res["settings"] += 1
                except Exception:
                    pass
                base["wheels_prompted"] = bool(raw.get("wheels_prompted"))
                dls = []
                for f in raw.get("dl_files") or []:
                    try:
                        if isinstance(f, dict) and isinstance(f.get("name"), str) and isinstance(f.get("data"), str) and isinstance(f.get("path"), list):
                            dls.append({"path": [str(x) for x in f["path"]], "name": f["name"], "size": int(f.get("size") or 0),
                                        "gz": bool(f.get("gz", True)), "data": f["data"]})
                    except Exception:
                        pass
                base["dl_files"] = dls[-40:]
                if dls:
                    res["settings"] += 1
        d = os.path.dirname(save_path())
        if d and not os.path.isdir(d):
            os.makedirs(d, exist_ok=True)
        tmp = save_path() + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(base, fh, ensure_ascii=False, indent=1)
        os.replace(tmp, save_path())
        res["ok"] = True
        try:
            with open(os.path.join(dst_data, "xp_import.json"), "w", encoding="utf-8") as fh:
                json.dump(dict(res, time=time.strftime("%Y-%m-%d %H:%M:%S")), fh, ensure_ascii=False, indent=1)
        except Exception:
            pass
        return res
    except Exception as exc:
        res["error"] = str(exc) or exc.__class__.__name__
        return res


def save_path():
    p = (os.environ.get("WINXP_SAVE") or "").strip()
    if p:
        return p
    return os.path.join(winxp_data_dir(), "win7_save.json")


def load_save():
    d = dict(version=VERSION, wallpaper="win7", volume=62, recycle_bin=[], minesweeper={}, solitaire_wins=0,
             wheels_prompted=False, dl_files=[], os_version="win7", win7_declined=False, xp_small="",
             win7_keep=True, win7_size_mb=9216)
    try:
        with open(save_path(), "r", encoding="utf-8") as fh:
            raw = json.load(fh)
    except Exception:
        return d
    if not isinstance(raw, dict):
        return d
    if isinstance(raw.get("wallpaper"), str) and raw["wallpaper"].strip():
        d["wallpaper"] = raw["wallpaper"].strip()
    try:
        d["volume"] = max(0, min(100, int(raw.get("volume", 62))))
    except Exception:
        pass
    if isinstance(raw.get("recycle_bin"), list):
        d["recycle_bin"] = [x for x in raw["recycle_bin"] if isinstance(x, (str, dict))][:300]
    if isinstance(raw.get("minesweeper"), dict):
        for k, v in raw["minesweeper"].items():
            try:
                d["minesweeper"][str(k)] = int(v)
            except Exception:
                pass
    try:
        d["solitaire_wins"] = max(0, int(raw.get("solitaire_wins", 0)))
    except Exception:
        pass
    d["wheels_prompted"] = bool(raw.get("wheels_prompted"))
    dls = []
    for f in raw.get("dl_files") or []:
        try:
            if isinstance(f, dict) and isinstance(f.get("name"), str) and isinstance(f.get("data"), str) and isinstance(f.get("path"), list):
                dls.append({"path": [str(x) for x in f["path"]], "name": f["name"], "size": int(f.get("size") or 0),
                            "gz": bool(f.get("gz", True)), "data": f["data"]})
        except Exception:
            pass
    d["dl_files"] = dls[-40:]
    if raw.get("os_version") == "win7":
        d["os_version"] = "win7"
    d["win7_declined"] = bool(raw.get("win7_declined"))
    if isinstance(raw.get("xp_small"), str):
        d["xp_small"] = raw["xp_small"][:40]
    if isinstance(raw.get("win7_keep"), bool):
        d["win7_keep"] = raw["win7_keep"]
    try:
        d["win7_size_mb"] = max(0, int(raw.get("win7_size_mb") or 0))
    except Exception:
        pass
    return d


def save_data(**kw):
    try:
        d = os.path.dirname(save_path())
        if d and not os.path.isdir(d):
            os.makedirs(d, exist_ok=True)
        tmp = save_path() + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(kw, fh, ensure_ascii=False, indent=1)
        os.replace(tmp, save_path())
        return True
    except Exception:
        return False


# ---------------------------------------------------------------- system backup / restore (10-day retention)
BACKUP_RETENTION_DAYS = 10


def backup_dir():
    d = os.path.join(winxp_data_dir(), "系统备份")
    try:
        os.makedirs(d, exist_ok=True)
    except Exception:
        pass
    return d


def backup_purge_expired(now=None):
    """Delete backups older than BACKUP_RETENTION_DAYS; returns removed file names."""
    now = time.time() if now is None else now
    removed = []
    try:
        names = os.listdir(backup_dir())
    except Exception:
        return removed
    limit = BACKUP_RETENTION_DAYS * 86400
    for nm in names:
        if not nm.lower().endswith(".zip"):
            continue
        fp = os.path.join(backup_dir(), nm)
        try:
            if os.path.isfile(fp) and now - os.path.getmtime(fp) >= limit:
                os.remove(fp)
                removed.append(nm)
        except Exception:
            pass
    return removed


def backup_list():
    import zipfile
    backup_purge_expired()
    d = backup_dir()
    now = time.time()
    out = []
    try:
        names = os.listdir(d)
    except Exception:
        names = []
    for nm in names:
        if not nm.lower().endswith(".zip"):
            continue
        fp = os.path.join(d, nm)
        try:
            sz = os.path.getsize(fp)
            mt = os.path.getmtime(fp)
        except Exception:
            continue
        meta = {}
        try:
            with zipfile.ZipFile(fp, "r") as z:
                if "backup_meta.json" in z.namelist():
                    meta = json.loads(z.read("backup_meta.json").decode("utf-8", "replace"))
        except Exception:
            meta = {}
        left = mt + BACKUP_RETENTION_DAYS * 86400 - now
        out.append({"name": nm, "path": fp, "size": sz, "mtime": mt,
                    "created": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(mt)),
                    "expires": time.strftime("%Y-%m-%d %H:%M", time.localtime(mt + BACKUP_RETENTION_DAYS * 86400)),
                    "days_left": max(0, int(math.ceil(left / 86400.0))),
                    "note": str(meta.get("note") or "系统备份"),
                    "version": str(meta.get("version") or "")})
    out.sort(key=lambda x: x["mtime"], reverse=True)
    return out


def _win7_bk_begin(app):
    if app is not None:
        try:
            app._hang_busy = int(getattr(app, "_hang_busy", 0)) + 1
            app._last_beat = time.time()
        except Exception:
            pass


def _win7_bk_end(app):
    if app is not None:
        try:
            app._hang_busy = max(0, int(getattr(app, "_hang_busy", 0)) - 1)
            app._last_beat = time.time()
        except Exception:
            pass


def _win7_bk_pump(app):
    if app is not None:
        try:
            app._last_beat = time.time()
            app.root.update_idletasks()
        except Exception:
            pass


def backup_create(app=None, note="", purge=True, skip_heavy=False):
    import zipfile
    _win7_bk_begin(app)
    try:
        return _backup_create_inner(app, note, purge, skip_heavy)
    finally:
        _win7_bk_end(app)


def _backup_create_inner(app=None, note="", purge=True, skip_heavy=False):
    import zipfile
    if purge:
        backup_purge_expired()
    d = backup_dir()
    now = time.time()
    base = "Win7备份_" + time.strftime("%Y%m%d-%H%M%S", time.localtime(now))
    name = base + ".zip"
    path = os.path.join(d, name)
    n = 2
    while os.path.exists(path):
        name = base + "_%d.zip" % n
        path = os.path.join(d, name)
        n += 1
    tmp = path + ".tmp"
    if app is not None:
        try:
            app.persist(force=True)
        except Exception:
            pass
    meta = {"created": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(now)), "ts": now, "version": VERSION,
            "note": note or "手动备份", "retention_days": BACKUP_RETENTION_DAYS,
            "expires": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(now + BACKUP_RETENTION_DAYS * 86400))}
    count = 0
    data_size = 0
    try:
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            z.writestr("backup_meta.json", json.dumps(meta, ensure_ascii=False, indent=1))
            for _sf in ("win7.py", "README.md", "使用说明.txt", "broadcast.txt", "update.json"):
                _spf = os.path.join(winxp_app_dir(), _sf)
                if os.path.isfile(_spf):
                    try:
                        z.write(_spf, "win7_system/" + _sf)
                    except Exception:
                        pass
            _img_ext = (".png", ".jpg", ".jpeg", ".gif", ".bmp", ".ico", ".webp")
            _ad = os.path.join(winxp_app_dir(), "assets")
            if os.path.isdir(_ad):
                for _r2, _d2, _f2 in os.walk(_ad):
                    _d2[:] = [x for x in _d2 if x not in ("__pycache__", "sounds_extra", "sounds")]
                    for _fn2 in _f2:
                        if not _fn2.lower().endswith(_img_ext):
                            continue
                        _fp2 = os.path.join(_r2, _fn2)
                        _arc2 = "win7_images/assets/" + os.path.relpath(_fp2, _ad).replace(os.sep, "/")
                        try:
                            z.write(_fp2, _arc2)
                            count += 1
                            data_size += os.path.getsize(_fp2)
                            if count % 25 == 0:
                                _win7_bk_pump(app)
                        except Exception:
                            pass
            sp = save_path()
            if os.path.isfile(sp):
                z.write(sp, "win7_save.json")
                count += 1
            elif app is not None:
                z.writestr("win7_save.json", json.dumps(getattr(app, "save", {}), ensure_ascii=False, indent=1))
                count += 1
            sim = os.path.join(winxp_data_dir(), "Win7_Sim")
            if os.path.isdir(sim):
                heavy = ("\u6a21\u578b", "\u5e94\u7528\u5546\u5e97", "\u97f3\u6548\u5e93")
                _imgext = (".png", ".jpg", ".jpeg", ".gif", ".bmp", ".ico", ".webp")
                for root, dirs, files in os.walk(sim):
                    dirs[:] = [x for x in dirs if x != "__pycache__"]
                    _in_heavy = False
                    if skip_heavy and os.path.abspath(root) == os.path.abspath(sim):
                        for _x in list(dirs):
                            if _x in heavy:
                                # 大目录仅单独收集图片文件，确保每次备份都包含图片
                                for _r3, _d3, _f3 in os.walk(os.path.join(sim, _x)):
                                    _d3[:] = [q for q in _d3 if q != "__pycache__"]
                                    for _fn3 in _f3:
                                        if _fn3.lower().endswith(_imgext):
                                            _fp3 = os.path.join(_r3, _fn3)
                                            _arc3 = "Win7_Sim/" + os.path.relpath(_fp3, sim).replace(os.sep, "/")
                                            try:
                                                z.write(_fp3, _arc3)
                                                count += 1
                                                data_size += os.path.getsize(_fp3)
                                            except Exception:
                                                pass
                        dirs[:] = [x for x in dirs if x not in heavy]
                    for fn in files:
                        fp = os.path.join(root, fn)
                        arc = "Win7_Sim/" + os.path.relpath(fp, sim).replace(os.sep, "/")
                        try:
                            z.write(fp, arc)
                            count += 1
                            data_size += os.path.getsize(fp)
                            if count % 25 == 0:
                                _win7_bk_pump(app)
                        except Exception:
                            pass
        size = os.path.getsize(tmp)
        os.replace(tmp, path)
    except Exception as exc:
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except Exception:
            pass
        return {"ok": False, "error": str(exc)[:200]}
    return {"ok": True, "path": path, "name": name, "size": size, "files": count, "data_size": data_size, "meta": meta}


def backup_restore(app, path):
    _win7_bk_begin(app)
    try:
        return _backup_restore_inner(app, path)
    finally:
        _win7_bk_end(app)


def _backup_restore_inner(app, path):
    import zipfile
    if not path or not os.path.isfile(path):
        return False, "找不到备份文件。"
    safety = None
    if app is not None:
        try:
            safety = backup_create(app, "还原前自动备份", purge=False)
        except Exception:
            safety = None
    tmp = os.path.join(backup_dir(), "_restore_tmp")
    try:
        if os.path.isdir(tmp):
            shutil.rmtree(tmp, ignore_errors=True)
        os.makedirs(tmp, exist_ok=True)
        with zipfile.ZipFile(path, "r") as z:
            for info in z.infolist():
                nm = info.filename.replace("\\", "/")
                if nm.endswith("/"):
                    continue
                parts = [x for x in nm.split("/") if x not in ("", ".")]
                if not parts or ".." in parts:
                    continue
                if parts[0] not in ("win7_save.json", "Win7_Sim", "backup_meta.json", "win7_system", "win7_images"):
                    continue
                dest = os.path.join(tmp, *parts)
                dd = os.path.dirname(dest)
                if dd and not os.path.isdir(dd):
                    os.makedirs(dd, exist_ok=True)
                with z.open(info) as src, open(dest, "wb") as dst:
                    shutil.copyfileobj(src, dst, 1024 * 1024)
                _win7_bk_pump(app)
    except Exception as exc:
        shutil.rmtree(tmp, ignore_errors=True)
        return False, "备份文件损坏或无法读取：" + str(exc)[:160]
    try:
        ts = os.path.join(tmp, "win7_save.json")
        if os.path.isfile(ts):
            os.replace(ts, save_path())
        new_sys = os.path.join(tmp, "win7_system")
        if os.path.isdir(new_sys):
            for _sf in os.listdir(new_sys):
                try:
                    shutil.copy2(os.path.join(new_sys, _sf), os.path.join(winxp_app_dir(), _sf))
                except Exception:
                    pass
        new_img = os.path.join(tmp, "win7_images")
        if os.path.isdir(new_img):
            _dstimg = os.path.join(winxp_app_dir(), "assets")
            for _r4, _d4, _f4 in os.walk(new_img):
                _rel4 = os.path.relpath(_r4, new_img)
                _td4 = _dstimg if _rel4 == "." else os.path.join(_dstimg, _rel4)
                try:
                    os.makedirs(_td4, exist_ok=True)
                except Exception:
                    pass
                for _fn4 in _f4:
                    try:
                        shutil.copy2(os.path.join(_r4, _fn4), os.path.join(_td4, _fn4))
                    except Exception:
                        pass
        if os.path.isdir(new_sys) or os.path.isdir(new_img):
            try:
                win7_integrity_write()
            except Exception:
                pass
        new_sim = os.path.join(tmp, "Win7_Sim")
        if os.path.isdir(new_sim):
            target = os.path.join(winxp_data_dir(), "Win7_Sim")
            old = target + ".bak_restore"
            if os.path.isdir(old):
                shutil.rmtree(old, ignore_errors=True)
            if os.path.isdir(target):
                os.replace(target, old)
            try:
                shutil.move(new_sim, target)
            except Exception:
                if os.path.isdir(old) and not os.path.isdir(target):
                    os.replace(old, target)
                raise
            if os.path.isdir(old):
                for nm in ("\u6a21\u578b", "\u5e94\u7528\u5546\u5e97", "\u97f3\u6548\u5e93"):
                    sp = os.path.join(old, nm)
                    dp = os.path.join(target, nm)
                    if os.path.isdir(sp) and not os.path.exists(dp):
                        try:
                            shutil.move(sp, dp)
                        except Exception:
                            pass
            shutil.rmtree(old, ignore_errors=True)
    except Exception as exc:
        shutil.rmtree(tmp, ignore_errors=True)
        return False, "还原失败：" + str(exc)[:160]
    shutil.rmtree(tmp, ignore_errors=True)
    if app is not None:
        try:
            app._reload_after_restore()
        except Exception:
            pass
    msg = "系统已还原到备份时间点。"
    if safety and safety.get("ok"):
        msg += "\n还原前已自动创建安全备份：%s" % safety["name"]
    return True, msg


# ---------------------------------------------------------------- cloud update
WINXP_REPO = "aohu20/win7"
WINXP_MANIFESTS = [
    "https://cdn.jsdelivr.net/gh/%s@main/update.json" % WINXP_REPO,
    "https://raw.githubusercontent.com/%s/main/update.json" % WINXP_REPO,
    "https://ghfast.top/https://raw.githubusercontent.com/%s/main/update.json" % WINXP_REPO,
    "https://api.github.com/repos/%s/contents/update.json?ref=main" % WINXP_REPO,
]

WINXP_BROADCASTS = [
    "https://cdn.jsdelivr.net/gh/%s@main/broadcast.txt" % WINXP_REPO,
    "https://raw.githubusercontent.com/%s/main/broadcast.txt" % WINXP_REPO,
    "https://ghfast.top/https://raw.githubusercontent.com/%s/main/broadcast.txt" % WINXP_REPO,
]


def winxp_fetch_broadcast():
    for u in WINXP_BROADCASTS:
        try:
            if "cdn.jsdelivr.net" in u:
                u = u + "?v=%d" % int(time.time() // 60)
            req = urllib.request.Request(u, headers={"User-Agent": IE_UA, "Cache-Control": "no-cache"})
            with urllib.request.urlopen(req, timeout=5) as r:
                raw = r.read(16384).decode("utf-8", "replace").strip()
            if raw:
                return raw[:600]
        except Exception:
            continue
    return None


def ver_tuple(v):
    out = []
    for p in re.findall(r"\d+", str(v or "")):
        out.append(int(p))
    out = out[:4]
    while len(out) < 4:
        out.append(0)
    return tuple(out)


def winxp_check_update():
    import queue
    q = queue.Queue()
    n = len(WINXP_MANIFESTS)

    def work(u):
        t0 = time.time()
        try:
            if "cdn.jsdelivr.net" in u:
                u = u + "?v=%d" % int(time.time() // 60)
            hdr = {"User-Agent": IE_UA, "Cache-Control": "no-cache", "Accept": "*/*"}
            if "api.github.com" in u:
                hdr["Accept"] = "application/vnd.github.raw"
            req = urllib.request.Request(u, headers=hdr)
            with urllib.request.urlopen(req, timeout=8) as r:
                meta = json.loads(r.read(262144).decode("utf-8", "replace"))
            if isinstance(meta, dict) and meta.get("version"):
                q.put((meta, None, time.time() - t0))
            else:
                q.put((None, "更新清单格式错误", time.time() - t0))
        except Exception as exc:
            q.put((None, str(exc) or exc.__class__.__name__, time.time() - t0))

    for u in WINXP_MANIFESTS:
        threading.Thread(target=work, args=(u,), daemon=True).start()
    best = None
    best_cost = 9e9
    last = "网络不可用"
    deadline = time.time() + 10
    for _ in range(n):
        rem = deadline - time.time()
        if rem <= 0:
            break
        try:
            meta, err, cost = q.get(timeout=rem)
        except queue.Empty:
            break
        if meta:
            if best is None:
                best, best_cost = meta, cost
            else:
                vm, vb = ver_tuple(meta.get("version")), ver_tuple(best.get("version"))
                if vm > vb or (vm == vb and cost < best_cost):
                    best, best_cost = meta, cost
        elif err:
            last = err
    if best:
        return best, None
    return None, last


def win7_update_urls(meta):
    urls = []

    def add(u):
        if isinstance(u, str) and u.startswith("http") and u not in urls:
            urls.append(u)

    asset = str(meta.get("asset") or "").strip().lstrip("/")
    ver = str(meta.get("version") or "").strip()
    if asset and "/" in asset and ver and re.match(r"^[0-9A-Za-z._-]+$", ver):
        add("https://cdn.jsdelivr.net/gh/%s@v%s/%s" % (WINXP_REPO, ver, urllib.parse.quote(asset)))
    for u in (meta.get("urls") or []):
        add(u)
    urls.sort(key=lambda x: (0 if "jsdelivr" in x and "@v" in x else (1 if "jsdelivr" in x else (2 if "raw.githubusercontent" in x else 3))))
    if asset:
        if "/" in asset:
            enc = urllib.parse.quote(asset)
            add("https://cdn.jsdelivr.net/gh/%s@main/%s" % (WINXP_REPO, enc))
            add("https://raw.githubusercontent.com/%s/main/%s" % (WINXP_REPO, enc))
            add("https://ghfast.top/https://raw.githubusercontent.com/%s/main/%s" % (WINXP_REPO, enc))
        else:
            gh = "https://github.com/%s/releases/latest/download/" % WINXP_REPO
            add("https://ghfast.top/" + gh + asset)
            add(gh + asset)
            add("https://cdn.jsdelivr.net/gh/%s@main/%s" % (WINXP_REPO, asset))
    return urls


def winxp_app_dir():
    return os.path.dirname(os.path.abspath(__file__))


def winxp_stage_dir():
    return os.path.join(winxp_app_dir(), "win7_update")


def winxp_pending_update():
    pj = os.path.join(winxp_stage_dir(), "pending.json")
    if not os.path.isfile(pj):
        return None
    try:
        meta = json.loads(open(pj, "r", encoding="utf-8").read())
        if isinstance(meta, dict) and meta.get("version"):
            return meta
    except Exception:
        pass
    return None


def winxp_apply_pending_update():
    import shutil
    sd = winxp_stage_dir()
    meta = winxp_pending_update()
    if not meta:
        shutil.rmtree(sd, ignore_errors=True)
        return False, ""
    src = os.path.join(sd, "files")
    dst = winxp_app_dir()
    if not os.path.isfile(os.path.join(src, "win7.py")):
        shutil.rmtree(sd, ignore_errors=True)
        return False, ""
    try:
        _new_src = open(os.path.join(src, "win7.py"), "r", encoding="utf-8", errors="replace").read()
        compile(_new_src, "win7.py", "exec")
    except Exception as _se:
        try:
            win7_log("更新包语法预检失败，已放弃安装并保留旧版：" + str(_se)[:160])
        except Exception:
            pass
        shutil.rmtree(sd, ignore_errors=True)
        return False, ""
    _prev_py = os.path.join(dst, "win7_prev.py")
    _prev_meta = os.path.join(dst, "win7_prev.json")
    try:
        _cur_py = os.path.join(dst, "win7.py")
        if os.path.isfile(_cur_py):
            _old_txt = open(_cur_py, "r", encoding="utf-8", errors="replace").read()
            _m = re.search(r'^\s*VERSION\s*=\s*["\']([^"\']+)["\']', _old_txt, re.M)
            _old_ver = _m.group(1) if _m else ""
            shutil.copy2(_cur_py, _prev_py)
            with open(_prev_meta, "w", encoding="utf-8") as _fh:
                json.dump(dict(version=_old_ver, saved_at=time.strftime("%Y-%m-%d %H:%M:%S"),
                               from_version=str(meta.get("version") or "")), _fh, ensure_ascii=False, indent=1)
    except Exception:
        pass
    try:
        for name in os.listdir(src):
            if name in ("win7_save.json", "win7_save.json.tmp", "__pycache__", "win7_update"):
                continue
            sp = os.path.join(src, name)
            dp = os.path.join(dst, name)
            if os.path.isdir(sp):
                for r2, d2, f2 in os.walk(sp):
                    rel = os.path.relpath(r2, sp)
                    tdir = dp if rel == "." else os.path.join(dp, rel)
                    os.makedirs(tdir, exist_ok=True)
                    for fn in f2:
                        a = os.path.join(r2, fn)
                        b = os.path.join(tdir, fn)
                        try:
                            if os.path.isfile(b) and os.path.getsize(b) == os.path.getsize(a) and fn != "win7.py":
                                continue
                        except Exception:
                            pass
                        shutil.copy2(a, b)
            else:
                shutil.copy2(sp, dp)
    except Exception as _ue:
        try:
            if os.path.isfile(_prev_py):
                shutil.copy2(_prev_py, os.path.join(dst, "win7.py"))
            win7_log("更新安装失败，已回滚旧版：" + str(_ue)[:160])
        except Exception:
            pass
        return False, ""
    shutil.rmtree(sd, ignore_errors=True)
    try:
        win7_integrity_write()
    except Exception:
        pass
    return True, str(meta.get("version") or "")


def winxp_proc_tree(root_pid):
    try:
        import ctypes
        from ctypes import wintypes

        class PE32(ctypes.Structure):
            _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD),
                        ("th32DefaultHeapID", ctypes.c_void_p), ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
                        ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", ctypes.c_long), ("dwFlags", wintypes.DWORD),
                        ("szExeFile", wintypes.WCHAR * 260)]
        k = ctypes.windll.kernel32
        k.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
        k.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
        k.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
        k.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
        snap = k.CreateToolhelp32Snapshot(2, 0)
        if not snap or snap == wintypes.HANDLE(-1).value:
            return set([root_pid]), {}
        pe = PE32()
        pe.dwSize = ctypes.sizeof(PE32)
        kids = {}
        names = {}
        ok = k.Process32FirstW(snap, ctypes.byref(pe))
        while ok:
            pid = int(pe.th32ProcessID)
            ppid = int(pe.th32ParentProcessID)
            names[pid] = pe.szExeFile
            kids.setdefault(ppid, []).append(pid)
            ok = k.Process32NextW(snap, ctypes.byref(pe))
        k.CloseHandle(snap)
        out = set([root_pid])
        st = [root_pid]
        while st:
            q = st.pop()
            for c in kids.get(q, []):
                if c not in out:
                    out.add(c)
                    st.append(c)
        return out, names
    except Exception:
        return set([root_pid]), {}


def winxp_enum_win_for_pids(pids):
    try:
        import ctypes
        from ctypes import wintypes
        u = ctypes.windll.user32
        res = []
        cb_t = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        def cb(h, lp):
            try:
                if not u.IsWindowVisible(h):
                    return True
                ln = u.GetWindowTextLengthW(h)
                if ln <= 0:
                    return True
                pid = wintypes.DWORD(0)
                u.GetWindowThreadProcessId(h, ctypes.byref(pid))
                if int(pid.value) not in pids:
                    return True
                ex = u.GetWindowLongW(h, -20) & 0xFFFFFFFF
                if ex & 0x80 or ex & 0x8:
                    return True
                buf = ctypes.create_unicode_buffer(ln + 2)
                u.GetWindowTextW(h, buf, ln + 1)
                res.append((int(h), int(pid.value), buf.value))
            except Exception:
                pass
            return True
        u.EnumWindows(cb_t(cb), 0)
        return res
    except Exception:
        return []


def winxp_is_window(hwnd):
    try:
        return bool(win32_u32().IsWindow(hwnd))
    except Exception:
        return False


def winxp_embed_child(child, parent, w, h):
    try:
        u = win32_u32()
        st = u.GetWindowLongW(child, -16) & 0xFFFFFFFF
        st = (st & ~(0x80000000 | 0x00C00000 | 0x00040000 | 0x00010000 | 0x00020000 | 0x00080000)) | 0x40000000 | 0x10000000 | 0x02000000 | 0x04000000
        u.SetWindowLongW(child, -16, st if st < 0x80000000 else st - 0x100000000)
        u.SetParent(child, parent)
        u.SetWindowPos(child, 0, 0, 0, max(10, int(w)), max(10, int(h)), 0x0004 | 0x0020)
        u.ShowWindow(child, 5)
        return True
    except Exception:
        return False


def winxp_run_elevated(exe_path, params=""):
    try:
        import ctypes
        from ctypes import wintypes

        class SHELLEXECUTEINFOW(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.DWORD), ("fMask", wintypes.DWORD), ("hwnd", wintypes.HWND),
                        ("lpVerb", wintypes.LPCWSTR), ("lpFile", wintypes.LPCWSTR), ("lpParameters", wintypes.LPCWSTR),
                        ("lpDirectory", wintypes.LPCWSTR), ("nShow", ctypes.c_int), ("hInstApp", wintypes.HINSTANCE),
                        ("lpIDList", ctypes.c_void_p), ("lpClass", wintypes.LPCWSTR), ("hkeyClass", wintypes.HANDLE),
                        ("dwHotKey", wintypes.DWORD), ("hIconOrMonitor", wintypes.HANDLE), ("hProcess", wintypes.HANDLE)]
        sei = SHELLEXECUTEINFOW()
        sei.cbSize = ctypes.sizeof(sei)
        sei.fMask = 0x00000040 | 0x00000100
        sei.hwnd = 0
        sei.lpVerb = "runas"
        sei.lpFile = exe_path
        sei.lpParameters = params or None
        sei.lpDirectory = os.path.dirname(exe_path) or None
        sei.nShow = 1
        if not ctypes.windll.shell32.ShellExecuteExW(ctypes.byref(sei)):
            return None, int(ctypes.GetLastError())
        pid = None
        if sei.hProcess:
            try:
                pid = int(ctypes.windll.kernel32.GetProcessId(sei.hProcess))
            except Exception:
                pid = None
            try:
                ctypes.windll.kernel32.CloseHandle(sei.hProcess)
            except Exception:
                pass
        return pid, 0
    except Exception as exc:
        return None, str(exc)


def winxp_win_area(hwnd):
    try:
        import ctypes
        from ctypes import wintypes
        rc = wintypes.RECT()
        ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(rc))
        return max(0, int(rc.right) - int(rc.left)) * max(0, int(rc.bottom) - int(rc.top))
    except Exception:
        return 0


class XPApp:
    def __init__(self, root, opts=None):
        opts = opts or {}
        self.root = root
        self.opts = opts
        init_fonts(root)
        try:
            w, h = [int(x) for x in str(opts.get("size") or "1024x768").lower().split("x")]
        except Exception:
            w, h = 1024, 768
        fullscreen_mode = bool(opts.get("fullscreen")) or ((not opts.get("windowed")) and not opts.get("shot"))
        if fullscreen_mode:
            self.W = root.winfo_screenwidth()
            self.H = root.winfo_screenheight()
            root.geometry("%dx%d+0+0" % (self.W, self.H))
            root.configure(bg="#000000")
            try:
                root.attributes("-fullscreen", True)
            except Exception:
                pass
        else:
            sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
            if opts.get("shot"):
                x, y = 0, 0
            else:
                w = max(640, min(w, sw - 40))
                h = max(480, min(h, sh - 90))
                x = max(0, (sw - w) // 2)
                y = max(0, (sh - h) // 2 - 24)
            root.geometry("%dx%d+%d+%d" % (w, h, x, y))
            root.configure(bg="#000000")
            try:
                root.resizable(True, True)
                root.minsize(800, 600)
            except Exception:
                pass
            root.update_idletasks()
            self.W, self.H = w, h
        self.save = load_save()
        self.save["os_version"] = "win7"
        self.win7 = True
        root.title("Windows 7 V%s" % VERSION)
        root.protocol("WM_DELETE_WINDOW", self.quit_app)
        self.running = True
        self.safe_mode = bool(opts.get("safe"))
        self._prev_hang = bool(not opts.get("shot") and os.path.isfile(win7_hang_flag()))
        self._diag_ready = bool(not opts.get("shot"))
        self._last_beat = time.time()
        self._hang_logged = 0.0
        self.menus = []
        self._popup = None
        self._shutdown_c = None
        self._power_c = None
        self._boot = None
        self._welcome = None
        self._sd_saved = []
        self._upgrade_c = None
        self._win7_install_c = None
        self.persist_enabled = not bool(opts.get("shot"))
        self.volume = self.save["volume"]
        self.recycle_bin = list(self.save["recycle_bin"])
        self.ms_best = dict(self.save["minesweeper"])
        self.sol_wins = int(self.save["solitaire_wins"])
        self.wheels_prompted = bool(self.save.get("wheels_prompted"))
        self.dl_files = [dict(x) for x in self.save.get("dl_files", [])]
        self._qt_result = None
        self._upd_result = None
        self._upd_state = None
        self._upd_checking = False
        self._upd_check_win = None
        self._upd_manual = False
        self._save_sig = None
        self._autosave_id = None
        self._resize_job = None
        self._resize_to = None
        root.bind("<Configure>", self._on_root_configure, add="+")
        self._fullscreen = bool(fullscreen_mode)
        self._normal_geo = None
        if not fullscreen_mode:
            try:
                self._normal_geo = root.geometry()
            except Exception:
                pass
        self._runtime_steps = self._make_runtime_steps()
        if opts.get("shot") or opts.get("no_splash"):
            self._run_runtime_steps_sync()
            return
        self.show_boot(None, dur=None, style="win7", loading=True)
        self.boot_progress("正在启动 Windows...", 0.02)
        try:
            root.update_idletasks()
            root.update()
        except Exception:
            pass
        self.root.after(20, lambda: self._run_runtime_steps_async(0))

    def _make_runtime_steps(self):
        def load_fs():
            self._init_fs()
            try:
                backup_purge_expired()
            except Exception:
                pass
        def load_vfs():
            self.vfs = make_vfs()
            WIN7_ICON_MODE[0] = bool(self.win7)
        def load_mgr():
            self.mgr = WinManager(self)
        def load_taskbar():
            self.taskbar = Taskbar(self)
        def load_desktop():
            self.desktop = Desktop(self)
        def load_start():
            self.start = Win7StartMenu(self) if self.win7 else StartMenu(self)
        def load_ready():
            self.root.bind_all("<ButtonPress-1>", self._global_click, add="+")
            self.root.bind_all("<Escape>", self._on_escape, add="+")
            self.root.bind_all("<Control-Escape>", self._on_ctrl_esc, add="+")
            self.root.bind_all("<F10>", self._on_f10, add="+")
            for _seq, _fn in (("<Alt-KeyPress-Tab>", lambda e: self.alt_tab_cycle()), ("<Meta-l>", lambda e: self.lock_screen()),
                              ("<Meta-d>", lambda e: self.show_desktop()), ("<Meta-e>", lambda e: self.open_app("mycomputer")),
                              ("<Meta-Left>", lambda e: self.win_snap("left")), ("<Meta-Right>", lambda e: self.win_snap("right")),
                              ("<Meta-Up>", lambda e: self.win_snap("up")), ("<Meta-Down>", lambda e: self.win_snap("down")),
                              ("<Control-Alt-l>", lambda e: self.lock_screen())):
                try:
                    self.root.bind_all(_seq, _fn, add="+")
                except Exception:
                    pass
            self.raise_chrome()
            self._save_sig = self._save_tuple()
            if self.persist_enabled:
                self._autosave_id = self.root.after(15000, self._autosave)
            self._diag_start()
            if not self.safe_mode and not self._prev_hang:
                self._schedule_auto_services()
            elif self._prev_hang and not self.opts.get("shot"):
                self.root.after(350, self._check_prev_hang)
        return [
            ("正在加载系统存储...", 0.12, load_fs),
            ("正在加载文件系统...", 0.26, load_vfs),
            ("正在加载窗口管理器...", 0.40, load_mgr),
            ("正在加载任务栏...", 0.54, load_taskbar),
            ("正在加载桌面图标...", 0.70, load_desktop),
            ("正在加载开始菜单...", 0.86, load_start),
            ("正在应用主题与启动服务...", 0.96, load_ready),
        ]

    def _run_runtime_steps_sync(self):
        for label, frac, fn in self._runtime_steps:
            fn()

    def _run_runtime_steps_async(self, idx):
        if not self.running:
            return
        if idx >= len(self._runtime_steps):
            self._finish_boot_loading()
            return
        label, frac, fn = self._runtime_steps[idx]
        self.boot_progress(label, frac)
        try:
            self.root.update_idletasks()
        except Exception:
            pass
        try:
            fn()
        except Exception:
            try:
                win7_log_exc("startup", *sys.exc_info())
            except Exception:
                pass
        self.boot_progress(label, frac)
        try:
            self.root.update_idletasks()
        except Exception:
            pass
        if self.running:
            self.root.after(15, lambda i=idx + 1: self._run_runtime_steps_async(i))

    def _finish_boot_loading(self):
        if not self.running:
            return
        self.boot_progress("启动完成", 1.0)
        try:
            self.root.update_idletasks()
        except Exception:
            pass
        self.cancel_boot()
        try:
            self.raise_chrome()
        except Exception:
            pass
        try:
            self.bring_self_to_front()
        except Exception:
            pass
        try:
            self.maybe_offer_win7()
        except Exception:
            try:
                win7_log_exc("startup", *sys.exc_info())
            except Exception:
                pass

    def _schedule_auto_services(self):
        if self.safe_mode:
            return
        if self.persist_enabled and sys.platform.startswith("win") and not self.opts.get("shot"):
            self.root.after(900, self._start_auto_libs)
        if self.persist_enabled and not self.opts.get("no_upd"):
            self.root.after(3000, lambda: self.check_update(silent=True))
            self.root.after(30 * 60 * 1000, self._auto_update_tick)
        if not self.opts.get("no_upd") and not self.opts.get("shot"):
            self.root.after(1200, self.check_broadcast)

    def _auto_update_tick(self):
        if not self.running or self.safe_mode:
            return
        try:
            self.check_update(silent=True)
        except Exception:
            pass
        try:
            self.root.after(30 * 60 * 1000, self._auto_update_tick)
        except Exception:
            pass

    def _diag_start(self):
        if not self._diag_ready:
            return
        try:
            self._start_ts = time.time()
            win7_log("启动 %s，数据目录 %s" % (VERSION, winxp_data_dir()))
        except Exception:
            pass
        try:
            def ex_hook(t, v, tb):
                win7_log_exc("main", t, v, tb)
                try:
                    sys.__excepthook__(t, v, tb)
                except Exception:
                    pass
            sys.excepthook = ex_hook
            try:
                def th_hook(args):
                    win7_log_exc("thread:" + str(getattr(args.thread, "name", "?")), args.exc_type, args.exc_value, args.exc_traceback)
                threading.excepthook = th_hook
            except Exception:
                pass
            self.root.report_callback_exception = self._report_cb_exception
        except Exception:
            pass
        try:
            self._beat_tick()
            threading.Thread(target=self._watchdog_loop, daemon=True).start()
        except Exception:
            pass

    def _report_cb_exception(self, exc_type, exc, tb):
        win7_log_exc("tk-callback", exc_type, exc, tb)
        try:
            if not self.opts.get("shot"):
                self.notify("程序异常已记录", "%s：%s（详见 诊断/win7.log）" % (exc_type.__name__, str(exc)[:80]))
        except Exception:
            pass

    def _beat_tick(self):
        if not self.running:
            return
        self._last_beat = time.time()
        try:
            self.root.after(400, self._beat_tick)
        except Exception:
            pass

    def _watchdog_loop(self):
        def envf(name, default):
            try:
                return max(0.3, float(os.environ.get(name) or default))
            except Exception:
                return float(default)
        warn = envf("WIN7_HANG_WARN_SEC", 12.0)
        kill = max(warn + 1.0, envf("WIN7_HANG_KILL_SEC", 30.0))
        while self.running:
            time.sleep(min(1.0, max(0.05, warn / 4.0)))
            if not self.running:
                break
            if int(getattr(self, "_hang_busy", 0)) > 0:
                self._last_beat = time.time()
                continue
            gap = time.time() - self._last_beat
            if gap >= warn:
                if time.time() - self._hang_logged > 45.0:
                    self._hang_logged = time.time()
                    win7_dump_hang("主线程 %.1f 秒无响应" % gap)
                if gap >= kill:
                    win7_log("主线程 %.1f 秒无响应，自动结束进程以触发安全恢复" % gap)
                    win7_dump_hang("主线程 %.1f 秒无响应，自动结束" % gap)
                    try:
                        self.root.destroy()
                    except Exception:
                        pass
                    os._exit(99)
            elif gap < 2.0 and self._hang_logged and os.path.isfile(win7_hang_flag()):
                try:
                    os.remove(win7_hang_flag())
                except Exception:
                    pass
                win7_log("界面已恢复响应")

    def _check_prev_hang(self):
        if not getattr(self, "running", False):
            return
        if not os.path.isfile(win7_hang_flag()):
            return
        try:
            info = open(win7_hang_flag(), "r", encoding="utf-8").read().strip().replace("\n", " / ")
        except Exception:
            info = "上次运行无响应"
        win7_clear_hang_flag()

        def done(safe):
            self.safe_mode = bool(safe)
            win7_log("上次卡死恢复选择：%s" % ("安全模式" if safe else "正常模式"))
            if safe:
                self.notify("安全模式", "已跳过自动更新、系统广播、IE 内核探测和商店自动刷新。")
            else:
                self._schedule_auto_services()

        self.msgbox("Windows 7 诊断", "上次运行检测到界面无响应并已自动恢复。\n\n记录：%s\n\n安全模式会跳过自动更新、系统广播、IE 内核探测和商店自动刷新；诊断日志位于数据目录的“诊断”文件夹。" % info[:160], "question",
                    buttons=[("安全模式", True, True), ("正常启动", False, False)], on_result=done)

    # ---- save data
    def _save_tuple(self):
        return (getattr(self.desktop, "wallpaper", "bliss"), int(self.volume), tuple(self.recycle_bin),
                tuple(sorted(self.ms_best.items())), int(self.sol_wins), bool(self.wheels_prompted),
                tuple((tuple(f.get("path") or []), f.get("name"), int(f.get("size") or 0)) for f in self.dl_files),
                "win7" if self.win7 else "xp", bool(self.save.get("win7_declined")),
                str(self.save.get("xp_small") or ""), self.save.get("win7_keep"),
                int(self.save.get("win7_size_mb") or 0))

    def persist(self, force=False):
        if not getattr(self, "persist_enabled", False):
            return
        try:
            sig = self._save_tuple()
        except Exception:
            return
        if not force and sig == self._save_sig:
            return
        if save_data(version=VERSION, saved_at=time.strftime("%Y-%m-%d %H:%M:%S"),
                     wallpaper=sig[0], volume=sig[1], recycle_bin=list(sig[2]),
                     minesweeper=dict(sig[3]), solitaire_wins=sig[4], wheels_prompted=sig[5],
                     dl_files=self.dl_files, os_version=sig[7], win7_declined=sig[8],
                     xp_small=sig[9], win7_keep=sig[10], win7_size_mb=sig[11]):
            self._save_tuple_apply(sig)

    def _reload_after_restore(self):
        try:
            d = load_save()
            d["os_version"] = "win7"
            self.save = d
            self.volume = d["volume"]
            self.recycle_bin = list(d["recycle_bin"])
            self.ms_best = dict(d["minesweeper"])
            self.sol_wins = int(d["solitaire_wins"])
            self.wheels_prompted = bool(d.get("wheels_prompted"))
            self.dl_files = [dict(x) for x in d.get("dl_files", [])]
            try:
                self.mgr.close_all()
            except Exception:
                pass
            self.desktop.set_wallpaper(d.get("wallpaper") or "win7")
            self.desktop.reload_icons()
            self._save_sig = self._save_tuple()
            self.persist(force=True)
            self.raise_chrome()
            try:
                self.taskbar.request_redraw() if hasattr(self.taskbar, "request_redraw") else None
            except Exception:
                pass
        except Exception:
            pass

    def _save_tuple_apply(self, sig):
        self._save_sig = sig
        self.save["os_version"] = sig[7]
        self.save["win7_declined"] = sig[8]
        self.save["xp_small"] = sig[9]
        self.save["win7_keep"] = sig[10]
        self.save["win7_size_mb"] = sig[11]

    # ---- main window resize
    def _on_root_configure(self, e):
        if e.widget is not self.root or not getattr(self, "running", False):
            return
        nw, nh = int(e.width), int(e.height)
        if nw < 200 or nh < 150 or (nw, nh) == (self.W, self.H):
            return
        self._resize_to = (nw, nh)
        if self._resize_job is None:
            self._resize_job = self.root.after(50, self._apply_resize)

    def _apply_resize(self):
        self._resize_job = None
        if not self._resize_to or not self.running:
            return
        w, h = self._resize_to
        if (w, h) == (self.W, self.H):
            return
        self.W, self.H = w, h
        try:
            self.hide_popup()
            self.close_all_menus()
            if getattr(self.start, "visible", False):
                self.start.hide()
        except Exception:
            pass
        try:
            self.taskbar.c.place_configure(x=0, y=h - TASKBAR_H, width=w, height=TASKBAR_H)
            self.taskbar.draw_static()
            self.taskbar.sync()
        except Exception:
            pass
        try:
            self.desktop.c.place_configure(x=0, y=0, width=w, height=h)
            self.desktop.draw_wallpaper()
            self.desktop.reload_icons()
        except Exception:
            pass
        for win in list(self.mgr.wins):
            try:
                if win.alive:
                    win.on_app_resize()
            except Exception:
                pass
        for cov in (self._shutdown_c, self._welcome, self._power_c):
            try:
                if cov is not None:
                    cov.place_configure(width=w, height=h)
            except Exception:
                pass
        try:
            if self._boot is not None and self._boot.get("c") is not None:
                self._boot["c"].place_configure(width=w, height=h)
        except Exception:
            pass

    # ---- cloud update (GitHub release + update.json)
    def _show_upd_check_win(self):
        try:
            w = getattr(self, "_upd_check_win", None)
            if w is not None and getattr(w, "alive", False):
                self.mgr.activate(w)
                return
            w = self.mgr.create("upd_chk", "Windows Update", 380, 132, icon="ie", resizable=False)
            self.center_win(w, 3)
            tk.Label(w.content, text="\u6b63\u5728\u68c0\u67e5\u4e91\u7aef\u66f4\u65b0\uff0c\u8bf7\u7a0d\u5019...", bg="#ECE9D8", fg="#003399", font=F(10, True)).pack(expand=True)
            self._upd_check_win = w
        except Exception:
            self._upd_check_win = None

    def _close_upd_check_win(self):
        w = getattr(self, "_upd_check_win", None)
        self._upd_check_win = None
        try:
            if w is not None and getattr(w, "alive", False):
                w.close()
        except Exception:
            pass

    def check_update(self, silent=False):
        if self._upd_state is not None:
            if not silent:
                self.notify("Windows Update", "\u6b63\u5728\u4e0b\u8f7d\u66f4\u65b0\uff0c\u8bf7\u7a0d\u5019...")
            return
        if not silent:
            self._upd_manual = True
            self._show_upd_check_win()
        if self._upd_checking:
            return
        self._upd_checking = True
        self._upd_result = None

        def work():
            self._upd_result = winxp_check_update()

        threading.Thread(target=work, daemon=True).start()
        self.root.after(250, lambda: self._poll_check_update(silent))

    def _poll_check_update(self, silent):
        if not self.running:
            return
        if self._upd_result is None:
            self.root.after(250, lambda: self._poll_check_update(silent))
            return
        self._upd_checking = False
        manual = (not silent) or bool(getattr(self, "_upd_manual", False))
        self._upd_manual = False
        meta, err = self._upd_result
        self._upd_result = None
        self._close_upd_check_win()
        if not meta:
            if manual:
                self.msgbox("Windows Update", "\u68c0\u67e5\u66f4\u65b0\u5931\u8d25\uff1a\n" + (err or "\u7f51\u7edc\u4e0d\u53ef\u7528") + "\n\n\u5f53\u524d\u7248\u672c " + VERSION, "error")
            return
        newv = str(meta.get("version") or "")
        if ver_tuple(newv) <= ver_tuple(VERSION):
            if manual:
                self.msgbox("Windows Update", "\u5f53\u524d\u5df2\u662f\u6700\u65b0\u7248\u672c\uff08%s\uff09\u3002" % VERSION, "info")
            return
        try:
            pend = winxp_pending_update()
            if pend and ver_tuple(str(pend.get("version") or "")) >= ver_tuple(newv):
                if manual:
                    self.msgbox("Windows Update", "\u65b0\u7248\u672c %s \u5df2\u4e0b\u8f7d\u5e76\u51c6\u5907\u5c31\u7eea\uff0c\u5c06\u5728\u5173\u673a\u6216\u91cd\u542f\u65f6\u81ea\u52a8\u5b89\u88c5\u3002" % newv, "info")
                return
        except Exception:
            pass
        if silent:
            self.root.after(500, lambda m=meta: self._start_update(m, silent=True) if self._upd_state is None else None)
            return
        try:
            mb = float(meta.get("size") or 0) / 1048576.0
        except Exception:
            mb = 0.0
        self.notify("Windows Update", "\u53d1\u73b0\u65b0\u7248\u672c %s\uff0c\u6b63\u5728\u81ea\u52a8\u4e0b\u8f7d...\n\u4e0b\u8f7d\u5b8c\u6210\u540e\u5728\u5173\u95ed\u8ba1\u7b97\u673a\u6216\u91cd\u65b0\u542f\u52a8\u65f6\u5b89\u88c5\u3002" % newv)
        self.root.after(500, lambda m=meta: self._start_update(m) if self._upd_state is None else None)

    def check_broadcast(self):
        if getattr(self, "_bc_busy", False):
            return
        self._bc_busy = True
        self._bc_result = "PENDING"

        def work():
            self._bc_result = winxp_fetch_broadcast()

        threading.Thread(target=work, daemon=True).start()
        self.root.after(250, self._poll_broadcast)

    def _poll_broadcast(self):
        if not self.running:
            return
        if getattr(self, "_bc_result", None) == "PENDING":
            self.root.after(250, self._poll_broadcast)
            return
        txt = getattr(self, "_bc_result", None)
        self._bc_busy = False
        self._bc_result = None
        if txt:
            self.show_broadcast(txt)

    def show_broadcast(self, text):
        try:
            txt = str(text or "").strip()
            if not txt:
                return
            tw = 320
            f_title = F(9, True)
            f_body = F(9)
            ft = tkfont.Font(font=f_body)
            chars = max(12, int((tw - 28) / max(8, ft.measure("\u4e2d"))))
            lines = 0
            for para in txt.replace("\r", "").split("\n"):
                lines += max(1, (len(para) + chars - 1) // chars)
            lines = max(1, min(lines, 12))
            th = 34 + lines * ft.metrics("linespace") + 14
            x = self.root.winfo_rootx() + max(0, self.W - tw - 12)
            y = self.root.winfo_rooty() + max(0, self.H - TASKBAR_H - th - 12)
            for t in list(getattr(self, "_bc_tops", [])):
                self._close_notify(t)
            self._bc_tops = []
            top = tk.Toplevel(self.root)
            top.overrideredirect(True)
            try:
                top.attributes("-topmost", True)
            except Exception:
                pass
            top.geometry("%dx%d+%d+%d" % (tw, th, x, y))
            c = tk.Canvas(top, width=tw, height=th, highlightthickness=1, highlightbackground="#0055E5", bg="#FFFFE1", bd=0)
            c.pack()
            c.create_rectangle(0, 0, tw, 24, fill="#0055E5", outline="#0055E5")
            c.create_text(10, 12, text="\u7cfb\u7edf\u5e7f\u64ad", anchor="w", fill="#FFFFFF", font=f_title)
            c.create_text(tw - 10, 12, text="\u00d7", anchor="e", fill="#FFFFFF", font=F(10, True))
            c.create_text(12, 32, text=txt, anchor="nw", fill="#222222", font=f_body, width=tw - 24)
            top.bind("<Button-1>", lambda e, t=top: self._close_notify(t))
            self._bc_tops = [top]
            try:
                play_sound("balloon")
            except Exception:
                pass
            ms = max(12000, min(30000, 6000 + len(txt) * 120))
            self.root.after(ms, lambda t=top: self._close_notify(t))
        except Exception:
            pass

    def notify(self, title, text, ms=8000):
        try:
            hl = self.save.setdefault("notifications", [])
            hl.append(dict(time=time.strftime("%m-%d %H:%M:%S"), title=str(title)[:80], text=str(text)[:300]))
            del hl[:-200]
        except Exception:
            pass
        try:
            tw, th = 300, 92
            x = self.root.winfo_rootx() + max(0, self.W - tw - 12)
            y = self.root.winfo_rooty() + max(0, self.H - TASKBAR_H - th - 12)
            top = tk.Toplevel(self.root)
            top.overrideredirect(True)
            try:
                top.attributes("-topmost", True)
            except Exception:
                pass
            top.geometry("%dx%d+%d+%d" % (tw, th, x, y))
            c = tk.Canvas(top, width=tw, height=th, highlightthickness=1, highlightbackground="#8C8F94", bg="#FFFFE1", bd=0)
            c.pack()
            c.create_text(12, 10, text=title, anchor="nw", fill="#000000", font=F(9, True))
            c.create_text(12, 32, text=text, anchor="nw", fill="#333333", font=F(8), width=tw - 24)
            top.bind("<Button-1>", lambda e, t=top: self._close_notify(t))
            play_sound("balloon")
            self.root.after(ms, lambda t=top: self._close_notify(t))
        except Exception:
            pass

    def _close_notify(self, top):
        try:
            top.destroy()
        except Exception:
            pass

    def _start_update(self, meta, silent=False):
        if self._upd_state is not None:
            return
        upd_win = None
        fr = msg_lbl = bar = pct_lbl = None
        if not silent:
            try:
                upd_win = self.mgr.create("upd", "Windows Update", 442, 176, icon="ie", resizable=False)
                parent = upd_win.content
            except Exception:
                parent = self.root
            fr = tk.Frame(parent, bg="#ECE9D8")
            fr.pack(fill="both", expand=True)
            tk.Label(fr, text="\u6b63\u5728\u4ece\u4e91\u7aef\u66f4\u65b0 Windows 7 \u590d\u523b\u7248", bg="#ECE9D8", fg="#003399", font=F(10, True), anchor="w").place(x=16, y=12)
            msg_lbl = tk.Label(fr, text="\u51c6\u5907\u4e0b\u8f7d...", bg="#ECE9D8", fg="#222222", font=F(8), anchor="w")
            msg_lbl.place(x=16, y=44)
            bar = tk.Canvas(fr, width=400, height=18, bg="#FFFFFF", highlightthickness=1, highlightbackground="#7F9DB9", bd=0)
            bar.place(x=16, y=70)
            pct_lbl = tk.Label(fr, text="0%", bg="#ECE9D8", fg="#222222", font=F(8))
            pct_lbl.place(x=16, y=94)
            tk.Label(fr, text="\u66f4\u65b0\u5b8c\u6210\u540e\u4f1a\u81ea\u52a8\u91cd\u542f\u7a0b\u5e8f\uff1b\u5b58\u6863 win7_save.json \u4f1a\u4fdd\u7559\u3002", bg="#ECE9D8", fg="#555555", font=F(8), anchor="w").place(x=16, y=122)
        state = dict(pct=0, msg="\u51c6\u5907\u4e0b\u8f7d...", err=None, done=False, newv=None, silent=bool(silent))
        self._upd_state = state

        def work():
            import hashlib
            import queue
            import shutil
            import tempfile
            import zipfile
            tmpd = tempfile.mkdtemp(prefix="winxp_upd_")
            urls = win7_update_urls(meta)
            q = queue.Queue()
            prog = {}
            lock = threading.Lock()
            cancel = threading.Event()
            want = int(meta.get("size") or 0)
            sha_want = str(meta.get("sha256") or "").strip().lower()
            if not urls:
                state["err"] = "没有可用下载地址"
                state["done"] = True
                return

            def attempt(idx, u):
                zp = os.path.join(tmpd, "update_%d.zip" % idx)
                try:
                    req = urllib.request.Request(u, headers={"User-Agent": IE_UA, "Accept": "*/*", "Cache-Control": "no-cache"})
                    with urllib.request.urlopen(req, timeout=12) as r:
                        total = int(r.headers.get("Content-Length") or 0) or want
                        if want and total and total != want:
                            raise RuntimeError("文件大小不符")
                        got = 0
                        with open(zp, "wb") as fh:
                            while True:
                                if cancel.is_set():
                                    fh.close()
                                    try:
                                        os.remove(zp)
                                    except Exception:
                                        pass
                                    return
                                chunk = r.read(262144)
                                if not chunk:
                                    break
                                fh.write(chunk)
                                got += len(chunk)
                                with lock:
                                    prog[idx] = got
                                    mx = max(prog.values()) if prog else got
                                    if total:
                                        state["pct"] = min(90, int(mx * 90 / total))
                                    state["msg"] = "并行测速下载中：%s  %.2f / %.2f MB" % (
                                        os.path.basename(u.split("?")[0])[:28], mx / 1048576.0, (total or got) / 1048576.0)
                    if got < 1024:
                        raise RuntimeError("下载内容为空")
                    if want and got != want:
                        raise RuntimeError("文件大小不符")
                    if sha_want:
                        hh = hashlib.sha256()
                        with open(zp, "rb") as fh:
                            for blk in iter(lambda: fh.read(1048576), b""):
                                hh.update(blk)
                        if hh.hexdigest().lower() != sha_want:
                            raise RuntimeError("sha256 校验失败（旧缓存源）")
                    if cancel.is_set():
                        try:
                            os.remove(zp)
                        except Exception:
                            pass
                        return
                    q.put((idx, zp, None, u))
                except Exception as exc:
                    try:
                        if os.path.isfile(zp):
                            os.remove(zp)
                    except Exception:
                        pass
                    q.put((idx, None, str(exc) or exc.__class__.__name__, u))

            for idx, u in enumerate(urls):
                state["msg"] = "正在并行检测下载源：%s ..." % (urllib.parse.urlparse(u).netloc or "镜像")
                threading.Thread(target=attempt, args=(idx, u), daemon=True).start()
            zpath = None
            err = "没有可用的下载地址"
            left = len(urls)
            last_t = time.time()
            last_max = 0
            while left > 0:
                try:
                    r2 = q.get(timeout=0.25)
                except queue.Empty:
                    mx = max(prog.values()) if prog else 0
                    if mx > last_max:
                        last_max = mx
                        last_t = time.time()
                    if time.time() - last_t > 45:
                        err = "下载超时"
                        break
                    continue
                left -= 1
                _, zp, e2, u = r2
                if zp:
                    zpath = zp
                    cancel.set()
                    break
                err = e2
            cancel.set()
            if zpath is None:
                state["err"] = err
                state["done"] = True
                return
            try:
                sha = str(meta.get("sha256") or "").strip().lower()
                if sha:
                    h = hashlib.sha256()
                    with open(zpath, "rb") as fh:
                        for blk in iter(lambda: fh.read(1048576), b""):
                            h.update(blk)
                    if h.hexdigest().lower() != sha:
                        raise RuntimeError("sha256 \u6821\u9a8c\u5931\u8d25")
                state["msg"] = "\u6b63\u5728\u89e3\u538b\u5e76\u8986\u76d6\u6587\u4ef6..."
                state["pct"] = 94
                ext = os.path.join(tmpd, "ext")
                with zipfile.ZipFile(zpath) as z:
                    z.extractall(ext)
                src = None
                for root, dirs, files in os.walk(ext):
                    if "win7.py" in files:
                        src = root
                        break
                if not src:
                    raise RuntimeError("\u66f4\u65b0\u5305\u91cc\u6ca1\u6709 win7.py")
                sd = winxp_stage_dir()
                if os.path.isdir(sd):
                    shutil.rmtree(sd, ignore_errors=True)
                sdf = os.path.join(sd, "files")
                os.makedirs(sdf, exist_ok=True)
                for name in os.listdir(src):
                    if name in ("win7_save.json", "win7_save.json.tmp", "__pycache__", "win7_update"):
                        continue
                    if os.path.isdir(os.path.join(src, name)):
                        shutil.copytree(os.path.join(src, name), os.path.join(sdf, name), dirs_exist_ok=True)
                    else:
                        shutil.copy2(os.path.join(src, name), os.path.join(sdf, name))
                with open(os.path.join(sd, "pending.json"), "w", encoding="utf-8") as fh:
                    json.dump({"version": meta.get("version"), "date": meta.get("date"), "notes": meta.get("notes")}, fh, ensure_ascii=False)
                state["newv"] = meta.get("version")
                state["pct"] = 100
                state["msg"] = "\u66f4\u65b0\u5df2\u5c31\u7eea\uff0c\u7b49\u5f85\u5173\u673a\u6216\u91cd\u542f\u5b89\u88c5"
                state["done"] = True
            except Exception as exc:
                state["err"] = str(exc) or exc.__class__.__name__
                state["done"] = True

        threading.Thread(target=work, daemon=True).start()

        def poll():
            if not self.running or self._upd_state is not state:
                return
            if not state.get("silent"):
                try:
                    bar.delete("all")
                    pct = max(0, min(100, int(state.get("pct") or 0)))
                    wpx = int(396 * pct / 100.0)
                    x = 2
                    while x < wpx:
                        bar.create_rectangle(x, 2, min(wpx, x + 7), 16, fill="#2F7BE0", outline="")
                        x += 9
                    msg_lbl.configure(text=state.get("msg") or "")
                    pct_lbl.configure(text="%d%%" % pct)
                except Exception:
                    pass
            if not state.get("done"):
                self.root.after(150, poll)
                return
            self._upd_state = None
            try:
                if upd_win is not None and upd_win.alive:
                    upd_win.close()
            except Exception:
                pass
            if state.get("err"):
                if state.get("silent"):
                    try:
                        win7_log("auto update failed: %s" % str(state.get("err"))[:400])
                    except Exception:
                        pass
                else:
                    self.msgbox("Windows Update", "\u66f4\u65b0\u5931\u8d25\uff1a\n" + str(state.get("err"))[:400] + "\n\n\u5f53\u524d\u7248\u672c %s \u672a\u6539\u52a8\u3002" % VERSION, "error")
            else:
                if state.get("silent"):
                    try:
                        self._upd_staged = state.get("newv")
                        win7_log("auto update staged %s" % state.get("newv"))
                    except Exception:
                        pass
                else:
                    self.msgbox("Windows Update", "\u65b0\u7248\u672c %s \u5df2\u4e0b\u8f7d\u5e76\u51c6\u5907\u5c31\u7eea\u3002\n\n\u66f4\u65b0\u5c06\u5728\u60a8\u5173\u95ed\u8ba1\u7b97\u673a\u6216\u91cd\u65b0\u542f\u52a8 Windows \u65f6\u81ea\u52a8\u5b89\u88c5\uff0c\u73b0\u5728\u8fd0\u884c\u7684\u7a0b\u5e8f\u548c\u5b58\u6863\u4e0d\u53d7\u5f71\u54cd\u3002" % state.get("newv"), "info",
                                buttons=[("\u7acb\u5373\u91cd\u65b0\u542f\u52a8", True, True), ("\u7a0d\u540e", False, False)],
                                on_result=lambda r: self.restart_self() if r else None)

        self.root.after(150, poll)

    def restart_self(self):
        try:
            if winxp_pending_update():
                winxp_apply_pending_update()
        except Exception:
            pass
        try:
            args = [a for a in sys.argv[1:] if a != "--upd"]
            subprocess.Popen([sys.executable, os.path.abspath(__file__)] + args)
        except Exception:
            pass
        self.quit_app()

    # ---- bundled extra libraries: check every launch, auto-install missing ones offline
    def _start_auto_libs(self):
        if getattr(self, "_auto_libs_running", False):
            return
        if not sys.platform.startswith("win"):
            return
        try:
            missing = extra_libs_missing()
        except Exception:
            missing = []
        if not missing or not qtweb_wheels_present():
            return
        self._auto_libs_running = True
        self._auto_libs_result = None
        try:
            self.notify("Windows 7", "检测到缺少额外库（%s），正在从 wheels 文件夹自动安装…" % "、".join(missing), 7000)
        except Exception:
            pass

        def work():
            try:
                ok, msg, installed = extra_libs_install(missing)
            except Exception as exc:
                ok, msg, installed = False, str(exc), []
            self._auto_libs_result = (ok, msg, installed)

        threading.Thread(target=work, daemon=True).start()
        self.root.after(600, self._poll_auto_libs)

    def _poll_auto_libs(self):
        if not self.running:
            return
        r = getattr(self, "_auto_libs_result", None)
        if r is None:
            self.root.after(600, self._poll_auto_libs)
            return
        self._auto_libs_result = None
        self._auto_libs_running = False
        ok, msg, installed = r
        try:
            _WX_PY[0] = False
            _IE_KERNEL_CACHE[0] = None
        except Exception:
            pass
        try:
            if ok:
                self.notify("Windows 7", "额外库已自动安装完成：%s" % "、".join(installed), 8000)
            else:
                self.notify("Windows 7", "额外库自动安装未完成：%s" % (msg or "")[:140], 10000)
        except Exception:
            pass

    # ---- bundled QtWebEngine ("real IE kernel") installer
    def _start_ie_probe(self):
        if not self.running or self.wheels_prompted:
            return
        if not sys.platform.startswith("win") or not qtweb_wheels_present():
            return
        res = {"done": False, "ok": True}

        def work():
            try:
                res["ok"] = bool(ie_kernel_available())
            except Exception:
                res["ok"] = True
            res["done"] = True

        threading.Thread(target=work, daemon=True).start()

        def poll():
            if not self.running:
                return
            if not res["done"]:
                self.root.after(150, poll)
                return
            if not res["ok"]:
                self._ask_install_qt(True)

        self.root.after(150, poll)

    def _ask_install_qt(self, known=False):
        if not self.running or self.wheels_prompted:
            return
        if not known and ie_kernel_available():
            return
        if not sys.platform.startswith("win") or not qtweb_wheels_present():
            return
        self.msgbox("Windows 7", "检测到随程序附带的“真 IE 内核”安装包（PyQt6 + Chromium，约 152 MB）。\n\n是否现在安装？安装后 IE 能打开抖音等需要 JavaScript 的网页并播放视频，离线安装、不用联网。\n\n只装到本机 Python 环境，首次约 1~3 分钟。", "question",
                    buttons=[("立即安装", True, True), ("以后再说", False, False)],
                    on_result=self._on_ask_install_qt)

    def _on_ask_install_qt(self, r):
        self.wheels_prompted = True
        self.persist(force=True)
        if not r:
            return
        self.msgbox("Windows 7", "真 IE 内核正在后台安装（离线，约 152 MB），完成后会再提示。", "info")
        self._qt_result = None

        def work():
            ok, msg = qtweb_install()
            self._qt_result = (ok, msg)

        threading.Thread(target=work, daemon=True).start()
        self.root.after(400, self._poll_qt_install)

    def _poll_qt_install(self):
        if not self.running:
            return
        r = self._qt_result
        if r is None:
            self.root.after(400, self._poll_qt_install)
            return
        self._qt_result = None
        ok, msg = r
        if ok:
            _IE_KERNEL_CACHE[0] = True
        if ok and ie_kernel_available(refresh=True):
            self.msgbox("Windows 7", "真 IE 内核安装完成！\n\n现在打开 IE，在地址栏输入网址（如 www.douyin.com），\n会用 Chromium 内核窗口打开，可显示视频与脚本网页。", "info")
        else:
            self.msgbox("Windows 7", "真 IE 内核安装失败：\n" + (msg or "")[:400] + "\n\n可手动在命令行执行：\npython -m pip install --no-index --find-links wheels PyQt6 PyQt6-WebEngine", "error")

    def _autosave(self):
        if not self.running:
            return
        try:
            self.persist()
        except Exception:
            pass
        try:
            backup_purge_expired()
        except Exception:
            pass
        try:
            self._autosave_id = self.root.after(15000, self._autosave)
        except Exception:
            pass

    # ---- fs
    def _init_fs(self):
        base = os.path.join(winxp_data_dir(), "Win7_Sim")
        self.fs_root = base
        try:
            os.makedirs(base, exist_ok=True)
        except Exception:
            pass
        for d in ("我的文档", "桌面", "图片", "音乐", "视频"):
            try:
                os.makedirs(os.path.join(base, d), exist_ok=True)
            except Exception:
                pass
        try:
            import shutil as _sh
            _roots = [base]
            try:
                _roots.append(win7_store_dir())
            except Exception:
                pass
            try:
                _roots.append(win7_store_model_root())
            except Exception:
                pass
            for _rt in _roots:
                if not os.path.isdir(_rt):
                    continue
                for _nm in os.listdir(_rt):
                    _p = os.path.join(_rt, _nm)
                    try:
                        if os.path.isdir(_p) and _nm.startswith("_tmp"):
                            _sh.rmtree(_p, ignore_errors=True)
                        elif os.path.isfile(_p) and _nm.lower().endswith((".part", ".tmp", ".w7delta.part")):
                            os.remove(_p)
                    except Exception:
                        pass
        except Exception:
            pass
        try:
            self._run_flag = os.path.join(winxp_data_dir(), "win7_running.flag")
            self._had_crash_flag = os.path.isfile(self._run_flag)
            with open(self._run_flag, "w", encoding="utf-8") as _ff:
                _ff.write("%d %s" % (os.getpid(), time.strftime("%Y-%m-%d %H:%M:%S")))
        except Exception:
            self._run_flag = ""
            self._had_crash_flag = False

    def doc_dir(self):
        return os.path.join(self.fs_root, "我的文档")

    def desk_dir(self):
        return os.path.join(self.fs_root, "桌面")

    def pics_dir(self):
        return os.path.join(self.fs_root, "图片")

    def music_dir(self):
        return os.path.join(self.fs_root, "音乐")

    def video_dir(self):
        return os.path.join(self.fs_root, "视频")

    def dl_bytes(self, f):
        raw = base64.b64decode(f.get("data") or "")
        if f.get("gz", True):
            raw = gzip.decompress(raw)
        return raw

    def add_dl_file(self, path, name, raw):
        base_n, ext = os.path.splitext(name)
        cur = [str(x).lower() for x in path]
        names = set(str(f.get("name", "")).lower() for f in self.dl_files if [str(x).lower() for x in (f.get("path") or [])] == cur)
        nm = name
        i = 1
        while nm.lower() in names:
            nm = "%s (%d)%s" % (base_n, i, ext)
            i += 1
        gz = base64.b64encode(gzip.compress(raw, 6)).decode("ascii")
        self.dl_files.append({"path": list(path), "name": nm, "size": len(raw), "gz": True, "data": gz})
        self.dl_files = self.dl_files[-40:]
        self.persist(force=True)
        return nm

    def release_dl_file(self, f):
        import tempfile
        nm = f.get("name") or "file.bin"
        raw = self.dl_bytes(f)
        td = os.path.join(tempfile.gettempdir(), "winxp_dl", re.sub(r"[^A-Za-z0-9_.-]", "_", nm) or "prog")
        os.makedirs(td, exist_ok=True)
        tp = os.path.join(td, nm)
        with open(tp, "wb") as fh:
            fh.write(raw)
        return tp

    def find_dl_exe(self, text):
        t = (text or "").strip().strip('"').replace("/", "\\")
        base = t
        for pre in ("c:\\下载\\", "c:\\downloads\\", "c:\\download\\", ".\\"):
            if base.lower().startswith(pre):
                base = base[len(pre):]
        base = base.strip("\\")
        if not base:
            return None
        low = base.lower()
        for f in reversed(list(getattr(self, "dl_files", []))):
            nm = str(f.get("name") or "")
            full = "\\".join(list(f.get("path") or []) + [nm]).lower()
            if nm.lower() == low or full == t.lower():
                return f
            if low.endswith(".exe") and nm.lower() == low:
                return f
        return None

    def open_dl_file(self, f):
        pth = "\\".join(list(f.get("path") or []) + [f.get("name") or ""])
        nm = f.get("name") or ""
        ext = os.path.splitext(nm)[1].lower()
        if ext in W7_IMAGE_EXT:
            try:
                tp = self.release_dl_file(f)
                self.open_app("imageviewer", path=tp, force_new=True)
                return
            except Exception as exc:
                self.msgbox("打开图片", "无法用图片查看器打开：\n" + str(exc)[:200], "error")
                return
        if ext in W7_AUDIO_EXT or ext in W7_VIDEO_EXT:
            try:
                tp = self.release_dl_file(f)
                self.open_app("wmp", path=tp, force_new=True)
                return
            except Exception as exc:
                self.msgbox("打开媒体", "无法用播放器打开：\n" + str(exc)[:200], "error")
                return

        def do(res):
            if not res or res == "cancel":
                return
            try:
                tp = self.release_dl_file(f)
                if res == "embed" and ext in (".exe", ".msi"):
                    self.launch_embedded(tp, nm)
                elif sys.platform.startswith("win"):
                    os.startfile(tp)
                else:
                    self.msgbox("下载文件", "已释放到：\n%s" % tp, "info")
            except Exception as exc:
                self.msgbox("下载文件", "无法运行该文件：\n" + str(exc)[:200], "error")

        if ext in (".exe", ".msi"):
            self.msgbox("下载文件", "文件：%s\n位置：%s（模拟系统，随存档保存）\n大小：%.2f MB\n\n在模拟系统窗口内运行？（真实程序窗口会嵌入当前 XP 窗口显示；程序实际仍安装在真实 Windows 上）" % (nm, pth, int(f.get("size") or 0) / 1048576.0),
                        "question", buttons=[("在模拟系统内运行", "embed", True), ("真实窗口运行", "real", False), ("取消", "cancel", False)], on_result=do)
        else:
            self.msgbox("下载文件", "文件：%s\n位置：%s（模拟系统，随存档保存）\n大小：%.2f MB\n\n是否用真实 Windows 打开？" % (nm, pth, int(f.get("size") or 0) / 1048576.0),
                        "question", buttons=[("打开", "real", True), ("取消", "cancel", False)], on_result=do)

    def launch_embedded(self, exe_path, name=""):
        nm = name or os.path.basename(exe_path)
        if not sys.platform.startswith("win"):
            try:
                subprocess.Popen([exe_path], cwd=os.path.dirname(exe_path) or None)
            except Exception as exc:
                self.msgbox("运行程序", "无法启动：\n" + str(exc)[:200], "error")
            return
        try:
            win = self.mgr.create("run_%d" % int(time.time() * 1000), nm, 920, 640, icon="dl", resizable=True)
        except Exception:
            win = None
        if win is None:
            return
        lbl = None
        box = None
        try:
            win.content.configure(bg="#ECE9D8")
            holder = tk.Frame(win.content, bg="#ECE9D8")
            holder.pack(fill="both", expand=True)
            lbl = tk.Label(holder, text="正在启动 %s ...\n如弹出“用户账户控制”请点“是”" % nm, bg="#ECE9D8", fg="#003399", font=F(10, True))
            lbl.pack(expand=True)
            box = tk.Frame(holder, bg="#000000", bd=0, highlightthickness=0)
        except Exception:
            box = None
        state = dict(child=0, embedded=False, pid=0, err=None, pids=set())
        ext = os.path.splitext(exe_path)[1].lower()

        def cleanup():
            pids = set(state.get("pids") or set())
            pid = state.get("pid")
            if pid:
                pids.add(pid)
            for pp in list(pids):
                if not pp:
                    continue
                try:
                    subprocess.run(["taskkill", "/T", "/F", "/PID", str(pp)], creationflags=0x08000000,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=6)
                except Exception:
                    pass
            return True
        win.before_close = cleanup

        def launch():
            try:
                d = os.path.dirname(exe_path) or "."
                if ext == ".msi":
                    pid, ec = winxp_run_elevated(os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "msiexec.exe"),
                                                 '/i "%s"' % exe_path)
                    if pid:
                        state["pid"] = pid
                    else:
                        state["err"] = ("已取消管理员授权" if ec == 1223 else "无法提权启动安装程序（错误 %s）" % ec)
                    return
                try:
                    p = subprocess.Popen([exe_path], cwd=d)
                    state["pid"] = p.pid
                    return
                except Exception as exc:
                    we = getattr(exc, "winerror", None)
                    if we == 740 or isinstance(exc, PermissionError):
                        pid, ec = winxp_run_elevated(exe_path)
                        if pid:
                            state["pid"] = pid
                            state["elevated"] = True
                        else:
                            state["err"] = ("已取消管理员授权" if ec == 1223 else "无法提权启动程序（错误 %s）" % ec)
                        return
                    raise
            except Exception as exc:
                state["err"] = str(exc) or exc.__class__.__name__
        threading.Thread(target=launch, daemon=True).start()
        core = re.match(r"[A-Za-z]{4,}", os.path.splitext(nm)[0])
        core = core.group(0).lower() if core else ""

        def resize(e=None):
            ch = state.get("child")
            if ch and state.get("embedded") and box is not None:
                try:
                    win32_u32().SetWindowPos(ch, 0, 0, 0, max(10, box.winfo_width()), max(10, box.winfo_height()), 0x0004 | 0x0020)
                except Exception:
                    pass
        if box is not None:
            box.bind("<Configure>", resize)

        def collect_pids(pid):
            pids, names = winxp_proc_tree(pid)
            if core and len(core) >= 4:
                for pp, en in names.items():
                    e2 = (en or "").lower()
                    if core in e2:
                        pids.add(pp)
            pids.discard(os.getpid())
            state["pids"] = set(state.get("pids") or set()) | set(pids)
            return state["pids"]

        def find_wins():
            best = None
            for hwnd, cpid, title in winxp_enum_win_for_pids(state.get("pids") or set()):
                area = winxp_win_area(hwnd)
                if area < 10000:
                    continue
                if best is None or area > best[0]:
                    best = (area, hwnd, cpid, title)
            return best

        def embed_win(hwnd, title):
            try:
                if lbl is not None:
                    lbl.destroy()
            except Exception:
                pass
            try:
                box.place(x=0, y=0, relwidth=1, relheight=1)
                win.content.update_idletasks()
            except Exception:
                pass
            ok = winxp_embed_child(hwnd, box.winfo_id(), box.winfo_width(), box.winfo_height())
            state["child"] = hwnd
            state["embedded"] = bool(ok)
            try:
                win.set_title((title or nm)[:40])
            except Exception:
                pass

        def tick():
            if not getattr(win, "alive", False):
                cleanup()
                return
            if state.get("err"):
                if lbl is not None:
                    try:
                        lbl.configure(text="启动失败：" + str(state["err"])[:160])
                    except Exception:
                        pass
                return
            pid = state.get("pid")
            if not pid:
                try:
                    win.after(300, tick)
                except Exception:
                    pass
                return
            collect_pids(pid)
            if not state.get("embedded"):
                best = find_wins()
                if best and box is not None:
                    embed_win(best[1], best[3])
            else:
                ch = state.get("child")
                if not ch or not winxp_is_window(ch):
                    state["embedded"] = False
                    state["child"] = 0
                    best = find_wins()
                    if best and box is not None:
                        embed_win(best[1], best[3])
                    else:
                        try:
                            win.close()
                        except Exception:
                            pass
                        return
            try:
                win.after(450, tick)
            except Exception:
                pass
        tick()

    # ---- helpers
    def raise_chrome(self):
        try:
            top_widget(self.taskbar.c)
            if self.start.visible and self.start.c is not None:
                top_widget(self.start.c)
            if self._popup is not None:
                top_widget(self._popup)
        except Exception:
            pass

    def find_win_for(self, w):
        while w is not None:
            win = getattr(w, "_win", None)
            if win is not None:
                return win
            w = getattr(w, "master", None)
        return None

    @staticmethod
    def _has_attr(w, attr):
        while w is not None:
            try:
                if getattr(w, attr, False):
                    return True
            except Exception:
                return False
            w = getattr(w, "master", None)
        return False

    def _global_click(self, e):
        w = e.widget
        try:
            in_menu = self._has_attr(w, "_xpmenu")
            in_popup = self._has_attr(w, "_is_popup")
            in_start = self._has_attr(w, "_is_startmenu")
            in_btn = (w is self.taskbar.c and e.x < 104)
            in_tray = (w is self.taskbar.c and e.x >= self.W - 112)
        except Exception:
            return
        if not in_menu:
            self.close_all_menus()
        if self._popup is not None and not in_popup and not in_tray:
            self.hide_popup()
        if self.start.visible and not in_start and not in_menu and not in_btn:
            self.start.hide()
        if self._shutdown_c is not None or self._welcome is not None or self._power_c is not None or self._boot is not None:
            return
        win = self.find_win_for(w)
        if win is not None and win.alive and win is not self.mgr.active_win():
            self.mgr.activate(win)

    def _on_f10(self, e=None):
        self.toggle_fullscreen()
        return "break"

    def toggle_fullscreen(self):
        try:
            if not self._fullscreen:
                try:
                    self._normal_geo = self.root.geometry()
                except Exception:
                    self._normal_geo = None
                sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
                self._fullscreen = True
                try:
                    self.root.attributes("-fullscreen", True)
                except Exception:
                    pass
                self.root.geometry("%dx%d+0+0" % (sw, sh))
                self._resize_to = (sw, sh)
                self._apply_resize()
            else:
                self._fullscreen = False
                try:
                    self.root.attributes("-fullscreen", False)
                except Exception:
                    pass
                geo = self._normal_geo or "%dx%d+40+40" % (min(1024, self.root.winfo_screenwidth() - 40), min(768, self.root.winfo_screenheight() - 90))
                self.root.geometry(geo)
                self.root.update_idletasks()
                w, h = self.root.winfo_width(), self.root.winfo_height()
                if w > 200 and h > 150:
                    self._resize_to = (w, h)
                    self._apply_resize()
        except Exception:
            pass
        return "break"

    def _on_escape(self, e):
        if self._upgrade_c is not None:
            if self._upgrade_page[0] == "confirm":
                self._upgrade_page[0] = "main"
                self._upgrade_hover[0] = None
                self._draw_upgrade_page()
            else:
                self.decline_win7()
            return
        if self.menus:
            self.close_all_menus()
        elif self.start.visible:
            self.start.hide()
        elif self._popup is not None:
            self.hide_popup()
        elif self._shutdown_c is not None:
            self.cancel_shutdown()

    def _on_ctrl_esc(self, e):
        if self._shutdown_c is None and self._welcome is None and self._boot is None:
            self.toggle_start()

    def log_event(self, source, msg):
        try:
            ev = self.save.setdefault("eventlog", [])
            ev.append(dict(time=time.strftime("%Y-%m-%d %H:%M:%S"), source=str(source)[:30], msg=str(msg)[:300], level="信息"))
            del ev[:-300]
        except Exception:
            pass

    def usb_insert(self):
        self.log_event("设备", "已插入可移动磁盘（F:）")
        self.notify("自动播放", "可移动磁盘 (F:)：已检测到 U 盘，单击此处打开自动播放选项。")
        msgbox(self, "自动播放", "可移动磁盘 (F:)\n\n选择要对 U 盘执行的操作：", "info",
               buttons=[("打开文件夹", "open", True), ("不执行操作", "none", False)],
               on_result=lambda r: self.open_app("mycomputer") if r == "open" else None)

    def lock_screen(self):
        if getattr(self, "_lock_c", None) is not None:
            return
        try:
            self.close_all_menus(); self.hide_popup()
            if getattr(self.start, "visible", False):
                self.start.hide()
        except Exception:
            pass
        self.log_event("安全", "工作站已锁定")
        W, H = self.W, self.H
        c = tk.Canvas(self.root, width=W, height=H, highlightthickness=0, bd=0, bg="#0A2342")
        c.place(x=0, y=0, width=W, height=H)
        top_widget(c)
        self._lock_c = c
        draw_dark_wallpaper(c, W, H, "win7", tint="#061C38", alpha=0.78, bright=0.8)
        draw_user(c, W // 2 - 44, H // 2 - 150, 88)
        c.create_text(W // 2, H // 2 - 42, text="Administrator", fill="#FFFFFF", font=(UI_FONT, 22, "bold"))
        c.create_text(W // 2, H // 2 - 14, text=time.strftime("%H:%M  %Y-%m-%d"), fill="#CFE6FF", font=F(11))
        c.create_text(W // 2, H // 2 + 30, text="已锁定 · 单击或按 Enter 解锁", fill="#E6F2FF", font=F(11))
        b = c.create_polygon(W // 2 - 80, H // 2 + 62, W // 2 + 80, H // 2 + 62, W // 2 + 90, H // 2 + 100, W // 2 - 90, H // 2 + 100,
                             fill="#2E7CD6", outline="#BFE0FF", width=2, smooth=True)
        c.create_text(W // 2, H // 2 + 81, text="解 锁", fill="#FFFFFF", font=F(11, True))

        def unlock(e=None):
            if self._lock_c is not c:
                return
            c.destroy()
            self._lock_c = None
            self.log_event("安全", "工作站已解锁")
            self.raise_chrome(); self.bring_self_to_front()
        c.bind("<Button-1>", unlock)
        c.bind("<Return>", unlock)
        c.focus_set()

    def alt_tab_cycle(self):
        wins = [w for w in self.mgr.wins if w.alive and w.state != "min"]
        if not wins:
            wins = [w for w in self.mgr.wins if w.alive]
        if not wins:
            return
        cur = None
        for i, w in enumerate(wins):
            if w.active:
                cur = i
                break
        nxt = wins[((cur + 1) if cur is not None else 0) % len(wins)]
        try:
            self.mgr.activate(nxt)
        except Exception:
            pass
        try:
            if getattr(self, "_sw_c", None) is not None:
                self._sw_c.destroy()
        except Exception:
            pass
        try:
            cw, ch = min(560, self.W - 80), 150
            c = tk.Canvas(self.root, width=cw, height=ch, bg="#F4F8FD", highlightthickness=1, highlightbackground="#7FA8D8", bd=0)
            c.place(x=(self.W - cw) // 2, y=(self.H - ch) // 2)
            top_widget(c)
            self._sw_c = c
            xs = max(1, min(5, len(wins)))
            step = cw // xs
            for i, w in enumerate(wins[:xs]):
                bx = i * step + step // 2
                c.create_rectangle(bx - 42, 18, bx + 42, 86, fill="#FFFFFF", outline="#2E74D6" if w is nxt else "#B8CCE0", width=2)
                draw_icon(c, bx - 16, 34, 32, w.icon)
                c.create_text(bx, 108, text=(w.title or "窗口")[:14], fill="#123A68", font=F(8, True))
            c.create_text(cw // 2, ch - 14, text="按 Alt+Tab 继续切换窗口", fill="#5B7188", font=F(8))
            self.root.after(1200, lambda cc=c: cc.destroy() if cc.winfo_exists() else None)
        except Exception:
            pass

    def win_snap(self, direction):
        ws = [w for w in self.mgr.wins if w.alive and w.active and w.state != "min"]
        if not ws:
            ws = [w for w in self.mgr.wins if w.alive and w.state != "min"]
        if not ws:
            return
        w = ws[-1]
        if not getattr(w, "resizable", True):
            return
        try:
            W, H = self.W, self.H - TASKBAR_H
            if direction == "left":
                w.state = "normal"; w._set_geo(0, 0, W // 2, H)
            elif direction == "right":
                w.state = "normal"; w._set_geo(W // 2, 0, W - W // 2, H)
            elif direction == "up":
                if w.state != "max":
                    w.normal_geo = list(w.geo); w.state = "max"; w._apply_max()
            elif direction == "down":
                if w.state == "max":
                    w.state = "normal"; w._set_geo(*w.normal_geo)
                else:
                    w.minimize()
            self.mgr.on_state_change(w)
        except Exception:
            pass

    def toggle_start(self):
        if self.start.visible:
            self.start.hide()
        else:
            self.close_all_menus()
            self.hide_popup()
            self.start.show()

    def close_all_menus(self):
        for m in list(self.menus)[::-1]:
            try:
                m.close()
            except Exception:
                pass

    def show_menu(self, items, x, y):
        self.close_all_menus()
        return XPMenu(self, items, x, y)

    def hide_popup(self):
        if self._popup is not None:
            try:
                self._popup.destroy()
            except Exception:
                pass
            self._popup = None

    def _set_popup(self, c, x, y):
        self.hide_popup()
        self._popup = c
        c._is_popup = True
        c.place(x=x, y=y)
        top_widget(c)

    # ---- popups
    def show_notification_center(self):
        try:
            self.hide_popup()
        except Exception:
            pass
        w = self.mgr.create("notifycenter", "操作中心", 520, 400, icon="msg", resizable=False)
        self.center_win(w, 2)
        fr = tk.Frame(w.content, bg="#F4F7FB")
        fr.pack(fill="both", expand=True)
        tk.Label(fr, text="操作中心 · 通知历史", bg="#D9E8F8", fg="#123A68", font=F(12, True), anchor="w").pack(fill="x", ipady=6, padx=0)
        lb = tk.Listbox(fr, font=F(9), bg="#FFFFFF", relief="solid", bd=1, activestyle="none",
                        selectbackground="#316AC5", selectforeground="#FFFFFF", highlightthickness=0)
        lb.pack(fill="both", expand=True, padx=12, pady=8)
        detail = tk.Label(fr, text="", bg="#F4F7FB", fg="#334E6B", font=F(9), anchor="w", justify="left", wraplength=480)
        detail.pack(fill="x", padx=12)

        def items():
            return list(reversed(self.save.get("notifications") or []))

        def fill():
            lb.delete(0, "end")
            its = items()
            if not its:
                lb.insert("end", "  （暂无通知）")
            for n in its:
                lb.insert("end", "  [%s] %s — %s" % (n.get("time", ""), n.get("title", ""), str(n.get("text", ""))[:40]))
            detail.configure(text="共 %d 条通知" % len(its))

        def sel(e=None):
            s = lb.curselection()
            its = items()
            if s and s[0] < len(its):
                n = its[s[0]]
                detail.configure(text="%s  %s\n%s" % (n.get("time", ""), n.get("title", ""), n.get("text", "")))

        def clear():
            self.save["notifications"] = []
            try:
                self.persist(force=True)
            except Exception:
                pass
            fill()
        lb.bind("<<ListboxSelect>>", sel)
        bf = tk.Frame(fr, bg="#F4F7FB")
        bf.pack(fill="x", padx=12, pady=(0, 10))
        XPButton(bf, "清空全部", command=clear, width=90, height=26).pack(side="left")
        XPButton(bf, "关闭", command=w.close, width=80, height=26).pack(side="right")
        fill()

    def show_clock_popup(self):
        import calendar
        c = tk.Canvas(self.root, width=252, height=234, bg="#FFFFFF", highlightthickness=1, highlightbackground="#0A4FA8")
        self._set_popup(c, self.W - 260, self.H - TASKBAR_H - 238)
        now = time.localtime()
        y, m = now.tm_year, now.tm_mon
        c.create_text(126, 20, text="%d年%d月" % (y, m), font=F(10, True), fill="#1A3F8F")
        c.create_polygon(10, 14, 18, 6, 26, 14, fill="#3F86E8", outline="")
        c.create_polygon(242, 14, 234, 6, 226, 14, fill="#3F86E8", outline="")
        c.create_text(122, 38, text=time.strftime("%Y-%m-%d  %H:%M:%S"), font=F(8), fill="#555555")
        wd = ["一", "二", "三", "四", "五", "六", "日"]
        for i, w in enumerate(wd):
            c.create_text(26 + i * 33, 62, text=w, font=F(8), fill="#1A3F8F")
        c.create_line(8, 72, 244, 72, fill="#C8D6EA")
        first_wd, ndays = calendar.monthrange(y, m)
        for d in range(1, ndays + 1):
            idx = first_wd + d - 1
            col = idx % 7
            row = idx // 7
            xx = 26 + col * 33
            yy = 84 + row * 27
            if d == now.tm_mday:
                c.create_oval(xx - 12, yy - 11, xx + 12, yy + 11, fill="#2F71CD", outline="")
                c.create_text(xx, yy, text=str(d), fill="#FFFFFF", font=F(8, True))
            else:
                c.create_text(xx, yy, text=str(d), fill="#222222", font=F(8))
        c.create_text(126, 224, text="双击托盘时钟可看日历", font=F(7), fill="#999999")

    def show_volume_popup(self):
        c = tk.Canvas(self.root, width=176, height=72, bg="#ECE9D8", highlightthickness=1, highlightbackground="#0A4FA8")
        self._set_popup(c, self.W - 184, self.H - TASKBAR_H - 76)
        c.create_text(12, 14, text="音量", anchor="w", font=F(9), fill="#000000")

        def draw():
            c.delete("vol")
            c.create_rectangle(14, 36, 158, 42, fill="#D6D3C6", outline="#8A8A8A", tags="vol")
            x = 14 + int(144 * self.volume / 100.0)
            c.create_rectangle(14, 36, x, 42, fill="#2F7BE0", outline="", tags="vol")
            c.create_rectangle(x - 5, 30, x + 5, 48, fill="#ECE9D8", outline="#555555", tags="vol")
            c.create_text(14, 60, text="%d%%" % self.volume, anchor="w", font=F(8), fill="#333333", tags="vol")

        def drag(e):
            self.volume = max(0, min(100, int(round((e.x - 14) * 100.0 / 144.0))))
            draw()

        draw()
        c.bind("<Button-1>", drag)
        c.bind("<B1-Motion>", drag)
        c.bind("<ButtonRelease-1>", lambda e: self.app.persist())

    # ---- windows
    def open_app(self, app_id, **opts):
        d = APP_REG[app_id]
        if d.get("single") and not opts.get("force_new"):
            for w in self.mgr.wins:
                if w.alive and w.app_id == app_id:
                    self.mgr.activate(w)
                    return w
        merged = dict(d.get("opts") or {})
        merged.update(opts)
        win = self.mgr.create(app_id, d["title"], d["w"], d["h"], icon=d["icon"],
                              resizable=d.get("resizable", True))
        d["build"](win, merged)
        try:
            self.mgr.activate(win)
        except Exception:
            pass
        return win

    def center_win(self, win, ydiv=3):
        w, h = win.w, win.h
        x = max(0, (self.W - w) // 2)
        y = max(0, (self.H - TASKBAR_H - h) // ydiv)
        win.state = "normal"
        win._set_geo(x, y, w, h)
        win.geo = [x, y, w, h]
        win.normal_geo = [x, y, w, h]

    def minimize_all_windows(self):
        for w in list(self.mgr.wins):
            if w.alive and w.state != "min":
                w.minimize()

    def cascade_windows(self):
        x, y = 8, 8
        for w in [w for w in self.mgr.wins if w.alive and w.state != "min"]:
            if w.state == "max":
                w.toggle_max()
            w.state = "normal"
            nw, nh = w.normal_geo[2], w.normal_geo[3]
            w._set_geo(x, y, nw, nh)
            self.mgr.activate(w)
            x += 26
            y += 26
            if x + nw > self.W - 20:
                x = 8
            if y + nh > self.H - TASKBAR_H - 10:
                y = 8

    def show_desktop(self):
        if self._sd_saved:
            saved = list(self._sd_saved)
            self._sd_saved = []
            for w in saved:
                if w.alive and w.state == "min":
                    w.restore()
            for w in saved:
                if w.alive:
                    self.mgr.activate(w)
        else:
            saved = [w for w in self.mgr.wins if w.alive and w.state != "min"]
            self._sd_saved = saved
            for w in saved:
                w.minimize()

    def msgbox(self, title, message, kind="info", buttons=None, on_result=None):
        return msgbox(self, title, message, kind, buttons, on_result)

    # ---- run dialog
    def show_run_dialog(self):
        w, h = 400, 184
        win = self.mgr.create("run", "运行", w, h, icon="run", resizable=False)
        self.center_win(win, 3)
        ic = tk.Canvas(win.content, width=36, height=36, bg="#ECE9D8", highlightthickness=0, bd=0)
        ic.place(x=16, y=18)
        draw_icon(ic, 0, 0, 36, "run")
        tk.Label(win.content, text="请键入程序、文件夹、文档或 Internet 资源的名称，Windows 将为您打开它。",
                 bg="#ECE9D8", fg="#000000", font=F(9), justify="left", anchor="nw", wraplength=290).place(x=64, y=16)
        ent = tk.Entry(win.content, font=F(9), bg="#FFFFFF", relief="flat", highlightthickness=1,
                       highlightbackground="#7F9DB9", highlightcolor="#316AC5")
        ent.place(x=64, y=88, width=318, height=24)

        def go(e=None):
            t = ent.get().strip()
            win.close()
            if t:
                self.run_command(t)

        x = w - 14
        for lab, fn in (("确定", go), ("取消", win.close)):
            b = XPButton(win.content, lab, command=fn, width=76, default=(lab == "确定"))
            x -= 76
            b.place(x=x, y=h - 33 - 12 - 23)
            x -= 8
        def browse():
            try:
                from tkinter import filedialog
                p = filedialog.askopenfilename(parent=self.root, title="浏览",
                                               filetypes=[("可执行文件", "*.exe *.msi *.bat *.cmd"), ("所有文件", "*.*")])
            except Exception:
                p = ""
            if p:
                ent.delete(0, "end")
                ent.insert(0, p)

        XPButton(win.content, "浏览(B)...", command=browse,
                 width=84).place(x=64, y=h - 33 - 12 - 23)
        ent.bind("<Return>", go)
        win.after(60, ent.focus_set)

    def run_command(self, text):
        t = text.strip().strip('"')
        if not t:
            return
        low = t.lower()
        aliases = {"notepad": "notepad", "notepad.exe": "notepad", "calc": "calc", "calc.exe": "calc",
                   "winmine": "minesweeper", "winmine.exe": "minesweeper", "mspaint": "paint",
                   "mspaint.exe": "paint", "cmd": "cmd", "cmd.exe": "cmd", "command": "cmd",
                   "explorer": "mycomputer", "explorer.exe": "mycomputer", "iexplore": "ie",
                   "iexplore.exe": "ie", "wmplayer": "wmp", "wmplayer.exe": "wmp", "sol": "solitaire",
                   "sol.exe": "solitaire", "control": "control", "sysdm.cpl": "sysprops", "desk.cpl": "display",
                   "regedit": "regedit", "regedit.exe": "regedit", "msconfig": "msconfig", "msconfig.exe": "msconfig",
                   "taskmgr": "taskmgr", "taskmgr.exe": "taskmgr", "devmgmt.msc": "devmgmt", "services.msc": "services",
                   "eventvwr.msc": "eventviewer", "taskschd.msc": "tasksched", "perfmon.msc": "perfmon", "resmon.exe": "resmon",
                   "cleanmgr": "diskcleanup", "dfrgui": "defrag", "rstrui": "sysrestore", "wuapp": "backupmgr",
                   "powershell": "powershell", "powershell.exe": "powershell", "mstsc": "rdp", "mstsc.exe": "rdp",
                   "osk": "osk", "osk.exe": "osk", "magnify": "magnifier", "magnify.exe": "magnifier",
                   "narrator": "narrator", "narrator.exe": "narrator", "snippingtool": "snipping", "snippingtool.exe": "snipping",
                   "stikynot": "stickynotes", "stikynot.exe": "stickynotes", "charmap": "charmap", "charmap.exe": "charmap",
                   "journal": "journal", "journal.exe": "journal", "wfs": "faxscan", "xpsrchvw": "xpsviewer",
                   "dvdmaker": "dvdmaker", "ehshell": "mediacenter", "ehshell.exe": "mediacenter", "wmplayer": "wmp",
                   "mspaint": "paint", "sidebar": "control", "rdp": "rdp", "wsearch": "wsearch", "msra": "easytransfer",
                   "firewall.cpl": "firewall", "timedate.cpl": "calendar", "wscui.cpl": "defender", "credwiz": "credmgr",
                   "freecell": "freecell", "freecell.exe": "freecell", "spider": "spider", "spider.exe": "spider",
                   "hearts": "hearts", "hearts.exe": "hearts", "chess": "chess", "mahjong": "mahjong", "purble": "purble"}
        if low in aliases:
            self.open_app(aliases[low])
            return
        if low in ("shutdown", "shutdown -s"):
            self.show_shutdown_dialog()
            return
        if low.startswith("http://") or low.startswith("https://") or low.startswith("www."):
            w = self.open_app("ie")
            if w is not None and hasattr(w, "ie_nav"):
                w.ie_nav(t if not low.startswith("www.") else "http://" + t)
            return
        p = os.path.expanduser(t)
        if os.path.isfile(p):
            ext = os.path.splitext(p)[1].lower()
            if ext in (".exe", ".msi"):
                self.launch_embedded(p, os.path.basename(p))
            elif ext in (".bat", ".cmd"):
                try:
                    subprocess.Popen(["cmd.exe", "/c", p], cwd=os.path.dirname(p) or None)
                except Exception as exc:
                    msgbox(self, "运行", "无法启动：\n" + str(exc)[:200], "error")
            else:
                self.open_app("notepad", path=p)
            return
        f = self.find_dl_exe(t)
        if f is not None:
            ext = os.path.splitext(f.get("name") or "")[1].lower()
            if ext in (".exe", ".msi"):
                try:
                    tp = self.release_dl_file(f)
                    self.launch_embedded(tp, f.get("name") or "")
                except Exception as exc:
                    msgbox(self, "运行", "无法运行该文件：\n" + str(exc)[:200], "error")
            else:
                self.open_dl_file(f)
            return
        msgbox(self, "运行", "Windows 找不到文件 '%s'。\n请确定文件名是否正确后，再试一次。" % t, "error")

    # ---- logoff / welcome
    def logoff(self):
        if self._welcome is not None:
            return
        self.start.hide()
        self.close_all_menus()
        self.hide_popup()
        self.mgr.close_all()
        W, H = self.W, self.H
        c = tk.Canvas(self.root, width=W, height=H, highlightthickness=0, bd=0, bg="#000000")
        c.place(x=0, y=0, width=W, height=H)
        top_widget(c)
        self._welcome = c
        play_sound("logoff")
        bg_kind = "win7hd12" if os.path.isfile(os.path.join(assets_root(), "wallpaper", "win7hd12.jpg")) else "win7"
        if not draw_dark_wallpaper(c, W, H, bg_kind, tint="#061C38", alpha=0.72, bright=0.86):
            c.create_rectangle(0, 0, W, H, fill="#0A2342", outline="")
        for y in range(H):
            c.create_line(0, y, W, y, fill=grad_color([(0.0, "#071C36"), (0.55, "#0B2748"), (1.0, "#04101F")], y / float(max(1, H - 1))),
                          stipple="gray25")
        top_widget(c)
        try:
            self.root.after(40, lambda: self._welcome is c and top_widget(c))
        except Exception:
            pass
        draw_win7_flag(c, 44, 42, 38)
        c.create_text(74, 34, text="Windows 7 Ultimate", anchor="w", fill="#FFFFFF", font=(UI_FONT, 17, "bold"))
        c.create_text(74, 56, text="独立云端版 · Build 7601: Service Pack 1", anchor="w", fill="#CFE6FF", font=F(9))
        cx, cy = W // 2, int(H * 0.42)
        c.create_rectangle(cx - 130, cy - 118, cx + 130, cy + 42, fill="#102F54", outline="#9CC9F5", width=2)
        draw_user(c, cx - 40, cy - 100, 80)
        c.create_text(cx, cy + 8, text="Administrator", fill="#FFFFFF", font=(UI_FONT, 20, "bold"))
        c.create_text(cx, cy + 30, text="管理员账户", fill="#BFD8F2", font=F(8))
        c.create_text(cx, cy + 68, text="要开始，请单击此处登录", fill="#E6F2FF", font=F(11))
        c.create_polygon(rr_points(cx - 58, cy + 92, cx + 58, cy + 124, 10, 4), fill="#2E7CD6", outline="#BFE0FF",
                         width=2, smooth=True)
        c.create_text(cx, cy + 108, text="登 录", fill="#FFFFFF", font=F(10, True))
        c.create_line(0, H - 76, W, H - 76, fill="#6FA3D8")
        c.create_text(28, H - 40, text="轻松访问", anchor="w", fill="#DCEBFF", font=F(9))
        c.create_text(W - 28, H - 40, text="Windows 7 · 独立云端版 V2.31", anchor="e", fill="#BFD8F2", font=F(8))

        def login(e=None):
            if self._welcome is not c:
                return
            play_sound("logon")
            c.delete("all")
            for y in range(H):
                c.create_line(0, y, W, y, fill=grad_color([(0.0, "#0A1E38"), (0.5, "#123B6D"), (1.0, "#061426")],
                                                          y / float(H - 1)))
            draw_win7_flag(c, W // 2, H // 2 - 52, 112, glow=True)
            top_widget(c)
            c.create_text(W // 2, H // 2 + 44, text="欢迎", fill="#FFFFFF", font=(UI_FONT, 24))
            c.create_text(W // 2, H // 2 + 80, text="正在准备桌面...", fill="#BFD8F2", font=F(10))
            self.root.after(900, self._finish_login)

        c.bind("<Button-1>", login)
        c.bind("<Return>", login)
        c.focus_set()

    def _finish_login(self):
        if self._welcome is not None:
            try:
                self._welcome.destroy()
            except Exception:
                pass
            self._welcome = None
        self.recycle_bin = []
        self.desktop.reload_icons()
        self.raise_chrome()
        self.bring_self_to_front()
        self.persist(force=True)
        play_sound("startup")

    def bring_self_to_front(self):
        if not getattr(self, "running", False):
            return
        force_foreground(self.root, 240)

    # ---- shutdown
    def show_shutdown_dialog(self):
        if self._shutdown_c is not None or self._welcome is not None or self._boot is not None:
            return
        self.start.hide()
        self.close_all_menus()
        self.hide_popup()
        W, H = self.W, self.H
        c = tk.Canvas(self.root, width=W, height=H, highlightthickness=0, bd=0, bg="#000000")
        c.place(x=0, y=0, width=W, height=H)
        top_widget(c)
        self._shutdown_c = c
        c.create_rectangle(0, 0, W, H, fill="#000000", outline="", stipple="gray50")
        pw, ph = 446, 306
        px = (W - pw) // 2
        py = (H - ph) // 2 - 10
        grad_round(c, px, py, px + pw, py + 48, 9, [(0.0, "#5A9EF9"), (0.4, "#2E74EA"), (1.0, "#1B58D2")],
                   outline="#7FB2FF")
        grad_round(c, px, py + 40, px + pw, py + ph, 7, [(0.0, "#3F80DE"), (0.25, "#2F69CC"), (1.0, "#153D8A")],
                   outline="#0E2F6E")
        c.create_text(px + 18, py + 24, text="关闭 Windows", anchor="w", fill="#FFFFFF", font=F(13, True))
        ys = py + 138
        opts = [("standby", "待机(S)", "#E8A31E", "#FFD36A", px + 86),
                ("off", "关闭计算机(U)", "#D94436", "#FF8A78", px + 223),
                ("restart", "重新启动(R)", "#3FA83A", "#8FE07F", px + 360)]
        c._hits = []
        r = 29
        for key, label, col, light, cx in opts:
            c.create_oval(cx - r - 3, ys - r - 3, cx + r + 3, ys + r + 3, fill="#C8C8C8", outline="#6E6E6E")
            c.create_oval(cx - r, ys - r, cx + r, ys + r, fill=col, outline="")
            c.create_oval(cx - r + 4, ys - r + 3, cx + r - 8, ys - 2, fill=light, outline="")
            if key == "standby":
                c.create_oval(cx - 12, ys - 12, cx + 10, ys + 10, fill="#FFFFFF", outline="")
                c.create_oval(cx - 4, ys - 15, cx + 16, ys + 5, fill=col, outline="")
            elif key == "off":
                c.create_arc(cx - 12, ys - 10, cx + 12, ys + 12, start=-60, extent=300, style="arc",
                             outline="#FFFFFF", width=3)
                c.create_line(cx, ys - 14, cx, ys - 1, fill="#FFFFFF", width=3)
            else:
                c.create_arc(cx - 12, ys - 12, cx + 12, ys + 12, start=40, extent=270, style="arc",
                             outline="#FFFFFF", width=3)
                c.create_polygon(cx + 1, ys - 15, cx + 11, ys - 12, cx + 2, ys - 5, fill="#FFFFFF")
            c.create_text(cx, ys + r + 22, text=label, fill="#FFFFFF", font=F(9))
            c._hits.append((cx - r - 4, ys - r - 4, cx + r + 4, ys + r + 30, key))
        cb = XPButton(c, "取消", command=self.cancel_shutdown, width=76)
        c.create_window(px + pw - 96, py + ph - 38, window=cb, anchor="nw")
        try:
            pm = winxp_pending_update()
        except Exception:
            pm = None
        if pm:
            c.create_text(px + 18, py + ph - 26, text="\u5173\u95ed\u6216\u91cd\u65b0\u542f\u52a8\u65f6\u5c06\u5b89\u88c5\u5df2\u4e0b\u8f7d\u7684\u66f4\u65b0 %s" % pm.get("version"),
                          anchor="w", fill="#D6E6FF", font=F(8))
        c._hits.append((px + pw - 98, py + ph - 40, px + pw - 18, py + ph - 12, "cancel"))

        def on_click(e):
            for x0, y0, x1, y1, key in reversed(c._hits):
                if x0 <= e.x <= x1 and y0 <= e.y <= y1:
                    if key == "cancel":
                        self.cancel_shutdown()
                    elif key == "standby":
                        self.do_standby()
                    elif key == "off":
                        self.power_off(False)
                    elif key == "restart":
                        self.power_off(True)
                    return

        c.bind("<Button-1>", on_click)
        c.bind("<Escape>", lambda e: self.cancel_shutdown())

    def cancel_shutdown(self):
        if self._shutdown_c is not None:
            try:
                self._shutdown_c.destroy()
            except Exception:
                pass
            self._shutdown_c = None

    def do_standby(self):
        W, H = self.W, self.H
        c = self._shutdown_c
        if c is None:
            return
        c.delete("all")
        c.create_rectangle(0, 0, W, H, fill="#000000", outline="")
        c.create_text(W // 2, H // 2 - 10, text="正在待机...", fill="#FFFFFF", font=F(15))
        c.create_text(W // 2, H // 2 + 30, text="单击或按任意键恢复", fill="#888888", font=F(9))
        c.unbind("<Button-1>")
        c.unbind("<Escape>")

        def wake(e=None):
            self.cancel_shutdown()

        c.bind("<Button-1>", wake)
        c.bind("<Key>", wake)
        c.focus_set()

    def auto_shutdown_backup(self):
        if getattr(self, "_auto_backup_done", False) or not getattr(self, "persist_enabled", False):
            return None
        self._auto_backup_done = True
        try:
            return backup_create(self, "\u5173\u673a\u81ea\u52a8\u5907\u4efd", purge=True, skip_heavy=True)
        except Exception:
            return None

    def power_off(self, restart=False):
        self.cancel_shutdown()
        self.start.hide()
        self.close_all_menus()
        self.hide_popup()
        self.mgr.close_all()
        W, H = self.W, self.H
        c = tk.Canvas(self.root, width=W, height=H, highlightthickness=0, bd=0, bg="#000000")
        c.place(x=0, y=0, width=W, height=H)
        top_widget(c)
        self._power_c = c
        play_sound("shutdown")
        stops = [(0.0, "#12335C"), (0.45, "#0A1E38"), (1.0, "#020812")]
        for y in range(H):
            c.create_line(0, y, W, y, fill=grad_color(stops, y / float(H - 1)))
        cx = W // 2
        for k in range(14):
            t = k / 13.0
            rr = 132 - 90 * t
            col = lerp("#061426", "#195A9E", t)
            c.create_oval(cx - rr, H // 2 - 70 - int(rr * 0.72), cx + rr, H // 2 - 70 + int(rr * 0.72),
                          fill=col, outline="")
        draw_win7_flag(c, cx, H // 2 - 70, 128)
        pending = None
        try:
            pending = winxp_pending_update()
        except Exception:
            pending = None
        if pending:
            c.create_text(cx, H // 2 + 46, text="\u6b63\u5728\u5b89\u88c5\u66f4\u65b0\uff0c\u8bf7\u52ff\u5173\u95ed\u8ba1\u7b97\u673a...",
                          fill="#FFFFFF", font=F(13))
        else:
            c.create_text(cx, H // 2 + 46, text="Windows 正在关机..." if not restart else "Windows 正在重新启动...",
                          fill="#FFFFFF", font=F(13))

        def later():
            if not self.running:
                return
            try:
                self.auto_shutdown_backup()
            except Exception:
                pass
            applied = False
            if pending:
                try:
                    applied, _v = winxp_apply_pending_update()
                except Exception:
                    applied = False
            if restart and applied:
                try:
                    c.destroy()
                except Exception:
                    pass
                self._power_c = None
                self.restart_self()
                return
            try:
                c.destroy()
            except Exception:
                pass
            self._power_c = None
            if restart:
                self.show_boot(None)
            else:
                self.quit_app()

        self.root.after(1800, later)

    # ---- windows 7 upgrade assistant
    WIN7_MIN_MB = 9216

    def _free_mb(self):
        try:
            return int(shutil.disk_usage(winxp_data_dir()).free // (1024 * 1024))
        except Exception:
            return 99999

    def maybe_offer_win7(self):
        mig = getattr(self, "_xp_migration", None)
        if mig is not None:
            self._xp_migration = None
            if self.opts.get("shot"):
                return
            if mig.get("ok"):
                if mig.get("retain"):
                    body = ("已从 Windows XP 直升到 Windows 7 独立版，并保留原有数据。\n\n"
                            "已迁移文件：%d 个，目录：%d 个；已迁移设置：%d 项。\n"
                            "桌面文件、我的文档、图片、音乐、下载文件和存档均已保留。\n"
                            "独立版应用商店、应用和 AI 模型可正常使用。") % (int(mig.get("files") or 0), int(mig.get("dirs") or 0), int(mig.get("settings") or 0))
                else:
                    body = ("已按你的选择全新安装 Windows 7 独立版（未导入 Windows XP 数据）。\n\n"
                            "桌面、我的文档、图片、音乐均为全新状态；原 Windows XP 存储点位未删除。")
                self.msgbox("Windows 7 独立版 直升完成", body, "info")
            else:
                self.msgbox("Windows 7 独立版 直升失败", "从 Windows XP 导入数据时出错：\n%s\n\nWindows 7 独立版仍可正常使用。" % (mig.get("error") or "未知错误"), "error")
            return
        if self.win7 or self.opts.get("shot") or not self.persist_enabled:
            return
        if self.save.get("win7_declined"):
            return
        if self._upgrade_c is not None or self._welcome is not None or self._boot is not None:
            return
        self.show_upgrade_assistant(False)

    def show_win7_assistant_info(self):
        self.msgbox("关于 Windows 7",
                    "当前系统：Windows 7 Ultimate（Build 7601: Service Pack 1）\n独立版 · Python · tkinter 复刻版\n\n最低空间要求：9 GB（9216 MB）\n· 双击桌面图标打开程序\n· 右键桌面可更换壁纸、新建文本文档\n· 开始菜单可进入系统属性、显示属性与 Windows Update\n\nWindows 7 独立云端版，已是最新版本。",
                    "info")

    def _destroy_upgrade_overlay(self):
        if self._upgrade_c is not None:
            try:
                self._upgrade_c.destroy()
            except Exception:
                pass
            self._upgrade_c = None

    def _upg_draw_button(self, x0, y0, x1, y1, text, hover, kind="normal"):
        c = self._upgrade_c
        if kind == "primary":
            stops = [(0.0, "#8FCBFF"), (0.22, "#4E9BF0"), (0.62, "#2470CE"), (1.0, "#1756A8")] if hover else \
                    [(0.0, "#6FB4F5"), (0.22, "#3582DE"), (0.62, "#1D5FB6"), (1.0, "#124690")]
            outline = "#CFE8FF"
            fg = "#FFFFFF"
        elif kind == "danger":
            stops = [(0.0, "#F8B4AA"), (0.25, "#E35244"), (0.7, "#BC261B"), (1.0, "#8F1810")] if hover else \
                    [(0.0, "#E6A095"), (0.25, "#C84034"), (0.7, "#A02218"), (1.0, "#7A130C")]
            outline = "#F4CFC9"
            fg = "#FFFFFF"
        else:
            stops = [(0.0, "#FFFFFF"), (0.5, "#EAF3FC"), (1.0, "#D7E7F7")] if hover else \
                    [(0.0, "#F8FBFF"), (0.5, "#E3EFFA"), (1.0, "#CCDFF2")]
            outline = "#7FA9D4"
            fg = "#103B66"
        grad_round(c, x0, y0, x1, y1, 6, stops, outline=outline, ow=2)
        c.create_text((x0 + x1) // 2, (y0 + y1) // 2, text=text, fill=fg, font=F(10, True))

    def _draw_upgrade_page(self):
        c = self._upgrade_c
        if c is None:
            return
        c.delete("all")
        W, H = self.W, self.H
        page = self._upgrade_page[0]
        bg = [(0.0, "#081B33"), (0.45, "#123E70"), (1.0, "#0A2242")]
        for y in range(H):
            c.create_line(0, y, W, y, fill=grad_color(bg, y / float(max(1, H - 1))))
        for k in range(4):
            c.create_line(0, 20 + k * 14, W, 20 + k * 14, fill="#2F6FB5", stipple="gray25")
        draw_win7_logo(c, W - 96, H - 80, 110, glow=True)
        cw = min(680, W - 60)
        ch = min(540, H - 36)
        x0 = (W - cw) // 2
        y0 = (H - ch) // 2
        grad_round(c, x0 + 8, y0 + 10, x0 + cw + 8, y0 + ch + 10, 12, [(0.0, "#04101F"), (1.0, "#04101F")], outline=None)
        grad_round(c, x0, y0, x0 + cw, y0 + ch, 12, [(0.0, "#FFFFFF"), (0.55, "#F4F9FF"), (1.0, "#E1EEFA")], outline="#7FB3E8", ow=2)
        hh = 78
        grad_round(c, x0, y0, x0 + cw, y0 + hh, 12, [(0.0, "#3F8FDB"), (0.45, "#1F60AA"), (1.0, "#113B70")], outline="#2A6FB5")
        c.create_rectangle(x0 + 1, y0 + hh - 14, x0 + cw - 1, y0 + hh - 1, fill="#113B70", outline="")
        c.create_oval(x0 + 22, y0 + 14, x0 + 72, y0 + 64, fill="#FFFFFF", outline="#CFE8FF", width=2)
        draw_win7_logo(c, x0 + 47, y0 + 39, 28)
        if page == "confirm":
            c.create_text(x0 + 86, y0 + 30, text="全新安装 Windows 7（不保留数据）", anchor="w", fill="#FFFFFF", font=(UI_FONT, 15, "bold"))
            c.create_text(x0 + 86, y0 + 54, text="请确认：此操作会清空数据，且不可恢复", anchor="w", fill="#FFD7CF", font=F(9))
        else:
            c.create_text(x0 + 86, y0 + 30, text="Windows 7 信息", anchor="w", fill="#FFFFFF", font=(UI_FONT, 16, "bold"))
            c.create_text(x0 + 86, y0 + 54, text="可升级到 Windows 7，也可暂不升级继续使用 Windows 7", anchor="w", fill="#CFE6FF", font=F(9))
        free = self._free_mb()
        need = self.WIN7_MIN_MB
        bx = x0 + 34
        by = y0 + hh + 20
        hits = []
        if page == "confirm":
            c.create_text(bx, by + 8, text="即将清空以下数据：", anchor="w", fill="#B01818", font=F(11, True))
            lines = [
                "· 桌面上的文件以及 我的文档 / 图片 / 音乐 中的全部内容",
                "· 已下载的文件（C:\\下载）、回收站和所有存档记录",
                "· 壁纸、音量、扫雷/纸牌成绩等个人设置",
                "· 原有 Windows 7 系统文件（将替换为 Windows 7）",
            ]
            yy = by + 40
            for t in lines:
                c.create_text(bx + 4, yy, text=t, anchor="w", fill="#22364D", font=F(10))
                yy += 28
            c.create_rectangle(bx, yy + 8, x0 + cw - 34, yy + 74, fill="#FFF4F1", outline="#E0A69D")
            c.create_text(bx + 14, yy + 28, text="保留数据请返回选择“升级并保留数据”。", anchor="w", fill="#7A2A20", font=F(9, True))
            c.create_text(bx + 14, yy + 52, text="Windows 7 至少需要 9 GB 可用空间；当前可用：%d MB" % free,
                          anchor="w", fill="#B01818" if free < need else "#245C2A", font=F(9))
            bw2 = (cw - 96) // 2
            r_by = y0 + ch - 74
            r_no = (x0 + 34, r_by, x0 + 34 + bw2, r_by + 44)
            r_yes = (x0 + 62 + bw2, r_by, x0 + 62 + bw2 * 2, r_by + 44)
            hits.append((r_no[0], r_no[1], r_no[2], r_no[3], "confirm_no"))
            hits.append((r_yes[0], r_yes[1], r_yes[2], r_yes[3], "confirm_yes"))
            hov = self._upgrade_hover[0]
            self._upg_draw_button(r_no[0], r_no[1], r_no[2], r_no[3], "取消，返回", hov == "confirm_no", "normal")
            self._upg_draw_button(r_yes[0], r_yes[1], r_yes[2], r_yes[3], "确定，清空并安装", hov == "confirm_yes", "danger")
        else:
            c.create_text(bx, by + 10, text="检测到你的电脑可以升级到 Windows 7 Ultimate（Build 7601）。", anchor="w", fill="#0E2C50", font=F(11, True))
            if free < need:
                c.create_text(bx, by + 40, text="磁盘空间不足：Windows 7 至少需要 9 GB 可用空间，当前仅 %d MB。" % free, anchor="w", fill="#B01818", font=F(9, True))
            else:
                c.create_text(bx, by + 40, text="Windows 7 至少需要 9 GB 可用空间；当前可用：%d MB（满足要求）。" % free, anchor="w", fill="#245C2A", font=F(9))
            opts = [
                ("升级并保留数据（推荐）", "保留桌面文件、文档、图片、音乐、下载文件和现有设置，直接升级到 Windows 7。", "#1B5CA8"),
                ("全新安装（不保留数据）", "清空桌面文件、文档、下载、回收站、存档和设置，安装全新的 Windows 7。", "#7A2A20"),
                ("暂不升级（安装 XP 小更新）", "继续使用 Windows 7 并接收 XP 小更新，之后可随时通过“升级到 Windows 7”图标升级。", "#224D2A"),
            ]
            yy = by + 70
            for t, d, col in opts:
                c.create_text(bx + 4, yy + 8, text="· " + t, anchor="w", fill=col, font=F(10, True))
                c.create_text(bx + 18, yy + 30, text=d, anchor="w", fill="#33475E", font=F(8))
                yy += 58
            r_by = y0 + ch - 152
            full_w = cw - 68
            r_ret = (x0 + 34, r_by, x0 + 34 + full_w, r_by + 44)
            half = (full_w - 14) // 2
            r_clean = (x0 + 34, r_by + 52, x0 + 34 + half, r_by + 96)
            r_dec = (x0 + 48 + half, r_by + 52, x0 + 34 + full_w, r_by + 96)
            # shrink text rows so buttons stay inside card when ch is small
            hits += [(r_ret[0], r_ret[1], r_ret[2], r_ret[3], "retain"),
                     (r_clean[0], r_clean[1], r_clean[2], r_clean[3], "clean"),
                     (r_dec[0], r_dec[1], r_dec[2], r_dec[3], "decline")]
            hov = self._upgrade_hover[0]
            self._upg_draw_button(r_ret[0], r_ret[1], r_ret[2], r_ret[3], "升级并保留数据（推荐）", hov == "retain", "primary")
            self._upg_draw_button(r_clean[0], r_clean[1], r_clean[2], r_clean[3], "全新安装（不保留数据）", hov == "clean", "normal")
            self._upg_draw_button(r_dec[0], r_dec[1], r_dec[2], r_dec[3], "暂不升级，安装 XP 小更新", hov == "decline", "normal")
            c.create_text(x0 + cw // 2, y0 + ch - 12, text="Windows 7 最低可用空间要求：9 GB", anchor="center", fill="#6A7F95", font=F(8))
        self._upgrade_hits = hits
        c.create_rectangle(0, 0, W - 1, H - 1, outline="#0A203C")

    def _upg_find(self, x, y):
        for x0, y0, x1, y1, hid in self._upgrade_hits:
            if x0 <= x <= x1 and y0 <= y <= y1:
                return hid
        return None

    def _upg_motion(self, e):
        hid = self._upg_find(e.x, e.y)
        if hid != self._upgrade_hover[0]:
            self._upgrade_hover[0] = hid
            self._draw_upgrade_page()

    def _upg_click(self, e):
        hid = self._upg_find(e.x, e.y)
        if not hid:
            return
        page = self._upgrade_page[0]
        if hid == "retain":
            self.start_win7_upgrade(True)
        elif hid == "clean":
            self._upgrade_page[0] = "confirm"
            self._upgrade_hover[0] = None
            self._draw_upgrade_page()
        elif hid == "decline":
            self.decline_win7()
        elif hid == "confirm_no":
            self._upgrade_page[0] = "main"
            self._upgrade_hover[0] = None
            self._draw_upgrade_page()
        elif hid == "confirm_yes":
            self.start_win7_upgrade(False)

    def show_upgrade_assistant(self, force=False):
        if self.win7:
            self.show_win7_assistant_info()
            return
        self._destroy_upgrade_overlay()
        self.close_all_menus()
        self.hide_popup()
        if getattr(self.start, "visible", False):
            self.start.hide()
        c = tk.Canvas(self.root, width=self.W, height=self.H, highlightthickness=0, bd=0, bg="#0B2444")
        c.place(x=0, y=0, width=self.W, height=self.H)
        c._is_upgrade = True
        top_widget(c)
        self._upgrade_c = c
        self._upgrade_page = ["main"]
        self._upgrade_hits = []
        self._upgrade_hover = [None]
        c.bind("<Motion>", self._upg_motion)
        c.bind("<Button-1>", self._upg_click)
        self._draw_upgrade_page()

    def decline_win7(self):
        self._destroy_upgrade_overlay()
        self.save["win7_declined"] = True
        first = not self.save.get("xp_small")
        self.save["xp_small"] = "2026-12"
        self.persist(force=True)
        self.desktop.reload_icons()
        if first:
            self.msgbox("Windows 7 小更新",
                        "你选择了暂不升级，继续使用 Windows 7。\n\n已自动安装 Windows 7 小更新（2026-12）：\n"
                        "· 新增壁纸「晨曦（XP 小更新）」，可在 显示属性 中选用\n"
                        "· 系统属性新增 XP 小更新状态显示\n"
                        "· 桌面与开始菜单保留“升级到 Windows 7”入口，可随时升级\n\n"
                        "升级 Windows 7 至少需要 9 GB 可用空间，升级时可选保留或不保留数据。",
                        "info")
        else:
            self.msgbox("Windows 7 小更新",
                        "已暂不升级，继续使用 Windows 7。\nXP 小更新（2026-12）已是最新。\n"
                        "可随时通过桌面“升级到 Windows 7”图标重新打开升级助手。", "info")

    def start_win7_upgrade(self, retain=True):
        free = self._free_mb()
        if free < self.WIN7_MIN_MB:
            self.msgbox("磁盘空间不足",
                        "安装 Windows 7 至少需要 9 GB 可用空间。\n当前存储位置可用空间：%d MB。\n"
                        "请清理磁盘空间后再试，你的数据未被改动。" % free, "error")
            return
        self._destroy_upgrade_overlay()
        self._begin_win7_install(bool(retain))

    def _begin_win7_install(self, retain):
        self.close_all_menus()
        self.hide_popup()
        if getattr(self.start, "visible", False):
            self.start.hide()
        if self._win7_install_c is not None:
            return
        try:
            self.mgr.close_all()
        except Exception:
            pass
        if not retain:
            try:
                sp = save_path()
                if os.path.isfile(sp):
                    os.remove(sp)
            except Exception:
                pass
            try:
                sim = os.path.join(winxp_data_dir(), "Win7_Sim")
                if os.path.isdir(sim):
                    shutil.rmtree(sim, ignore_errors=True)
            except Exception:
                pass
            self.recycle_bin = []
            self.dl_files = []
            self.ms_best = {}
            self.sol_wins = 0
            self.volume = 62
            self.wheels_prompted = False
            try:
                self._init_fs()
            except Exception:
                pass
        self.win7 = True
        self.save["os_version"] = "win7"
        self.save["win7_keep"] = bool(retain)
        self.save["win7_size_mb"] = self.WIN7_MIN_MB
        self.save["win7_declined"] = False
        W, H = self.W, self.H
        c = tk.Canvas(self.root, width=W, height=H, highlightthickness=0, bd=0, bg="#0B1E38")
        c.place(x=0, y=0, width=W, height=H)
        c._is_win7_install = True
        top_widget(c)
        self._win7_install_c = c
        t0 = [time.time()]
        dur = 2.2
        phases = [
            (0.00, "正在收集信息"),
            (0.08, "正在复制 Windows 文件（至少 9 GB）"),
            (0.38, "正在展开 Windows 文件"),
            (0.64, "正在安装功能"),
            (0.84, "正在配置更新"),
            (0.96, "正在完成安装"),
        ]

        def tick():
            if self._win7_install_c is not c:
                return
            el = time.time() - t0[0]
            frac = min(1.0, el / dur)
            c.delete("all")
            bg = [(0.0, "#061426"), (0.5, "#0F3560"), (1.0, "#071A33")]
            for y in range(H):
                c.create_line(0, y, W, y, fill=grad_color(bg, y / float(max(1, H - 1))))
            draw_win7_logo(c, W // 2, int(H * 0.32), 76, glow=True)
            c.create_text(W // 2, int(H * 0.47), text="正在安装 Windows 7", fill="#FFFFFF", font=("DejaVu Sans", 20))
            mode = "升级（保留数据）" if retain else "全新安装（不保留数据）"
            c.create_text(W // 2, int(H * 0.47) + 30, text=mode, fill="#A9CBEA", font=F(9))
            ph = phases[0][1]
            for th, name in phases:
                if frac >= th:
                    ph = name
            c.create_text(W // 2, int(H * 0.56), text=ph, fill="#E6F2FF", font=F(10))
            bw = int(min(540, W * 0.55))
            bx = W // 2 - bw // 2
            by = int(H * 0.62)
            grad_round(c, bx, by, bx + bw, by + 22, 8, [(0.0, "#0B2038"), (1.0, "#163C64")], outline="#5C9AD6")
            fw = max(8, int((bw - 6) * frac))
            grad_round(c, bx + 3, by + 3, bx + 3 + fw, by + 19, 6, [(0.0, "#7FC4FF"), (0.5, "#2F86DC"), (1.0, "#1A5FB0")], outline=None)
            c.create_text(W // 2, by + 40, text="%d%%" % int(frac * 100), fill="#FFFFFF", font=F(10, True))
            c.create_text(W // 2, H - 54, text="请不要关闭计算机，安装期间数据正在写入 Win7存储点位", fill="#8FA9C4", font=F(8))
            c.create_text(W // 2, H - 34, text="Windows 7 最低空间要求 9 GB", fill="#5C7A99", font=F(8))
            if frac >= 1.0:
                try:
                    c.destroy()
                except Exception:
                    pass
                self._win7_install_c = None
                self._apply_win7_ui()
                self.show_boot(then=lambda: self._win7_install_done(retain), dur=2100, style="win7")
                return
            self.root.after(60, tick)

        tick()

    def _apply_win7_ui(self):
        global WIN7_ICON_MODE
        self.win7 = True
        WIN7_ICON_MODE[0] = True
        try:
            self.root.title("Windows 7 V%s" % VERSION)
        except Exception:
            pass
        try:
            self.taskbar.c.destroy()
        except Exception:
            pass
        self.taskbar = Taskbar(self)
        try:
            if getattr(self.start, "visible", False):
                self.start.hide()
            elif getattr(self.start, "c", None) is not None:
                try:
                    self.start.c.destroy()
                except Exception:
                    pass
        except Exception:
            pass
        self.start = Win7StartMenu(self)
        self.desktop.wallpaper = "win7"
        self.desktop.selected = None
        self.desktop.draw_wallpaper()
        self.desktop.reload_icons()
        for w in list(self.mgr.wins):
            try:
                w._draw_frame()
            except Exception:
                pass
        try:
            self.raise_chrome()
        except Exception:
            pass
        self.persist(force=True)

    def _win7_install_done(self, retain):
        if retain:
            msg = ("Windows 7 安装完成！\n\n已保留原有数据：桌面文件、我的文档、图片、音乐、下载文件和设置均已保留。\n"
                   "系统最低占用空间：9 GB（已满足）。\n壁纸已切换为 Windows 7，可在显示属性中更换。")
        else:
            msg = ("Windows 7 安装完成！\n\n已按你的选择执行全新安装：原桌面文件、文档、图片、音乐、下载、回收站、存档和设置已清空，无法恢复。\n"
                   "系统最低占用空间：9 GB（已满足）。")
        self.msgbox("Windows 7 安装完成", msg, "info")

    # ---- boot splash
    def show_boot(self, then=None, dur=2400, style=None, loading=False):
        W, H = self.W, self.H
        style = style or ("win7" if self.win7 else "xp")
        c = tk.Canvas(self.root, width=W, height=H, highlightthickness=0, bd=0, bg="#000000")
        c.place(x=0, y=0, width=W, height=H)
        top_widget(c)
        if loading:
            dur = None
        self._boot = dict(c=c, t0=time.time(), dur=dur, then=then, style=style, loading=bool(loading))
        cx, cy = W // 2, H // 2
        if style == "win7":
            c.create_rectangle(0, 0, W, H, fill="#000000", outline="")
            fs = int(round(min(190, max(120, H * 0.22))))
            fcy = int(H * 0.45)
            rings = []
            for k in range(18):
                t = k / 17.0
                rr = fs * (1.42 - 0.88 * t)
                col = lerp("#02050A", "#123E72", t * 0.9)
                rings.append((c.create_oval(cx - rr, fcy - rr * 0.72, cx + rr, fcy + rr * 0.72,
                                            fill=col, outline=""), t, rr))
            c.create_text(cx, int(H * 0.30), text="正在启动 Windows", fill="#F4F9FF", font=("DejaVu Sans", 25))
            c.create_oval(cx - fs * 0.58, fcy - fs * 0.42, cx + fs * 0.58, fcy + fs * 0.42,
                          fill="#0E355F", outline="")
            draw_win7_flag(c, cx, fcy, fs, tags=("bootflag",))
            sparks = []
            for k in range(10):
                ang = k * math.pi / 5.0
                rr = fs * (0.56 + 0.035 * (k % 3))
                sx, sy = cx + rr * math.cos(ang), fcy + rr * 0.62 * math.sin(ang)
                sid = c.create_oval(sx - 2, sy - 2, sx + 2, sy + 2, fill="#D6EEFF", outline="")
                sparks.append((sid, ang, rr, k))
            dots = [c.create_oval(cx - 28 + i * 24, int(H * 0.655) - 4, cx - 20 + i * 24, int(H * 0.655) + 4,
                                  fill="#3A83D6", outline="") for i in range(3)]
            if loading:
                py = H - 98
                c.create_rectangle(cx - 150, py, cx + 150, py + 4, fill="#1A2B3D", outline="")
                fill_id = c.create_rectangle(cx - 150, py, cx - 150, py + 4, fill="#4CA3FF", outline="")
                status_id = c.create_text(cx, py - 16, text="正在启动...", fill="#9FC4E8", font=F(9))
                self._boot["prog_fill"] = fill_id
                self._boot["prog_text"] = status_id
                self._boot["prog_x"] = (cx - 150, cx + 150)
                self._boot["prog_y"] = (py, py + 4)
            c.create_text(cx, H - 62, text="版权所有 © 2009 Microsoft Corporation", fill="#7F98B5", font=F(9))
            c.create_text(cx, H - 40, text="Windows 7 Ultimate · 独立云端版 V%s · Python · tkinter" % VERSION, fill="#4F6B8A", font=F(8))

            def tick7():
                if self._boot is None or self._boot.get("c") is not c:
                    return
                el = time.time() - self._boot["t0"]
                pulse = 0.5 + 0.5 * math.sin(el * 4.2)
                for i, (gid, t, rr) in enumerate(rings):
                    try:
                        col = lerp("#02050A", "#123E72", t * (0.72 + 0.28 * pulse))
                        c.itemconfigure(gid, fill=col)
                    except Exception:
                        pass
                for sid, ang, rr, k in sparks:
                    aa = ang + el * 0.55 * (1 if k % 2 == 0 else -1)
                    sx, sy = cx + rr * math.cos(aa), fcy + rr * 0.62 * math.sin(aa)
                    c.coords(sid, sx - 2, sy - 2, sx + 2, sy + 2)
                for i, did in enumerate(dots):
                    c.itemconfigure(did, fill="#C8E9FF" if int(el * 4) % 3 == i else "#2E6DB5")
                if self._boot["dur"] is not None and el * 1000 >= self._boot["dur"]:
                    then_fn = self._boot.get("then")
                    self.cancel_boot()
                    try:
                        self.bring_self_to_front()
                    except Exception:
                        pass
                    if then_fn:
                        then_fn()
                    return
                self.root.after(50, tick7)

            tick7()
            return c
        lw = int(min(620, max(320, W * 0.58)))
        lh = int(round(lw * 349.0 / 571.0))
        lg = asset_photo(c, "img/boot_logo.jpg", lw, lh)
        if lg is not None:
            c.create_image(cx, cy - 24, image=lg)
        else:
            draw_flag(c, cx - 132, cy - 112, 54)
            c.create_text(cx - 64, cy - 98, text="Microsoft®", anchor="w", fill="#DADADA", font=("DejaVu Sans", 11))
            c.create_text(cx - 66, cy - 70, text="Windows", anchor="w", fill="#FFFFFF", font=("DejaVu Sans", 32, "bold italic"))
            c.create_text(cx - 62, cy - 32, text="xp", anchor="w", fill="#F28C1E", font=("DejaVu Sans", 15, "bold italic"))
            c.create_text(cx - 124, cy + 2, text="Professional", anchor="w", fill="#C8C8C8", font=("DejaVu Sans", 11))
        bw, bh = 150, 12
        bx, by = cx - bw // 2, H - 100
        c.create_rectangle(bx, by, bx + bw, by + bh, outline="#8A8A8A", fill="#0A0A0A")
        blocks = [c.create_rectangle(bx + 2, by + 2, bx + 13, by + bh - 2, fill="#2E70D8", outline="") for _ in range(3)]
        c.create_text(cx, H - 64, text="版权所有 © Microsoft Corporation", fill="#9A9A9A", font=F(9))
        c.create_text(cx, H - 42, text="Python · tkinter 复刻版", fill="#6E6E6E", font=F(8))

        def tick():
            if self._boot is None or self._boot.get("c") is not c:
                return
            el = time.time() - self._boot["t0"]
            pos = (el * 0.14) % 1.0
            for i, bid in enumerate(blocks):
                x0 = bx + 2 + ((pos + i * 0.13) % 1.0) * (bw - 18)
                c.coords(bid, x0, by + 2, x0 + 11, by + bh - 2)
            if self._boot["dur"] is not None and el * 1000 >= self._boot["dur"]:
                then_fn = self._boot.get("then")
                self.cancel_boot()
                try:
                    self.bring_self_to_front()
                except Exception:
                    pass
                if then_fn:
                    then_fn()
                return
            self.root.after(40, tick)

        tick()
        return c

    def boot_progress(self, text=None, frac=None):
        if self._boot is None:
            return
        try:
            c = self._boot["c"]
            if text is not None and self._boot.get("prog_text") is not None:
                c.itemconfigure(self._boot["prog_text"], text=text)
            if frac is not None and self._boot.get("prog_fill") is not None:
                x0, x1 = self._boot["prog_x"]
                y0, y1 = self._boot["prog_y"]
                frac = max(0.0, min(1.0, float(frac)))
                c.coords(self._boot["prog_fill"], x0, y0, x0 + (x1 - x0) * frac, y1)
            top_widget(c)
        except Exception:
            pass

    def cancel_boot(self):
        if self._boot is not None:
            try:
                self._boot["c"].destroy()
            except Exception:
                pass
            self._boot = None

    def quit_app(self):
        try:
            if getattr(self, "_run_flag", "") and os.path.isfile(self._run_flag):
                os.remove(self._run_flag)
        except Exception:
            pass
        try:
            self.auto_shutdown_backup()
        except Exception:
            pass
        try:
            if getattr(self, "_diag_ready", False):
                win7_log("正常退出，运行 %.1f 秒" % (time.time() - getattr(self, "_start_ts", time.time())))
        except Exception:
            pass
        try:
            self.persist(force=True)
            if self._autosave_id:
                self.root.after_cancel(self._autosave_id)
        except Exception:
            pass
        self.running = False
        try:
            if getattr(self.taskbar, "_tick_id", None):
                self.root.after_cancel(self.taskbar._tick_id)
        except Exception:
            pass
        try:
            self.root.destroy()
        except Exception:
            pass


# ---------------------------------------------------------------- scripted screenshots
def grab_screen(path):
    try:
        r = subprocess.run(["import", "-window", "root", path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if r.returncode == 0 and os.path.exists(path):
            return True
    except Exception:
        pass
    try:
        from PIL import ImageGrab
        img = ImageGrab.grab()
        img.save(path)
        return True
    except Exception:
        pass
    return False


def _walk(w):
    out = [w]
    try:
        for ch in w.winfo_children():
            out.extend(_walk(ch))
    except Exception:
        pass
    return out


def find_button(win, text):
    for w in _walk(win.content):
        if isinstance(w, XPButton) and w.text == text and not w.disabled:
            return w
    return None


def find_canvas(widget, bg=None, reqw=None, reqh=None):
    for w in _walk(widget):
        if isinstance(w, tk.Canvas) and not isinstance(w, ToolBtn):
            if bg is not None and str(w["bg"]).lower() != bg.lower():
                continue
            if reqw is not None and w.winfo_reqwidth() != reqw:
                continue
            if reqh is not None and w.winfo_reqheight() != reqh:
                continue
            return w
    return None


def run_shots(app, outdir):
    os.makedirs(outdir, exist_ok=True)
    root = app.root

    def pump(ms=140):
        end = time.time() + ms / 1000.0
        while time.time() < end:
            root.update()
            time.sleep(0.012)

    def snap(name):
        pump(180)
        p = os.path.join(outdir, name + ".png")
        ok = grab_screen(p)
        print("[shot] %s %s" % (name, "ok" if ok else "FAILED"))

    try:
        # 01 boot splash
        app.show_boot(None, dur=60000)
        pump(350)
        snap("01_boot")
        app.cancel_boot()
        pump(250)
        snap("02_desktop")

        # 03 start menu + all programs submenu
        app.toggle_start()
        pump(160)
        ap_item = None
        for x0, y0, x1, y1, it in app.start.hits:
            if it.get("kind") == "allprog":
                ap_item = it
        if ap_item is not None:
            app.start._open_sub(ap_item)
        pump(220)
        snap("03_startmenu")
        app.start.hide()
        app.close_all_menus()
        pump(100)

        # 04 notepad
        w = app.open_app("notepad", text="欢迎使用 Windows 7（Python 复刻版）\n\n这是一个用纯 tkinter、纯标准库实现的桌面环境。\n· 双击桌面图标打开程序\n· 右键桌面可以新建文本文档、更换壁纸\n· 开始菜单 → 关闭计算机 可以关机 / 重启\n\n快捷键：Ctrl+Esc 开始菜单，Ctrl+S 保存，F5 插入时间。\n")
        pump(160)
        snap("04_notepad")
        w.close()
        pump(80)

        # 05 calculator
        w = app.open_app("calc")
        pump(140)
        for lab in ("1", "2", "*", "3", "4", "="):
            b = find_button(w, lab)
            if b is not None:
                b.command()
            pump(30)
        snap("05_calc")
        w.close()
        pump(80)

        # 06 minesweeper
        w = app.open_app("minesweeper")
        pump(160)
        board = find_canvas(w.content, bg="#C0c0c0")
        if board is not None:
            for (cx, cy) in [(98, 140), (98, 120), (118, 140), (78, 140), (98, 160), (118, 120)]:
                board.event_generate("<Button-1>", x=cx, y=cy)
                pump(60)
            for (cx, cy) in [(28, 58), (60, 60)]:
                board.event_generate("<Button-3>", x=cx, y=cy)
                pump(40)
        pump(1150)
        snap("06_minesweeper")
        w.close()
        pump(80)

        # 07 paint
        w = app.open_app("paint")
        pump(180)
        cv = find_canvas(w.content, bg="#ffffff", reqw=620)
        pal = find_canvas(w.content, reqh=46)

        def stroke(pts):
            if cv is None:
                return
            cv.event_generate("<Button-1>", x=pts[0][0], y=pts[0][1])
            for px, py in pts[1:]:
                cv.event_generate("<B1-Motion>", x=px, y=py)
                pump(8)
            cv.event_generate("<ButtonRelease-1>", x=pts[-1][0], y=pts[-1][1])
            pump(30)

        if pal is not None:
            pal.event_generate("<Button-1>", x=8 + 2 * 18 + 8, y=5 + 18 + 8)
        stroke([(60 + i * 14, 210 + int(40 * math.sin(i * 0.45))) for i in range(24)])
        for c in _walk(w.content):
            if isinstance(c, ToolBtn) and c.tool == "brush":
                c.cb("brush")
        b3 = find_button(w, "3")
        if b3 is not None:
            b3.command()
        if pal is not None:
            pal.event_generate("<Button-1>", x=8 + 6 * 18 + 8, y=5 + 8)
        stroke([(80 + i * 12, 130 + int(18 * math.cos(i * 0.5))) for i in range(16)])
        for c in _walk(w.content):
            if isinstance(c, ToolBtn) and c.tool == "ellipse":
                c.cb("ellipse")
        if pal is not None:
            pal.event_generate("<Button-1>", x=8 + 3 * 18 + 8, y=5 + 8)
        stroke([(360, 60), (400, 90), (440, 120), (470, 150)])
        pump(200)
        snap("07_paint")
        w.close()
        pump(80)

        # 08 my computer
        w = app.open_app("mycomputer")
        pump(220)
        snap("08_mycomputer")
        w.close()
        pump(80)

        # 09 internet explorer
        w = app.open_app("ie")
        pump(220)
        snap("09_ie")
        w.close()
        pump(80)

        # 10 command prompt
        w = app.open_app("cmd")
        pump(160)
        t = None
        for c in _walk(w.content):
            if isinstance(c, tk.Text):
                t = c
                break
        if t is not None:
            for cmdline in ("ver", "dir", "ipconfig"):
                t.insert("end", cmdline)
                t.event_generate("<Return>")
                pump(60)
        snap("10_cmd")
        w.close()
        pump(80)

        # 11 media player
        w = app.open_app("wmp")
        pump(160)
        if hasattr(w, "wmp_toggle"):
            w.wmp_toggle()
        pump(900)
        snap("11_wmp")
        w.close()
        pump(80)

        # 12 system properties
        w = app.open_app("sysprops")
        pump(220)
        snap("12_sysprops")
        w.close()
        pump(80)

        # 13 solitaire
        w = app.open_app("solitaire")
        pump(220)
        snap("13_solitaire")
        w.close()
        pump(80)

        # 14 display properties
        w = app.open_app("display")
        pump(220)
        snap("14_display")
        w.close()
        pump(80)

        # 15 shutdown dialog
        app.show_shutdown_dialog()
        pump(260)
        snap("15_shutdown")
        app.cancel_shutdown()
        pump(100)

        # 16 file dialog
        app.open_app("notepad")
        pump(120)
        file_dialog(app, "打开", init_dir=app.doc_dir(), on_ok=lambda p: None, mode="open")
        pump(260)
        snap("16_filedialog")
        app.close_all_menus()
        for x in list(app.mgr.wins):
            if x.alive:
                x.close()
        pump(100)

        # 17 multi windows
        app.open_app("mycomputer")
        pump(120)
        app.open_app("minesweeper")
        pump(80)
        app.open_app("calc")
        pump(80)
        app.open_app("notepad", text="多窗口演示：\n记事本、计算器、扫雷、我的电脑同时运行。\n")
        pump(320)
        snap("17_multi")
        print("[shot] done")
    except Exception:
        import traceback
        traceback.print_exc()
    try:
        app.quit_app()
    except Exception:
        pass


def win7_hide_host_console():
    if not sys.platform.startswith("win"):
        return
    try:
        import ctypes
        hwnd = ctypes.windll.kernel32.GetConsoleWindow()
        if hwnd:
            ctypes.windll.user32.ShowWindow(hwnd, 0)
    except Exception:
        pass


_WIN7_CORE_FILES = ("win7.py", "README.md", "使用说明.txt", "broadcast.txt", "update.json")


def win7_file_sha256(path):
    import hashlib
    h = hashlib.sha256()
    try:
        with open(path, "rb") as fh:
            for blk in iter(lambda: fh.read(1024 * 1024), b""):
                h.update(blk)
        return h.hexdigest()
    except Exception:
        return ""


def win7_integrity_path():
    return os.path.join(winxp_data_dir(), "系统完整性.json")


def win7_integrity_compute():
    out = {}
    base = winxp_app_dir()
    for fn in _WIN7_CORE_FILES:
        fp = os.path.join(base, fn)
        if os.path.isfile(fp):
            out[fn] = win7_file_sha256(fp)
    return out


def win7_image_files():
    out = []
    base = os.path.join(winxp_app_dir(), "assets")
    if not os.path.isdir(base):
        return out
    ext = (".png", ".jpg", ".jpeg", ".gif", ".bmp", ".ico", ".webp")
    for r, ds, fs in os.walk(base):
        ds[:] = [x for x in ds if x not in ("__pycache__", "sounds_extra", "sounds")]
        for fn in fs:
            if fn.lower().endswith(ext):
                out.append(os.path.join(r, fn))
    out.sort()
    return out


def win7_integrity_compute_images():
    out = {}
    base = os.path.join(winxp_app_dir(), "assets")
    for fp in win7_image_files():
        try:
            rel = os.path.relpath(fp, base).replace(os.sep, "/")
            out[rel] = win7_file_sha256(fp)
        except Exception:
            pass
    return out


def win7_integrity_write():
    try:
        rec = dict(version=VERSION, updated=time.strftime("%Y-%m-%d %H:%M:%S"), files=win7_integrity_compute(),
                   images=win7_integrity_compute_images())
        tmp = win7_integrity_path() + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(rec, fh, ensure_ascii=False, indent=1)
        os.replace(tmp, win7_integrity_path())
        return rec
    except Exception:
        return None


def _win7_restore_system_from_backup(bpath, appdir):
    import zipfile
    ok = False
    try:
        with zipfile.ZipFile(bpath, "r") as z:
            for info in z.infolist():
                nm = info.filename.replace("\\", "/")
                if nm.startswith("win7_images/assets/"):
                    rel = nm[len("win7_images/assets/"):]
                    if ".." in rel.split("/") or not rel.lower().endswith((".png", ".jpg", ".jpeg", ".gif", ".bmp", ".ico", ".webp")):
                        continue
                    dst = os.path.join(appdir, "assets", *rel.split("/"))
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    with open(dst, "wb") as fh:
                        fh.write(z.read(info))
                    continue
                if not nm.startswith("win7_system/"):
                    continue
                fn = nm.split("/", 1)[1]
                if fn not in _WIN7_CORE_FILES:
                    continue
                data = z.read(info)
                if fn == "win7.py":
                    compile(data.decode("utf-8", errors="replace"), "win7.py", "exec")
                with open(os.path.join(appdir, fn), "wb") as fh:
                    fh.write(data)
                ok = True
    except Exception:
        ok = False
    return ok


def _win7_fetch_first(urls, timeout=5.0):
    import threading as _th
    import queue as _q
    res = _q.Queue()

    def _one(u):
        try:
            req = urllib.request.Request(u, headers={"User-Agent": "curl/8.0", "Accept": "*/*"})
            with urllib.request.urlopen(req, timeout=max(2.0, timeout - 0.5)) as r:
                res.put((u, r.read()))
        except Exception:
            pass
    for u in urls:
        try:
            _th.Thread(target=_one, args=(u,), daemon=True).start()
        except Exception:
            pass
    try:
        return res.get(timeout=timeout)
    except Exception:
        return None, None


def win7_cloud_sync():
    import hashlib
    res = dict(checked=False, changed=[], failed=[], version="", msg="", reexec=False)
    try:
        _tag_cur = "v" + str(VERSION)
        base_urls = [
            "https://cdn.jsdelivr.net/gh/aohu20/win7@%s/system_files.json" % _tag_cur,
            "https://raw.githubusercontent.com/aohu20/win7/%s/system_files.json" % _tag_cur,
            "https://ghfast.top/https://raw.githubusercontent.com/aohu20/win7/%s/system_files.json" % _tag_cur,
        ]
        _u, raw = _win7_fetch_first(base_urls, 5.0)
        if not raw:
            return res
        man = json.loads(raw.decode("utf-8", "replace"))
        files = man.get("files") if isinstance(man, dict) else None
        if not isinstance(files, dict):
            return res
        ver = str(man.get("version") or "").strip()
        if ver != str(VERSION):
            return res
        res["checked"] = True
        res["version"] = ver
        appdir = winxp_app_dir()
        tag = "v" + str(VERSION)
        for fn in _WIN7_CORE_FILES:
            meta = files.get(fn)
            if not isinstance(meta, dict):
                continue
            want = str(meta.get("sha256") or "").lower()
            if not want:
                continue
            local = os.path.join(appdir, fn)
            have = win7_file_sha256(local) if os.path.isfile(local) else ""
            if have == want:
                continue
            rel = urllib.parse.quote(fn)
            cands = []
            if tag:
                cands += ["https://cdn.jsdelivr.net/gh/aohu20/win7@%s/%s" % (tag, rel),
                          "https://raw.githubusercontent.com/aohu20/win7/%s/%s" % (tag, rel),
                          "https://ghfast.top/https://raw.githubusercontent.com/aohu20/win7/%s/%s" % (tag, rel)]
            cands += ["https://raw.githubusercontent.com/aohu20/win7/main/%s" % rel,
                      "https://cdn.jsdelivr.net/gh/aohu20/win7@main/%s" % rel,
                      "https://ghfast.top/https://raw.githubusercontent.com/aohu20/win7/main/%s" % rel]
            _du, data = _win7_fetch_first(cands, 7.0)
            if not data:
                res["failed"].append(fn)
                continue
            import hashlib
            if hashlib.sha256(data).hexdigest().lower() != want:
                res["failed"].append(fn)
                continue
            if fn == "win7.py":
                try:
                    compile(data.decode("utf-8", errors="replace"), "win7.py", "exec")
                except Exception:
                    res["failed"].append(fn)
                    continue
            try:
                tmp = local + ".cloudtmp"
                with open(tmp, "wb") as fh:
                    fh.write(data)
                os.replace(tmp, local)
                res["changed"].append(fn)
            except Exception:
                res["failed"].append(fn)
        # ---- 云端图片校验：system_images.json（当前版本标签）
        img_changed = []
        try:
            _img_man_urls = [
                "https://cdn.jsdelivr.net/gh/aohu20/win7@%s/system_images.json" % tag,
                "https://raw.githubusercontent.com/aohu20/win7/%s/system_images.json" % tag,
                "https://ghfast.top/https://raw.githubusercontent.com/aohu20/win7/%s/system_images.json" % tag,
            ]
            _iu, _iraw = _win7_fetch_first(_img_man_urls, 5.0)
            if _iraw:
                _iman = json.loads(_iraw.decode("utf-8", "replace"))
                _ifiles = _iman.get("files") if isinstance(_iman, dict) else None
                if isinstance(_ifiles, dict) and str(_iman.get("version") or "") == str(VERSION):
                    _base = os.path.join(appdir, "assets")
                    _local_imgs = {}
                    for _fp in win7_image_files():
                        try:
                            _local_imgs[os.path.relpath(_fp, _base).replace(os.sep, "/")] = _fp
                        except Exception:
                            pass
                    _todo = []
                    for _rel, _m in _ifiles.items():
                        if not isinstance(_m, dict):
                            continue
                        _want = str(_m.get("sha256") or "").lower()
                        if not _want:
                            continue
                        _fp = os.path.join(_base, *_rel.split("/"))
                        if os.path.isfile(_fp) and win7_file_sha256(_fp) == _want:
                            continue
                        _todo.append((_rel, _fp, _want))
                    for _rel, _fp in _local_imgs.items():
                        if _rel not in _ifiles:
                            try:
                                os.remove(_fp)
                                img_changed.append(_rel + "（移除多余图片）")
                            except Exception:
                                pass
                    if _todo:
                        import concurrent.futures as _cf
                        def _fix_img(_item):
                            _rel, _fp, _want = _item
                            if any(q == ".." for q in _rel.split("/")) or os.path.isabs(_rel):
                                return None
                            _q = urllib.parse.quote(_rel)
                            _urls = ["https://cdn.jsdelivr.net/gh/aohu20/win7@%s/assets/%s" % (tag, _q),
                                     "https://raw.githubusercontent.com/aohu20/win7/%s/assets/%s" % (tag, _q),
                                     "https://ghfast.top/https://raw.githubusercontent.com/aohu20/win7/%s/assets/%s" % (tag, _q)]
                            _du, _data = _win7_fetch_first(_urls, 9.0)
                            if not _data:
                                return None
                            if hashlib.sha256(_data).hexdigest().lower() != _want:
                                return None
                            try:
                                os.makedirs(os.path.dirname(_fp), exist_ok=True)
                                _tmp = _fp + ".cloudtmp"
                                with open(_tmp, "wb") as _fh:
                                    _fh.write(_data)
                                os.replace(_tmp, _fp)
                                return _rel
                            except Exception:
                                return None
                        with _cf.ThreadPoolExecutor(max_workers=4) as _ex:
                            for _r in _ex.map(_fix_img, _todo):
                                if _r:
                                    img_changed.append(_r)
                                else:
                                    res["failed"].append("图片下载失败")
                    res["images_changed"] = img_changed
        except Exception:
            pass
        if res["changed"] or img_changed:
            _p1 = ("系统文件 %d 个（%s）" % (len(res["changed"]), "、".join(res["changed"]))) if res["changed"] else ""
            _p2 = ("图片 %d 张（%s%s）" % (len(img_changed), "、".join(img_changed[:6]), " 等" if len(img_changed) > 6 else "")) if img_changed else ""
            res["msg"] = "开机云端校验：本地与云端不一致，已从云端覆盖：%s%s" % (_p1, ("；" if _p1 and _p2 else "") + _p2)
            res["reexec"] = "win7.py" in res["changed"]
            try:
                with open(os.path.join(winxp_data_dir(), "云端覆盖提示.json"), "w", encoding="utf-8") as fh:
                    json.dump(dict(time=time.strftime("%Y-%m-%d %H:%M:%S"), changed=res["changed"], failed=res["failed"][:20],
                                   images_changed=(res.get("images_changed") or [])[:50], version=ver, msg=res["msg"]), fh, ensure_ascii=False)
            except Exception:
                pass
            try:
                win7_integrity_write()
            except Exception:
                pass
            try:
                win7_log(res["msg"])
            except Exception:
                pass
    except Exception:
        pass
    return res


def win7_tamper_check():
    res = dict(tampered=[], restored="", ok=True, reexec=False, msg="")
    try:
        man_p = win7_integrity_path()
        cur = win7_integrity_compute()
        if not cur:
            return res
        man = None
        if os.path.isfile(man_p):
            try:
                man = json.loads(open(man_p, "r", encoding="utf-8").read())
            except Exception:
                man = None
        if not isinstance(man, dict) or not isinstance(man.get("files"), dict):
            win7_integrity_write()
            return res
        old = man.get("files") or {}
        # 版本变化视为正常升级，重建基线；仅同版本文件哈希不一致视为篡改
        if str(man.get("version") or "") != str(VERSION):
            win7_integrity_write()
            return res
        changed = [fn for fn in old if fn in cur and old.get(fn) != cur.get(fn)]
        missing = [fn for fn in old if fn not in cur]
        img_old = man.get("images") if isinstance(man.get("images"), dict) else None
        img_cur = win7_integrity_compute_images()
        img_changed = []
        if img_old is not None:
            for k in img_old:
                if img_cur.get(k) != img_old.get(k):
                    img_changed.append("assets/" + k)
            for k in img_cur:
                if k not in img_old:
                    img_changed.append("assets/" + k)
        if not changed and not missing and not img_changed:
            return res
        res["tampered"] = changed + missing + img_changed
        res["ok"] = False
        appdir = winxp_app_dir()
        restored_from = ""
        # 优先使用最近一次“关机自动备份”
        try:
            cands = [b for b in backup_list() if "关机" in str(b.get("note") or "")] or backup_list()
        except Exception:
            cands = []
        for b in cands:
            if _win7_restore_system_from_backup(b.get("path"), appdir):
                restored_from = str(b.get("name") or b.get("path"))
                break
        if not restored_from:
            prev = os.path.join(appdir, "win7_prev.py")
            if os.path.isfile(prev):
                try:
                    compile(open(prev, "r", encoding="utf-8", errors="replace").read(), "win7_prev.py", "exec")
                    shutil.copy2(prev, os.path.join(appdir, "win7.py"))
                    restored_from = "win7_prev.py（上一版本）"
                except Exception:
                    pass
        res["restored"] = restored_from
        if restored_from:
            res["msg"] = "检测到系统文件被篡改：%s。\n已自动恢复到关机前备份：%s\n请重新启动模拟器。" % ("、".join(res["tampered"]), restored_from)
            win7_integrity_write()
            res["reexec"] = True
        else:
            res["msg"] = "检测到系统文件被篡改：%s。\n但没有找到可用的关机前备份或上一版本，无法自动恢复。" % "、".join(res["tampered"])
        try:
            with open(os.path.join(winxp_data_dir(), "篡改恢复提示.json"), "w", encoding="utf-8") as fh:
                json.dump(dict(time=time.strftime("%Y-%m-%d %H:%M:%S"), tampered=res["tampered"], restored=restored_from, msg=res["msg"]), fh, ensure_ascii=False)
        except Exception:
            pass
        try:
            win7_log("完整性检测：" + res["msg"].replace("\n", " "))
        except Exception:
            pass
    except Exception as exc:
        res["msg"] = str(exc)[:120]
    return res


_WIN7_LOCK_SOCK = [None]


def win7_acquire_single():
    try:
        import socket
        import zlib
        if os.environ.get("WIN7_ALLOW_MULTI"):
            return True
        base = "WIN7SIM|" + os.path.abspath(winxp_data_dir())
        port = 41000 + (zlib.crc32(base.encode("utf-8")) % 18000)
        for _try in range(24):
            sk = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
                try:
                    sk.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
                except Exception:
                    pass
            try:
                sk.bind(("127.0.0.1", port))
                sk.listen(1)
                _WIN7_LOCK_SOCK[0] = sk
                return True
            except Exception:
                try:
                    sk.close()
                except Exception:
                    pass
                if _try < 23:
                    time.sleep(0.15)
        return False
    except Exception:
        return False


def win7_restore_prev():
    import shutil
    dst = winxp_app_dir()
    prev = os.path.join(dst, "win7_prev.py")
    cur = os.path.join(dst, "win7.py")
    if not os.path.isfile(prev):
        return False, "没有可回滚的上一版本（win7_prev.py 不存在）"
    try:
        compile(open(prev, "r", encoding="utf-8", errors="replace").read(), "win7_prev.py", "exec")
        shutil.copy2(prev, cur)
        return True, "已回滚到上一版本，请重新启动"
    except Exception as exc:
        return False, "回滚失败：%s" % exc


def main():
    import argparse
    global FORCE_DRAWN
    ap = argparse.ArgumentParser(description="Windows 7 Desktop Simulator (pure tkinter, standard library only)")
    ap.add_argument("--fullscreen", action="store_true", help="run fullscreen (default)")
    ap.add_argument("--windowed", action="store_true", help="run in a normal window instead of fullscreen")
    ap.add_argument("--size", default="1024x768", help="window size, e.g. 1024x768 or 1280x800")
    ap.add_argument("--classic", action="store_true", help="original hand-drawn art style instead of the real XP artwork")
    ap.add_argument("--no-splash", action="store_true", help="skip the boot splash screen")
    ap.add_argument("--shot", default="", metavar="DIR", help="run scripted demos, save screenshots into DIR and exit")
    ap.add_argument("--save", default="", metavar="FILE", help="save data file (default: win7_save.json next to win7.py)")
    ap.add_argument("--qtweb", default="", metavar="URL", help="open URL in the PyQt6 QtWebEngine kernel window (used by the IE app)")
    ap.add_argument("--wxie", default="", metavar="URL", help="open URL in the Edge WebView2 kernel window (used by the IE app)")
    ap.add_argument("--qtvideo", default="", metavar="FILE", help="open a local video with the optional QtMultimedia player")
    ap.add_argument("--embed", type=int, default=0, help="(internal) parent window handle to embed the browser view into")
    ap.add_argument("--embed-cmd", default="", help="(internal) command file for the embedded view")
    ap.add_argument("--embed-state", default="", help="(internal) state file written by the embedded view")
    ap.add_argument("--upd", action="store_true", help="check for cloud updates right after startup")
    ap.add_argument("--no-upd", action="store_true", help="skip the automatic cloud update check at startup")
    ap.add_argument("--safe", action="store_true", help="safe mode: skip auto update, broadcast, IE probe and store auto refresh")
    ap.add_argument("--from-xp", default="", metavar="DIR", help="direct upgrade: import Windows XP data into this Win7 standalone store on startup")
    ap.add_argument("--xp-mode", choices=["retain", "clean"], default="retain", help="with --from-xp: retain XP data (default) or clean install")
    ap.add_argument("--xp-save", default="", metavar="FILE", help="with --from-xp: explicit Windows XP save file path")
    ap.add_argument("--rollback", action="store_true", help="restore win7.py from the previous version backup (win7_prev.py)")
    args = ap.parse_args()
    if args.rollback:
        _ok, _msg = win7_restore_prev()
        print(_msg)
        sys.exit(0 if _ok else 1)
    if args.qtvideo:
        sys.exit(run_qtvideo(args.qtvideo))
    if args.wxie:
        sys.exit(run_wxie(args.wxie, args.embed, args.embed_cmd, args.embed_state))
    if args.qtweb:
        sys.exit(run_qtweb(args.qtweb, args.embed, args.embed_cmd, args.embed_state))
    win7_hide_host_console()
    if args.save:
        os.environ["WINXP_SAVE"] = args.save
    if args.classic:
        FORCE_DRAWN = True
    if not args.shot:
        try:
            if winxp_pending_update():
                ok_p, _v = winxp_apply_pending_update()
                if ok_p:
                    os.execv(sys.executable, [sys.executable, os.path.abspath(__file__)] + sys.argv[1:])
        except Exception:
            pass
    root = tk.Tk()
    if not args.shot and not (os.environ.get("WINXP_SAVE") or "").strip():
        if not winxp_load_config():
            winxp_pick_data_dir(root)
    else:
        winxp_load_config()
    _tamper = None
    if not args.shot:
        try:
            _tamper = win7_tamper_check()
            if _tamper.get("reexec") and os.environ.get("WIN7_TAMPER_REEXEC") != "1":
                os.environ["WIN7_TAMPER_REEXEC"] = "1"
                os.execv(sys.executable, [sys.executable, os.path.abspath(__file__)] + sys.argv[1:])
        except Exception:
            _tamper = None
        try:
            win7_store_purge_banned()
        except Exception:
            pass
        try:
            _cs = win7_cloud_sync()
            if _cs.get("reexec") and os.environ.get("WIN7_CLOUD_REEXEC") != "1":
                os.environ["WIN7_CLOUD_REEXEC"] = "1"
                os.execv(sys.executable, [sys.executable, os.path.abspath(__file__)] + sys.argv[1:])
        except Exception:
            pass
    if not args.shot and not win7_acquire_single():
        try:
            if os.name == "nt":
                import ctypes
                ctypes.windll.user32.MessageBoxW(0, "Windows 7 独立模拟器已经在运行（同一数据目录只允许一个实例）。", "Windows 7", 0x40)
            else:
                print("Windows 7 already running; only one instance per data directory is allowed.")
        except Exception:
            pass
        try:
            root.destroy()
        except Exception:
            pass
        return
    mig_res = None
    if args.from_xp:
        try:
            mig_res = win7_migrate_from_xp(args.from_xp, args.xp_mode != "clean", args.xp_save)
        except Exception as exc:
            mig_res = {"ok": False, "error": str(exc) or exc.__class__.__name__}
    app = XPApp(root, vars(args))
    if mig_res is not None:
        app._xp_migration = mig_res
    if not args.shot:
        try:
            _cf = os.path.join(winxp_data_dir(), "云端覆盖提示.json")
            if os.path.isfile(_cf):
                _cd = json.loads(open(_cf, "r", encoding="utf-8").read())
                os.remove(_cf)
                _cm = str(_cd.get("msg") or "")
                if _cm:
                    def _show_cloud(msg=_cm):
                        try:
                            app.log_event("系统", msg[:240])
                            app.notify("开机云端校验", msg[:180], 10000)
                            app.msgbox("系统文件云端校验", msg + ("\n下载失败项：%s" % "、".join(_cd.get("failed") or []) if _cd.get("failed") else ""), "info")
                        except Exception:
                            pass
                    root.after(1300, _show_cloud)
        except Exception:
            pass
        try:
            _tf = os.path.join(winxp_data_dir(), "篡改恢复提示.json")
            if os.path.isfile(_tf):
                _td = json.loads(open(_tf, "r", encoding="utf-8").read())
                os.remove(_tf)
                _tm = str(_td.get("msg") or "检测到系统文件被篡改。")
                def _show_tamper(msg=_tm):
                    try:
                        app.log_event("安全", msg.replace("\n", " ")[:240])
                        app.notify("系统完整性保护", msg.replace("\n", " ")[:180], 12000)
                        app.msgbox("系统完整性保护", msg, "warn")
                    except Exception:
                        pass
                root.after(1200, _show_tamper)
        except Exception:
            pass
    if getattr(app, "_had_crash_flag", False) and not args.shot:
        try:
            win7_log("检测到上次异常退出标记，本次启动已清理临时文件")
        except Exception:
            pass
        try:
            root.after(2200, lambda: app.notify("系统恢复", "检测到上次未正常退出。已清理临时文件，自动备份仍可在“系统备份与还原”中恢复。", 10000))
        except Exception:
            pass
    if not args.shot:
        root.after(150, app.bring_self_to_front)
    if args.upd:
        root.after(500, lambda: app.check_update(False))
    if args.shot:
        root.after(250, lambda: run_shots(app, args.shot))
    elif args.no_splash:
        root.after(500, app.maybe_offer_win7)
    root.mainloop()


if __name__ == "__main__":
    main()