"""
FastClicker - nowoczesny autoclicker dla Windows.
Bez zewnetrznych bibliotek: tylko Python 3 (tkinter + ctypes).

Uruchomienie ze zrodel:  py FastClicker.py
Budowa instalatora:      build.bat 4.1.0   (patrz README.md)

Ustawienia zapisuja sie w:  %APPDATA%\\FastClicker\\settings.json
Licencja: LICENSE.txt   Prywatnosc: PRIVACY.md
"""
import ctypes
import ctypes.wintypes as wt
import hashlib
import json
import math
import os
import queue
import random
import re
import subprocess
import sys
import tempfile
import threading
import time
import tkinter as tk
import urllib.request
import webbrowser
from collections import deque

try:
    import winsound
except ImportError:  # nie-Windows (tylko do testow)
    winsound = None
try:
    import winreg
except ImportError:
    winreg = None

# ---------------------------------------------------------------- WinAPI ---
user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(1)  # ostre okno na HiDPI
except Exception:
    pass
try:
    ctypes.windll.winmm.timeBeginPeriod(1)  # dokladniejsze time.sleep
except Exception:
    pass

user32.GetForegroundWindow.restype = ctypes.c_void_p
user32.GetWindowThreadProcessId.argtypes = [ctypes.c_void_p,
                                            ctypes.POINTER(wt.DWORD)]
user32.GetWindowRect.argtypes = [ctypes.c_void_p, ctypes.POINTER(wt.RECT)]
user32.SetCursorPos.argtypes = [ctypes.c_int, ctypes.c_int]
user32.GetCursorPos.argtypes = [ctypes.POINTER(wt.POINT)]
user32.SendMessageW.argtypes = [ctypes.c_void_p, wt.UINT, ctypes.c_void_p,
                                ctypes.c_void_p]
user32.SendMessageW.restype = ctypes.c_void_p
user32.LoadIconW.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
user32.LoadIconW.restype = ctypes.c_void_p
kernel32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
kernel32.OpenProcess.restype = ctypes.c_void_p
kernel32.QueryFullProcessImageNameW.argtypes = [
    ctypes.c_void_p, wt.DWORD, wt.LPWSTR, ctypes.POINTER(wt.DWORD)]
kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, wt.BOOL, wt.LPCWSTR]
kernel32.CreateMutexW.restype = ctypes.c_void_p

BUTTONS = {  # klucz: (flaga down, flaga up, kod VK)
    "left": (0x0002, 0x0004, 0x01),
    "middle": (0x0020, 0x0040, 0x04),
    "right": (0x0008, 0x0010, 0x02),
}
REC_VK = 0x77  # F8 - nagrywanie makra
MAX_STEPS = 5000

KEY_NAMES = {
    2: "Prawy przycisk myszy", 4: "Środkowy przycisk myszy",
    5: "Przycisk myszy X1", 6: "Przycisk myszy X2",
    8: "Backspace", 9: "Tab", 13: "Enter", 19: "Pause", 20: "Caps Lock",
    27: "Esc", 32: "Spacja", 33: "Page Up", 34: "Page Down", 35: "End",
    36: "Home", 37: "←", 38: "↑", 39: "→", 40: "↓", 45: "Insert",
    46: "Delete",
}
CAPTURE_EXCLUDE = {0x01, 0x10, 0x11, 0x12, 0xFF}  # LPM i ogolne Shift/Ctrl/Alt


def vk_name(vk):
    if vk in KEY_NAMES:
        return KEY_NAMES[vk]
    if 0x70 <= vk <= 0x87:
        return f"F{vk - 0x6F}"
    if 0x30 <= vk <= 0x39 or 0x41 <= vk <= 0x5A:
        return chr(vk)
    if 0x60 <= vk <= 0x69:
        return f"Num {vk - 0x60}"
    sc = user32.MapVirtualKeyW(vk, 0)
    buf = ctypes.create_unicode_buffer(64)
    if sc and user32.GetKeyNameTextW(sc << 16, buf, 64):
        return buf.value
    return f"VK 0x{vk:02X}"


def is_down(vk):
    return bool(user32.GetAsyncKeyState(vk) & 0x8000)


def cursor_pos():
    p = wt.POINT()
    user32.GetCursorPos(ctypes.byref(p))
    return p.x, p.y


def fg_process():
    """Nazwa pliku exe procesu okna na wierzchu (male litery)."""
    try:
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return ""
        pid = wt.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        h = kernel32.OpenProcess(0x1000, False, pid.value)
        if not h:
            return ""
        try:
            buf = ctypes.create_unicode_buffer(520)
            size = wt.DWORD(520)
            if kernel32.QueryFullProcessImageNameW(h, 0, buf,
                                                   ctypes.byref(size)):
                return os.path.basename(buf.value).lower()
        finally:
            kernel32.CloseHandle(h)
    except Exception:
        pass
    return ""


def own_process():
    return os.path.basename(sys.executable).lower()


# ------------------------------------------------ Parsowanie i walidacja ---
def p_cps(s):
    v = float(str(s).replace(",", ".").strip())
    if not 0.1 <= v <= 500:
        raise ValueError
    return v


def p_int(lo, hi):
    def f(s):
        v = int(str(s).strip() or "0")
        if not lo <= v <= hi:
            raise ValueError
        return v
    return f


def p_duration(s):
    """'90' (sekundy), '5m', '1h30m', '1:30', '0:05:00' -> sekundy."""
    t = str(s).strip().lower().replace(",", ".").replace(" ", "")
    if not t:
        return 0.0
    if ":" in t:
        parts = t.split(":")
        if len(parts) > 3:
            raise ValueError
        v = 0.0
        for part in parts:
            v = v * 60 + float(part)
    else:
        try:
            v = float(t)
        except ValueError:
            m = re.fullmatch(r"(?:(\d+(?:\.\d+)?)h)?(?:(\d+(?:\.\d+)?)m)?"
                             r"(?:(\d+(?:\.\d+)?)s)?", t)
            if not m or not any(m.groups()):
                raise ValueError
            h, mi, se = (float(g) if g else 0.0 for g in m.groups())
            v = h * 3600 + mi * 60 + se
    if not math.isfinite(v) or v < 0 or v > 10 * 24 * 3600:
        raise ValueError
    return v


def fmt_time(sec):
    sec = int(sec)
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


STR_PARSERS = {
    "cps": p_cps,
    "limit": p_int(0, 10 ** 9),
    "duration": p_duration,
    "jitter": p_int(0, 90),
    "repeats": p_int(0, 10 ** 9),
    "gap": p_int(0, 60000),
}
FIELD_ERRORS = {
    "cps": "Częstotliwość musi być w zakresie 0,1 – 500.",
    "limit": "Limit kliknięć: liczba całkowita (0 = bez limitu).",
    "duration": "Limit czasu: np. 90, 5m, 1h30m lub 1:30 (0 = bez limitu).",
    "jitter": "Losowość: liczba całkowita 0 – 90 (%).",
    "repeats": "Powtórzenia: liczba całkowita (0 = bez końca).",
    "gap": "Przerwa po cyklu: 0 – 60000 ms.",
}


def valid_trigger(vk):
    return (isinstance(vk, int) and not isinstance(vk, bool)
            and 2 <= vk <= 254 and vk not in CAPTURE_EXCLUDE
            and vk != REC_VK)


# ------------------------------------------------------------ Aktualizacje ---
APP_VERSION = "4.1.5"  # build.bat / GitHub Actions podmieniaja to wg tagu
GITHUB_REPO = "rickulinio/FastClicker"
REPO_URL = f"https://github.com/{GITHUB_REPO}"
API_LATEST = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
DOWNLOAD_PREFIX = f"{REPO_URL}/releases/download/"
MUTEX_NAME = "FastClicker.SingleInstance.Mutex"  # = AppMutex w installer.iss
FROZEN = bool(getattr(sys, "frozen", False)) or "__compiled__" in globals()
UPDATES_ENABLED = ("TWOJ_LOGIN" not in GITHUB_REPO
                   and not os.environ.get("FASTCLICKER_NO_UPDATE"))
THEME_ANIM_MS = 320  # czas plynnej zmiany motywu


def parse_version(text):
    nums = [int(n) for n in re.findall(r"\d+", str(text).split("-")[0])][:4]
    return tuple(nums + [0] * (4 - len(nums)))


