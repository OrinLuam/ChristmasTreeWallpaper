"""Win32 preview and Explorer desktop embedding for the wallpaper renderer."""

import ctypes as ct
from ctypes import wintypes as wt
import os
import sys


if sys.platform != "win32":
    raise OSError("The live desktop and preview window require Windows.")

user = ct.WinDLL("user32", use_last_error=True)
gdi = ct.WinDLL("gdi32", use_last_error=True)
kernel = ct.WinDLL("kernel32", use_last_error=True)
LRESULT = ct.c_ssize_t
CALLBACK = ct.WINFUNCTYPE(LRESULT, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)
ENUM_CALLBACK = ct.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)


class WNDCLASS(ct.Structure):
    _fields_ = [
        ("style", wt.UINT), ("proc", CALLBACK), ("class_extra", ct.c_int),
        ("window_extra", ct.c_int), ("instance", wt.HINSTANCE), ("icon", wt.HICON),
        ("cursor", wt.HANDLE), ("background", wt.HBRUSH), ("menu", wt.LPCWSTR),
        ("name", wt.LPCWSTR),
    ]


class PAINTSTRUCT(ct.Structure):
    _fields_ = [
        ("dc", wt.HDC), ("erase", wt.BOOL), ("rect", wt.RECT),
        ("restore", wt.BOOL), ("inc_update", wt.BOOL), ("reserved", wt.BYTE * 32),
    ]


class BITMAPINFOHEADER(ct.Structure):
    _fields_ = [
        ("size", wt.DWORD), ("width", wt.LONG), ("height", wt.LONG),
        ("planes", wt.WORD), ("bitcount", wt.WORD), ("compression", wt.DWORD),
        ("size_image", wt.DWORD), ("x_resolution", wt.LONG), ("y_resolution", wt.LONG),
        ("colors_used", wt.DWORD), ("colors_important", wt.DWORD),
    ]


def signature(dll, name, restype, *args):
    fn = getattr(dll, name)
    fn.argtypes, fn.restype = args, restype
    return fn


find_window = signature(user, "FindWindowW", wt.HWND, wt.LPCWSTR, wt.LPCWSTR)
find_child = signature(user, "FindWindowExW", wt.HWND, wt.HWND, wt.HWND, wt.LPCWSTR, wt.LPCWSTR)
enum_windows = signature(user, "EnumWindows", wt.BOOL, ENUM_CALLBACK, wt.LPARAM)
is_window = signature(user, "IsWindow", wt.BOOL, wt.HWND)
is_visible = signature(user, "IsWindowVisible", wt.BOOL, wt.HWND)
is_minimized = signature(user, "IsIconic", wt.BOOL, wt.HWND)
get_parent = signature(user, "GetParent", wt.HWND, wt.HWND)
get_client = signature(user, "GetClientRect", wt.BOOL, wt.HWND, ct.POINTER(wt.RECT))
screen_to_client = signature(user, "ScreenToClient", wt.BOOL, wt.HWND, ct.POINTER(wt.POINT))
get_metric = signature(user, "GetSystemMetrics", ct.c_int, ct.c_int)
send_timeout = signature(user, "SendMessageTimeoutW", LRESULT, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM,
                         wt.UINT, wt.UINT, ct.POINTER(ct.c_size_t))
register_class = signature(user, "RegisterClassW", wt.WORD, ct.POINTER(WNDCLASS))
unregister_class = signature(user, "UnregisterClassW", wt.BOOL, wt.LPCWSTR, wt.HINSTANCE)
module_handle = signature(kernel, "GetModuleHandleW", wt.HMODULE, wt.LPCWSTR)
console_window = signature(kernel, "GetConsoleWindow", wt.HWND)
load_cursor = signature(user, "LoadCursorW", wt.HANDLE, wt.HINSTANCE, ct.c_void_p)
create_window = signature(user, "CreateWindowExW", wt.HWND, wt.DWORD, wt.LPCWSTR, wt.LPCWSTR,
                          wt.DWORD, ct.c_int, ct.c_int, ct.c_int, ct.c_int, wt.HWND, wt.HMENU,
                          wt.HINSTANCE, ct.c_void_p)
def_window = signature(user, "DefWindowProcW", LRESULT, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)
set_pos = signature(user, "SetWindowPos", wt.BOOL, wt.HWND, wt.HWND, ct.c_int, ct.c_int,
                    ct.c_int, ct.c_int, wt.UINT)
layer_attributes = signature(user, "SetLayeredWindowAttributes", wt.BOOL, wt.HWND, wt.COLORREF,
                             wt.BYTE, wt.DWORD)
show_window = signature(user, "ShowWindow", wt.BOOL, wt.HWND, ct.c_int)
set_window_title = signature(user, "SetWindowTextW", wt.BOOL, wt.HWND, wt.LPCWSTR)
destroy_window = signature(user, "DestroyWindow", wt.BOOL, wt.HWND)
invalidate = signature(user, "InvalidateRect", wt.BOOL, wt.HWND, ct.POINTER(wt.RECT), wt.BOOL)
update_window = signature(user, "UpdateWindow", wt.BOOL, wt.HWND)
begin_paint = signature(user, "BeginPaint", wt.HDC, wt.HWND, ct.POINTER(PAINTSTRUCT))
end_paint = signature(user, "EndPaint", wt.BOOL, wt.HWND, ct.POINTER(PAINTSTRUCT))
fill_rect = signature(user, "FillRect", ct.c_int, wt.HDC, ct.POINTER(wt.RECT), wt.HBRUSH)
get_stock = signature(gdi, "GetStockObject", wt.HANDLE, ct.c_int)
stretch_mode = signature(gdi, "SetStretchBltMode", ct.c_int, wt.HDC, ct.c_int)
copy_dib = signature(gdi, "SetDIBitsToDevice", ct.c_int, wt.HDC, ct.c_int, ct.c_int,
                     wt.DWORD, wt.DWORD, ct.c_int, ct.c_int, wt.UINT, wt.UINT,
                     ct.c_char_p, ct.POINTER(BITMAPINFOHEADER), wt.UINT)
stretch_dib = signature(gdi, "StretchDIBits", ct.c_int, wt.HDC, ct.c_int, ct.c_int,
                        ct.c_int, ct.c_int, ct.c_int, ct.c_int, ct.c_int, ct.c_int,
                        ct.c_char_p, ct.POINTER(BITMAPINFOHEADER), wt.UINT, wt.DWORD)
peek_msg = signature(user, "PeekMessageW", wt.BOOL, ct.POINTER(wt.MSG), wt.HWND, wt.UINT, wt.UINT, wt.UINT)
translate_msg = signature(user, "TranslateMessage", wt.BOOL, ct.POINTER(wt.MSG))
dispatch_msg = signature(user, "DispatchMessageW", LRESULT, ct.POINTER(wt.MSG))
register_hotkey = signature(user, "RegisterHotKey", wt.BOOL, wt.HWND, ct.c_int, wt.UINT, wt.UINT)
unregister_hotkey = signature(user, "UnregisterHotKey", wt.BOOL, wt.HWND, ct.c_int)

PREVIEW_KEYS = {
    0x1B: "exit", 0x20: "toggle", 0x47: "toggle", 0x0D: "pinch",
    0x25: "previous", 0x27: "next", 0x54: "fist", 0x57: "wish", 0x4D: "music",
}
DESKTOP_KEYS = {0x51: "exit", 0x47: "toggle", 0x0D: "pinch",
                0x25: "previous", 0x27: "next", 0x54: "fist", 0x57: "wish", 0x4D: "music"}
PREVIEW_CONTROLS = "Space: gallery  ·  Enter: zoom  ·  Arrows: browse  ·  Esc: exit"


def desktop_host():
    """Return the desktop host and the sibling to put our window behind."""
    progman = find_window("Progman", None)
    if not progman:
        return None, None
    answer = ct.c_size_t()
    for wparam, lparam in ((0xD, 0), (0xD, 1), (0, 0)):
        send_timeout(progman, 0x052C, wparam, lparam, 0x0002, 500, ct.byref(answer))
        icons = find_child(progman, None, "SHELLDLL_DefView", None)
        if icons and find_child(progman, None, "WorkerW", None):
            return progman, icons
        hosts = []

        @ENUM_CALLBACK
        def collect(hwnd, _):
            if find_child(hwnd, None, "SHELLDLL_DefView", None):
                hosts.append(hwnd)
            return True

        enum_windows(collect, 0)
        for host in hosts:
            worker = find_child(None, host, "WorkerW", None)
            if worker and is_visible(worker) and not find_child(worker, None, "SHELLDLL_DefView", None):
                return worker, None
    return None, None