def _http_get(url, timeout=12, limit=2_000_000):
    req = urllib.request.Request(url, headers={
        "User-Agent": f"FastClicker/{APP_VERSION}",
        "Accept": "application/vnd.github+json, */*"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(limit)


def check_update():
    """Zwraca dict z danymi nowszego wydania albo None (brak / blad sieci)."""
    data = json.loads(_http_get(API_LATEST).decode("utf-8"))
    if data.get("draft") or data.get("prerelease"):
        return None
    ver = str(data.get("tag_name", "")).lstrip("vV")
    if parse_version(ver) <= parse_version(APP_VERSION):
        return None
    setup = sha = None
    for a in data.get("assets") or []:
        name = str(a.get("name", ""))
        low = name.lower()
        if low.endswith(".exe") and "setup" in low:
            setup = a
        elif low.endswith(".sha256"):
            sha = a
    if not setup:
        return None
    url = str(setup.get("browser_download_url", ""))
    if not url.startswith(DOWNLOAD_PREFIX):  # tylko z TWOJEGO repozytorium
        return None
    return dict(
        version=ver, url=url, name=os.path.basename(setup["name"]),
        size=int(setup.get("size") or 0),
        digest=str(setup.get("digest") or ""),
        sha_url=str(sha.get("browser_download_url", "")) if sha else "",
        notes=(data.get("body") or "").strip()[:500],
        page=str(data.get("html_url") or f"{REPO_URL}/releases/latest"))


def expected_sha256(info):
    d = info["digest"].lower()
    if d.startswith("sha256:") and re.fullmatch(r"[0-9a-f]{64}", d[7:]):
        return d[7:]
    if info["sha_url"].startswith(DOWNLOAD_PREFIX):
        m = re.search(r"\b[0-9a-fA-F]{64}\b",
                      _http_get(info["sha_url"], limit=4096).decode("utf-8",
                                                                  "ignore"))
        if m:
            return m.group(0).lower()
    return None


def download_installer(info, progress):
    """Pobiera instalator do %TEMP% i weryfikuje SHA-256. Zwraca sciezke."""
    want = expected_sha256(info)
    if not want:
        raise RuntimeError("wydanie nie zawiera sumy kontrolnej SHA-256")
    path = os.path.join(tempfile.gettempdir(), info["name"])
    h, done, last = hashlib.sha256(), 0, 0.0
    req = urllib.request.Request(
        info["url"], headers={"User-Agent": f"FastClicker/{APP_VERSION}"})
    with urllib.request.urlopen(req, timeout=20) as r, open(path, "wb") as f:
        total = int(r.headers.get("Content-Length") or info["size"] or 0)
        while True:
            chunk = r.read(65536)
            if not chunk:
                break
            f.write(chunk)
            h.update(chunk)
            done += len(chunk)
            now = time.perf_counter()
            if now - last > 0.08:
                last = now
                progress(done, total)
    progress(done, total)
    if h.hexdigest() != want:
        os.remove(path)
        raise RuntimeError("suma kontrolna pliku jest niepoprawna")
    return path


# ----------------------------------------------------------------- Motywy ---
_DARK = dict(dark=True, BG="#0e1016", CARD="#161922", FIELD="#1e222d",
             BORDER="#272c3a", TEXT="#e8eaf2", MUTED="#8a91a6")

THEMES = {
    "violet": dict(_DARK, name="Fiolet", ACCENT="#7c5cff", ACCENT_HI="#9279ff"),
    "blue": dict(_DARK, name="Niebieski", ACCENT="#3b82f6", ACCENT_HI="#60a5fa"),
    "green": dict(_DARK, name="Zielony", ACCENT="#10b981", ACCENT_HI="#34d399"),
    "pink": dict(_DARK, name="Różowy", ACCENT="#ec4899", ACCENT_HI="#f472b6"),
    "orange": dict(_DARK, name="Pomarańczowy", ACCENT="#f97316",
                   ACCENT_HI="#fb923c"),
    "light": dict(dark=False, name="Jasny", BG="#f3f4f8", CARD="#ffffff",
                  FIELD="#eceef4", BORDER="#d9dce6", TEXT="#171a24",
                  MUTED="#6b7288", ACCENT="#6d4aff", ACCENT_HI="#8466ff"),
}

BG = CARD = FIELD = BORDER = TEXT = MUTED = ACCENT = ACCENT_HI = ""
GREEN = "#22c55e"
AMBER = "#f59e0b"
RED = "#ef4444"
RED_HI = "#f26262"
FONT = "Segoe UI"


def apply_theme(key):
    globals().update({k: v for k, v in THEMES[key].items() if k.isupper()})


def windows_uses_light():
    try:
        with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Themes"
                r"\Personalize") as k:
            return winreg.QueryValueEx(k, "AppsUseLightTheme")[0] == 1
    except Exception:
        return False


def resolve_theme(choice):
    if choice == "auto":
        return "light" if windows_uses_light() else "violet"
    return choice if choice in THEMES else "violet"


# --------------------------------------------------------- Ustawienia ---
SETTINGS_DIR = os.path.join(
    os.environ.get("APPDATA", os.path.expanduser("~")), "FastClicker")
SETTINGS_PATH = os.path.join(SETTINGS_DIR, "settings.json")

CLICK_DEFAULTS = dict(
    cps="10", limit="0", duration="0", jitter="0", repeats="0", gap="200",
    burst=1, button="left", mode="toggle", trigger_vk=0x75,
    use_point=False, point=[0, 0], use_window=False, window_proc="",
    use_macro=False)
UI_DEFAULTS = dict(topmost=False, tray=False, sound=True, failsafe=True,
                   theme="violet", compact=False, x=None, y=None)


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def sanitize_click(data):
    """Zwraca poprawny zestaw ustawien klikania (zle pola -> domyslne)."""
    s = dict(CLICK_DEFAULTS)
    s["point"] = list(CLICK_DEFAULTS["point"])
    if not isinstance(data, dict):
        return s
    for k, parser in STR_PARSERS.items():
        if k in data:
            try:
                parser(data[k])
                s[k] = str(data[k])
            except (ValueError, TypeError):
                pass
    if _is_int(data.get("burst")) and data["burst"] in (1, 2, 3):
        s["burst"] = data["burst"]
    if data.get("button") in BUTTONS:
        s["button"] = data["button"]
    if data.get("mode") in ("toggle", "hold"):
        s["mode"] = data["mode"]
    if valid_trigger(data.get("trigger_vk")):
        s["trigger_vk"] = data["trigger_vk"]
    pt = data.get("point")
    if (isinstance(pt, (list, tuple)) and len(pt) == 2
            and all(_is_int(v) and -32768 <= v <= 32767 for v in pt)):
        s["point"] = [pt[0], pt[1]]
    wp = data.get("window_proc")
    if isinstance(wp, str) and len(wp) <= 260:
        s["window_proc"] = wp.lower()
    for k in ("use_point", "use_window", "use_macro"):
        s[k] = bool(data.get(k, False))
    if BUTTONS[s["button"]][2] == s["trigger_vk"]:
        s["trigger_vk"] = CLICK_DEFAULTS["trigger_vk"]
    return s


def sanitize_macro(m):
    out = []
    if not isinstance(m, list):
        return out
    for st in m[:MAX_STEPS]:
        try:
            d, x, y, b = st
            d, x, y = float(d), int(x), int(y)
        except (TypeError, ValueError):
            continue
        if b in BUTTONS and 0 <= d <= 3600:
            out.append([round(d, 3), x, y, b])
    return out


def load_settings():
    try:
        with open(SETTINGS_PATH, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        data = {}
    if not isinstance(data, dict):
        data = {}
    s = sanitize_click(data)
    s.update(UI_DEFAULTS)
    for k in ("topmost", "tray", "sound", "failsafe", "compact"):
        if k in data:
            s[k] = bool(data[k])
    if data.get("theme") in THEMES or data.get("theme") == "auto":
        s["theme"] = data["theme"]
    for k in ("x", "y"):
        if _is_int(data.get(k)):
            s[k] = data[k]
    s["macro"] = sanitize_macro(data.get("macro"))
    profiles = {}
    raw = data.get("profiles")
    if isinstance(raw, dict):
        for name, p in list(raw.items())[:50]:
            if isinstance(name, str) and 1 <= len(name) <= 24:
                profiles[name] = sanitize_click(p)
    s["profiles"] = profiles
    prof = data.get("profile")
    s["profile"] = prof if prof in profiles else ""
    return s


# ------------------------------------------------------ Zasobnik systemowy ---
class GUID(ctypes.Structure):
    _fields_ = [("Data1", wt.DWORD), ("Data2", wt.WORD), ("Data3", wt.WORD),
                ("Data4", ctypes.c_ubyte * 8)]


class NOTIFYICONDATAW(ctypes.Structure):
    _fields_ = [("cbSize", wt.DWORD), ("hWnd", wt.HWND), ("uID", wt.UINT),
                ("uFlags", wt.UINT), ("uCallbackMessage", wt.UINT),
                ("hIcon", wt.HICON), ("szTip", wt.WCHAR * 128),
                ("dwState", wt.DWORD), ("dwStateMask", wt.DWORD),
                ("szInfo", wt.WCHAR * 256), ("uTimeoutOrVersion", wt.UINT),
                ("szInfoTitle", wt.WCHAR * 64), ("dwInfoFlags", wt.DWORD),
                ("guidItem", GUID), ("hBalloonIcon", wt.HICON)]


WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, wt.HWND, wt.UINT, wt.WPARAM,
                             wt.LPARAM)


class WNDCLASSW(ctypes.Structure):
    _fields_ = [("style", wt.UINT), ("lpfnWndProc", WNDPROC),
                ("cbClsExtra", ctypes.c_int), ("cbWndExtra", ctypes.c_int),
                ("hInstance", wt.HINSTANCE), ("hIcon", wt.HICON),
                ("hCursor", wt.HANDLE), ("hbrBackground", wt.HBRUSH),
                ("lpszMenuName", wt.LPCWSTR), ("lpszClassName", wt.LPCWSTR)]


class TrayIcon:
    """Ikona w zasobniku (przy zegarze) zrobiona czystym ctypes.
    Dziala we wlasnym watku z ukrytym oknem komunikatow."""
    WM_TRAY, WM_ADD, WM_DEL, WM_BALLOON = 0x8001, 0x8002, 0x8003, 0x8004

    def __init__(self, on_event):
        self.on_event = on_event  # on_event("show"|"toggle"|"quit")
        self.hwnd = None
        self.hicon = None
        self.tip = "FastClicker"
        self.balloon_data = ("", "")
        self.ok = False
        self._ready = threading.Event()
        threading.Thread(target=self._run, daemon=True).start()
        self._ready.wait(3)

    def _run(self):
        try:
            self.u = u = ctypes.WinDLL("user32")
            self.s = s = ctypes.WinDLL("shell32")
            k = ctypes.WinDLL("kernel32")
            u.DefWindowProcW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM,
                                         wt.LPARAM]
            u.DefWindowProcW.restype = ctypes.c_ssize_t
            u.RegisterClassW.argtypes = [ctypes.POINTER(WNDCLASSW)]
            u.RegisterClassW.restype = wt.ATOM
            u.CreateWindowExW.argtypes = [
                wt.DWORD, wt.LPCWSTR, wt.LPCWSTR, wt.DWORD, ctypes.c_int,
                ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_void_p,
                wt.HMENU, wt.HINSTANCE, wt.LPVOID]
            u.CreateWindowExW.restype = wt.HWND
            u.GetMessageW.argtypes = [ctypes.POINTER(wt.MSG), wt.HWND,
                                      wt.UINT, wt.UINT]
            u.GetMessageW.restype = ctypes.c_int
            u.TranslateMessage.argtypes = [ctypes.POINTER(wt.MSG)]
            u.DispatchMessageW.argtypes = [ctypes.POINTER(wt.MSG)]
            u.DispatchMessageW.restype = ctypes.c_ssize_t
            u.PostMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM,
                                       wt.LPARAM]
            u.PostQuitMessage.argtypes = [ctypes.c_int]
            u.CreatePopupMenu.restype = wt.HMENU
            u.AppendMenuW.argtypes = [wt.HMENU, wt.UINT, ctypes.c_size_t,
                                      wt.LPCWSTR]
            u.TrackPopupMenu.argtypes = [wt.HMENU, wt.UINT, ctypes.c_int,
                                         ctypes.c_int, ctypes.c_int, wt.HWND,
                                         ctypes.c_void_p]
            u.TrackPopupMenu.restype = ctypes.c_int
            u.DestroyMenu.argtypes = [wt.HMENU]
            u.SetForegroundWindow.argtypes = [wt.HWND]
            u.GetCursorPos.argtypes = [ctypes.POINTER(wt.POINT)]
            s.Shell_NotifyIconW.argtypes = [wt.DWORD,
                                            ctypes.POINTER(NOTIFYICONDATAW)]
            s.Shell_NotifyIconW.restype = wt.BOOL
            k.GetModuleHandleW.argtypes = [wt.LPCWSTR]
            k.GetModuleHandleW.restype = wt.HINSTANCE

            self._proc = WNDPROC(self._wndproc)  # trzymaj referencje!
            hinst = k.GetModuleHandleW(None)
            wc = WNDCLASSW()
            wc.lpfnWndProc = self._proc
            wc.hInstance = hinst
            wc.lpszClassName = "FastClickerTrayWnd"
            u.RegisterClassW(ctypes.byref(wc))
            self.hwnd = u.CreateWindowExW(
                0, "FastClickerTrayWnd", "FastClickerTray", 0, 0, 0, 0, 0,
                ctypes.c_void_p(-3), None, hinst, None)  # HWND_MESSAGE
            self.ok = bool(self.hwnd)
        except Exception:
            self.ok = False
        finally:
            self._ready.set()
        if not self.ok:
            return
        msg = wt.MSG()
        while self.u.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            self.u.TranslateMessage(ctypes.byref(msg))
            self.u.DispatchMessageW(ctypes.byref(msg))

    def _nid(self, flags):
        nid = NOTIFYICONDATAW()
        nid.cbSize = ctypes.sizeof(nid)
        nid.hWnd = self.hwnd
        nid.uID = 1
        nid.uFlags = flags
        nid.uCallbackMessage = self.WM_TRAY
        nid.hIcon = self.hicon
        nid.szTip = self.tip[:120]
        return nid

    def _wndproc(self, hwnd, msg, wp, lp):
        try:
            if msg == self.WM_TRAY:
                ev = lp & 0xFFFF
                if ev in (0x202, 0x203):  # LBUTTONUP / LBUTTONDBLCLK
                    self.on_event("show")
                elif ev == 0x205:  # RBUTTONUP
                    self._menu()
                return 0
            if msg == self.WM_ADD:
                self.s.Shell_NotifyIconW(0, ctypes.byref(self._nid(0x7)))
                return 0
            if msg == self.WM_DEL:
                self.s.Shell_NotifyIconW(2, ctypes.byref(self._nid(0x1)))
                return 0
            if msg == self.WM_BALLOON:
                nid = self._nid(0x10)  # NIF_INFO
                nid.szInfoTitle = self.balloon_data[0][:60]
                nid.szInfo = self.balloon_data[1][:250]
                nid.dwInfoFlags = 1
                self.s.Shell_NotifyIconW(1, ctypes.byref(nid))
                return 0
            if msg == 0x0002:  # WM_DESTROY
                self.s.Shell_NotifyIconW(2, ctypes.byref(self._nid(0x1)))
                self.u.PostQuitMessage(0)
                return 0
        except Exception:
            pass
        return self.u.DefWindowProcW(hwnd, msg, wp, lp)

    def _menu(self):
        u = self.u
        hmenu = u.CreatePopupMenu()
        u.AppendMenuW(hmenu, 0, 1, "Pokaż okno")
        u.AppendMenuW(hmenu, 0, 2, "Start / Stop")
        u.AppendMenuW(hmenu, 0x800, 0, None)  # separator
        u.AppendMenuW(hmenu, 0, 3, "Zakończ")
        pt = wt.POINT()
        u.GetCursorPos(ctypes.byref(pt))
        u.SetForegroundWindow(self.hwnd)
        cmd = u.TrackPopupMenu(hmenu, 0x180, pt.x, pt.y, 0, self.hwnd, None)
        u.PostMessageW(self.hwnd, 0, 0, 0)
        u.DestroyMenu(hmenu)
        if cmd == 1:
            self.on_event("show")
        elif cmd == 2:
            self.on_event("toggle")
        elif cmd == 3:
            self.on_event("quit")

    # --- publiczne (bezpieczne z kazdego watku) ---
    def add(self, hicon, tip):
        if self.ok:
            self.hicon, self.tip = hicon, tip
            self.u.PostMessageW(self.hwnd, self.WM_ADD, 0, 0)

    def remove(self):
        if self.ok:
            self.u.PostMessageW(self.hwnd, self.WM_DEL, 0, 0)

    def balloon(self, title, text):
        if self.ok:
            self.balloon_data = (title, text)
            self.u.PostMessageW(self.hwnd, self.WM_BALLOON, 0, 0)

    def close(self):
        if self.ok:
            self.u.PostMessageW(self.hwnd, 0x0010, 0, 0)  # WM_CLOSE


# ------------------------------------------------------------- Widgety ---
# Ikony okna (PNG 64x64, base64) - po jednej na motyw
ICONS = {
    "violet": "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",
    "blue": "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",
    "green": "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",
    "pink": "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",
    "orange": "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",
    "light": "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",
}


class Segmented(tk.Frame):
    """Prosty przelacznik segmentowy."""

    def __init__(self, master, options, value, command, scale=1.0,
                 stretch=False):
        super().__init__(master, bg=FIELD, highlightthickness=1,
                         highlightbackground=BORDER)
        self.command = command
        self.labels = {}
        for key, text in options:
            lb = tk.Label(self, text=text, bg=FIELD, fg=MUTED,
                          font=(FONT, 9, "bold"), cursor="hand2",
                          padx=int(10 * scale), pady=int(5 * scale))
            lb.pack(side="left", fill="x" if stretch else "none",
                    expand=stretch)
            lb.bind("<Button-1>", lambda _e, k=key: self.set(k, True))
            self.labels[key] = lb
        self.set(value, False)

    def set(self, key, fire):
        self.value = key
        for k, lb in self.labels.items():
            on = k == key
            lb.configure(bg=ACCENT if on else FIELD,
                         fg="#ffffff" if on else MUTED)
        if fire:
            self.command(key)


class FlatButton(tk.Label):
    def __init__(self, master, text, command, bg, hover, fg="#ffffff",
                 font=None, pady=10):
        super().__init__(master, text=text, bg=bg, fg=fg, cursor="hand2",
                         font=font or (FONT, 10, "bold"), pady=pady)
        self.base, self.hover = bg, hover
        self.bind("<Enter>", lambda _e: self.configure(bg=self.hover))
        self.bind("<Leave>", lambda _e: self.configure(bg=self.base))
        self.bind("<Button-1>", lambda _e: command())

    def recolor(self, base, hover):
        self.base, self.hover = base, hover
        self.configure(bg=base)