class WallpaperWindow:
    def __init__(self, desktop):
        self.requested_desktop = desktop
        self.handle = self.host = None
        self.running = True
        self.registered = []
        self.events = []
        self.pixels = self.info = None
        self.instance = module_handle(None)
        self.class_name = f"ChristmasTreeWallpaper_{os.getpid()}"
        self.proc = CALLBACK(self.process)

    def __enter__(self):
        try:
            try:
                signature(user, "SetProcessDpiAwarenessContext", wt.BOOL, ct.c_void_p)(ct.c_void_p(-4))
            except AttributeError:
                signature(user, "SetProcessDPIAware", wt.BOOL)()
            window_class = WNDCLASS(0, self.proc, 0, 0, self.instance, None,
                                    load_cursor(None, 32512), None, None, self.class_name)
            if not register_class(ct.byref(window_class)):
                raise ct.WinError(ct.get_last_error())
            if self.requested_desktop:
                self.host, behind = desktop_host()
                if self.host:
                    try:
                        self.open_desktop(behind)
                    except OSError as exc:
                        self.close_window()
                        self.host = None
                        self.running = True
                        print(f"Explorer could not attach the wallpaper. Opening preview: {exc}", file=sys.stderr)
                else:
                    print("Explorer desktop layer unavailable. Opening a preview window.", file=sys.stderr)
            if not self.host:
                self.open_preview()
            return self
        except BaseException:
            self.__exit__(None, None, None)
            raise

    def open_desktop(self, behind):
        screen = (max(1, get_metric(0)), max(1, get_metric(1)))
        origin = wt.POINT()
        if not screen_to_client(self.host, ct.byref(origin)):
            raise ct.WinError(ct.get_last_error())
        ex_style = 0x08000020 | (0x00080000 if behind else 0)
        self.handle = create_window(ex_style, self.class_name, "Christmas Tree Wallpaper",
                                    0x40000000, origin.x, origin.y, *screen,
                                    self.host, None, self.instance, None)
        if not self.handle:
            raise ct.WinError(ct.get_last_error())
        if behind and not layer_attributes(self.handle, 0, 255, 0x00000002):
            raise ct.WinError(ct.get_last_error())
        # Keep a way to exit when a global hotkey is reserved by another app.
        for vk, action in DESKTOP_KEYS.items():
            if register_hotkey(self.handle, vk, 0x4003, vk):
                self.registered.append(vk)
                if action == "music":
                    print("Ctrl+Alt+M toggles background music.")
            elif action == "music":
                if register_hotkey(self.handle, vk, 0x4007, vk):
                    self.registered.append(vk)
                    print("Ctrl+Alt+Shift+M toggles background music.")
                else:
                    print("Desktop music shortcuts unavailable.", file=sys.stderr)
            elif action == "exit":
                if not console_window():
                    raise OSError("Global exit shortcut unavailable and no console is attached.")
                print("Ctrl+Alt+Q unavailable. Press Ctrl+C in the launcher window to exit.", file=sys.stderr)
            else:
                print(f"Desktop shortcut unavailable (virtual key {vk}).", file=sys.stderr)
        if not set_pos(self.handle, behind or 1, origin.x, origin.y, *screen, 0x0010 | 0x0040):
            raise ct.WinError(ct.get_last_error())
        if get_parent(self.handle) != self.host:
            raise RuntimeError("Explorer did not retain the wallpaper window.")
        print("Desktop wallpaper active.")
        if 0x51 in self.registered:
            print("Ctrl+Alt+Q exits.")
        if 0x47 in self.registered:
            print("Ctrl+Alt+G opens photos.")

    def open_preview(self):
        sw, sh = get_metric(0), get_metric(1)
        width, height = min(1180, int(sw * .86)), min(720, int(sh * .84))
        title = f"Christmas Tree  |  M: music  ·  {PREVIEW_CONTROLS}"
        self.handle = create_window(0, self.class_name, title, 0x00CF0000,
                                    (sw - width) // 2, (sh - height) // 2, width, height,
                                    None, None, self.instance, None)
        if not self.handle:
            raise ct.WinError(ct.get_last_error())
        show_window(self.handle, 5)

    def set_music_state(self, playing):
        state = "on" if playing else "off"
        if self.host:
            print(f"Background music: {state}.")
        else:
            title = f"Christmas Tree  |  M: music {state}  ·  {PREVIEW_CONTROLS}"
            set_window_title(self.handle, title)

    def client_size(self):
        rect = wt.RECT()
        if not get_client(self.handle, ct.byref(rect)):
            raise ct.WinError(ct.get_last_error())
        return max(1, rect.right), max(1, rect.bottom)

    def __exit__(self, *_):
        self.close_window()
        unregister_class(self.class_name, self.instance)

    def close_window(self):
        if self.handle and is_window(self.handle):
            for vk in self.registered:
                unregister_hotkey(self.handle, vk)
            destroy_window(self.handle)
        self.handle = None
        self.registered.clear()

    def process(self, hwnd, msg, wparam, lparam):
        if msg in (0x0010, 0x0002):  # WM_CLOSE and WM_DESTROY
            self.running = False
            return 0
        if msg == 0x0014:  # WM_ERASEBKGND
            return 1
        if msg == 0x007E and self.host:  # WM_DISPLAYCHANGE
            origin = wt.POINT()
            if screen_to_client(self.host, ct.byref(origin)):
                set_pos(hwnd, None, origin.x, origin.y, get_metric(0), get_metric(1),
                        0x0004 | 0x0010)
            return 0
        if msg == 0x000F:  # WM_PAINT
            paint = PAINTSTRUCT()
            dc = begin_paint(hwnd, ct.byref(paint))
            try:
                if dc:
                    self.paint(hwnd, dc)
            finally:
                end_paint(hwnd, ct.byref(paint))
            return 0
        action = None
        if msg == 0x0312:  # WM_HOTKEY
            action = DESKTOP_KEYS.get(wparam)
        elif msg == 0x0100 and not self.host and not lparam & (1 << 30):  # WM_KEYDOWN
            action = PREVIEW_KEYS.get(wparam)
        if action == "exit":
            self.running = False
            return 0
        if action:
            self.events.append(action)
            return 0
        return def_window(hwnd, msg, wparam, lparam)

    def paint(self, hwnd, dc):
        rect = wt.RECT()
        if not get_client(hwnd, ct.byref(rect)):
            return
        if not self.pixels:
            fill_rect(dc, ct.byref(rect), get_stock(4))
            return
        source_w, source_h = self.info.width, -self.info.height
        if (source_w, source_h) == (rect.right, rect.bottom):
            copy_dib(dc, 0, 0, source_w, source_h, 0, 0, 0, source_h,
                     self.pixels, ct.byref(self.info), 0)
            return
        scale = min(rect.right / source_w, rect.bottom / source_h)
        width, height = round(source_w * scale), round(source_h * scale)
        if width < rect.right or height < rect.bottom:
            fill_rect(dc, ct.byref(rect), get_stock(4))
        if width and height:
            stretch_mode(dc, 4)
            stretch_dib(dc, (rect.right - width) // 2, (rect.bottom - height) // 2, width, height,
                        0, 0, source_w, source_h, self.pixels, ct.byref(self.info), 0, 0x00CC0020)

    def poll(self, messages):
        msg = wt.MSG()
        while peek_msg(ct.byref(msg), None, 0, 0, 1):
            if msg.message == 0x0012:  # WM_QUIT
                self.running = False
                break
            translate_msg(ct.byref(msg))
            dispatch_msg(ct.byref(msg))
        for event in self.events:
            messages.put(event)
        self.events.clear()
        return self.running

    def host_intact(self):
        return bool(is_window(self.handle) and
                    (not self.host or (is_window(self.host) and get_parent(self.handle) == self.host)))

    def visible(self):
        return bool(is_visible(self.handle) and not is_minimized(self.handle))

    def present(self, frame):
        if self.info is None or (self.info.width, -self.info.height) != frame.size:
            self.info = BITMAPINFOHEADER(ct.sizeof(BITMAPINFOHEADER), frame.width, -frame.height, 1, 24)
        stride = (frame.width * 3 + 3) & ~3
        self.pixels = frame.tobytes("raw", "BGR", stride)
        invalidate(self.handle, None, False)
        update_window(self.handle)