# ------------------------------------------------------------ Aplikacja ---
class App:
    def __init__(self):
        s = load_settings()
        self.theme = s["theme"]
        self.theme_eff = resolve_theme(self.theme)
        apply_theme(self.theme_eff)

        self._mutex = kernel32.CreateMutexW(None, False, MUTEX_NAME)
        self.root = root = tk.Tk()
        root.title("FastClicker")
        root.configure(bg=BG)
        root.resizable(False, False)
        self.k = root.winfo_fpixels("1i") / 96.0  # skala DPI
        self.apply_icon()

        # --- stan wspoldzielony z watkami ---
        self.active = threading.Event()
        self.quit = False
        self.capturing = False
        self.recording = False
        self.paused = False
        self.count = 0
        self.start_time = None
        self.end_time = None
        self.run_start = 0.0
        self.hwnd = 0
        self.events = queue.Queue()
        self.rec_buf, self.rec_last, self.rec_prev = [], None, {}
        self._win_t, self._win_ok = 0.0, True

        # --- ustawienia klikania ---
        self.v = {k: tk.StringVar(value=s[k]) for k in STR_PARSERS}
        self.entries = {}
        self.cps, self.limit, self.duration = 10.0, 0, 0.0
        self.jitter, self.repeats, self.gap = 0.0, 0, 200
        self.cfg_ok = True
        self.burst = s["burst"]
        self.button = s["button"]
        self.mode = s["mode"]
        self.trigger_vk = s["trigger_vk"]
        self.use_point = s["use_point"]
        self.point = list(s["point"])
        self.use_window = s["use_window"]
        self.window_proc = s["window_proc"]
        self.use_macro = s["use_macro"]
        self.macro = s["macro"]
        self.profiles = s["profiles"]
        self.profile = s["profile"]
        # --- opcje programu ---
        self.topmost = s["topmost"]
        self.tray_enabled = s["tray"]
        self.sound = s["sound"]
        self.failsafe = s["failsafe"]
        self.compact = s["compact"]
        self.tab = "click"
        self._used = set()
        self.update_used()

        self.tray = None
        self.in_tray = False
        self.countdown_job = None
        self.pick_job = None
        self.pick_kind = None
        self.save_job = None
        self._shown_state = None
        self._tick = 0
        self._rate_samples = deque()
        self._rate_session = None
        self._last_rate = 0.0
        self._anim_job = None
        self._anim_bar = True
        self.update_info = self.update_win = None
        self.update_required = self.update_busy = False

        self.build_ui()
        for var in self.v.values():
            var.trace_add("write", self.refresh_cfg)
        self.refresh_cfg()
        self.update_hint()

        root.attributes("-topmost", self.topmost)
        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        x, y = s["x"], s["y"]
        if x is not None and y is not None \
                and -20 <= x <= sw - 120 and -20 <= y <= sh - 120:
            root.geometry(f"+{x}+{y}")

        self.dark_titlebar()
        threading.Thread(target=self.worker, daemon=True).start()
        threading.Thread(target=self.poller, daemon=True).start()
        if UPDATES_ENABLED:
            threading.Thread(target=self.update_worker, daemon=True).start()
        root.protocol("WM_DELETE_WINDOW", self.on_close)
        root.bind("<Unmap>", self.on_unmap)
        root.after(40, self.pump)

    def S(self, x):
        return int(x * self.k)

    # ------------------------------------------------ zapis / profile ---
    def snapshot(self):
        d = {k: self.v[k].get() for k in STR_PARSERS}
        d.update(burst=self.burst, button=self.button, mode=self.mode,
                 trigger_vk=self.trigger_vk, use_point=self.use_point,
                 point=list(self.point), use_window=self.use_window,
                 window_proc=self.window_proc, use_macro=self.use_macro)
        return d

    def apply_click(self, data):
        d = sanitize_click(data)
        for k in STR_PARSERS:
            self.v[k].set(d[k])
        self.burst, self.button, self.mode = d["burst"], d["button"], d["mode"]
        self.trigger_vk = d["trigger_vk"]
        self.use_point, self.point = d["use_point"], list(d["point"])
        self.use_window, self.window_proc = d["use_window"], d["window_proc"]
        self.use_macro = d["use_macro"]
        self.update_used()

    def save_settings(self):
        data = self.snapshot()
        data.update(
            macro=self.macro, profiles=self.profiles, profile=self.profile,
            topmost=self.topmost, tray=self.tray_enabled, sound=self.sound,
            failsafe=self.failsafe, theme=self.theme, compact=self.compact,
            x=self.root.winfo_x(), y=self.root.winfo_y())
        try:
            os.makedirs(SETTINGS_DIR, exist_ok=True)
            with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
        except OSError:
            pass

    def schedule_save(self):
        if self.save_job is not None:
            self.root.after_cancel(self.save_job)
        self.save_job = self.root.after(600, self._do_save)

    def _do_save(self):
        self.save_job = None
        self.save_settings()

    def update_used(self):
        """Ktore przyciski myszy sa uzywane do klikania (kolizja z klawiszem
        startu)."""
        if self.use_macro and self.macro:
            self._used = {BUTTONS[st[3]][2] for st in self.macro}
        else:
            self._used = {BUTTONS[self.button][2]}

    # ----------------------------------------------------------- GUI ---
    def apply_icon(self):
        """Ikona okna / paska zadan w kolorze aktualnego motywu."""
        key = self.theme_eff if self.theme_eff in ICONS else "violet"
        try:
            self._icon = tk.PhotoImage(data=ICONS[key])
            self._icon_key = key
            self.root.iconphoto(True, self._icon)
        except tk.TclError:
            pass

    def prepare_icon_transition(self, old_key, new_key):
        try:
            cache = getattr(self, "_icon_pixels", {})
            images = []
            for key in (old_key, new_key):
                if key not in cache:
                    image = tk.PhotoImage(data=ICONS[key])
                    width, height = image.width(), image.height()
                    pixels = tuple(
                        tuple(image.get(x, y) for x in range(width))
                        for y in range(height))
                    transparent = tuple(
                        (x, y) for y in range(height) for x in range(width)
                        if image.transparency_get(x, y))
                    cache[key] = (width, height, pixels, transparent)
                images.append(cache[key])
            self._icon_pixels = cache
            self._icon_transition = images
        except tk.TclError:
            self._icon_transition = None

    def animate_icon(self, progress):
        if not getattr(self, "_icon_transition", None):
            return
        (width, height, source, source_transparent), (
            _target_width, _target_height, target, target_transparent
        ) = self._icon_transition
        rows = []
        for y in range(height):
            row = []
            for x in range(width):
                a, b = source[y][x], target[y][x]
                row.append("#%02x%02x%02x" % tuple(
                    round(start + (end - start) * progress)
                    for start, end in zip(a, b)))
            rows.append("{" + " ".join(row) + "}")
        try:
            image = tk.PhotoImage(width=width, height=height)
            image.put(" ".join(rows))
            transparent = (source_transparent if progress < 1.0
                           else target_transparent)
            for x, y in transparent:
                image.transparency_set(x, y, True)
            self._icon = image
            self.root.iconphoto(True, image)
        except tk.TclError:
            self._icon_transition = None

    def dark_titlebar(self):
        try:
            self.root.update()
            self.hwnd = user32.GetParent(self.root.winfo_id())
        except Exception:
            pass
        self.set_titlebar(self.hwnd)

    def set_titlebar(self, hwnd):
        try:
            val = ctypes.c_int(1 if THEMES[self.theme_eff]["dark"] else 0)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                hwnd, 20, ctypes.byref(val), 4)
        except Exception:
            pass

    def card(self, parent, pady):
        f = tk.Frame(parent, bg=CARD, highlightthickness=1,
                     highlightbackground=BORDER)
        f.pack(fill="x", pady=pady)
        return f

    def entry(self, parent, var):
        return tk.Entry(parent, textvariable=var, bg=FIELD, fg=TEXT,
                        insertbackground=TEXT, relief="flat", bd=0,
                        justify="center", width=9, font=(FONT, 11, "bold"),
                        highlightthickness=1, highlightbackground=BORDER,
                        highlightcolor=ACCENT)

    def make_entry(self, parent, name):
        e = self.entry(parent, self.v[name])
        e.pack(ipady=self.S(3 if self.compact else 4))
        self.entries[name] = e
        return e

    def small_button(self, parent, text, command):
        b = FlatButton(parent, text, command, FIELD, BORDER, fg=TEXT,
                       font=(FONT, 9, "bold"), pady=self.S(5))
        b.configure(padx=self.S(12), highlightthickness=1,
                    highlightbackground=BORDER)
        return b

    def row(self, parent, title, hint=None):
        c = self.compact
        r = tk.Frame(parent, bg=CARD)
        r.pack(fill="x", padx=self.S(14 if c else 16),
               pady=self.S(4 if c else 7))
        left = tk.Frame(r, bg=CARD)
        left.pack(side="left")
        tk.Label(left, text=title, bg=CARD, fg=TEXT,
                 font=(FONT, 10, "bold")).pack(anchor="w")
        if hint and not c:
            tk.Label(left, text=hint, bg=CARD, fg=MUTED,
                     font=(FONT, 8)).pack(anchor="w")
        right = tk.Frame(r, bg=CARD)
        right.pack(side="right")
        return right

    def seg_row(self, card, title, options, value, command, hint=None):
        seg = Segmented(self.row(card, title, hint), options, value, command,
                        self.k)
        seg.pack()
        return seg

    def pad(self, card):
        tk.Frame(card, bg=CARD, height=self.S(3 if self.compact else 5)).pack()

    def build_ui(self):
        S, c = self.S, self.compact
        gap = S(8 if c else 12)
        self.main = main = tk.Frame(self.root, bg=BG)
        main.pack(fill="both", expand=True, padx=S(14 if c else 22),
                  pady=S(12 if c else 20))

        # naglowek (normalny) lub waski pasek profilu (kompaktowy)
        head = tk.Frame(main, bg=BG)
        head.pack(fill="x", pady=(0, S(6 if c else 12)))
        if not c:
            tk.Label(head, text="Fast", bg=BG, fg=TEXT,
                     font=(FONT, 20, "bold")).pack(side="left")
            tk.Label(head, text="Clicker", bg=BG, fg=ACCENT,
                     font=(FONT, 20, "bold")).pack(side="left")
        else:
            tk.Label(head, text="Profil", bg=BG, fg=MUTED,
                     font=(FONT, 9, "bold")).pack(side="left")
        self.profile_btn = self.small_button(head, "", self.open_profile_menu)
        self.profile_btn.pack(side="right")
        self.refresh_profile_btn()

        # karta statusu
        sc = self.card(main, (0, gap))
        top = tk.Frame(sc, bg=CARD)
        top.pack(fill="x", padx=S(14 if c else 16),
                 pady=(S(8 if c else 14), 0))
        self.dot = tk.Canvas(top, width=S(12), height=S(12), bg=CARD,
                             highlightthickness=0)
        self.dot_id = self.dot.create_oval(1, 1, S(11), S(11), fill=MUTED,
                                           outline="")
        self.dot.pack(side="left")
        self.status = tk.Label(top, text="Gotowy", bg=CARD, fg=MUTED,
                               font=(FONT, 10, "bold"))
        self.status.pack(side="left", padx=S(8))
        count_txt = f"{self.count:,}".replace(",", " ")
        if c:
            self.counter = tk.Label(top, text=count_txt, bg=CARD, fg=TEXT,
                                    font=(FONT, 16, "bold"))
            self.counter.pack(side="right")
            self.stats = tk.Label(sc, text="", bg=CARD, fg=MUTED,
                                  font=(FONT, 8))
            self.stats.pack(anchor="w", padx=S(14), pady=(0, S(8)))
        else:
            self.counter = tk.Label(sc, text=count_txt, bg=CARD, fg=TEXT,
                                    font=(FONT, 34, "bold"))
            self.counter.pack(pady=(S(2), 0))
            self.stats = tk.Label(sc, text="kliknięć", bg=CARD, fg=MUTED,
                                  font=(FONT, 9))
            self.stats.pack(pady=(0, S(14)))

        # zakladki
        if self.tab not in ("click", "target", "macro", "opts"):
            self.tab = "click"
        Segmented(main, [("click", "Klikanie"), ("target", "Cel i limity"),
                         ("macro", "Makro"), ("opts", "Opcje")],
                  self.tab, self.show_tab, self.k,
                  stretch=True).pack(fill="x", pady=(0, gap))
        holder = tk.Frame(main, bg=BG)
        holder.pack(fill="x")
        holder.grid_rowconfigure(0, weight=1)
        holder.grid_columnconfigure(0, weight=1)
        self.tabs = {}
        for key, builder in (("click", self.build_tab_click),
                             ("target", self.build_tab_target),
                             ("macro", self.build_tab_macro),
                             ("opts", self.build_tab_opts)):
            f = tk.Frame(holder, bg=BG)
            f.grid(row=0, column=0, sticky="nsew")
            self.tabs[key] = f
            builder(f)
        self.tabs[self.tab].tkraise()

        # glowny przycisk
        self.main_btn = FlatButton(main, "START", self.on_main_button,
                                   ACCENT, ACCENT_HI,
                                   font=(FONT, 11 if c else 12, "bold"),
                                   pady=S(8 if c else 12))
        self.main_btn.pack(fill="x", pady=(gap, S(6 if c else 10)))

        width = S(360 if c else 430)
        self.hint = tk.Label(main, text="", bg=BG, fg=MUTED,
                             font=(FONT, 8 if c else 9),
                             wraplength=width - S(40), justify="center")
        self.hint.pack()

        self.root.update_idletasks()
        self.root.geometry(f"{width}x{self.root.winfo_reqheight()}")

    # --- zakladka: Klikanie ---
    def build_tab_click(self, f):
        card = self.card(f, 0)
        self.pad(card)
        self.make_entry(self.row(card, "Kliknięć na sekundę",
                                 "ułamki dozwolone, np. 0,5"), "cps")
        self.make_entry(self.row(card, "Losowość czasu (±%)",
                                 "0 = idealnie równo"), "jitter")
        self.burst_seg = self.seg_row(
            card, "Kliknięć w serii",
            [(1, "1×"), (2, "2×"), (3, "3×")],
            self.burst, self.set_burst,
            "2× = podwójne, 3× = potrójne kliknięcie")
        self.btn_seg = self.seg_row(
            card, "Przycisk myszy",
            [("left", "Lewy"), ("middle", "Środk."), ("right", "Prawy")],
            self.button, self.set_button)
        self.key_btn = self.small_button(
            self.row(card, "Klawisz startu"), vk_name(self.trigger_vk),
            self.begin_capture)
        self.key_btn.pack()
        self.mode_seg = self.seg_row(
            card, "Tryb", [("toggle", "Przełącznik"),
                           ("hold", "Przytrzymanie")],
            self.mode, self.set_mode)
        self.pad(card)

    # --- zakladka: Cel i limity ---
    def build_tab_target(self, f):
        card = self.card(f, 0)
        self.pad(card)
        self.make_entry(self.row(card, "Zatrzymaj po kliknięciach",
                                 "0 = bez limitu"), "limit")
        self.make_entry(self.row(card, "Zatrzymaj po czasie",
                                 "np. 90, 5m, 1h30m (0 = bez)"), "duration")
        self.point_seg = self.seg_row(
            card, "Klikaj w jednym punkcie",
            [("off", "Wył."), ("on", "Wł.")],
            "on" if self.use_point else "off", self.set_use_point,
            "kursor wraca na punkt przy każdym kliknięciu")
        self.point_btn = self.small_button(
            self.row(card, "Punkt"), "", lambda: self.start_pick("point"))
        self.point_btn.pack()
        self.window_seg = self.seg_row(
            card, "Tylko w wybranym oknie",
            [("off", "Wył."), ("on", "Wł.")],
            "on" if self.use_window else "off", self.set_use_window,
            "w innych oknach klikanie robi pauzę")
        self.win_btn = self.small_button(
            self.row(card, "Okno (program)"), "",
            lambda: self.start_pick("window"))
        self.win_btn.pack()
        self.refresh_pick_buttons()
        self.pad(card)

    # --- zakladka: Makro ---
    def build_tab_macro(self, f):
        card = self.card(f, 0)
        self.pad(card)
        self.macro_seg = self.seg_row(
            card, "Użyj makra zamiast klikania",
            [("off", "Wył."), ("on", "Wł.")],
            "on" if self.use_macro else "off", self.set_use_macro,
            "odtwarza nagrane kliknięcia w pętli")
        self.rec_btn = self.small_button(
            self.row(card, "Nagrywanie", "klawisz F8 też włącza / kończy"),
            "", self.toggle_record)
        self.rec_btn.pack()
        right = self.row(card, "Zapisane makro")
        self.macro_info = tk.Label(right, text="", bg=CARD, fg=MUTED,
                                   font=(FONT, 9))
        self.macro_info.pack(side="left", padx=(0, self.S(8)))
        self.small_button(right, "Wyczyść", self.clear_macro).pack(side="left")
        self.make_entry(self.row(card, "Powtórzenia makra",
                                 "0 = bez końca"), "repeats")
        self.make_entry(self.row(card, "Przerwa po cyklu (ms)",
                                 "pauza między powtórzeniami"), "gap")
        self.refresh_macro_ui()
        self.pad(card)

    # --- zakladka: Opcje ---
    def build_tab_opts(self, f):
        S = self.S
        card = self.card(f, 0)
        self.pad(card)
        sw_row = self.row(card, "Motyw")
        for key in ["auto"] + list(THEMES):
            cv = tk.Canvas(sw_row, width=S(24), height=S(24), bg=CARD,
                           highlightthickness=0, cursor="hand2")
            if key == self.theme:
                cv.create_oval(S(1), S(1), S(23), S(23), outline=TEXT, width=2)
            box = (S(5), S(5), S(19), S(19))
            if key == "auto":  # pol na pol: ciemny / jasny
                cv.create_arc(*box, start=90, extent=180, fill="#1e222d",
                              outline="")
                cv.create_arc(*box, start=270, extent=180, fill="#f3f4f8",
                              outline="")
            elif THEMES[key]["dark"]:
                cv.create_oval(*box, fill=THEMES[key]["ACCENT"], outline="")
            else:
                cv.create_oval(*box, fill="#ffffff", outline="#9aa0b4")
                cv.create_oval(S(9), S(9), S(15), S(15),
                               fill=THEMES[key]["ACCENT"], outline="")
            cv._theme_key = key
            cv._noanim = True  # kolka podgladu motywow nie sa animowane
            cv.pack(side="left", padx=S(1))
            cv.bind("<Button-1>", lambda _e, k=key: self.set_theme(k))
        self.seg_row(card, "Układ", [("normal", "Normalny"),
                                     ("compact", "Kompaktowy")],
                     "compact" if self.compact else "normal", self.set_layout)
        onoff = [("off", "Wył."), ("on", "Wł.")]
        self.seg_row(card, "Zawsze na wierzchu", onoff,
                     "on" if self.topmost else "off", self.set_topmost)
        self.seg_row(card, "Minimalizuj do zasobnika", onoff,
                     "on" if self.tray_enabled else "off", self.set_tray,
                     "program zostaje przy zegarze")
        self.seg_row(card, "Dźwięk po zakończeniu", onoff,
                     "on" if self.sound else "off", self.set_sound)
        self.seg_row(card, "Awaryjny STOP", onoff,
                     "on" if self.failsafe else "off", self.set_failsafe,
                     "kursor w lewym górnym rogu ekranu")
        about = self.row(card, "O programie", f"FastClicker {APP_VERSION}")
        self.small_button(about, "Licencja", lambda: webbrowser.open(
            REPO_URL + "/blob/main/LICENSE.txt")).pack(side="left",
                                                       padx=(0, S(6)))
        self.small_button(about, "Prywatność", lambda: webbrowser.open(
            REPO_URL + "/blob/main/PRIVACY.md")).pack(side="left")
        self.pad(card)

    def show_tab(self, key):
        self.tab = key
        self.tabs[key].tkraise()

    def rebuild(self):
        """Przebudowuje interfejs (zmiana ukladu lub profilu)."""
        for job in (self.countdown_job, self.pick_job):
            if job is not None:
                self.root.after_cancel(job)
        self.countdown_job = self.pick_job = None
        self.entries = {}
        self.root.configure(bg=BG)
        self.apply_icon()
        self.main.destroy()
        self._shown_state = None
        self.build_ui()
        self.refresh_cfg()
        self.update_hint()
        self.dark_titlebar()

    def refresh_theme_previews(self, w=None):
        w = self.root if w is None else w
        if isinstance(w, tk.Canvas) and hasattr(w, "_theme_key"):
            key = w._theme_key
            w.delete("all")
            S = self.S
            if key == self.theme:
                w.create_oval(S(1), S(1), S(23), S(23),
                              outline=TEXT, width=2)
            box = (S(5), S(5), S(19), S(19))
            if key == "auto":
                w.create_arc(*box, start=90, extent=180, fill="#1e222d",
                             outline="")
                w.create_arc(*box, start=270, extent=180, fill="#f3f4f8",
                             outline="")
            elif THEMES[key]["dark"]:
                w.create_oval(*box, fill=THEMES[key]["ACCENT"], outline="")
            else:
                w.create_oval(*box, fill="#ffffff", outline="#9aa0b4")
                w.create_oval(S(9), S(9), S(15), S(15),
                              fill=THEMES[key]["ACCENT"], outline="")
        for child in w.winfo_children():
            self.refresh_theme_previews(child)

    def refresh_live_theme(self, w=None):
        w = self.root if w is None else w
        pairs = getattr(self, "_theme_pairs", {})

        if isinstance(w, FlatButton):
            base = pairs.get(str(w.base).lower(), w.base)
            hover = pairs.get(str(w.hover).lower(), w.hover)
            w.recolor(base, hover)
        elif isinstance(w, Segmented):
            w.set(w.value, False)

        for child in w.winfo_children():
            self.refresh_live_theme(child)

    # ------------------------------------------------------ ustawienia ---
    def refresh_cfg(self, *_):
        vals, err = {}, None
        for k, parser in STR_PARSERS.items():
            try:
                vals[k] = parser(self.v[k].get())
                ok = True
            except (ValueError, TypeError):
                ok = False
                err = err or FIELD_ERRORS[k]
            e = self.entries.get(k)
            if e is not None:
                e.configure(highlightbackground=BORDER if ok else RED)
        self.cfg_ok = err is None
        if self.cfg_ok:
            self.cps, self.limit = vals["cps"], vals["limit"]
            self.duration = vals["duration"]
            self.jitter = vals["jitter"] / 100.0
            self.repeats, self.gap = vals["repeats"], vals["gap"]
            self.update_hint()
            self.schedule_save()
        else:
            self.hint.configure(text=err, fg=RED)

    def update_hint(self, msg=None, color=None):
        if msg:
            self.hint.configure(text=msg, fg=color or MUTED)
            return
        key = vk_name(self.trigger_vk)
        if self.mode == "toggle":
            t = f"Naciśnij {key}, aby włączyć / wyłączyć klikanie."
        else:
            t = f"Klikanie trwa, dopóki trzymasz {key}."
        self.hint.configure(text=t, fg=MUTED)

    def set_burst(self, key):
        self.burst = key
        self.schedule_save()

    def set_button(self, key):
        if BUTTONS[key][2] == self.trigger_vk:
            self.btn_seg.set(self.button, False)
            self.update_hint("Klawisz startu nie może być tym samym "
                             "przyciskiem, który klika.", RED)
            return
        self.button = key
        self.update_used()
        self.update_hint()
        self.schedule_save()

    def set_mode(self, key):
        self.mode = key
        self.stop()
        self.update_hint()
        self.schedule_save()

    def set_use_point(self, key):
        self.use_point = key == "on"
        self.schedule_save()

    def set_use_window(self, key):
        self.use_window = key == "on"
        self.schedule_save()

    def set_use_macro(self, key):
        self.use_macro = key == "on"
        self.update_used()
        self.schedule_save()

    def set_topmost(self, key):
        self.topmost = key == "on"
        self.root.attributes("-topmost", self.topmost)
        self.schedule_save()

    def set_tray(self, key):
        self.tray_enabled = key == "on"
        self.schedule_save()

    def set_sound(self, key):
        self.sound = key == "on"
        self.schedule_save()

    def set_failsafe(self, key):
        self.failsafe = key == "on"
        self.schedule_save()

    def set_theme(self, key):
        if key == self.theme or self._anim_job is not None:
            return
        self.theme = key
        self.transition_to(resolve_theme(key))
        self.schedule_save()

    # ----------------------------------------------- animacja motywu ---
    _COLOR_OPTS = ("bg", "fg", "highlightbackground", "highlightcolor",
                   "insertbackground", "activebackground", "activeforeground")
    _THEME_KEYS = ("BG", "CARD", "FIELD", "BORDER", "TEXT", "MUTED",
                   "ACCENT", "ACCENT_HI")

    @staticmethod
    def _rgb(c):
        c = c.lstrip("#")
        return int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)

    def _collect_anim(self, w, pairs, widgets, items):
        opts = {}
        for opt in self._COLOR_OPTS:
            try:
                val = str(w.cget(opt)).lower()
            except tk.TclError:
                continue
            if val in pairs:
                opts[opt] = (self._rgb(val), self._rgb(pairs[val]))
        if opts:
            widgets.append((w, opts))
        if isinstance(w, tk.Canvas) and not getattr(w, "_noanim", False):
            for item in w.find_all():
                for opt in ("fill", "outline"):
                    try:
                        val = str(w.itemcget(item, opt)).lower()
                    except tk.TclError:
                        continue
                    if val in pairs:
                        items.append((w, item, opt, self._rgb(val),
                                      self._rgb(pairs[val])))
        for ch in w.winfo_children():
            self._collect_anim(ch, pairs, widgets, items)

    def transition_to(self, new_eff):
        """Plynnie przechodzi na motyw new_eff (crossfade kolorow widgetow)."""
        old_eff = self.theme_eff
        self.theme_eff = new_eff
        if new_eff == old_eff or THEME_ANIM_MS <= 0:
            apply_theme(new_eff)
            self.apply_icon()
            self.refresh_theme_previews()
            self.dark_titlebar()
            return
        self.prepare_icon_transition(old_eff, new_eff)
        pairs = {THEMES[old_eff][k].lower(): THEMES[new_eff][k].lower()
                 for k in self._THEME_KEYS}
        self._theme_pairs = pairs
        self._anim_widgets, self._anim_items = [], []
        try:
            self._collect_anim(self.root, pairs, self._anim_widgets,
                               self._anim_items)
        except tk.TclError:
            self._anim_widgets = []
        self._anim_t0 = time.perf_counter()
        self._anim_bar = False
        self._anim_job = self.root.after(0, self._anim_step)

    def _anim_step(self):
        t = min(1.0, (time.perf_counter() - self._anim_t0)
                / (THEME_ANIM_MS / 1000.0))
        e = t * t * (3 - 2 * t)  # smoothstep: lagodny start i koniec

        def mix(a, b):
            return "#%02x%02x%02x" % tuple(round(x + (y - x) * e)
                                           for x, y in zip(a, b))
        for w, opts in self._anim_widgets:
            try:
                w.configure(**{o: mix(a, b) for o, (a, b) in opts.items()})
            except tk.TclError:
                pass
        for cv, item, opt, a, b in self._anim_items:
            try:
                cv.itemconfigure(item, **{opt: mix(a, b)})
            except tk.TclError:
                pass
        self.animate_icon(e)
        if not self._anim_bar and t >= 0.5:  # pasek tytulu: w polowie
            self._anim_bar = True
            self.set_titlebar(self.hwnd)
        if t < 1.0:
            self._anim_job = self.root.after(15, self._anim_step)
            return
        self._anim_job = None
        self._anim_widgets = self._anim_items = []
        self._icon_transition = None
        apply_theme(self.theme_eff)
        self.apply_icon()
        self.refresh_theme_previews()
        self.refresh_live_theme()
        self.dark_titlebar()

    def set_layout(self, key):
        self.compact = key == "compact"
        self.rebuild()
        self.schedule_save()

    # ------------------------------------------------------- profile ---
    def refresh_profile_btn(self):
        self.profile_btn.configure(
            text=f"{self.profile or 'Bez profilu'}  ▾")

    def open_profile_menu(self):
        m = tk.Menu(self.root, tearoff=0, bg=CARD, fg=TEXT,
                    activebackground=ACCENT, activeforeground="#ffffff",
                    bd=0, relief="flat", font=(FONT, 9))
        for name in sorted(self.profiles, key=str.lower):
            mark = "✓  " if name == self.profile else "      "
            m.add_command(label=mark + name,
                          command=lambda n=name: self.select_profile(n))
        if self.profiles:
            m.add_separator()
        m.add_command(label="＋  Zapisz bieżące ustawienia jako nowy profil…",
                      command=self.new_profile)
        if self.profile:
            m.add_command(label=f"Zapisz zmiany w „{self.profile}”",
                          command=self.update_profile)
            m.add_command(label=f"Usuń profil „{self.profile}”",
                          command=self.delete_profile)
        x = self.profile_btn.winfo_rootx()
        y = self.profile_btn.winfo_rooty() + self.profile_btn.winfo_height()
        try:
            m.tk_popup(x, y)
        finally:
            m.grab_release()

    def select_profile(self, name):
        if name not in self.profiles:
            return
        self.stop()
        self.profile = name
        self.apply_click(self.profiles[name])
        self.rebuild()
        self.update_hint(f"Wczytano profil „{name}”.", GREEN)
        self.schedule_save()

    def new_profile(self):
        name = self.ask_name()
        if not name:
            return
        self.profiles[name] = self.snapshot()
        self.profile = name
        self.refresh_profile_btn()
        self.update_hint(f"Zapisano profil „{name}”.", GREEN)
        self.schedule_save()

    def update_profile(self):
        if self.profile in self.profiles:
            self.profiles[self.profile] = self.snapshot()
            self.update_hint(f"Zaktualizowano profil „{self.profile}”.", GREEN)
            self.schedule_save()

    def delete_profile(self):
        name = self.profile
        if name in self.profiles:
            del self.profiles[name]
        self.profile = ""
        self.refresh_profile_btn()
        self.update_hint(f"Usunięto profil „{name}”.")
        self.schedule_save()

    def ask_name(self):
        S = self.S
        top = tk.Toplevel(self.root)
        top.configure(bg=BG)
        top.title("Nowy profil")
        top.resizable(False, False)
        top.transient(self.root)
        result = [None]
        tk.Label(top, text="Nazwa profilu", bg=BG, fg=TEXT,
                 font=(FONT, 10, "bold")).pack(anchor="w", padx=S(20),
                                               pady=(S(18), S(6)))
        var = tk.StringVar()
        e = self.entry(top, var)
        e.configure(width=28, justify="left")
        e.pack(padx=S(20), ipady=S(5))

        def ok():
            n = var.get().strip()
            if 1 <= len(n) <= 24:
                result[0] = n
                top.destroy()

        btns = tk.Frame(top, bg=BG)
        btns.pack(fill="x", padx=S(20), pady=S(16))
        FlatButton(btns, "Zapisz", ok, ACCENT, ACCENT_HI, pady=S(7),
                   font=(FONT, 9, "bold")).pack(side="left", expand=True,
                                                fill="x", padx=(0, S(6)))
        FlatButton(btns, "Anuluj", top.destroy, FIELD, BORDER, fg=TEXT,
                   pady=S(7), font=(FONT, 9, "bold")).pack(
            side="left", expand=True, fill="x")
        e.bind("<Return>", lambda _e: ok())
        top.bind("<Escape>", lambda _e: top.destroy())
        top.update_idletasks()
        top.geometry(f"+{self.root.winfo_rootx() + S(40)}"
                     f"+{self.root.winfo_rooty() + S(80)}")
        e.focus_set()
        top.grab_set()
        self.root.wait_window(top)
        return result[0]

    # ---------------------------------- punkt / okno docelowe (3 s) ---
    def refresh_pick_buttons(self):
        x, y = self.point
        self.point_btn.configure(text=f"X {x} · Y {y}   —   ustaw")
        self.win_btn.configure(
            text=f"{self.window_proc or 'nie wybrano'}   —   wybierz")

    def start_pick(self, kind):
        if self.pick_job is not None:
            return
        self.stop()
        self.pick_kind = kind
        if kind == "point":
            self.update_hint("Najedź kursorem na miejsce, w które mam "
                             "klikać…")
        else:
            self.update_hint("Przełącz się na okno docelowe (np. grę lub "
                             "przeglądarkę)…")
        self.pick_tick(3)

    def pick_tick(self, n):
        btn = self.point_btn if self.pick_kind == "point" else self.win_btn
        if n == 0:
            self.pick_job = None
            if self.pick_kind == "point":
                self.point = list(cursor_pos())
                self.update_hint(f"Zapisano punkt: X {self.point[0]}, "
                                 f"Y {self.point[1]}.", GREEN)
            else:
                name = fg_process()
                if not name or name == own_process():
                    self.update_hint("Nie wybrano okna – przełącz się na "
                                     "inny program niż FastClicker.", RED)
                else:
                    self.window_proc = name
                    self.update_hint(f"Wybrano program: {name}.", GREEN)
            self.refresh_pick_buttons()
            self.schedule_save()
            return
        btn.configure(text=f"Wybieram za {n}…")
        self.pick_job = self.root.after(1000, lambda: self.pick_tick(n - 1))

    # ----------------------------------------------------- makro ---
    def refresh_macro_ui(self):
        if self.recording:
            self.rec_btn.configure(text="■  Zakończ  (F8)", fg=RED)
        else:
            self.rec_btn.configure(text="●  Nagrywaj  (F8)", fg=TEXT)
        if self.macro:
            total = sum(st[0] for st in self.macro)
            self.macro_info.configure(
                text=f"{len(self.macro)} kroków · {total:.1f} s")
        else:
            self.macro_info.configure(text="brak")

    def toggle_record(self):
        if self.recording:
            self.stop_record()
        else:
            self.start_record()

    def start_record(self):
        if self.recording or self.pick_job is not None:
            return
        self.stop()
        self.rec_buf, self.rec_last = [], None
        self.rec_prev = {k: is_down(v[2]) for k, v in BUTTONS.items()}
        self.recording = True
        self.refresh_macro_ui()
        self.update_hint("● Nagrywam… klikaj w innych oknach. "
                         "F8 = koniec nagrania.", RED)

    def stop_record(self):
        self.recording = False
        steps = [list(s) for s in self.rec_buf][:MAX_STEPS]
        if steps:
            self.macro = steps
            self.use_macro = True
            self.update_used()
            if hasattr(self, "macro_seg"):
                self.macro_seg.set("on", False)
            self.update_hint(f"Zapisano makro: {len(steps)} kroków. "
                             "Włączone – naciśnij START.", GREEN)
            self.schedule_save()
        else:
            self.update_hint("Nie nagrano żadnych kliknięć (kliknięcia w "
                             "oknie FastClicker są pomijane).", AMBER)
        self.refresh_macro_ui()

    def clear_macro(self):
        if self.recording:
            return
        self.stop()
        self.macro = []
        self.use_macro = False
        self.update_used()
        self.macro_seg.set("off", False)
        self.refresh_macro_ui()
        self.update_hint("Makro wyczyszczone.")
        self.schedule_save()

    def in_own_window(self, x, y):
        if not self.hwnd:
            return False
        r = wt.RECT()
        if not user32.GetWindowRect(self.hwnd, ctypes.byref(r)):
            return False
        return r.left <= x < r.right and r.top <= y < r.bottom

    def sample_record(self):
        for key, (_, _, vk) in BUTTONS.items():
            d = is_down(vk)
            if d and not self.rec_prev.get(key, False):
                x, y = cursor_pos()
                if not self.in_own_window(x, y):
                    now = time.perf_counter()
                    delay = 0.0 if self.rec_last is None \
                        else min(now - self.rec_last, 3600.0)
                    self.rec_last = now
                    if len(self.rec_buf) < MAX_STEPS:
                        self.rec_buf.append([round(delay, 3), x, y, key])
                    else:
                        self.events.put(("rec_toggle", None))
            self.rec_prev[key] = d

    # --------------------------------------------- wybor klawisza startu ---
    def begin_capture(self):
        if self.capturing or self.recording:
            return
        self.stop()
        self.capturing = True
        self.key_btn.configure(text="Naciśnij klawisz…", fg=ACCENT_HI)
        self.update_hint("Naciśnij klawisz lub przycisk myszy (Esc = anuluj).")
        threading.Thread(target=self.capture_thread, daemon=True).start()

    def capture_thread(self):
        t0 = time.time()
        while any(is_down(v) for v in range(1, 255)) and time.time() - t0 < 3:
            time.sleep(0.02)  # poczekaj az wszystko zostanie puszczone
        t0 = time.time()
        while time.time() - t0 < 10 and not self.quit:
            for vk in range(1, 255):
                if vk not in CAPTURE_EXCLUDE and is_down(vk):
                    self.events.put(("captured", vk))
                    return
            time.sleep(0.01)
        self.events.put(("captured", None))

    def finish_capture(self, vk):
        self.capturing = False
        self.key_btn.configure(fg=TEXT)
        old = vk_name(self.trigger_vk)
        if vk is None or vk == 0x1B:
            self.key_btn.configure(text=old)
            self.update_hint()
            return
        if vk == REC_VK:
            self.key_btn.configure(text=old)
            self.update_hint("F8 jest zarezerwowany do nagrywania makr – "
                             "wybierz inny klawisz.", RED)
            return
        if vk in self._used:
            self.key_btn.configure(text=old)
            self.update_hint("Ten przycisk jest używany do klikania – "
                             "wybierz inny.", RED)
            return
        self.trigger_vk = vk
        self.key_btn.configure(text=vk_name(vk))
        self.update_hint()
        self.schedule_save()

    # --------------------------------------------------- start / stop ---
    def precheck(self):
        if not self.cfg_ok:
            return "Popraw ustawienia (pola na czerwono)."
        if self.use_macro and not self.macro:
            return "Makro jest puste – nagraj je (zakładka Makro, F8)."
        if self.use_window and not self.window_proc:
            return "Wybierz okno w zakładce „Cel i limity”."
        return None

    def start(self):
        if self.update_required or self.active.is_set() \
                or self.recording or self.pick_job is not None:
            return
        err = self.precheck()
        if err:
            self.events.put(("msg", err))
            return
        now = time.perf_counter()
        self.count = 0
        self.start_time = self.run_start = now
        self.end_time = None
        self.paused = False
        self.active.set()

    def stop(self):
        if self.active.is_set():
            self.end_time = time.perf_counter()
            self.active.clear()

    def finish(self, reason):
        if self.active.is_set():
            self.end_time = time.perf_counter()
            self.active.clear()
            self.events.put(("done", reason))

    def toggle(self):
        self.stop() if self.active.is_set() else self.start()

    def on_main_button(self):
        if self.active.is_set():
            self.stop()
            return
        if self.countdown_job is not None:  # anuluj odliczanie
            self.root.after_cancel(self.countdown_job)
            self.countdown_job = None
            self._shown_state = None
            return
        if self.recording:
            self.update_hint("Najpierw zakończ nagrywanie (F8).", RED)
            return
        err = self.precheck()
        if err:
            self.update_hint(err, RED)
            return
        self.run_countdown(3)

    def run_countdown(self, n):
        if n == 0:
            self.countdown_job = None
            self._shown_state = None
            self.start()
            return
        self.main_btn.configure(text=f"Start za {n}…  (kliknij, aby anulować)")
        self.countdown_job = self.root.after(
            1000, lambda: self.run_countdown(n - 1))

    # ------------------------------------------------------ silnik ---
    def jit(self):
        j = self.jitter
        return 1.0 if j <= 0 else random.uniform(1.0 - j, 1.0 + j)

    def limit_reason(self):
        if self.limit and self.count >= self.limit:
            return "limit"
        if self.duration and \
                time.perf_counter() - self.run_start >= self.duration:
            return "time"
        return None

    def window_ok(self):
        if not (self.use_window and self.window_proc):
            return True
        now = time.perf_counter()
        if now - self._win_t > 0.1:
            self._win_ok = fg_process() == self.window_proc
            self._win_t = now
        return self._win_ok

    def wait_window(self):
        """0 = przerwano, 1 = ok, 2 = ok po pauzie."""
        resumed = False
        while self.active.is_set() and not self.quit:
            if self.window_ok():
                self.paused = False
                return 2 if resumed else 1
            self.paused = resumed = True
            time.sleep(0.05)
            r = self.limit_reason()
            if r:
                self.finish(r)
                return 0
        return 0

    def wait_until(self, t):
        """Czeka do chwili t (perf_counter). False = sesja przerwana."""
        while True:
            if not self.active.is_set() or self.quit:
                return False
            r = self.limit_reason()
            if r:
                self.finish(r)
                return False
            rem = t - time.perf_counter()
            if rem <= 0:
                return True
            if rem > 0.004:
                time.sleep(min(rem - 0.002, 0.02))

    def click(self, button):
        down, up, _ = BUTTONS[button]
        user32.mouse_event(down, 0, 0, 0, 0)
        user32.mouse_event(up, 0, 0, 0, 0)

    def run_clicker(self):
        next_t = time.perf_counter()
        while self.active.is_set() and not self.quit:
            st = self.wait_window()
            if not st:
                return
            if st == 2:
                next_t = time.perf_counter()
            if not self.wait_until(next_t):
                return
            if self.use_point:
                user32.SetCursorPos(self.point[0], self.point[1])
            burst = self.burst
            for i in range(burst):
                if self.limit and self.count >= self.limit:
                    break
                self.click(self.button)
                self.count += 1
                if i < burst - 1:
                    time.sleep(0.012)
            base = burst / self.cps
            interval = base * self.jit()
            next_t += interval
            t = time.perf_counter()
            if next_t < t - base * 5:  # zaległości: bez serii
                next_t = t + interval

    def run_macro(self):
        steps = list(self.macro)
        loops = 0
        while self.active.is_set() and not self.quit:
            for delay, x, y, b in steps:
                if not self.wait_window():
                    return
                if not self.wait_until(time.perf_counter()
                                       + delay * self.jit()):
                    return
                user32.SetCursorPos(x, y)
                self.click(b)
                self.count += 1
            loops += 1
            if self.repeats and loops >= self.repeats:
                self.finish("repeats")
                return
            if not self.wait_until(time.perf_counter()
                                   + self.gap / 1000.0 * self.jit()):
                return

    def worker(self):
        while not self.quit:
            if not self.active.wait(0.05):
                continue
            try:
                if self.use_macro and self.macro:
                    self.run_macro()
                else:
                    self.run_clicker()
            except Exception as exc:  # nie zabijaj watku
                self.active.clear()
                self.events.put(("msg", f"Błąd: {exc}"))
            self.paused = False

    def poller(self):
        prev = prev_rec = corner_armed = False
        while not self.quit:
            # F8: nagrywanie makra
            d = is_down(REC_VK)
            if d and not prev_rec and not self.capturing \
                    and self.pick_job is None:
                self.events.put(("rec_toggle", None))
            prev_rec = d
            if self.recording:
                self.sample_record()
            # klawisz startu
            vk = self.trigger_vk
            if not self.capturing and not self.recording \
                    and vk not in self._used:
                d = is_down(vk)
                if self.mode == "toggle":
                    if d and not prev:
                        self.toggle()
                else:
                    if d and not prev:
                        self.start()
                    elif not d and prev:
                        self.stop()
                prev = d
            else:
                prev = False
            # awaryjny STOP: kursor w lewym gornym rogu
            if self.active.is_set():
                x, y = cursor_pos()
                if x <= 1 and y <= 1:
                    if corner_armed and self.failsafe:
                        self.stop()
                        self.events.put(("failsafe", None))
                else:
                    corner_armed = True
            else:
                corner_armed = False
            time.sleep(0.005)

    # ----------------------------------------- zasobnik / powiadomienia ---
    def on_unmap(self, e):
        if e.widget is self.root and self.tray_enabled and not self.in_tray \
                and self.root.state() == "iconic":
            self.hide_to_tray()

    def window_hicon(self):
        for which in (0, 1, 2):  # ICON_SMALL, ICON_BIG, ICON_SMALL2
            h = user32.SendMessageW(self.hwnd, 0x7F, which, 0)
            if h:
                return h
        return user32.LoadIconW(None, ctypes.c_void_p(32512))

    def hide_to_tray(self):
        try:
            if self.tray is None:
                self.tray = TrayIcon(lambda name: self.events.put(
                    ("tray", name)))
            if not self.tray.ok:
                self.tray_enabled = False
                self.update_hint("Nie udało się utworzyć ikony w zasobniku.",
                                 RED)
                return
            self.root.withdraw()
            self.in_tray = True
            self.tray.add(self.window_hicon(), "FastClicker")
        except Exception:
            self.in_tray = False
            self.root.deiconify()

    def show_from_tray(self):
        if self.tray is not None:
            self.tray.remove()
        self.in_tray = False
        self.root.deiconify()
        self.root.state("normal")
        self.root.lift()

    def notify(self, text, color, beep=True):
        self.update_hint(text, color)
        if self.sound and beep and winsound is not None:
            try:
                winsound.MessageBeep(winsound.MB_ICONASTERISK)
            except Exception:
                pass
        if self.in_tray and self.tray is not None:
            self.tray.balloon("FastClicker", text)

    # ------------------------------------------- odswiezanie interfejsu ---
    def handle_event(self, kind, val):
        if kind == "captured":
            self.finish_capture(val)
        elif kind == "update":
            self.show_update(val)
        elif kind == "upd_prog":
            self.update_progress(*val)
        elif kind == "upd_done":
            self.run_installer(val)
        elif kind == "upd_err":
            self.update_failed(val)
        elif kind == "done":
            msgs = {
                "limit": f"Osiągnięto limit {self.limit} kliknięć.",
                "time": f"Upłynął limit czasu ({fmt_time(self.duration)}).",
                "repeats": f"Makro odtworzone {self.repeats} razy.",
            }
            self.notify(msgs.get(val, "Zakończono."), GREEN)
        elif kind == "msg":
            self.update_hint(val, RED)
        elif kind == "failsafe":
            self.notify("Awaryjny STOP: kursor w rogu ekranu.", AMBER)
        elif kind == "rec_toggle":
            if not self.update_required:
                self.toggle_record()
        elif kind == "tray":
            if val == "show":
                self.show_from_tray()
            elif val == "toggle":
                self.toggle()
            elif val == "quit":
                self.on_close()

    def update_stats(self, act):
        if self.start_time is None:
            self.stats.configure(text="" if self.compact else "kliknięć")
            return
        now = time.perf_counter()
        end = now if act else (self.end_time or now)
        elapsed = max(end - self.start_time, 0.0)
        if act:
            if self._rate_session != self.start_time:
                self._rate_session = self.start_time
                self._rate_samples.clear()
            self._rate_samples.append((now, self.count))
            while len(self._rate_samples) > 2 and \
                    now - self._rate_samples[0][0] > 1.5:
                self._rate_samples.popleft()
            t0, c0 = self._rate_samples[0]
            self._last_rate = (self.count - c0) / (now - t0) \
                if now - t0 > 0.3 else self._last_rate
        else:
            self._last_rate = self.count / elapsed if elapsed > 0 else 0.0
        rate = f"{self._last_rate:.1f}".replace(".", ",")
        tail = f"{fmt_time(elapsed)}  ·  {rate}/s"
        self.stats.configure(
            text=tail if self.compact else f"kliknięć  ·  {tail}")

    def pump(self):
        try:
            while True:
                kind, val = self.events.get_nowait()
                self.handle_event(kind, val)
        except queue.Empty:
            pass

        act = self.active.is_set()
        if self.recording:
            state = "rec"
        elif act:
            state = "pause" if self.paused else "run"
        else:
            state = "idle"
        if state != self._shown_state:
            self._shown_state = state
            dot, text, fg = {
                "rec": (RED, "Nagrywam…", RED),
                "pause": (AMBER, "Pauza – inne okno", AMBER),
                "run": (GREEN, "Makro…" if self.use_macro and self.macro
                        else "Klikam…", GREEN),
                "idle": (MUTED, "Gotowy", MUTED),
            }[state]
            self.dot.itemconfig(self.dot_id, fill=dot)
            self.status.configure(text=text, fg=fg)
            if state in ("run", "pause"):
                self.main_btn.configure(text="STOP")
                self.main_btn.recolor(RED, RED_HI)
                self.root.title("FastClicker • klika")
            else:
                self.main_btn.configure(text="START (po 3 s)")
                self.main_btn.recolor(ACCENT, ACCENT_HI)
                self.root.title("FastClicker")
        self.counter.configure(text=f"{self.count:,}".replace(",", " "))
        self.update_stats(act)

        self._tick += 1
        if self.theme == "auto" and self._tick % 75 == 0:
            eff = resolve_theme("auto")
            if eff != self.theme_eff and self._anim_job is None:
                self.transition_to(eff)
        self.root.after(40, self.pump)

    # --------------------------------------------- wymagana aktualizacja ---
    def update_worker(self):
        time.sleep(2)
        while not self.quit:
            wait = 900  # blad sieci: sprobuj ponownie za 15 min
            try:
                info = check_update()
                if info:
                    self.events.put(("update", info))
                    return
                wait = 6 * 3600  # brak nowej wersji: sprawdz za 6 h
            except Exception:
                pass
            for _ in range(wait):
                if self.quit:
                    return
                time.sleep(1)

    def show_update(self, info):
        if self.update_win is not None:
            self.update_win.lift()
            return
        self.update_required = True
        self.update_info = info
        self.active.clear()
        if self.in_tray:
            self.show_from_tray()
        S = self.S
        W = S(420)
        top = tk.Toplevel(self.root)
        self.update_win = top
        top.configure(bg=BG)
        top.title("Wymagana aktualizacja")
        top.resizable(False, False)
        top.transient(self.root)
        top.protocol("WM_DELETE_WINDOW", self.on_close)  # X = zamknij program
        box = tk.Frame(top, bg=BG)
        box.pack(fill="both", expand=True, padx=S(22), pady=S(20))
        wrap = W - S(10)
        tk.Label(box, text="Wymagana aktualizacja", bg=BG, fg=TEXT,
                 font=(FONT, 14, "bold")).pack(anchor="w")
        tk.Label(box, bg=BG, fg=MUTED, font=(FONT, 9), justify="left",
                 wraplength=wrap,
                 text=f"Dostępna jest wersja {info['version']} (Twoja: "
                      f"{APP_VERSION}). Aby dalej korzystać z FastClickera, "
                      "zainstaluj aktualizację – to potrwa chwilę."
                 ).pack(anchor="w", pady=(S(6), S(10)))
        if info["notes"]:
            nb = tk.Frame(box, bg=CARD, highlightthickness=1,
                          highlightbackground=BORDER)
            nb.pack(fill="x", pady=(0, S(10)))
            tk.Label(nb, text=info["notes"], bg=CARD, fg=TEXT, anchor="w",
                     font=(FONT, 9), justify="left",
                     wraplength=wrap - S(24)).pack(fill="x", padx=S(12),
                                                   pady=S(10))
        self.upd_bar = tk.Canvas(box, height=S(6), bg=FIELD,
                                 highlightthickness=0)
        self.upd_bar.pack(fill="x", pady=(0, S(6)))
        self.upd_fill = self.upd_bar.create_rectangle(
            0, 0, 0, S(6), fill=ACCENT, outline="")
        self.upd_msg = tk.Label(box, text="", bg=BG, fg=MUTED, anchor="w",
                                font=(FONT, 9), justify="left", wraplength=wrap)
        self.upd_msg.pack(fill="x", pady=(0, S(10)))
        btns = tk.Frame(box, bg=BG)
        btns.pack(fill="x")
        self.upd_btn = FlatButton(btns, "Aktualizuj teraz", self.start_update,
                                  ACCENT, ACCENT_HI, pady=S(8),
                                  font=(FONT, 10, "bold"))
        self.upd_btn.pack(side="left", expand=True, fill="x", padx=(0, S(6)))
        FlatButton(btns, "Zamknij program", self.on_close, FIELD, BORDER,
                   fg=TEXT, pady=S(8), font=(FONT, 10, "bold")).pack(
            side="left", expand=True, fill="x")
        top.update_idletasks()
        w, h = W + S(44), top.winfo_reqheight()
        x = self.root.winfo_rootx() + (self.root.winfo_width() - w) // 2
        y = self.root.winfo_rooty() + S(60)
        top.geometry(f"{w}x{h}+{max(x, 0)}+{max(y, 0)}")
        try:
            top.update_idletasks()
            self.set_titlebar(user32.GetParent(top.winfo_id()))
            top.wait_visibility()
            top.grab_set()
        except tk.TclError:
            pass
        top.focus_force()

    def start_update(self):
        info = self.update_info
        if self.update_busy or not info:
            return
        if not FROZEN:  # uruchomione ze zrodel - nie ma czego instalowac
            webbrowser.open(info["page"])
            self.upd_msg.configure(
                text="Uruchomiono ze źródeł – pobierz instalator ze strony "
                     "wydania.", fg=AMBER)
            return
        self.update_busy = True
        self.upd_btn.configure(text="Pobieranie…")
        self.upd_msg.configure(text="Pobieranie aktualizacji…", fg=MUTED)

        def work():
            try:
                path = download_installer(info, lambda d, t: self.events.put(
                    ("upd_prog", (d, t))))
                self.events.put(("upd_done", path))
            except Exception as e:  # siec, suma kontrolna, dysk
                self.events.put(("upd_err", str(e) or e.__class__.__name__))
        threading.Thread(target=work, daemon=True).start()

    def update_progress(self, done, total):
        try:
            if total > 0:
                w = self.upd_bar.winfo_width()
                self.upd_bar.coords(self.upd_fill, 0, 0, w * done / total,
                                    self.S(6))
                self.upd_msg.configure(
                    text=f"Pobieranie… {done / 1e6:.1f} / {total / 1e6:.1f} MB")
        except tk.TclError:
            pass

    def update_failed(self, reason):
        self.update_busy = False
        try:
            self.upd_btn.configure(text="Spróbuj ponownie")
            self.upd_msg.configure(
                text=f"Nie udało się zaktualizować ({reason}). Możesz też "
                     f"pobrać instalator ręcznie: {REPO_URL}/releases/latest",
                fg=RED)
        except tk.TclError:
            pass

    def run_installer(self, path):
        try:
            self.upd_msg.configure(text="Uruchamianie instalatora…", fg=MUTED)
            if self._mutex:  # instalator nie moze czekac na ten proces
                kernel32.CloseHandle(self._mutex)
                self._mutex = None
            subprocess.Popen(
                [path, "/SILENT", "/CLOSEAPPLICATIONS", "/NORESTART",
                 "/SUPPRESSMSGBOXES"], close_fds=True,
                creationflags=0x00000008 | 0x00000200)  # DETACHED | NEW_GROUP
        except OSError as e:
            self.update_failed(str(e))
            return
        self.on_close()  # instalator uruchomi nowa wersje po zakonczeniu

    def on_close(self):
        self.quit = True
        self.active.clear()
        try:
            self.save_settings()
            if self.tray is not None:
                self.tray.remove()
                self.tray.close()
        finally:
            self.root.destroy()

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    App().run()