"""Application entrypoint for Waydroid Gaming."""

from __future__ import annotations

import ctypes
import os
import sys
import time
from pathlib import Path


def main() -> int:
    os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")
    os.environ.setdefault("QT_QPA_PLATFORM", "xcb")

    try:
        from PySide6.QtCore import QEvent, QFileSystemWatcher, QPoint, QRect, QSize, Qt, QTimer, QUrl
        from PySide6.QtGui import QColor, QCursor, QFont, QGuiApplication, QIcon, QImage, QKeySequence, QPainter, QPen, QShortcut
        from PySide6.QtOpenGL import QOpenGLBuffer, QOpenGLShader, QOpenGLShaderProgram, QOpenGLWindow
        from PySide6.QtQuick import QQuickView
        from PySide6.QtWidgets import (
            QApplication,
            QCheckBox,
            QComboBox,
            QDialog,
            QDoubleSpinBox,
            QFileDialog,
            QFormLayout,
            QFrame,
            QHBoxLayout,
            QInputDialog,
            QLabel,
            QListWidget,
            QListWidgetItem,
            QMessageBox,
            QPlainTextEdit,
            QPushButton,
            QStackedLayout,
            QVBoxLayout,
            QWidget,
        )
    except ImportError as exc:
        print(
            "PySide6 is required to run Waydroid Gaming UI.\n"
            "Install on Ubuntu/Debian: sudo apt install python3-pyside6.qtqml "
            "python3-pyside6.qtquick python3-pyside6.qtquickcontrols2 python3-pyside6.qtgui "
            "python3-pyside6.qtwidgets qml6-module-qtquick-controls qml6-module-qtquick-dialogs qml6-module-qtquick-layouts\n"
            f"Details: {exc}",
            file=sys.stderr,
        )
        return 1

    from waydroid_gaming.backend.resolution_manager import detect_monitor_resolution
    from waydroid_gaming.backend.waydroid_service import clean_user_waydroid_desktop_entries
    from waydroid_gaming.ui.bridge import AppBridge
    from waydroid_gaming.window.gaming_window import FpsBenchmarkCounter

    clean_user_waydroid_desktop_entries()
    user_apps_dir = Path.home() / ".local" / "share" / "applications"
    user_apps_dir.mkdir(parents=True, exist_ok=True)

    runtime_dir = Path(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}"))
    for stale in ("wayland-waydroid-gaming", "wayland-waydroid-gaming.lock"):
        p = runtime_dir / stale
        if p.exists():
            try:
                p.unlink()
            except OSError:
                pass

    app = QApplication(sys.argv)
    app.setApplicationName("Waydroid Gaming")
    app.setOrganizationName("BNJ")

    desktop_watcher = QFileSystemWatcher([str(user_apps_dir)], app)
    desktop_watcher.directoryChanged.connect(lambda _p: clean_user_waydroid_desktop_entries())

    assets_dir = Path(__file__).resolve().parent / "ui" / "assets"
    icon_path = assets_dir / "waydroid-gaming.png"
    if icon_path.is_file():
        app.setWindowIcon(QIcon(str(icon_path)))

    bridge = AppBridge(app)
    screen = app.primaryScreen()
    if screen is not None:
        sz = screen.size()
        mw, mh = detect_monitor_resolution(
            preferred_connector=screen.name(),
            fallback_w=int(sz.width()),
            fallback_h=int(sz.height()),
        )
        bridge.set_monitor_size(mw, mh)
    app.aboutToQuit.connect(bridge.shutdown)

    qml_dir = Path(__file__).resolve().parent / "ui" / "qml"

    # ---- X11 structures & helper for embedded XComposite + XShm capture & input ----
    class _XImage(ctypes.Structure):
        _fields_ = [
            ("width", ctypes.c_int),
            ("height", ctypes.c_int),
            ("xoffset", ctypes.c_int),
            ("format", ctypes.c_int),
            ("data", ctypes.c_void_p),
            ("byte_order", ctypes.c_int),
            ("bitmap_unit", ctypes.c_int),
            ("bitmap_bit_order", ctypes.c_int),
            ("bitmap_pad", ctypes.c_int),
            ("depth", ctypes.c_int),
            ("bytes_per_line", ctypes.c_int),
            ("bits_per_pixel", ctypes.c_int),
        ]

    class _XShmSegmentInfo(ctypes.Structure):
        _fields_ = [
            ("shmseg", ctypes.c_ulong),
            ("shmid", ctypes.c_int),
            ("shmaddr", ctypes.c_void_p),
            ("readOnly", ctypes.c_int),
        ]

    class _XButtonEvent(ctypes.Structure):
        _fields_ = [
            ("type", ctypes.c_int),
            ("serial", ctypes.c_ulong),
            ("send_event", ctypes.c_int),
            ("display", ctypes.c_void_p),
            ("window", ctypes.c_ulong),
            ("root", ctypes.c_ulong),
            ("subwindow", ctypes.c_ulong),
            ("time", ctypes.c_ulong),
            ("x", ctypes.c_int),
            ("y", ctypes.c_int),
            ("x_root", ctypes.c_int),
            ("y_root", ctypes.c_int),
            ("state", ctypes.c_uint),
            ("button", ctypes.c_uint),
            ("same_screen", ctypes.c_int),
        ]

    class _XMotionEvent(ctypes.Structure):
        _fields_ = [
            ("type", ctypes.c_int),
            ("serial", ctypes.c_ulong),
            ("send_event", ctypes.c_int),
            ("display", ctypes.c_void_p),
            ("window", ctypes.c_ulong),
            ("root", ctypes.c_ulong),
            ("subwindow", ctypes.c_ulong),
            ("time", ctypes.c_ulong),
            ("x", ctypes.c_int),
            ("y", ctypes.c_int),
            ("x_root", ctypes.c_int),
            ("y_root", ctypes.c_int),
            ("state", ctypes.c_uint),
            ("is_hint", ctypes.c_char),
            ("same_screen", ctypes.c_int),
        ]

    class _XKeyEvent(ctypes.Structure):
        _fields_ = [
            ("type", ctypes.c_int),
            ("serial", ctypes.c_ulong),
            ("send_event", ctypes.c_int),
            ("display", ctypes.c_void_p),
            ("window", ctypes.c_ulong),
            ("root", ctypes.c_ulong),
            ("subwindow", ctypes.c_ulong),
            ("time", ctypes.c_ulong),
            ("x", ctypes.c_int),
            ("y", ctypes.c_int),
            ("x_root", ctypes.c_int),
            ("y_root", ctypes.c_int),
            ("state", ctypes.c_uint),
            ("keycode", ctypes.c_uint),
            ("same_screen", ctypes.c_int),
        ]

    class _XEvent(ctypes.Union):
        _fields_ = [
            ("type", ctypes.c_int),
            ("xbutton", _XButtonEvent),
            ("xmotion", _XMotionEvent),
            ("xkey", _XKeyEvent),
            ("pad", ctypes.c_long * 24),
        ]

    class _X11CompositedBridge:
        """Embeds Weston inside host, redirects rendering offscreen via XComposite, and reads frames via XShm."""

        def __init__(self) -> None:
            self.x11 = ctypes.CDLL("libX11.so.6")
            self.xcomp = ctypes.CDLL("libXcomposite.so.1")
            self.xext = ctypes.CDLL("libXext.so.6")
            self.xfixes = ctypes.CDLL("libXfixes.so.3")
            self.libc = ctypes.CDLL("libc.so.6")
            try:
                self.xdamage = ctypes.CDLL("libXdamage.so.1")
            except OSError:
                self.xdamage = None
            try:
                self.glx = ctypes.CDLL("libGLX.so.0")
                self.gl = ctypes.CDLL("libGL.so.1")
            except OSError:
                self.glx = None
                self.gl = None

            # Install non-fatal X11 error handler so transient BadDrawable/BadMatch on restart never crashes
            self._err_cb_type = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)
            self._err_cb = self._err_cb_type(lambda _dpy, _ev: 0)
            self.x11.XSetErrorHandler.argtypes = [self._err_cb_type]
            self.x11.XSetErrorHandler.restype = ctypes.c_void_p
            self.x11.XSetErrorHandler(self._err_cb)

            self.x11.XOpenDisplay.restype = ctypes.c_void_p
            self.x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
            self.x11.XCloseDisplay.argtypes = [ctypes.c_void_p]
            self.x11.XDefaultScreen.argtypes = [ctypes.c_void_p]
            self.x11.XDefaultRootWindow.restype = ctypes.c_ulong
            self.x11.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
            self.x11.XDefaultVisual.restype = ctypes.c_void_p
            self.x11.XDefaultVisual.argtypes = [ctypes.c_void_p, ctypes.c_int]
            self.x11.XDefaultDepth.argtypes = [ctypes.c_void_p, ctypes.c_int]
            self.x11.XGetGeometry.argtypes = [
                ctypes.c_void_p, ctypes.c_ulong,
                ctypes.POINTER(ctypes.c_ulong), ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_int),
                ctypes.POINTER(ctypes.c_uint), ctypes.POINTER(ctypes.c_uint),
                ctypes.POINTER(ctypes.c_uint), ctypes.POINTER(ctypes.c_uint),
            ]
            self.x11.XGetGeometry.restype = ctypes.c_int
            self.x11.XWithdrawWindow.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int]
            self.x11.XReparentWindow.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_int, ctypes.c_int]
            self.x11.XResizeWindow.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_uint, ctypes.c_uint]
            self.x11.XMapWindow.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
            self.x11.XLowerWindow.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
            self.x11.XFreePixmap.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
            self.x11.XSync.argtypes = [ctypes.c_void_p, ctypes.c_int]
            self.x11.XFlush.argtypes = [ctypes.c_void_p]
            self.x11.XPending.argtypes = [ctypes.c_void_p]
            self.x11.XPending.restype = ctypes.c_int
            self.x11.XNextEvent.argtypes = [ctypes.c_void_p, ctypes.POINTER(_XEvent)]
            self.x11.XDestroyImage.argtypes = [ctypes.c_void_p]
            self.x11.XSendEvent.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int, ctypes.c_long, ctypes.POINTER(_XEvent)]
            self.x11.XQueryTree.argtypes = [
                ctypes.c_void_p,
                ctypes.c_ulong,
                ctypes.POINTER(ctypes.c_ulong),
                ctypes.POINTER(ctypes.c_ulong),
                ctypes.POINTER(ctypes.c_void_p),
                ctypes.POINTER(ctypes.c_uint),
            ]
            self.x11.XFree.argtypes = [ctypes.c_void_p]

            self.xcomp.XCompositeRedirectWindow.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int]
            self.xcomp.XCompositeNameWindowPixmap.restype = ctypes.c_ulong
            self.xcomp.XCompositeNameWindowPixmap.argtypes = [ctypes.c_void_p, ctypes.c_ulong]

            self.xfixes.XFixesCreateRegion.restype = ctypes.c_ulong
            self.xfixes.XFixesCreateRegion.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int]
            self.xfixes.XFixesSetWindowShapeRegion.argtypes = [
                ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_ulong
            ]
            self.xfixes.XFixesDestroyRegion.argtypes = [ctypes.c_void_p, ctypes.c_ulong]

            self.xext.XShmCreateImage.restype = ctypes.POINTER(_XImage)
            self.xext.XShmCreateImage.argtypes = [
                ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint, ctypes.c_int, ctypes.c_void_p,
                ctypes.POINTER(_XShmSegmentInfo), ctypes.c_uint, ctypes.c_uint,
            ]
            self.xext.XShmAttach.argtypes = [ctypes.c_void_p, ctypes.POINTER(_XShmSegmentInfo)]
            self.xext.XShmDetach.argtypes = [ctypes.c_void_p, ctypes.POINTER(_XShmSegmentInfo)]
            self.xext.XShmGetImage.argtypes = [
                ctypes.c_void_p, ctypes.c_ulong, ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_ulong,
            ]

            self.libc.shmget.argtypes = [ctypes.c_int, ctypes.c_size_t, ctypes.c_int]
            self.libc.shmat.restype = ctypes.c_void_p
            self.libc.shmat.argtypes = [ctypes.c_int, ctypes.c_void_p, ctypes.c_int]
            self.libc.shmdt.argtypes = [ctypes.c_void_p]
            self.libc.shmctl.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_void_p]

            if self.xdamage is not None:
                self.xdamage.XDamageQueryExtension.argtypes = [
                    ctypes.c_void_p, ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_int)
                ]
                self.xdamage.XDamageQueryExtension.restype = ctypes.c_int
                self.xdamage.XDamageCreate.restype = ctypes.c_ulong
                self.xdamage.XDamageCreate.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int]
                self.xdamage.XDamageDestroy.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
                self.xdamage.XDamageSubtract.argtypes = [
                    ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong
                ]

            if self.glx is not None and self.gl is not None:
                self.glx.glXGetCurrentDisplay.restype = ctypes.c_void_p
                self.glx.glXGetFBConfigs.restype = ctypes.POINTER(ctypes.c_void_p)
                self.glx.glXGetFBConfigs.argtypes = [
                    ctypes.c_void_p, ctypes.c_int, ctypes.POINTER(ctypes.c_int)
                ]
                self.glx.glXGetFBConfigAttrib.argtypes = [
                    ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.POINTER(ctypes.c_int)
                ]
                self.glx.glXGetProcAddressARB.restype = ctypes.c_void_p
                self.glx.glXGetProcAddressARB.argtypes = [ctypes.c_char_p]
                self.glx.glXCreatePixmap.restype = ctypes.c_ulong
                self.glx.glXCreatePixmap.argtypes = [
                    ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(ctypes.c_int)
                ]
                self.glx.glXDestroyPixmap.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
                self.gl.glClearColor.argtypes = [ctypes.c_float, ctypes.c_float, ctypes.c_float, ctypes.c_float]
                self.gl.glClear.argtypes = [ctypes.c_uint]
                self.gl.glViewport.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int]
                self.gl.glGenTextures.argtypes = [ctypes.c_int, ctypes.POINTER(ctypes.c_uint)]
                self.gl.glDeleteTextures.argtypes = [ctypes.c_int, ctypes.POINTER(ctypes.c_uint)]
                self.gl.glBindTexture.argtypes = [ctypes.c_uint, ctypes.c_uint]
                self.gl.glTexParameteri.argtypes = [ctypes.c_uint, ctypes.c_uint, ctypes.c_int]
                self.gl.glDrawArrays.argtypes = [ctypes.c_uint, ctypes.c_int, ctypes.c_int]

            self._dpy = None
            self._shminfo = None
            self._ximg = None
            self._shm_view = None
            self._shm_w = 0
            self._shm_h = 0
            self._damage_id = 0
            self._damage_ev_base = -1
            self._damage_win_id = 0

        def _ensure_dpy(self):
            if not self._dpy:
                self._dpy = self.x11.XOpenDisplay(None)
            return self._dpy

        def _ensure_shm(self, w: int, h: int) -> bool:
            if self._ximg and self._shm_w == w and self._shm_h == h:
                return True
            self._free_shm()
            dpy = self._ensure_dpy()
            if not dpy:
                return False
            scr = self.x11.XDefaultScreen(dpy)
            vis = self.x11.XDefaultVisual(dpy, scr)
            depth = self.x11.XDefaultDepth(dpy, scr)
            shminfo = _XShmSegmentInfo()
            ximg = self.xext.XShmCreateImage(dpy, vis, depth, 2, None, ctypes.byref(shminfo), w, h)
            if not ximg:
                return False
            size = ximg.contents.bytes_per_line * h
            shmid = self.libc.shmget(0, size, 0o1000 | 0o666)
            if shmid < 0:
                self.x11.XDestroyImage(ximg)
                return False
            addr = self.libc.shmat(shmid, None, 0)
            if not addr or addr == ctypes.c_void_p(-1).value:
                self.libc.shmctl(shmid, 0, None)
                self.x11.XDestroyImage(ximg)
                return False
            shminfo.shmid = shmid
            shminfo.shmaddr = addr
            shminfo.readOnly = 0
            ximg.contents.data = addr
            self.xext.XShmAttach(dpy, ctypes.byref(shminfo))
            self.x11.XSync(dpy, 0)
            self._shminfo = shminfo
            self._ximg = ximg
            self._shm_view = memoryview((ctypes.c_ubyte * size).from_address(addr))
            self._shm_w = w
            self._shm_h = h
            return True

        def _free_shm(self) -> None:
            if self._shm_view is not None:
                try:
                    self._shm_view.release()
                except Exception:
                    pass
                self._shm_view = None
            if self._dpy and self._shminfo is not None:
                try:
                    self.xext.XShmDetach(self._dpy, ctypes.byref(self._shminfo))
                except Exception:
                    pass
            if self._ximg:
                try:
                    self._ximg.contents.data = None  # owned by shmat, do not let XDestroyImage free() it
                    self.x11.XDestroyImage(self._ximg)
                except Exception:
                    pass
            if self._shminfo is not None:
                try:
                    if self._shminfo.shmaddr:
                        self.libc.shmdt(self._shminfo.shmaddr)
                    if self._shminfo.shmid >= 0:
                        self.libc.shmctl(self._shminfo.shmid, 0, None)
                except Exception:
                    pass
            self._shminfo = None
            self._ximg = None
            self._shm_w = 0
            self._shm_h = 0

        def get_parent(self, win_id: int) -> int:
            dpy = self._ensure_dpy()
            if not dpy:
                return 0
            root = ctypes.c_ulong(0)
            parent = ctypes.c_ulong(0)
            children = ctypes.c_void_p(0)
            nchildren = ctypes.c_uint(0)
            ok = self.x11.XQueryTree(
                dpy, win_id, ctypes.byref(root), ctypes.byref(parent), ctypes.byref(children), ctypes.byref(nchildren)
            )
            if children.value:
                self.x11.XFree(children)
            return int(parent.value) if ok else 0

        def reparent_redirected(self, child_id: int, parent_id: int, w: int, h: int) -> bool:
            dpy = self._ensure_dpy()
            if not dpy:
                return False
            scr = self.x11.XDefaultScreen(dpy)
            self.x11.XWithdrawWindow(dpy, child_id, scr)
            self.x11.XSync(dpy, 0)
            time.sleep(0.12)
            self.x11.XReparentWindow(dpy, child_id, parent_id, 0, 0)
            self.x11.XResizeWindow(dpy, child_id, max(1, w), max(1, h))
            self.x11.XMapWindow(dpy, child_id)
            self.x11.XLowerWindow(dpy, child_id)
            self.xcomp.XCompositeRedirectWindow(dpy, child_id, 1)  # CompositeRedirectManual
            # Make Weston window 100% click-through so X11 never hides host cursor or fires wl_pointer
            empty_reg = self.xfixes.XFixesCreateRegion(dpy, None, 0)
            self.xfixes.XFixesSetWindowShapeRegion(dpy, child_id, 2, 0, 0, empty_reg)  # ShapeInput = 2
            self.xfixes.XFixesDestroyRegion(dpy, empty_reg)
            self.x11.XSync(dpy, 0)
            return self.get_parent(child_id) == parent_id

        def capture_frame(self, win_id: int, w: int, h: int) -> QImage | None:
            dpy = self._ensure_dpy()
            if not dpy:
                return None
            pix = self.xcomp.XCompositeNameWindowPixmap(dpy, win_id)
            if not pix:
                return None
            try:
                root = ctypes.c_ulong(0)
                gx = ctypes.c_int(0)
                gy = ctypes.c_int(0)
                gw = ctypes.c_uint(0)
                gh = ctypes.c_uint(0)
                gbw = ctypes.c_uint(0)
                gd = ctypes.c_uint(0)
                if not self.x11.XGetGeometry(
                    dpy, pix, ctypes.byref(root), ctypes.byref(gx), ctypes.byref(gy),
                    ctypes.byref(gw), ctypes.byref(gh), ctypes.byref(gbw), ctypes.byref(gd),
                ):
                    return None
                pw, ph = int(gw.value), int(gh.value)
                if pw <= 0 or ph <= 0 or not self._ensure_shm(pw, ph):
                    return None
                ok = self.xext.XShmGetImage(dpy, pix, self._ximg, 0, 0, 0xFFFFFFFF)
                if not ok:
                    return None
                bpl = self._ximg.contents.bytes_per_line
                qview = QImage(self._shm_view, pw, ph, bpl, QImage.Format.Format_RGB32)
                return qview.copy()
            finally:
                self.x11.XFreePixmap(dpy, pix)

        def send_mouse(self, win_id: int, ev_type: int, x: int, y: int, button: int = 1, state: int = 0) -> None:
            dpy = self._ensure_dpy()
            if not dpy:
                return
            root = self.x11.XDefaultRootWindow(dpy)
            ev = _XEvent()
            if ev_type in (4, 5):  # ButtonPress / ButtonRelease
                ev.xbutton.type = ev_type
                ev.xbutton.display = dpy
                ev.xbutton.window = win_id
                ev.xbutton.root = root
                ev.xbutton.x = x
                ev.xbutton.y = y
                ev.xbutton.x_root = x
                ev.xbutton.y_root = y
                ev.xbutton.button = button
                ev.xbutton.state = state
                ev.xbutton.same_screen = 1
                mask = (1 << 2) if ev_type == 4 else (1 << 3)
            else:  # MotionNotify = 6
                ev.xmotion.type = 6
                ev.xmotion.display = dpy
                ev.xmotion.window = win_id
                ev.xmotion.root = root
                ev.xmotion.x = x
                ev.xmotion.y = y
                ev.xmotion.x_root = x
                ev.xmotion.y_root = y
                ev.xmotion.state = state
                ev.xmotion.same_screen = 1
                mask = 1 << 6
            self.x11.XSendEvent(dpy, win_id, 0, mask, ctypes.byref(ev))
            self.x11.XFlush(dpy)

        def send_key(self, win_id: int, is_press: bool, native_scan_or_keycode: int, mods: int = 0) -> None:
            dpy = self._ensure_dpy()
            if not dpy or not native_scan_or_keycode:
                return
            root = self.x11.XDefaultRootWindow(dpy)
            ev = _XEvent()
            ev.xkey.type = 2 if is_press else 3
            ev.xkey.display = dpy
            ev.xkey.window = win_id
            ev.xkey.root = root
            ev.xkey.keycode = native_scan_or_keycode
            ev.xkey.state = mods
            ev.xkey.same_screen = 1
            mask = (1 << 0) if is_press else (1 << 1)
            self.x11.XSendEvent(dpy, win_id, 0, mask, ctypes.byref(ev))
            self.x11.XFlush(dpy)

        def create_damage(self, win_id: int) -> bool:
            self.destroy_damage()
            if self.xdamage is None or not win_id:
                return False
            dpy = self._ensure_dpy()
            if not dpy:
                return False
            if self._damage_ev_base < 0:
                ev_base = ctypes.c_int(0)
                err_base = ctypes.c_int(0)
                if not self.xdamage.XDamageQueryExtension(dpy, ctypes.byref(ev_base), ctypes.byref(err_base)):
                    return False
                self._damage_ev_base = int(ev_base.value)
            # XDamageReportNonEmpty (3): compact single notification per dirty cycle
            dmg = self.xdamage.XDamageCreate(dpy, win_id, 3)
            if not dmg:
                return False
            self._damage_id = int(dmg)
            self._damage_win_id = int(win_id)
            self.x11.XFlush(dpy)
            return True

        def destroy_damage(self) -> None:
            if self.xdamage is not None and self._dpy and self._damage_id:
                try:
                    self.xdamage.XDamageDestroy(self._dpy, self._damage_id)
                    self.x11.XFlush(self._dpy)
                except Exception:
                    pass
            self._damage_id = 0
            self._damage_win_id = 0

        def has_damage(self) -> bool:
            return bool(self._damage_id and self._damage_ev_base >= 0)

        def consume_damage(self) -> bool:
            if not self._dpy or not self._damage_id:
                return False
            damaged = False
            ev = _XEvent()
            while self.x11.XPending(self._dpy) > 0:
                self.x11.XNextEvent(self._dpy, ctypes.byref(ev))
                if int(ev.type) == self._damage_ev_base:
                    damaged = True
            if damaged:
                self.xdamage.XDamageSubtract(self._dpy, self._damage_id, 0, 0)
                self.x11.XFlush(self._dpy)
            return damaged

        def close(self) -> None:
            self.destroy_damage()
            self._free_shm()
            if self._dpy:
                self.x11.XCloseDisplay(self._dpy)
                self._dpy = None

    x11_bridge = _X11CompositedBridge()
    app.aboutToQuit.connect(x11_bridge.close)

    def _qt_event_to_keyname(event) -> str:
        key = event.key()
        vk = int(event.nativeVirtualKey()) if hasattr(event, "nativeVirtualKey") else 0
        sc = int(event.nativeScanCode()) if hasattr(event, "nativeScanCode") else 0
        # Distinguish Left vs Right Shift/Ctrl/Alt on X11 (fallback to Left when unknown)
        if key == int(Qt.Key.Key_Shift):
            return "RShift" if (vk == 0xFFE2 or sc == 62) else "LShift"
        if key == int(Qt.Key.Key_Control):
            return "RCtrl" if (vk == 0xFFE4 or sc == 105) else "LCtrl"
        if key == int(Qt.Key.Key_Alt):
            return "RAlt" if (vk in (0xFFEA, 0xFE03) or sc == 108) else "LAlt"
        special = {
            int(Qt.Key.Key_Space): "Space",
            int(Qt.Key.Key_Tab): "Tab",
            int(Qt.Key.Key_Backtab): "Tab",
            int(Qt.Key.Key_Escape): "Esc",
            int(Qt.Key.Key_Return): "Enter",
            int(Qt.Key.Key_Enter): "Enter",
            int(Qt.Key.Key_Backspace): "Backspace",
            int(Qt.Key.Key_CapsLock): "CapsLock",
            int(Qt.Key.Key_Up): "Up",
            int(Qt.Key.Key_Down): "Down",
            int(Qt.Key.Key_Left): "Left",
            int(Qt.Key.Key_Right): "Right",
        }
        if key in special:
            return special[key]
        if int(Qt.Key.Key_F1) <= key <= int(Qt.Key.Key_F12):
            return f"F{key - int(Qt.Key.Key_F1) + 1}"
        if int(Qt.Key.Key_A) <= key <= int(Qt.Key.Key_Z):
            return chr(ord("A") + (key - int(Qt.Key.Key_A)))
        if int(Qt.Key.Key_0) <= key <= int(Qt.Key.Key_9):
            return chr(ord("0") + (key - int(Qt.Key.Key_0)))
        txt = QKeySequence(key).toString().strip()
        return txt if len(txt) <= 12 else ""

    def _qt_mouse_to_name(button) -> str:
        btn_map = {
            Qt.MouseButton.LeftButton: "MouseLeft",
            Qt.MouseButton.RightButton: "MouseRight",
            Qt.MouseButton.MiddleButton: "MouseMiddle",
            Qt.MouseButton.BackButton: "MouseBack",
            Qt.MouseButton.ForwardButton: "MouseForward",
            Qt.MouseButton.ExtraButton4: "MouseX4",
            Qt.MouseButton.ExtraButton5: "MouseX5",
        }
        return btn_map.get(button, "")

    class PillSwitch(QCheckBox):
        """Modern pill-shaped toggle switch checkbox for Keymapper ON/OFF."""

        def __init__(self, parent: QWidget | None = None) -> None:
            super().__init__(parent)
            self.setCursor(Qt.CursorShape.PointingHandCursor)
            self.setFixedSize(52, 28)

        def sizeHint(self) -> QSize:
            return QSize(52, 28)

        def hitButton(self, pos: QPoint) -> bool:
            return self.rect().contains(pos)

        def paintEvent(self, _event) -> None:
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            track_color = QColor("#2ED573") if self.isChecked() else QColor("#334155")
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(track_color)
            p.drawRoundedRect(1, 2, 50, 24, 12, 12)
            knob_x = 27 if self.isChecked() else 4
            p.setBrush(QColor("#F8FAFC"))
            p.drawEllipse(knob_x, 5, 18, 18)

    class KeyCaptureButton(QPushButton):
        """Click to capture any keyboard key or mouse button."""

        def __init__(self, on_captured, parent: QWidget | None = None) -> None:
            super().__init__(parent)
            self._on_captured = on_captured
            self._capturing = False
            self.setProperty("class", "actionBtn")
            self.clicked.connect(self._begin_capture)

        def _begin_capture(self) -> None:
            self._capturing = True
            self.setText(bridge.tr.get("keymapper.press_key", "Press any key or click..."))
            self.grabKeyboard()
            self.grabMouse()

        def _finish_capture(self, key_name: str | None) -> None:
            if not self._capturing:
                return
            self._capturing = False
            self.releaseKeyboard()
            self.releaseMouse()
            if key_name:
                self._on_captured(key_name)

        def event(self, ev) -> bool:
            # Intercept Tab/Backtab/ShortcutOverride before QDialog steals focus on Tab
            if self._capturing and ev.type() in (
                QEvent.Type.ShortcutOverride,
                QEvent.Type.KeyPress,
            ):
                if ev.type() == QEvent.Type.ShortcutOverride:
                    ev.accept()
                    return True
                self.keyPressEvent(ev)
                return True
            return super().event(ev)

        def keyPressEvent(self, event) -> None:
            if not self._capturing:
                super().keyPressEvent(event)
                return
            if event.key() == Qt.Key.Key_Escape:
                self._finish_capture(None)
                return
            name = _qt_event_to_keyname(event)
            if name:
                self._finish_capture(name)

        def mousePressEvent(self, event) -> None:
            if not self._capturing:
                super().mousePressEvent(event)
                return
            name = _qt_mouse_to_name(event.button())
            if name:
                self._finish_capture(name)

    class _ViewportGLWindow(QOpenGLWindow):
        """Zero-copy GPU-accelerated XComposite/GLX viewport + Keymapper overlay."""

        def __init__(self) -> None:
            super().__init__(QOpenGLWindow.UpdateBehavior.NoPartialUpdate)
            self.weston_win_id: int = 0
            self.source_w: int = 1680
            self.source_h: int = 720
            self.show_keymap_overlay: bool = False
            self.selected_binding_id: str = ""
            self.on_binding_selected = None
            self._dragging_binding_id: str = ""
            self._resizing_binding_id: str = ""
            self._resize_mode: str = ""
            self._pending_key_id: str = ""
            self._mouse_down = False
            self._overlay_dirty = True
            self._has_drawn_frame = False
            self._aim_was_locked = False
            self._aim_last_pos: tuple[float, float] | None = None
            self._aim_warping = False
            self._aim_sync_wait = False
            self._aim_sync_deadline = 0.0

            self._glx_ready = False
            self._glx_dpy = None
            self._cfg24 = None
            self._cfg32 = None
            self._bind_tex_fn = None
            self._release_tex_fn = None
            self._tex = ctypes.c_uint(0)
            self._prog: QOpenGLShaderProgram | None = None
            self._vbo: QOpenGLBuffer | None = None
            self._fallback_frame: QImage | None = None
            self._last_target_tuple = (0, 0, 0, 0)
            self._fps_counter = FpsBenchmarkCounter(1.0)
            self._fps_display_val: int = 0
            self._fps_last_sample: float = 0.0

        def reset_fps(self) -> None:
            self._fps_counter.reset()
            self._fps_display_val = 0
            self._fps_last_sample = 0.0

        def record_presented_frame(self, now: float | None = None) -> None:
            t = time.monotonic() if now is None else now
            self._fps_counter.record_frame(t)
            if t - self._fps_last_sample >= 0.25 or self._fps_display_val == 0:
                self._fps_display_val = self._fps_counter.fps(t)
                self._fps_last_sample = t

        def refresh_fps(self, now: float | None = None) -> bool:
            t = time.monotonic() if now is None else now
            if t - self._fps_last_sample < 0.25:
                return False
            new_val = self._fps_counter.fps(t)
            self._fps_last_sample = t
            if new_val != self._fps_display_val:
                self._fps_display_val = new_val
                return True
            return False

        def initializeGL(self) -> None:
            glx = x11_bridge.glx
            gl = x11_bridge.gl
            if glx is None or gl is None:
                return
            try:
                dpy = glx.glXGetCurrentDisplay()
                if not dpy:
                    return
                scr = x11_bridge.x11.XDefaultScreen(dpy)
                n = ctypes.c_int(0)
                cfgs = glx.glXGetFBConfigs(dpy, scr, ctypes.byref(n))
                if not cfgs or n.value <= 0:
                    return
                cfg24 = None
                cfg32 = None
                try:
                    val_int = ctypes.c_int(-1)
                    for i in range(n.value):
                        def _attr(a: int) -> int:
                            glx.glXGetFBConfigAttrib(dpy, cfgs[i], a, ctypes.byref(val_int))
                            return int(val_int.value)

                        if not (_attr(0x8010) & 2):   # GLX_PIXMAP_BIT
                            continue
                        if not (_attr(0x8011) & 1):   # GLX_RGBA_BIT
                            continue
                        if not (_attr(0x20D3) & 2):   # GLX_TEXTURE_2D_BIT_EXT
                            continue
                        red = _attr(8)
                        alpha = _attr(11)
                        if red == 8 and alpha == 0 and _attr(0x20D0) and cfg24 is None:
                            cfg24 = cfgs[i]
                        if red == 8 and alpha == 8 and _attr(0x20D1) and cfg32 is None:
                            cfg32 = cfgs[i]
                        if cfg24 is not None and cfg32 is not None:
                            break
                finally:
                    x11_bridge.x11.XFree(cfgs)

                bind_ptr = glx.glXGetProcAddressARB(b"glXBindTexImageEXT")
                rel_ptr = glx.glXGetProcAddressARB(b"glXReleaseTexImageEXT")
                if not bind_ptr or not rel_ptr or (cfg24 is None and cfg32 is None):
                    return

                self._bind_tex_fn = ctypes.CFUNCTYPE(
                    None, ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int, ctypes.c_void_p
                )(bind_ptr)
                self._release_tex_fn = ctypes.CFUNCTYPE(
                    None, ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int
                )(rel_ptr)

                prog = QOpenGLShaderProgram(self)
                if not prog.addShaderFromSourceCode(
                    QOpenGLShader.ShaderTypeBit.Vertex,
                    "attribute vec2 aPos; attribute vec2 aTex; varying vec2 vTex;"
                    "void main() { gl_Position = vec4(aPos, 0.0, 1.0); vTex = aTex; }",
                ):
                    return
                if not prog.addShaderFromSourceCode(
                    QOpenGLShader.ShaderTypeBit.Fragment,
                    "uniform sampler2D uTex; varying vec2 vTex;"
                    "void main() { gl_FragColor = vec4(texture2D(uTex, vTex).rgb, 1.0); }",
                ):
                    return
                if not prog.link():
                    return

                vbo = QOpenGLBuffer(QOpenGLBuffer.Type.VertexBuffer)
                if not vbo.create():
                    return
                vbo.bind()
                vbo.allocate(16 * 4)
                vbo.release()

                gl.glGenTextures(1, ctypes.byref(self._tex))
                self._glx_dpy = dpy
                self._cfg24 = cfg24
                self._cfg32 = cfg32
                self._prog = prog
                self._vbo = vbo
                self._glx_ready = True
            except Exception:
                self._glx_ready = False

        def cleanup_gl(self) -> None:
            try:
                if self._tex.value and x11_bridge.gl is not None and self.context():
                    self.makeCurrent()
                    x11_bridge.gl.glDeleteTextures(1, ctypes.byref(self._tex))
                    self._tex = ctypes.c_uint(0)
                    if self._vbo is not None:
                        self._vbo.destroy()
                        self._vbo = None
                    self.doneCurrent()
            except Exception:
                pass
            self._glx_ready = False

        def _render_glx_frame(self) -> bool:
            if not self._glx_ready or not self.weston_win_id or not self._glx_dpy:
                return False
            dpy = self._glx_dpy
            glx = x11_bridge.glx
            gl = x11_bridge.gl
            pm = x11_bridge.xcomp.XCompositeNameWindowPixmap(dpy, self.weston_win_id)
            if not pm:
                return False
            glx_pm = 0
            bound = False
            try:
                root = ctypes.c_ulong(0)
                gx = ctypes.c_int(0)
                gy = ctypes.c_int(0)
                gw = ctypes.c_uint(0)
                gh = ctypes.c_uint(0)
                gbw = ctypes.c_uint(0)
                gd = ctypes.c_uint(0)
                if not x11_bridge.x11.XGetGeometry(
                    dpy, pm, ctypes.byref(root), ctypes.byref(gx), ctypes.byref(gy),
                    ctypes.byref(gw), ctypes.byref(gh), ctypes.byref(gbw), ctypes.byref(gd),
                ):
                    return False
                pw, ph, depth = int(gw.value), int(gh.value), int(gd.value)
                if pw <= 0 or ph <= 0:
                    return False
                self.source_w = pw
                self.source_h = ph

                cfg = self._cfg32 if (depth == 32 and self._cfg32 is not None) else self._cfg24
                if cfg is None:
                    return False
                fmt = 0x20DA if (depth == 32 and cfg is self._cfg32) else 0x20D9
                px_attrs = (ctypes.c_int * 5)(0x20D6, 0x20DC, 0x20D5, fmt, 0)
                glx_pm = glx.glXCreatePixmap(dpy, cfg, pm, px_attrs)
                if not glx_pm:
                    return False

                gl.glBindTexture(0x0DE1, self._tex.value)
                gl.glTexParameteri(0x0DE1, 0x2801, 0x2601)  # GL_TEXTURE_MIN_FILTER = GL_LINEAR
                gl.glTexParameteri(0x0DE1, 0x2800, 0x2601)  # GL_TEXTURE_MAG_FILTER = GL_LINEAR
                gl.glTexParameteri(0x0DE1, 0x2802, 0x812F)  # GL_CLAMP_TO_EDGE
                gl.glTexParameteri(0x0DE1, 0x2803, 0x812F)
                self._bind_tex_fn(dpy, glx_pm, 0x20DE, None)  # GLX_FRONT_LEFT_EXT
                bound = True

                vw = max(1, self.width())
                vh = max(1, self.height())
                target = self._target_rect()
                x0 = (target.x() / vw) * 2.0 - 1.0
                x1 = ((target.x() + target.width()) / vw) * 2.0 - 1.0
                y_top = 1.0 - (target.y() / vh) * 2.0
                y_bot = 1.0 - ((target.y() + target.height()) / vh) * 2.0

                self._prog.bind()
                self._prog.setUniformValue("uTex", 0)
                self._vbo.bind()
                cur_tuple = (target.x(), target.y(), target.width(), target.height())
                if cur_tuple != self._last_target_tuple:
                    verts = (ctypes.c_float * 16)(
                        x0, y_top, 0.0, 0.0,
                        x1, y_top, 1.0, 0.0,
                        x0, y_bot, 0.0, 1.0,
                        x1, y_bot, 1.0, 1.0,
                    )
                    self._vbo.write(0, bytes(verts), ctypes.sizeof(verts))
                    self._last_target_tuple = cur_tuple
                self._prog.enableAttributeArray("aPos")
                self._prog.enableAttributeArray("aTex")
                self._prog.setAttributeBuffer("aPos", 0x1406, 0, 2, 16)
                self._prog.setAttributeBuffer("aTex", 0x1406, 8, 2, 16)
                gl.glDrawArrays(0x0005, 0, 4)  # GL_TRIANGLE_STRIP
                self._prog.disableAttributeArray("aPos")
                self._prog.disableAttributeArray("aTex")
                self._vbo.release()
                self._prog.release()
                gl.glBindTexture(0x0DE1, 0)
                self._has_drawn_frame = True
                return True
            finally:
                if bound and self._release_tex_fn is not None and glx_pm:
                    self._release_tex_fn(dpy, glx_pm, 0x20DE)
                if glx_pm:
                    glx.glXDestroyPixmap(dpy, glx_pm)
                x11_bridge.x11.XFreePixmap(dpy, pm)

        def _target_rect(self) -> QRect:
            vw = max(1, self.width())
            vh = max(1, self.height())
            sw = max(1, self.source_w)
            sh = max(1, self.source_h)
            scale = min(vw / sw, vh / sh)
            tw = max(1, int(round(sw * scale)))
            th = max(1, int(round(sh * scale)))
            tx = (vw - tw) // 2
            ty = (vh - th) // 2
            return QRect(tx, ty, tw, th)

        def _normalize_pos(self, pos) -> tuple[float, float]:
            target = self._target_rect()
            nx = max(0.0, min(1.0, (pos.x() - target.x()) / max(1, target.width())))
            ny = max(0.0, min(1.0, (pos.y() - target.y()) / max(1, target.height())))
            return nx, ny

        def _map_to_source(self, pos) -> tuple[int, int]:
            nx, ny = self._normalize_pos(pos)
            return int(nx * (self.source_w - 1)), int(ny * (self.source_h - 1))

        def paintGL(self) -> None:
            gl = x11_bridge.gl
            if gl is not None:
                dpr = self.devicePixelRatio() or 1.0
                gl.glViewport(0, 0, max(1, int(round(self.width() * dpr))), max(1, int(round(self.height() * dpr))))
                gl.glClearColor(0.02, 0.031, 0.059, 1.0)
                gl.glClear(0x4000)

            rendered_gpu = self._render_glx_frame()
            if not rendered_gpu and self.weston_win_id:
                img = x11_bridge.capture_frame(self.weston_win_id, self.source_w, self.source_h)
                if img is not None:
                    if img.width() > 0 and img.height() > 0:
                        self.source_w = img.width()
                        self.source_h = img.height()
                    self._fallback_frame = img
                    self._has_drawn_frame = True
                    if not x11_bridge.has_damage():
                        self.record_presented_frame()
            elif rendered_gpu and not x11_bridge.has_damage():
                self.record_presented_frame()

            need_badges = self.show_keymap_overlay or (bridge.keymapperActive and bridge.showKeymapBadges)
            need_fps = bool(bridge.showFpsCounter)
            need_overlay = need_badges or need_fps
            if rendered_gpu and not need_overlay:
                self._overlay_dirty = False
                return

            painter = QPainter(self)
            try:
                target = self._target_rect()
                if not rendered_gpu:
                    painter.fillRect(QRect(0, 0, self.width(), self.height()), QColor("#05080F"))
                    if self._fallback_frame is not None:
                        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
                        painter.drawImage(target, self._fallback_frame)
                    else:
                        painter.setPen(QColor("#94A3B8"))
                        painter.drawText(
                            QRect(0, 0, self.width(), self.height()),
                            Qt.AlignmentFlag.AlignCenter,
                            "Booting Android container...",
                        )

                if need_badges:
                    for b in bridge.activeProfile.get("bindings", []):
                        is_aim = b["kind"] == "aim"
                        is_wasd = b["kind"] == "wasd"
                        is_sel = self.show_keymap_overlay and (b["id"] == self.selected_binding_id)
                        if is_aim:
                            hx = max(0.05, min(0.495, float(b.get("range_x", b.get("radius", 0.20)))))
                            hy = max(0.05, min(0.495, float(b.get("range_y", b.get("radius", 0.20)))))
                            ax = max(0.005 + hx, min(0.995 - hx, float(b["x"])))
                            ay = max(0.005 + hy, min(0.995 - hy, float(b["y"])))
                            cx = target.x() + int(round(ax * target.width()))
                            cy = target.y() + int(round(ay * target.height()))
                        else:
                            cx = target.x() + int(b["x"] * target.width())
                            cy = target.y() + int(b["y"] * target.height())
                        r = self._binding_pixel_radius(b, target)
                        if is_wasd:
                            color = QColor("#38BDF8") if is_sel else QColor("#60A5FA")
                        elif is_aim:
                            color = QColor("#38BDF8") if is_sel else QColor("#F59E0B")
                        else:
                            color = QColor("#38BDF8") if is_sel else QColor("#2ED573")
                        fill = QColor(color)
                        fill.setAlpha(85 if self.show_keymap_overlay else 50)
                        painter.setBrush(fill)
                        painter.setPen(QPen(color, 3 if is_sel else 2))
                        painter.drawEllipse(cx - r, cy - r, r * 2, r * 2)
                        if is_aim:
                            painter.drawLine(cx - 10, cy, cx + 10, cy)
                            painter.drawLine(cx, cy - 10, cx, cy + 10)
                        painter.setPen(QColor("#F8FAFC"))
                        raw_key = str(b.get("key", ""))
                        short_map = {
                            "MouseLeft": "LMB",
                            "MouseRight": "RMB",
                            "MouseMiddle": "MMB",
                            "MouseBack": "MB4",
                            "MouseForward": "MB5",
                            "MouseX4": "MX4",
                            "MouseX5": "MX5",
                        }
                        lbl = "..." if (self.show_keymap_overlay and b["id"] == self._pending_key_id) else short_map.get(raw_key, raw_key)
                        if is_wasd:
                            pad = max(10, r - 14)
                            painter.drawText(cx - 10, cy - pad - 6, 20, 14, Qt.AlignmentFlag.AlignCenter, b.get("up_key", "W"))
                            painter.drawText(cx - 10, cy + pad - 8, 20, 14, Qt.AlignmentFlag.AlignCenter, b.get("down_key", "S"))
                            painter.drawText(cx - pad - 6, cy - 7, 16, 14, Qt.AlignmentFlag.AlignCenter, b.get("left_key", "A"))
                            painter.drawText(cx + pad - 10, cy - 7, 16, 14, Qt.AlignmentFlag.AlignCenter, b.get("right_key", "D"))
                        elif is_aim:
                            painter.drawText(cx - 40, cy - r - 18, 80, 16, Qt.AlignmentFlag.AlignCenter, f"AIM [{lbl}]")
                        else:
                            painter.drawText(cx - r, cy - r, r * 2, r * 2, Qt.AlignmentFlag.AlignCenter, lbl)

                        if self.show_keymap_overlay and is_aim:
                            bx1 = target.x() + int(round((ax - hx) * target.width()))
                            bx2 = target.x() + int(round((ax + hx) * target.width()))
                            by1 = target.y() + int(round((ay - hy) * target.height()))
                            by2 = target.y() + int(round((ay + hy) * target.height()))
                            mid_x = (bx1 + bx2) // 2
                            mid_y = (by1 + by2) // 2
                            box_pen = QPen(QColor("#F59E0B"), 1.5, Qt.PenStyle.DashLine)
                            painter.setPen(box_pen)
                            painter.setBrush(Qt.BrushStyle.NoBrush)
                            painter.drawRect(bx1, by1, max(8, bx2 - bx1), max(8, by2 - by1))
                            painter.setBrush(QColor("#F59E0B"))
                            painter.setPen(QPen(QColor("#0F172A"), 1))
                            for hx_px, hy_px, rad in (
                                (bx1, mid_y, 6),
                                (bx2, mid_y, 6),
                                (mid_x, by1, 6),
                                (mid_x, by2, 6),
                                (bx1, by1, 6),
                                (bx2, by1, 6),
                                (bx1, by2, 6),
                                (bx2, by2, 6),
                            ):
                                painter.drawEllipse(hx_px - rad, hy_px - rad, rad * 2, rad * 2)

                        if self.show_keymap_overlay:
                            dx = cx + int(r * 0.78)
                            dy = cy - int(r * 0.78)
                            painter.setBrush(QColor("#EF4444"))
                            painter.setPen(QPen(QColor("#F8FAFC"), 1))
                            painter.drawEllipse(dx - 8, dy - 8, 16, 16)
                            painter.drawText(dx - 8, dy - 8, 16, 16, Qt.AlignmentFlag.AlignCenter, "×")
                            if is_wasd:
                                gx = cx + int(r * 0.78)
                                gy = cy + int(r * 0.78)
                                painter.setBrush(QColor("#38BDF8"))
                                painter.setPen(QPen(QColor("#0F172A"), 1))
                                painter.drawEllipse(gx - 7, gy - 7, 14, 14)

                if need_fps:
                    fps_val = int(self._fps_display_val)
                    fps_color = (
                        QColor("#2ED573") if fps_val >= 45
                        else QColor("#F59E0B") if fps_val >= 25
                        else QColor("#EF4444")
                    )
                    fps_text = str(fps_val)
                    font = QFont("monospace", 16, QFont.Weight.Bold)
                    painter.setFont(font)
                    fm = painter.fontMetrics()
                    tw = max(28, fm.horizontalAdvance(fps_text) + 14)
                    th = fm.height() + 6
                    bx = target.x() + 12
                    by = target.y() + 10
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.setBrush(QColor(11, 16, 27, 180))
                    painter.drawRoundedRect(bx, by, tw, th, 6, 6)
                    painter.setPen(fps_color)
                    painter.drawText(bx, by, tw, th, Qt.AlignmentFlag.AlignCenter, fps_text)
            finally:
                painter.end()
            self._overlay_dirty = False

        def sync_cursor_state(self) -> None:
            aim_locked = (not self.show_keymap_overlay) and bool(bridge.aimActive)
            if aim_locked:
                self.setCursor(Qt.CursorShape.BlankCursor)
                if QGuiApplication.focusWindow() is not self and self.isVisible():
                    self.requestActivate()
                if self.isVisible():
                    self.setMouseGrabEnabled(True)
                if not self._aim_was_locked:
                    self._aim_was_locked = True
                    cx = max(1, self.width() // 2)
                    cy = max(1, self.height() // 2)
                    self._aim_last_pos = None
                    self._aim_warping = True
                    self._aim_sync_wait = True
                    self._aim_sync_deadline = time.monotonic() + 0.04
                    QCursor.setPos(self.mapToGlobal(QPoint(cx, cy)))
            else:
                self._aim_was_locked = False
                self._aim_last_pos = None
                self._aim_warping = False
                self._aim_sync_wait = False
                self.setMouseGrabEnabled(False)
                self.setCursor(Qt.CursorShape.ArrowCursor)

        def _binding_pixel_radius(self, b: dict, target: QRect) -> int:
            if b["kind"] == "wasd":
                return max(24, int(b.get("radius", 0.12) * min(target.width(), target.height())))
            if b["kind"] == "aim":
                return 26
            return 21

        def _hit_delete_badge(self, pos) -> str:
            target = self._target_rect()
            for b in reversed(bridge.activeProfile.get("bindings", [])):
                r = self._binding_pixel_radius(b, target)
                dx = target.x() + int(b["x"] * target.width()) + int(r * 0.78)
                dy = target.y() + int(b["y"] * target.height()) - int(r * 0.78)
                if ((pos.x() - dx) ** 2 + (pos.y() - dy) ** 2) ** 0.5 <= 12.0:
                    return b["id"]
            return ""

        def _hit_range_resize(self, pos) -> tuple[str, str]:
            target = self._target_rect()
            for b in bridge.activeProfile.get("bindings", []):
                if b["kind"] == "wasd":
                    r = self._binding_pixel_radius(b, target)
                    gx = target.x() + int(b["x"] * target.width()) + int(r * 0.78)
                    gy = target.y() + int(b["y"] * target.height()) + int(r * 0.78)
                    if ((pos.x() - gx) ** 2 + (pos.y() - gy) ** 2) ** 0.5 <= 13.0:
                        return b["id"], "wasd"
                elif b["kind"] == "aim":
                    hx = max(0.05, min(0.495, float(b.get("range_x", b.get("radius", 0.20)))))
                    hy = max(0.05, min(0.495, float(b.get("range_y", b.get("radius", 0.20)))))
                    ax = max(0.005 + hx, min(0.995 - hx, float(b["x"])))
                    ay = max(0.005 + hy, min(0.995 - hy, float(b["y"])))
                    bx1 = target.x() + int(round((ax - hx) * target.width()))
                    bx2 = target.x() + int(round((ax + hx) * target.width()))
                    by1 = target.y() + int(round((ay - hy) * target.height()))
                    by2 = target.y() + int(round((ay + hy) * target.height()))
                    mid_x = (bx1 + bx2) // 2
                    mid_y = (by1 + by2) // 2
                    handles = (
                        (bx1, mid_y, "aim_x"),
                        (bx2, mid_y, "aim_x"),
                        (mid_x, by1, "aim_y"),
                        (mid_x, by2, "aim_y"),
                        (bx1, by1, "aim_xy"),
                        (bx2, by1, "aim_xy"),
                        (bx1, by2, "aim_xy"),
                        (bx2, by2, "aim_xy"),
                    )
                    for hx_px, hy_px, mode in handles:
                        if ((pos.x() - hx_px) ** 2 + (pos.y() - hy_px) ** 2) ** 0.5 <= 13.0:
                            return b["id"], mode
            return "", ""

        def _hit_binding(self, pos) -> str:
            target = self._target_rect()
            best_id = ""
            best_dist = 1e9
            for b in bridge.activeProfile.get("bindings", []):
                bx = target.x() + b["x"] * target.width()
                by = target.y() + b["y"] * target.height()
                r = self._binding_pixel_radius(b, target)
                hit_r = float(r + 8) if b["kind"] == "wasd" else 32.0
                dist = ((pos.x() - bx) ** 2 + (pos.y() - by) ** 2) ** 0.5
                if dist <= hit_r and dist < best_dist:
                    best_dist = dist
                    best_id = b["id"]
            return best_id

        def mousePressEvent(self, event) -> None:
            if not self.show_keymap_overlay and QGuiApplication.focusWindow() is not self:
                self.requestActivate()
            if self.show_keymap_overlay:
                if self._pending_key_id and event.button() != Qt.MouseButton.LeftButton:
                    mname = _qt_mouse_to_name(event.button())
                    if mname:
                        pid = self._pending_key_id
                        self._pending_key_id = ""
                        bridge.updateBindingKey(pid, mname)
                        return
                if event.button() == Qt.MouseButton.LeftButton:
                    del_id = self._hit_delete_badge(event.position())
                    if del_id:
                        self._pending_key_id = ""
                        self._dragging_binding_id = ""
                        self._resizing_binding_id = ""
                        if self.selected_binding_id == del_id:
                            self.selected_binding_id = ""
                        bridge.removeBinding(del_id)
                        self._overlay_dirty = True
                        self.update()
                        return
                    resize_id, resize_mode = self._hit_range_resize(event.position())
                    if resize_id:
                        self._pending_key_id = ""
                        self._resizing_binding_id = resize_id
                        self._resize_mode = resize_mode
                        self.selected_binding_id = resize_id
                        if self.on_binding_selected:
                            self.on_binding_selected(resize_id)
                        self._overlay_dirty = True
                        self.update()
                        return
                    hit = self._hit_binding(event.position())
                    if hit:
                        self._pending_key_id = ""
                        self.selected_binding_id = hit
                        self._dragging_binding_id = hit
                        if self.on_binding_selected:
                            self.on_binding_selected(hit)
                        self._overlay_dirty = True
                        self.update()
                    else:
                        nx, ny = self._normalize_pos(event.position())
                        new_id = bridge.addBinding("tap", nx, ny)
                        self.selected_binding_id = new_id
                        self._pending_key_id = new_id
                        self._dragging_binding_id = new_id
                        if self.on_binding_selected:
                            self.on_binding_selected(new_id)
                        self._overlay_dirty = True
                        self.update()
                return

            if bridge.aimActive:
                name = _qt_mouse_to_name(event.button())
                if name:
                    bridge.forwardKeyPress(name)
                return

            if bridge.keymapperActive and event.button() != Qt.MouseButton.LeftButton:
                name = _qt_mouse_to_name(event.button())
                if name:
                    bridge.forwardKeyPress(name)
                    return

            nx, ny = self._normalize_pos(event.position())
            if event.button() == Qt.MouseButton.LeftButton:
                bridge.injectTouch(0, nx, ny)
                self._mouse_down = True

        def mouseMoveEvent(self, event) -> None:
            if self.show_keymap_overlay:
                if self._resizing_binding_id:
                    target = self._target_rect()
                    rb = next(
                        (x for x in bridge.activeProfile.get("bindings", []) if x["id"] == self._resizing_binding_id),
                        None,
                    )
                    if rb is not None:
                        if rb["kind"] == "wasd":
                            bx = target.x() + rb["x"] * target.width()
                            by = target.y() + rb["y"] * target.height()
                            dist = ((event.position().x() - bx) ** 2 + (event.position().y() - by) ** 2) ** 0.5
                            new_r = dist / max(1, min(target.width(), target.height()))
                            bridge.updateWasdRadius(self._resizing_binding_id, new_r)
                        elif rb["kind"] == "aim":
                            nx, ny = self._normalize_pos(event.position())
                            cur_rx = float(rb.get("range_x", rb.get("radius", 0.20)))
                            cur_ry = float(rb.get("range_y", rb.get("radius", 0.20)))
                            new_rx = abs(nx - rb["x"]) if self._resize_mode in ("aim_x", "aim_xy") else cur_rx
                            new_ry = abs(ny - rb["y"]) if self._resize_mode in ("aim_y", "aim_xy") else cur_ry
                            bridge.updateAimRange(self._resizing_binding_id, new_rx, new_ry)
                    return
                if self._dragging_binding_id:
                    nx, ny = self._normalize_pos(event.position())
                    bridge.moveBinding(self._dragging_binding_id, nx, ny)
                return

            if bridge.aimActive:
                cx = max(1, self.width() // 2)
                cy = max(1, self.height() // 2)
                px = float(event.position().x())
                py = float(event.position().y())
                near_center = abs(px - cx) <= 2.5 and abs(py - cy) <= 2.5

                if self._aim_sync_wait:
                    if near_center:
                        self._aim_sync_wait = False
                        self._aim_warping = False
                        self._aim_last_pos = (px, py)
                        return
                    if time.monotonic() < self._aim_sync_deadline and (abs(px - cx) > 48.0 or abs(py - cy) > 48.0):
                        # Ignore stale pre-warp cursor events before initial recenter settles
                        return
                    self._aim_sync_wait = False
                    self._aim_warping = False
                    self._aim_last_pos = (px, py)
                    return

                if self._aim_warping and near_center:
                    self._aim_warping = False
                    self._aim_last_pos = (px, py)
                    return

                if self._aim_last_pos is None:
                    self._aim_last_pos = (px, py)
                    return

                lx, ly = self._aim_last_pos
                dx = px - lx
                dy = py - ly

                # If a delayed warp landed slightly outside near_center, suppress the jump back toward center
                if self._aim_warping and (abs(dx) > 40.0 or abs(dy) > 40.0) and (abs(px - cx) < abs(lx - cx) or abs(py - cy) < abs(ly - cy)):
                    self._aim_warping = False
                    self._aim_last_pos = (px, py)
                    return

                self._aim_last_pos = (px, py)
                if abs(dx) >= 0.01 or abs(dy) >= 0.01:
                    # Clamp single-event outliers to avoid stray OS warp spikes
                    dx = max(-160.0, min(160.0, dx))
                    dy = max(-160.0, min(160.0, dy))
                    bridge.forwardMouseDelta(dx, dy)

                # Only recenter when cursor drifts beyond safe inner box (reduces XWayland warp jitter)
                margin = max(48, min(120, min(self.width(), self.height()) // 4))
                if not self._aim_warping and (abs(px - cx) > margin or abs(py - cy) > margin):
                    self._aim_warping = True
                    QCursor.setPos(self.mapToGlobal(QPoint(cx, cy)))
                return

            if not self._mouse_down:
                return
            nx, ny = self._normalize_pos(event.position())
            bridge.injectTouch(2, nx, ny)

        def mouseReleaseEvent(self, event) -> None:
            if self.show_keymap_overlay:
                self._dragging_binding_id = ""
                self._resizing_binding_id = ""
                self._resize_mode = ""
                return

            if bridge.aimActive:
                name = _qt_mouse_to_name(event.button())
                if name:
                    bridge.forwardKeyRelease(name)
                return

            if bridge.keymapperActive and event.button() != Qt.MouseButton.LeftButton:
                name = _qt_mouse_to_name(event.button())
                if name:
                    bridge.forwardKeyRelease(name)
                    return

            nx, ny = self._normalize_pos(event.position())
            if self._mouse_down and event.button() == Qt.MouseButton.LeftButton:
                bridge.injectTouch(1, nx, ny)
                self._mouse_down = False

        def wheelEvent(self, event) -> None:
            if self.show_keymap_overlay:
                hit = self._hit_binding(event.position())
                step = 0.015 if event.angleDelta().y() > 0 else -0.015
                for b in bridge.activeProfile.get("bindings", []):
                    if b["kind"] in ("wasd", "aim") and (hit == b["id"] or self.selected_binding_id == b["id"]):
                        if b["kind"] == "wasd":
                            bridge.updateWasdRadius(b["id"], float(b.get("radius", 0.12)) + step)
                        else:
                            cur_rx = float(b.get("range_x", b.get("radius", 0.20)))
                            cur_ry = float(b.get("range_y", b.get("radius", 0.20)))
                            bridge.updateAimRange(b["id"], cur_rx + step, cur_ry + step)
                        event.accept()
                        return
            super().wheelEvent(event)

        def event(self, ev) -> bool:
            if ev.type() == QEvent.Type.ShortcutOverride:
                if ev.key() == int(Qt.Key.Key_F11):
                    return False
                if bridge.keymapperActive or (self.show_keymap_overlay and self._pending_key_id):
                    ev.accept()
                    return True
            if ev.type() == QEvent.Type.KeyPress and ev.key() in (
                int(Qt.Key.Key_Tab),
                int(Qt.Key.Key_Backtab),
            ):
                self.keyPressEvent(ev)
                return True
            if ev.type() == QEvent.Type.KeyRelease and ev.key() in (
                int(Qt.Key.Key_Tab),
                int(Qt.Key.Key_Backtab),
            ):
                self.keyReleaseEvent(ev)
                return True
            return super().event(ev)

        def focusOutEvent(self, event) -> None:
            # Deactivation on Alt+Tab / external focus loss is handled at EmulatorWindow level
            # so QWindowContainer focus bounces on mouse clicks never suspend Aim.
            super().focusOutEvent(event)

        def keyPressEvent(self, event) -> None:
            if self.show_keymap_overlay and self._pending_key_id and not event.isAutoRepeat():
                if event.key() == Qt.Key.Key_Escape:
                    self._pending_key_id = ""
                    self._overlay_dirty = True
                    self.update()
                    return
                name = _qt_event_to_keyname(event)
                if name:
                    pid = self._pending_key_id
                    self._pending_key_id = ""
                    bridge.updateBindingKey(pid, name)
                    return
            if bridge.keymapperActive and (not self.show_keymap_overlay) and not event.isAutoRepeat():
                name = _qt_event_to_keyname(event)
                if name and bridge.forwardKeyPress(name):
                    return
            if self.weston_win_id:
                x11_bridge.send_key(self.weston_win_id, True, event.nativeScanCode(), event.nativeModifiers())

        def keyReleaseEvent(self, event) -> None:
            if bridge.keymapperActive and (not self.show_keymap_overlay) and not event.isAutoRepeat():
                name = _qt_event_to_keyname(event)
                if name and bridge.forwardKeyRelease(name):
                    return
            if self.weston_win_id:
                x11_bridge.send_key(self.weston_win_id, False, event.nativeScanCode(), event.nativeModifiers())

    class ScaledViewportWidget(QWidget):
        """Widget host wrapping _ViewportGLWindow with XDamage-driven GPU rendering."""

        def __init__(self, parent: QWidget | None = None) -> None:
            super().__init__(parent)
            self.setAttribute(Qt.WidgetAttribute.WA_NativeWindow, True)
            self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            self._gl_win = _ViewportGLWindow()
            self._gl_container = QWidget.createWindowContainer(self._gl_win, self)
            self._gl_container.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            lay = QVBoxLayout(self)
            lay.setContentsMargins(0, 0, 0, 0)
            lay.setSpacing(0)
            lay.addWidget(self._gl_container)

            self._force_redraw = False
            self._timer = QTimer(self)
            self._timer.setTimerType(Qt.TimerType.PreciseTimer)
            self._timer.setInterval(8)
            self._timer.timeout.connect(self._grab_tick)
            app.aboutToQuit.connect(self._gl_win.cleanup_gl)

        @property
        def weston_win_id(self) -> int:
            return self._gl_win.weston_win_id

        @weston_win_id.setter
        def weston_win_id(self, val: int) -> None:
            self._gl_win.weston_win_id = val

        @property
        def source_w(self) -> int:
            return self._gl_win.source_w

        @source_w.setter
        def source_w(self, val: int) -> None:
            self._gl_win.source_w = val

        @property
        def source_h(self) -> int:
            return self._gl_win.source_h

        @source_h.setter
        def source_h(self, val: int) -> None:
            self._gl_win.source_h = val

        @property
        def show_keymap_overlay(self) -> bool:
            return self._gl_win.show_keymap_overlay

        @show_keymap_overlay.setter
        def show_keymap_overlay(self, val: bool) -> None:
            self._gl_win.show_keymap_overlay = bool(val)

        @property
        def selected_binding_id(self) -> str:
            return self._gl_win.selected_binding_id

        @selected_binding_id.setter
        def selected_binding_id(self, val: str) -> None:
            self._gl_win.selected_binding_id = val

        @property
        def on_binding_selected(self):
            return self._gl_win.on_binding_selected

        @on_binding_selected.setter
        def on_binding_selected(self, cb) -> None:
            self._gl_win.on_binding_selected = cb

        @property
        def _pending_key_id(self) -> str:
            return self._gl_win._pending_key_id

        @_pending_key_id.setter
        def _pending_key_id(self, val: str) -> None:
            self._gl_win._pending_key_id = val

        def sync_cursor_state(self) -> None:
            self._gl_win.sync_cursor_state()

        def setFocus(self, reason=Qt.FocusReason.OtherFocusReason) -> None:
            super().setFocus(reason)
            self._gl_container.setFocus(reason)
            self._gl_win.requestActivate()

        def update(self) -> None:  # type: ignore[override]
            self._gl_win._overlay_dirty = True
            self._force_redraw = True
            self._gl_win.update()
            super().update()

        def start_capture(self, win_id: int, src_w: int, src_h: int) -> None:
            self._gl_win.weston_win_id = win_id
            self._gl_win.source_w = max(1, src_w)
            self._gl_win.source_h = max(1, src_h)
            self._gl_win._has_drawn_frame = False
            self._gl_win.reset_fps()
            self._force_redraw = True
            if x11_bridge.create_damage(win_id):
                self._timer.setInterval(8)
            else:
                self._timer.setInterval(16)
            if not self._timer.isActive():
                self._timer.start()
            self._gl_win.update()

        def stop_capture(self) -> None:
            if self._timer.isActive():
                self._timer.stop()
            self._gl_win.setMouseGrabEnabled(False)
            x11_bridge.destroy_damage()
            self._gl_win.weston_win_id = 0
            self._gl_win._fallback_frame = None
            self._gl_win._has_drawn_frame = False
            self._gl_win.reset_fps()
            self._force_redraw = False
            self.update()

        def _grab_tick(self) -> None:
            if bridge.aimActive:
                bridge.flushAim()
            if not self._gl_win.weston_win_id or not self.isVisible():
                return
            if x11_bridge.has_damage():
                damaged = x11_bridge.consume_damage()
                if damaged:
                    self._gl_win.record_presented_frame()
                elif not self._force_redraw and self._gl_win._has_drawn_frame:
                    if bridge.showFpsCounter and self._gl_win.refresh_fps():
                        self._gl_win.update()
                    return
                self._force_redraw = False
            self._gl_win.update()

    class EmulatorWindow(QWidget):
        def __init__(self) -> None:
            super().__init__()
            self.setWindowTitle("Waydroid Gaming")
            self.setStyleSheet("""
                QWidget { background-color: #0B101B; color: #F1F5F9; font-family: sans-serif; }
                QFrame#RightRail { background-color: #121928; border-left: 1px solid #29354D; }
                QFrame#DrawerPanel { background-color: #121928; border-left: 1px solid #29354D; }
                QPushButton.railBtn {
                    background-color: #1A2336;
                    color: #F1F5F9;
                    border: 1px solid #29354D;
                    border-radius: 8px;
                    font-weight: bold;
                    font-size: 13px;
                    min-height: 46px;
                }
                QPushButton.railBtn:hover { background-color: #222E46; border-color: #38BDF8; }
                QPushButton.railBtn[active="true"] { border-color: #2ED573; color: #2ED573; }
                QPushButton.actionBtn {
                    background-color: #1A2336;
                    color: #F1F5F9;
                    border: 1px solid #29354D;
                    border-radius: 6px;
                    padding: 6px 10px;
                    font-weight: bold;
                }
                QPushButton.actionBtn:hover { background-color: #222E46; border-color: #38BDF8; }
                QPushButton.actionBtn[active="true"] { border-color: #2ED573; color: #2ED573; background-color: #222E46; }
                QListWidget {
                    background-color: #0B101B;
                    border: 1px solid #29354D;
                    border-radius: 8px;
                    padding: 4px;
                }
                QListWidget::item {
                    padding: 8px;
                    border-radius: 6px;
                    margin: 2px 0;
                }
                QListWidget::item:selected { background-color: #222E46; color: #2ED573; }
            """)
            self._allow_direct_exit = False
            self._embedded_win_id: int = 0
            self._session_boot_requested = False
            self._embed_retries = 0
            self._arm_dialog: QDialog | None = None
            self._res_dialog: QDialog | None = None
            self._lang_dialog: QDialog | None = None
            self._km_dialog: QDialog | None = None

            self._stack = QStackedLayout(self)
            self._stack.setContentsMargins(0, 0, 0, 0)

            # Page 0: First-run Container Setup ONLY
            self._setup_view = QQuickView()
            self._setup_view.setResizeMode(QQuickView.ResizeMode.SizeRootObjectToView)
            self._setup_view.engine().addImportPath(str(qml_dir))
            self._setup_view.rootContext().setContextProperty("bridge", bridge)
            self._setup_view.setSource(QUrl.fromLocalFile(str(qml_dir / "SetupShell.qml")))
            self._setup_widget = QWidget.createWindowContainer(self._setup_view, self)
            self._stack.addWidget(self._setup_widget)

            # Page 1: Borderless Rescaled Android Viewport + Native Right-Edge Rail (no inline drawers!)
            self._emu_page = QWidget(self)
            emu_layout = QHBoxLayout(self._emu_page)
            emu_layout.setContentsMargins(0, 0, 0, 0)
            emu_layout.setSpacing(0)

            self._viewport_host = QWidget(self._emu_page)
            self._viewport_host.setStyleSheet("background-color: #05080F;")
            vp_lay = QStackedLayout(self._viewport_host)
            vp_lay.setStackingMode(QStackedLayout.StackingMode.StackAll)
            vp_lay.setContentsMargins(0, 0, 0, 0)
            self._scaled_canvas = ScaledViewportWidget(self._viewport_host)
            vp_lay.addWidget(self._scaled_canvas)
            self._scaled_canvas.raise_()
            emu_layout.addWidget(self._viewport_host, 1)

            # Separate Dialog 0: Resolution (16:9, 21:9, 4:3)
            self._res_dialog = QDialog(self)
            self._res_dialog.setWindowTitle(bridge.tr.get("resolution.title", "Resolution (16:9 / 21:9 / 4:3)"))
            self._res_dialog.resize(430, 460)
            self._res_aspect_filter = "all"
            res_lay = QVBoxLayout(self._res_dialog)
            self._monitor_lbl = QLabel("")
            self._monitor_lbl.setStyleSheet("color: #38BDF8; font-size: 12px; font-weight: bold;")
            res_lay.addWidget(self._monitor_lbl)
            self._fps_locked_lbl = QLabel("")
            self._fps_locked_lbl.setStyleSheet("color: #94A3B8; font-size: 11px; font-weight: bold;")
            res_lay.addWidget(self._fps_locked_lbl)

            aspect_row = QHBoxLayout()
            self._res_aspect_btns: dict[str, QPushButton] = {}
            for aspect_key, aspect_lbl in (("all", "All"), ("16:9", "16:9"), ("21:9", "21:9"), ("4:3", "4:3")):
                abtn = QPushButton(aspect_lbl)
                abtn.setProperty("class", "actionBtn")
                abtn.setProperty("active", "true" if aspect_key == "all" else "false")
                abtn.clicked.connect(lambda _chk=False, k=aspect_key: self._set_res_aspect_filter(k))
                aspect_row.addWidget(abtn)
                self._res_aspect_btns[aspect_key] = abtn
            res_lay.addLayout(aspect_row)

            self._res_list = QListWidget()
            self._res_list.itemClicked.connect(self._on_resolution_clicked)
            res_lay.addWidget(self._res_list, 1)

            # Separate Dialog 1: 16 Languages
            self._lang_dialog = QDialog(self)
            self._lang_dialog.setWindowTitle(bridge.tr.get("settings.language", "Language"))
            self._lang_dialog.resize(340, 460)
            lang_lay = QVBoxLayout(self._lang_dialog)
            self._lang_list = QListWidget()
            self._lang_list.itemClicked.connect(self._on_language_clicked)
            lang_lay.addWidget(self._lang_list, 1)

            # Separate Dialog 2: BlueStacks/LDPlayer Keymapper (Keys + Aim X/Y only)
            self._km_dialog = QDialog(self)
            self._km_dialog.setWindowTitle(bridge.tr.get("keymapper.title", "Keymapper"))
            self._km_dialog.resize(410, 520)
            self._km_dialog.finished.connect(self._on_km_dialog_closed)
            self._km_dialog.installEventFilter(self)
            km_lay = QVBoxLayout(self._km_dialog)
            km_lay.setSpacing(10)

            profile_row = QHBoxLayout()
            self._km_profile_lbl = QLabel(bridge.tr.get("keymapper.profile", "Active Profile"))
            self._km_profile_lbl.setStyleSheet("font-size: 12px; font-weight: bold; color: #38BDF8;")
            self._km_profile_combo = QComboBox()
            self._km_profile_combo.setStyleSheet(
                "QComboBox { background-color: #0B101B; color: #F1F5F9; border: 1px solid #29354D; "
                "border-radius: 6px; padding: 4px 8px; min-width: 140px; }"
            )
            self._km_profile_combo.currentIndexChanged.connect(self._on_profile_selected)
            self._btn_new_profile = QPushButton("+")
            self._btn_new_profile.setProperty("class", "actionBtn")
            self._btn_new_profile.setFixedWidth(32)
            self._btn_new_profile.setToolTip(bridge.tr.get("keymapper.new_profile", "New Profile"))
            self._btn_new_profile.clicked.connect(self._on_new_profile_clicked)
            self._btn_rename_profile = QPushButton("✎")
            self._btn_rename_profile.setProperty("class", "actionBtn")
            self._btn_rename_profile.setFixedWidth(32)
            self._btn_rename_profile.setToolTip(bridge.tr.get("keymapper.rename_profile", "Rename Profile"))
            self._btn_rename_profile.clicked.connect(self._on_rename_profile_clicked)
            self._btn_del_profile = QPushButton("🗑")
            self._btn_del_profile.setProperty("class", "actionBtn")
            self._btn_del_profile.setFixedWidth(32)
            self._btn_del_profile.setToolTip(bridge.tr.get("keymapper.delete_profile", "Delete Profile"))
            self._btn_del_profile.clicked.connect(self._on_delete_profile_clicked)
            profile_row.addWidget(self._km_profile_lbl)
            profile_row.addWidget(self._km_profile_combo, 1)
            profile_row.addWidget(self._btn_new_profile)
            profile_row.addWidget(self._btn_rename_profile)
            profile_row.addWidget(self._btn_del_profile)
            km_lay.addLayout(profile_row)

            toggle_row = QHBoxLayout()
            self._km_status_lbl = QLabel(bridge.tr.get("keymapper.inactive", "Keymapper Off"))
            self._km_status_lbl.setStyleSheet("font-size: 13px; font-weight: bold;")
            self._km_pill = PillSwitch()
            self._km_pill.toggled.connect(bridge.setKeymapperActive)
            toggle_row.addWidget(self._km_status_lbl, 1)
            toggle_row.addWidget(self._km_pill)
            km_lay.addLayout(toggle_row)

            show_keys_row = QHBoxLayout()
            self._km_show_keys_lbl = QLabel(bridge.tr.get("keymapper.show_keys", "Show Mapped Keys"))
            self._km_show_keys_lbl.setStyleSheet("font-size: 12px; color: #CBD5E1;")
            self._km_show_keys_pill = PillSwitch()
            self._km_show_keys_pill.toggled.connect(bridge.setShowKeymapBadges)
            show_keys_row.addWidget(self._km_show_keys_lbl, 1)
            show_keys_row.addWidget(self._km_show_keys_pill)
            km_lay.addLayout(show_keys_row)

            show_fps_row = QHBoxLayout()
            self._km_fps_lbl = QLabel(bridge.tr.get("keymapper.show_fps", "Show FPS Counter"))
            self._km_fps_lbl.setStyleSheet("font-size: 12px; color: #CBD5E1;")
            self._km_fps_pill = PillSwitch()
            self._km_fps_pill.toggled.connect(bridge.setShowFpsCounter)
            show_fps_row.addWidget(self._km_fps_lbl, 1)
            show_fps_row.addWidget(self._km_fps_pill)
            km_lay.addLayout(show_fps_row)

            self._km_hint_lbl = QLabel(bridge.tr.get("keymapper.hint", ""))
            self._km_hint_lbl.setWordWrap(True)
            self._km_hint_lbl.setStyleSheet("color: #94A3B8; font-size: 11px;")
            km_lay.addWidget(self._km_hint_lbl)

            add_row = QHBoxLayout()
            self._btn_add_key = QPushButton(bridge.tr.get("btn.add_tap", "+ Key"))
            self._btn_add_key.setProperty("class", "actionBtn")
            self._btn_add_key.clicked.connect(self._on_add_key_clicked)
            self._btn_add_wasd = QPushButton(bridge.tr.get("btn.add_wasd", "+ WASD"))
            self._btn_add_wasd.setProperty("class", "actionBtn")
            self._btn_add_wasd.clicked.connect(self._on_add_wasd_clicked)
            self._btn_add_aim = QPushButton(bridge.tr.get("btn.add_aim", "+ Aim"))
            self._btn_add_aim.setProperty("class", "actionBtn")
            self._btn_add_aim.clicked.connect(self._on_add_aim_clicked)
            add_row.addWidget(self._btn_add_key)
            add_row.addWidget(self._btn_add_wasd)
            add_row.addWidget(self._btn_add_aim)
            km_lay.addLayout(add_row)

            mouse_row = QHBoxLayout()
            self._btn_add_fire = QPushButton(bridge.tr.get("btn.add_fire", "+ Fire (Left Click)"))
            self._btn_add_fire.setProperty("class", "actionBtn")
            self._btn_add_fire.clicked.connect(self._on_add_fire_clicked)
            self._btn_add_scope = QPushButton(bridge.tr.get("btn.add_scope", "+ Scope (Right Click)"))
            self._btn_add_scope.setProperty("class", "actionBtn")
            self._btn_add_scope.clicked.connect(self._on_add_scope_clicked)
            mouse_row.addWidget(self._btn_add_fire)
            mouse_row.addWidget(self._btn_add_scope)
            km_lay.addLayout(mouse_row)

            self._km_list = QListWidget()
            self._km_list.currentItemChanged.connect(self._on_km_list_selection)
            km_lay.addWidget(self._km_list, 1)

            inspector = QFrame()
            inspector.setStyleSheet("QFrame { background-color: #121928; border: 1px solid #29354D; border-radius: 8px; }")
            insp_form = QFormLayout(inspector)
            insp_form.setContentsMargins(10, 10, 10, 10)
            self._km_key_lbl = QLabel(bridge.tr.get("keymapper.assign_key", "Assign Key"))
            self._km_key_btn = KeyCaptureButton(self._on_key_captured)
            insp_form.addRow(self._km_key_lbl, self._km_key_btn)

            spin_style = (
                "QDoubleSpinBox { background-color: #0B101B; color: #F1F5F9; "
                "border: 1px solid #29354D; border-radius: 6px; padding: 4px 8px; }"
            )
            self._km_sens_x_lbl = QLabel(bridge.tr.get("keymapper.sens_x", "Aim Sensitivity X (%)"))
            self._km_sens_x = QDoubleSpinBox()
            self._km_sens_x.setRange(0.1, 100.0)
            self._km_sens_x.setDecimals(1)
            self._km_sens_x.setSingleStep(0.5)
            self._km_sens_x.setSuffix(" %")
            self._km_sens_x.setStyleSheet(spin_style)
            self._km_sens_x.valueChanged.connect(self._on_aim_sensitivity_changed)
            insp_form.addRow(self._km_sens_x_lbl, self._km_sens_x)

            self._km_sens_y_lbl = QLabel(bridge.tr.get("keymapper.sens_y", "Aim Sensitivity Y (%)"))
            self._km_sens_y = QDoubleSpinBox()
            self._km_sens_y.setRange(0.1, 100.0)
            self._km_sens_y.setDecimals(1)
            self._km_sens_y.setSingleStep(0.5)
            self._km_sens_y.setSuffix(" %")
            self._km_sens_y.setStyleSheet(spin_style)
            self._km_sens_y.valueChanged.connect(self._on_aim_sensitivity_changed)
            insp_form.addRow(self._km_sens_y_lbl, self._km_sens_y)

            self._km_aim_range_x_lbl = QLabel(bridge.tr.get("keymapper.aim_range_x", "Aim Range H (%)"))
            self._km_aim_range_x = QDoubleSpinBox()
            self._km_aim_range_x.setRange(5.0, 50.0)
            self._km_aim_range_x.setDecimals(1)
            self._km_aim_range_x.setSingleStep(1.0)
            self._km_aim_range_x.setSuffix(" %")
            self._km_aim_range_x.setStyleSheet(spin_style)
            self._km_aim_range_x.valueChanged.connect(self._on_aim_range_changed)
            insp_form.addRow(self._km_aim_range_x_lbl, self._km_aim_range_x)

            self._km_aim_range_y_lbl = QLabel(bridge.tr.get("keymapper.aim_range_y", "Aim Range V (%)"))
            self._km_aim_range_y = QDoubleSpinBox()
            self._km_aim_range_y.setRange(5.0, 50.0)
            self._km_aim_range_y.setDecimals(1)
            self._km_aim_range_y.setSingleStep(1.0)
            self._km_aim_range_y.setSuffix(" %")
            self._km_aim_range_y.setStyleSheet(spin_style)
            self._km_aim_range_y.valueChanged.connect(self._on_aim_range_changed)
            insp_form.addRow(self._km_aim_range_y_lbl, self._km_aim_range_y)

            self._km_wasd_lbl = QLabel(bridge.tr.get("keymapper.wasd_size", "WASD Size (%)"))
            self._km_wasd_size = QDoubleSpinBox()
            self._km_wasd_size.setRange(4.0, 35.0)
            self._km_wasd_size.setDecimals(0)
            self._km_wasd_size.setSingleStep(1.0)
            self._km_wasd_size.setSuffix(" %")
            self._km_wasd_size.setStyleSheet(spin_style)
            self._km_wasd_size.valueChanged.connect(self._on_wasd_size_changed)
            insp_form.addRow(self._km_wasd_lbl, self._km_wasd_size)
            km_lay.addWidget(inspector)

            km_btns = QHBoxLayout()
            self._btn_del_km = QPushButton(bridge.tr.get("btn.remove", "Remove"))
            self._btn_del_km.setProperty("class", "actionBtn")
            self._btn_del_km.clicked.connect(self._remove_selected_binding)
            self._btn_save_km = QPushButton(bridge.tr.get("btn.save_profile", "Save Keymap"))
            self._btn_save_km.setProperty("class", "actionBtn")
            self._btn_save_km.clicked.connect(self._on_save_keymap_clicked)
            km_btns.addWidget(self._btn_del_km)
            km_btns.addWidget(self._btn_save_km)
            km_lay.addLayout(km_btns)
            self._scaled_canvas.on_binding_selected = self._select_binding_in_list

            # Native Right-Edge BlueStacks Abbreviation Rail
            self._rail = QFrame(self._emu_page)
            self._rail.setObjectName("RightRail")
            self._rail.setFixedWidth(64)
            rail_layout = QVBoxLayout(self._rail)
            rail_layout.setContentsMargins(6, 8, 6, 8)
            rail_layout.setSpacing(8)

            self._btn_km = QPushButton("KM")
            self._btn_apk = QPushButton("APK")
            self._btn_res = QPushButton("RES")
            self._btn_arm = QPushButton("ARM")
            self._btn_fs = QPushButton("FS")
            self._btn_lang = QPushButton(bridge.currentLanguage.upper())

            for btn in (self._btn_km, self._btn_apk, self._btn_res, self._btn_arm, self._btn_fs, self._btn_lang):
                btn.setProperty("class", "railBtn")
                btn.setCursor(Qt.CursorShape.PointingHandCursor)

            self._btn_km.clicked.connect(self._open_km_dialog)
            self._btn_apk.clicked.connect(self._open_apk_picker)
            self._btn_res.clicked.connect(self._open_res_dialog)
            self._btn_arm.clicked.connect(self._open_arm_modal)
            self._btn_fs.clicked.connect(self._toggle_fullscreen)
            self._btn_lang.clicked.connect(self._open_lang_dialog)

            self._fs_shortcut = QShortcut(QKeySequence("F11"), self)
            self._fs_shortcut.setContext(Qt.ShortcutContext.ApplicationShortcut)
            self._fs_shortcut.activated.connect(self._toggle_fullscreen)

            rail_layout.addWidget(self._btn_km)
            rail_layout.addWidget(self._btn_apk)
            rail_layout.addWidget(self._btn_res)
            rail_layout.addWidget(self._btn_arm)
            rail_layout.addWidget(self._btn_fs)
            rail_layout.addStretch(1)
            rail_layout.addWidget(self._btn_lang)

            emu_layout.addWidget(self._rail, 0)
            self._stack.addWidget(self._emu_page)

            bridge.statusChanged.connect(self._sync_mode)
            bridge.westonWindowReady.connect(self._schedule_embed_weston)
            bridge.sessionRestarting.connect(self._on_session_restarting)
            bridge.languageChanged.connect(self._refresh_texts)
            bridge.settingsChanged.connect(self._refresh_resolutions)
            bridge.keymapChanged.connect(self._refresh_keymap)
            bridge.installerChanged.connect(self._refresh_arm_dialog)
            bridge.setupModalCloseRequested.connect(self._close_arm_modal)
            app.applicationStateChanged.connect(self._on_app_state_changed)
            app.focusChanged.connect(self._on_focus_widget_changed)

            self._refresh_languages()
            self._refresh_resolutions()
            self._refresh_keymap()
            self._refresh_arm_dialog()
            self._refresh_texts()
            self._sync_mode()

        def _on_app_state_changed(self, state) -> None:
            if state != Qt.ApplicationState.ApplicationActive:
                self._scaled_canvas._gl_win.setMouseGrabEnabled(False)
                bridge.deactivateAim()

        def _on_focus_widget_changed(self, _old, new) -> None:
            if new is not None and new not in (
                self,
                self._scaled_canvas,
                self._scaled_canvas._gl_container,
                self._viewport_host,
            ):
                self._scaled_canvas._gl_win.setMouseGrabEnabled(False)
                bridge.deactivateAim()

        def focusNextPrevChild(self, _next: bool) -> bool:
            if (
                hasattr(self, "_stack")
                and hasattr(self, "_scaled_canvas")
                and self._stack.currentIndex() == 1
                and bridge.keymapperActive
                and not self._scaled_canvas.show_keymap_overlay
            ):
                return False
            return super().focusNextPrevChild(_next)

        def event(self, ev) -> bool:
            if (
                hasattr(self, "_stack")
                and hasattr(self, "_scaled_canvas")
                and self._stack.currentIndex() == 1
                and bridge.keymapperActive
                and not self._scaled_canvas.show_keymap_overlay
                and QApplication.activeWindow() is self
                and QGuiApplication.focusWindow() is not self._scaled_canvas._gl_win
            ):
                if ev.type() == QEvent.Type.ShortcutOverride and ev.key() != int(Qt.Key.Key_F11):
                    ev.accept()
                    return True
                if ev.type() == QEvent.Type.KeyPress and ev.key() in (
                    int(Qt.Key.Key_Tab),
                    int(Qt.Key.Key_Backtab),
                ):
                    self._scaled_canvas._gl_win.keyPressEvent(ev)
                    return True
                if ev.type() == QEvent.Type.KeyRelease and ev.key() in (
                    int(Qt.Key.Key_Tab),
                    int(Qt.Key.Key_Backtab),
                ):
                    self._scaled_canvas._gl_win.keyReleaseEvent(ev)
                    return True
            return super().event(ev)

        def keyPressEvent(self, event) -> None:
            if (
                self._stack.currentIndex() == 1
                and QGuiApplication.focusWindow() is not self._scaled_canvas._gl_win
            ):
                self._scaled_canvas._gl_win.keyPressEvent(event)
                return
            super().keyPressEvent(event)

        def keyReleaseEvent(self, event) -> None:
            if (
                self._stack.currentIndex() == 1
                and QGuiApplication.focusWindow() is not self._scaled_canvas._gl_win
            ):
                self._scaled_canvas._gl_win.keyReleaseEvent(event)
                return
            super().keyReleaseEvent(event)

        def changeEvent(self, event) -> None:
            if event.type() == QEvent.Type.ActivationChange and not self.isActiveWindow():
                self._scaled_canvas._gl_win.setMouseGrabEnabled(False)
                bridge.deactivateAim()
            super().changeEvent(event)

        def _sync_mode(self) -> None:
            initialized = bool(bridge.status.get("containerInitialized"))
            if initialized:
                if self._stack.currentIndex() != 1:
                    self._stack.setCurrentIndex(1)
                    if not self.isFullScreen():
                        screen = app.primaryScreen()
                        avail = screen.availableGeometry() if screen else QRect(0, 0, 1280, 720)
                        mon_ratio = avail.width() / max(1, avail.height())
                        win_h = max(540, min(int(avail.height() * 0.86), 900))
                        win_w = min(avail.width(), max(860, int(round(win_h * mon_ratio))))
                        win_h = min(avail.height(), max(480, int(round(win_w / mon_ratio))))
                        min_h = 480
                        min_w = max(760, int(round(min_h * mon_ratio)))
                        self.setMinimumSize(min_w, min_h)
                        self.resize(win_w, win_h)
                    self._scaled_canvas.setFocus()
                if not self._session_boot_requested and self._embedded_win_id == 0:
                    self._session_boot_requested = True
                    bridge.startWindowedSession("")
            else:
                self._stack.setCurrentIndex(0)
                self.resize(740, 600)
                self.setMinimumSize(500, 460)

        def _on_session_restarting(self) -> None:
            self._scaled_canvas.stop_capture()
            self._embedded_win_id = 0

        def _schedule_embed_weston(self, win_id: int) -> None:
            if not win_id:
                return
            self._embedded_win_id = win_id
            self._embed_retries = 0
            QTimer.singleShot(450, self._attempt_reparent)

        def _attempt_reparent(self) -> None:
            if not self._embedded_win_id:
                return
            src_w = bridge.window_ctrl.config.width
            src_h = bridge.window_ctrl.config.height
            parent_id = int(self._viewport_host.winId())
            ok = x11_bridge.reparent_redirected(self._embedded_win_id, parent_id, src_w, src_h)
            if ok:
                self._scaled_canvas.raise_()
                self._scaled_canvas.start_capture(self._embedded_win_id, src_w, src_h)
                self._scaled_canvas.setFocus()
            elif self._embed_retries < 8:
                self._embed_retries += 1
                QTimer.singleShot(300, self._attempt_reparent)

        def _open_res_dialog(self) -> None:
            bridge.deactivateAim()
            scr = self.screen() or app.primaryScreen()
            if scr is not None:
                sz = scr.size()
                mw, mh = detect_monitor_resolution(
                    preferred_connector=scr.name(),
                    fallback_w=int(sz.width()),
                    fallback_h=int(sz.height()),
                )
                bridge.set_monitor_size(mw, mh)
            self._refresh_resolutions()
            self._res_dialog.show()
            self._res_dialog.raise_()

        def _set_res_aspect_filter(self, aspect_key: str) -> None:
            self._res_aspect_filter = aspect_key
            for key, btn in self._res_aspect_btns.items():
                btn.setProperty("active", "true" if key == aspect_key else "false")
                btn.style().unpolish(btn)
                btn.style().polish(btn)
            self._refresh_resolutions()

        def _open_lang_dialog(self) -> None:
            bridge.deactivateAim()
            self._lang_dialog.show()
            self._lang_dialog.raise_()

        def _open_km_dialog(self) -> None:
            bridge.deactivateAim()
            self._scaled_canvas.show_keymap_overlay = True
            self._scaled_canvas.sync_cursor_state()
            self._scaled_canvas.update()
            self._km_dialog.show()
            self._km_dialog.raise_()

        def _on_km_dialog_closed(self, _res: int = 0) -> None:
            self._scaled_canvas.show_keymap_overlay = False
            self._scaled_canvas._pending_key_id = ""
            self._scaled_canvas.sync_cursor_state()
            self._scaled_canvas.update()
            self._scaled_canvas.setFocus()

        def _refresh_texts(self) -> None:
            tr = bridge.tr
            self._btn_lang.setText(bridge.currentLanguage.upper())
            self._btn_km.setToolTip(tr.get("keymapper.title", "Keymapper"))
            self._btn_apk.setToolTip(tr.get("btn.install_apk", "Install APK"))
            self._btn_res.setToolTip(tr.get("resolution.title", "Resolution"))
            self._btn_arm.setToolTip(tr.get("settings.translator", "ARM Translator"))
            self._btn_fs.setToolTip(tr.get("sidebar.fullscreen", "Fullscreen (F11)"))
            self._btn_lang.setToolTip(tr.get("settings.language", "Language"))
            self._res_dialog.setWindowTitle(tr.get("resolution.title", "Resolution"))
            self._lang_dialog.setWindowTitle(tr.get("settings.language", "Language"))
            self._km_dialog.setWindowTitle(tr.get("keymapper.title", "Keymapper"))
            if self._arm_dialog is not None:
                self._arm_dialog.setWindowTitle(tr.get("settings.translator", "ARM Translator"))
            self._refresh_resolutions()
            self._refresh_keymap()
            self._refresh_arm_dialog()

        def _refresh_resolutions(self) -> None:
            tr = bridge.tr
            mw = bridge.status.get("monitorWidth", 1920)
            mh = bridge.status.get("monitorHeight", 1080)
            self._monitor_lbl.setText(
                tr.get("resolution.monitor_info", "Monitor: {w}x{h}").replace("{w}", str(mw)).replace("{h}", str(mh))
            )
            self._fps_locked_lbl.setText(tr.get("resolution.fps_locked", "Max FPS: 60 (Fixed)"))
            self._res_list.clear()
            cur_w = bridge.settings.get("width", 1680)
            cur_h = bridge.settings.get("height", 720)
            for p in bridge.resolutionPresets:
                if self._res_aspect_filter != "all" and p.get("aspect") != self._res_aspect_filter:
                    continue
                text = p["label"]
                if p.get("exceedsMonitor"):
                    warn = tr.get(
                        "resolution.exceeds_monitor",
                        "Larger than monitor ({w}x{h}): works, renders extra pixels",
                    ).replace("{w}", str(mw)).replace("{h}", str(mh))
                    text = f"{text}\n  ⚠ {warn}"
                item = QListWidgetItem(text)
                item.setData(Qt.ItemDataRole.UserRole, (p["width"], p["height"]))
                self._res_list.addItem(item)
                if p["width"] == cur_w and p["height"] == cur_h:
                    self._res_list.setCurrentItem(item)

        def _on_resolution_clicked(self, item: QListWidgetItem) -> None:
            w, h = item.data(Qt.ItemDataRole.UserRole)
            if w == bridge.settings.get("width") and h == bridge.settings.get("height"):
                return
            tr = bridge.tr
            box = QMessageBox(self)
            box.setWindowTitle(tr.get("confirm.res_title", "Restart Emulator?"))
            box.setText(
                tr.get(
                    "confirm.res_msg",
                    "Changing resolution to {w}x{h} requires restarting the emulator session. Restart now?",
                ).replace("{w}", str(w)).replace("{h}", str(h))
            )
            btn_ok = box.addButton(
                tr.get("confirm.restart_apply", "Restart & Apply"),
                QMessageBox.ButtonRole.AcceptRole,
            )
            box.addButton(tr.get("btn.cancel", "Cancel"), QMessageBox.ButtonRole.RejectRole)
            box.exec()
            if box.clickedButton() == btn_ok:
                self._res_dialog.accept()
                bridge.restartWithResolution(w, h)
            else:
                self._refresh_resolutions()

        def _refresh_languages(self) -> None:
            self._lang_list.clear()
            for lang in bridge.languages:
                item = QListWidgetItem(f"{lang['name']} ({lang['code']})")
                item.setData(Qt.ItemDataRole.UserRole, lang["code"])
                self._lang_list.addItem(item)
                if lang["code"] == bridge.currentLanguage:
                    self._lang_list.setCurrentItem(item)

        def _on_language_clicked(self, item: QListWidgetItem) -> None:
            bridge.setLanguage(item.data(Qt.ItemDataRole.UserRole))
            self._lang_dialog.accept()

        def _refresh_keymap(self) -> None:
            tr = bridge.tr
            self._scaled_canvas.sync_cursor_state()
            self._km_profile_lbl.setText(tr.get("keymapper.profile", "Active Profile"))
            self._btn_new_profile.setToolTip(tr.get("keymapper.new_profile", "New Profile"))
            self._btn_rename_profile.setToolTip(tr.get("keymapper.rename_profile", "Rename Profile"))
            self._btn_del_profile.setToolTip(tr.get("keymapper.delete_profile", "Delete Profile"))
            profiles = bridge.keymapProfiles
            active_pid = bridge.activeProfileId
            self._km_profile_combo.blockSignals(True)
            self._km_profile_combo.clear()
            sel_prof_idx = 0
            for idx, p in enumerate(profiles):
                self._km_profile_combo.addItem(p["name"], p["id"])
                if p["id"] == active_pid:
                    sel_prof_idx = idx
            if profiles:
                self._km_profile_combo.setCurrentIndex(sel_prof_idx)
            self._km_profile_combo.blockSignals(False)
            self._btn_del_profile.setEnabled(len(profiles) > 1)
            self._km_pill.blockSignals(True)
            self._km_pill.setChecked(bool(bridge.keymapperActive))
            self._km_pill.blockSignals(False)
            self._km_show_keys_pill.blockSignals(True)
            self._km_show_keys_pill.setChecked(bool(bridge.showKeymapBadges))
            self._km_show_keys_pill.blockSignals(False)
            self._km_show_keys_lbl.setText(tr.get("keymapper.show_keys", "Show Mapped Keys"))
            self._km_fps_pill.blockSignals(True)
            self._km_fps_pill.setChecked(bool(bridge.showFpsCounter))
            self._km_fps_pill.blockSignals(False)
            self._km_fps_lbl.setText(tr.get("keymapper.show_fps", "Show FPS Counter"))
            self._km_status_lbl.setText(
                tr.get("keymapper.active", "Keymapper Active")
                if bridge.keymapperActive
                else tr.get("keymapper.inactive", "Keymapper Off")
            )
            self._km_status_lbl.setStyleSheet(
                f"font-size: 13px; font-weight: bold; color: {'#2ED573' if bridge.keymapperActive else '#F1F5F9'};"
            )
            self._km_hint_lbl.setText(tr.get("keymapper.hint", ""))
            self._btn_add_key.setText(tr.get("btn.add_tap", "+ Key"))
            self._btn_add_wasd.setText(tr.get("btn.add_wasd", "+ WASD"))
            self._btn_add_aim.setText(tr.get("btn.add_aim", "+ Aim"))
            self._btn_add_fire.setText(tr.get("btn.add_fire", "+ Fire (Left Click)"))
            self._btn_add_scope.setText(tr.get("btn.add_scope", "+ Scope (Right Click)"))
            self._km_key_lbl.setText(tr.get("keymapper.assign_key", "Assign Key"))
            self._km_sens_x_lbl.setText(tr.get("keymapper.sens_x", "Aim Sensitivity X (%)"))
            self._km_sens_y_lbl.setText(tr.get("keymapper.sens_y", "Aim Sensitivity Y (%)"))
            self._km_aim_range_x_lbl.setText(tr.get("keymapper.aim_range_x", "Aim Range H (%)"))
            self._km_aim_range_y_lbl.setText(tr.get("keymapper.aim_range_y", "Aim Range V (%)"))
            self._km_wasd_lbl.setText(tr.get("keymapper.wasd_size", "WASD Size (%)"))
            self._btn_del_km.setText(tr.get("btn.remove", "Remove"))
            self._btn_save_km.setText(tr.get("btn.save_profile", "Save Keymap"))

            prev_id = self._scaled_canvas.selected_binding_id
            self._km_list.blockSignals(True)
            self._km_list.clear()
            selected_row = 0
            bindings = bridge.activeProfile.get("bindings", [])
            has_wasd = any(b["kind"] == "wasd" for b in bindings)
            has_aim = any(b["kind"] == "aim" for b in bindings)
            has_fire = any(
                b["kind"] == "tap" and str(b.get("key", "")).lower() == "mouseleft"
                for b in bindings
            )
            has_scope = any(
                b["kind"] == "tap" and str(b.get("key", "")).lower() == "mouseright"
                for b in bindings
            )
            self._btn_add_wasd.setEnabled(not has_wasd)
            self._btn_add_aim.setEnabled(not has_aim)
            self._btn_add_fire.setEnabled(not has_fire)
            self._btn_add_scope.setEnabled(not has_scope)
            for idx, b in enumerate(bindings):
                if b["kind"] == "aim":
                    label = f"AIM  •  [{b['key']}]  •  X {b.get('sensitivity_x', 25.0):.1f}%  Y {b.get('sensitivity_y', 20.0):.1f}%"
                elif b["kind"] == "wasd":
                    label = f"WASD  •  [W/A/S/D]  ({b['x']:.2f}, {b['y']:.2f})"
                else:
                    label = f"KEY  •  [{b['key']}]  ({b['x']:.2f}, {b['y']:.2f})"
                item = QListWidgetItem(label)
                item.setData(Qt.ItemDataRole.UserRole, b["id"])
                self._km_list.addItem(item)
                if b["id"] == prev_id:
                    selected_row = idx
            if bindings:
                self._km_list.setCurrentRow(selected_row)
                self._scaled_canvas.selected_binding_id = bindings[selected_row]["id"]
            else:
                self._scaled_canvas.selected_binding_id = ""
            self._km_list.blockSignals(False)
            self._sync_km_inspector()
            self._scaled_canvas.update()

        def _select_binding_in_list(self, binding_id: str) -> None:
            for idx in range(self._km_list.count()):
                item = self._km_list.item(idx)
                if item.data(Qt.ItemDataRole.UserRole) == binding_id:
                    self._km_list.setCurrentRow(idx)
                    break

        def _on_km_list_selection(self, current, _prev) -> None:
            if current is not None:
                self._scaled_canvas.selected_binding_id = current.data(Qt.ItemDataRole.UserRole)
                self._scaled_canvas.update()
            self._sync_km_inspector()

        def _selected_binding_dict(self):
            bid = self._scaled_canvas.selected_binding_id
            for b in bridge.activeProfile.get("bindings", []):
                if b["id"] == bid:
                    return b
            return None

        def _sync_km_inspector(self) -> None:
            b = self._selected_binding_dict()
            has_sel = b is not None
            is_wasd = bool(has_sel and b["kind"] == "wasd")
            self._km_key_btn.setEnabled(has_sel and not is_wasd)
            self._btn_del_km.setEnabled(has_sel)
            self._km_key_btn.setText("W / A / S / D" if is_wasd else (b["key"] if has_sel else "-"))
            aim_b = next((x for x in bridge.activeProfile.get("bindings", []) if x["kind"] == "aim"), None)
            has_aim = aim_b is not None
            self._km_sens_x.setEnabled(has_aim)
            self._km_sens_y.setEnabled(has_aim)
            self._km_aim_range_x.setEnabled(has_aim)
            self._km_aim_range_y.setEnabled(has_aim)
            if has_aim:
                self._km_sens_x.blockSignals(True)
                self._km_sens_y.blockSignals(True)
                self._km_aim_range_x.blockSignals(True)
                self._km_aim_range_y.blockSignals(True)
                self._km_sens_x.setValue(float(aim_b.get("sensitivity_x", 25.0)))
                self._km_sens_y.setValue(float(aim_b.get("sensitivity_y", 20.0)))
                self._km_aim_range_x.setValue(round(float(aim_b.get("range_x", aim_b.get("radius", 0.20))) * 100.0, 1))
                self._km_aim_range_y.setValue(round(float(aim_b.get("range_y", aim_b.get("radius", 0.20))) * 100.0, 1))
                self._km_sens_x.blockSignals(False)
                self._km_sens_y.blockSignals(False)
                self._km_aim_range_x.blockSignals(False)
                self._km_aim_range_y.blockSignals(False)
            wasd_b = next((x for x in bridge.activeProfile.get("bindings", []) if x["kind"] == "wasd"), None)
            has_wasd = wasd_b is not None
            self._km_wasd_size.setEnabled(has_wasd)
            if has_wasd:
                self._km_wasd_size.blockSignals(True)
                self._km_wasd_size.setValue(round(float(wasd_b.get("radius", 0.12)) * 100.0))
                self._km_wasd_size.blockSignals(False)

        def _on_add_key_clicked(self) -> None:
            new_id = bridge.addBinding("tap", 0.50, 0.50)
            self._scaled_canvas.selected_binding_id = new_id
            self._scaled_canvas._pending_key_id = new_id
            self._select_binding_in_list(new_id)
            self._scaled_canvas.setFocus()
            self._scaled_canvas.update()

        def _on_add_wasd_clicked(self) -> None:
            new_id = bridge.addBinding("wasd", 0.18, 0.72)
            self._scaled_canvas._pending_key_id = ""
            self._scaled_canvas.selected_binding_id = new_id
            self._select_binding_in_list(new_id)
            self._scaled_canvas.update()

        def _on_add_aim_clicked(self) -> None:
            new_id = bridge.addBinding("aim", 0.65, 0.45)
            self._scaled_canvas._pending_key_id = ""
            self._scaled_canvas.selected_binding_id = new_id
            self._select_binding_in_list(new_id)
            self._scaled_canvas.update()

        def _on_add_fire_clicked(self) -> None:
            new_id = bridge.addKeyPreset("MouseLeft", "Fire", 0.84, 0.60)
            self._scaled_canvas._pending_key_id = ""
            self._scaled_canvas.selected_binding_id = new_id
            self._select_binding_in_list(new_id)
            self._scaled_canvas.update()

        def _on_add_scope_clicked(self) -> None:
            new_id = bridge.addKeyPreset("MouseRight", "Scope", 0.88, 0.44)
            self._scaled_canvas._pending_key_id = ""
            self._scaled_canvas.selected_binding_id = new_id
            self._select_binding_in_list(new_id)
            self._scaled_canvas.update()

        def _on_profile_selected(self, idx: int) -> None:
            if idx < 0:
                return
            pid = self._km_profile_combo.itemData(idx)
            if pid and pid != bridge.activeProfileId:
                self._scaled_canvas._pending_key_id = ""
                bridge.selectKeymapProfile(str(pid))

        def _on_new_profile_clicked(self) -> None:
            tr = bridge.tr
            name, ok = QInputDialog.getText(
                self._km_dialog,
                tr.get("keymapper.new_profile", "New Profile"),
                tr.get("keymapper.profile_name_prompt", "Profile name:"),
            )
            if ok and name.strip():
                self._scaled_canvas._pending_key_id = ""
                bridge.createKeymapProfile(name.strip(), True)

        def _on_rename_profile_clicked(self) -> None:
            tr = bridge.tr
            cur_name = self._km_profile_combo.currentText()
            pid = bridge.activeProfileId
            name, ok = QInputDialog.getText(
                self._km_dialog,
                tr.get("keymapper.rename_profile", "Rename Profile"),
                tr.get("keymapper.profile_name_prompt", "Profile name:"),
                text=cur_name,
            )
            if ok and name.strip():
                bridge.renameKeymapProfile(pid, name.strip())

        def _on_delete_profile_clicked(self) -> None:
            if len(bridge.keymapProfiles) <= 1:
                return
            tr = bridge.tr
            cur_name = self._km_profile_combo.currentText()
            pid = bridge.activeProfileId
            msg = tr.get("keymapper.confirm_delete_profile", "Delete profile '{name}'?").replace("{name}", cur_name)
            ans = QMessageBox.question(
                self._km_dialog,
                tr.get("keymapper.delete_profile", "Delete Profile"),
                msg,
            )
            if ans == QMessageBox.StandardButton.Yes:
                self._scaled_canvas._pending_key_id = ""
                bridge.deleteKeymapProfile(pid)

        def _on_save_keymap_clicked(self) -> None:
            self._scaled_canvas._pending_key_id = ""
            saved_path = bridge.saveKeymap()
            msg = bridge.tr.get(
                "keymapper.saved_at", "Saved successfully at {path}"
            ).replace("{path}", saved_path)
            QMessageBox.information(
                self._km_dialog,
                bridge.tr.get("keymapper.title", "Keymapper"),
                msg,
            )

        def _on_key_captured(self, key_name: str) -> None:
            b = self._selected_binding_dict()
            if b is not None:
                self._scaled_canvas._pending_key_id = ""
                bridge.updateBindingKey(b["id"], key_name)

        def _on_aim_sensitivity_changed(self, _val: float) -> None:
            aim_b = next((x for x in bridge.activeProfile.get("bindings", []) if x["kind"] == "aim"), None)
            if aim_b is not None:
                bridge.updateAimSensitivity(
                    aim_b["id"],
                    round(self._km_sens_x.value(), 1),
                    round(self._km_sens_y.value(), 1),
                )

        def _toggle_fullscreen(self) -> None:
            is_fs = self.isFullScreen()
            if is_fs:
                self.showNormal()
                self._rail.setVisible(True)
            else:
                self._rail.setVisible(False)
                self.showFullScreen()
            self._btn_fs.setProperty("active", "false" if is_fs else "true")
            self._btn_fs.style().unpolish(self._btn_fs)
            self._btn_fs.style().polish(self._btn_fs)

        def _on_aim_range_changed(self, _val: float) -> None:
            aim_b = next((x for x in bridge.activeProfile.get("bindings", []) if x["kind"] == "aim"), None)
            if aim_b is not None:
                bridge.updateAimRange(
                    aim_b["id"],
                    float(self._km_aim_range_x.value()) / 100.0,
                    float(self._km_aim_range_y.value()) / 100.0,
                )

        def _on_wasd_size_changed(self, val: float) -> None:
            wasd_b = next((x for x in bridge.activeProfile.get("bindings", []) if x["kind"] == "wasd"), None)
            if wasd_b is not None:
                bridge.updateWasdRadius(wasd_b["id"], float(val) / 100.0)

        def eventFilter(self, obj, ev) -> bool:
            if (
                obj is self._km_dialog
                and self._scaled_canvas.show_keymap_overlay
                and self._scaled_canvas._pending_key_id
                and not self._km_key_btn._capturing
                and not any(
                    w.hasFocus()
                    for w in (self._km_sens_x, self._km_sens_y, self._km_aim_range_x, self._km_aim_range_y, self._km_wasd_size)
                )
            ):
                if ev.type() == QEvent.Type.ShortcutOverride:
                    ev.accept()
                    return True
                if ev.type() == QEvent.Type.KeyPress and not ev.isAutoRepeat():
                    if ev.key() == Qt.Key.Key_Escape:
                        self._scaled_canvas._pending_key_id = ""
                        self._scaled_canvas.update()
                        return True
                    name = _qt_event_to_keyname(ev)
                    if name:
                        pid = self._scaled_canvas._pending_key_id
                        self._scaled_canvas._pending_key_id = ""
                        bridge.updateBindingKey(pid, name)
                        return True
            return super().eventFilter(obj, ev)

        def _remove_selected_binding(self) -> None:
            item = self._km_list.currentItem()
            if item:
                bridge.removeBinding(item.data(Qt.ItemDataRole.UserRole))

        def _open_apk_picker(self) -> None:
            path, _ = QFileDialog.getOpenFileName(
                self,
                bridge.tr.get("btn.install_apk", "Install APK"),
                "",
                "Android APK (*.apk);;All files (*)",
            )
            if path:
                bridge.installApk(path)

        def _ensure_arm_dialog(self) -> None:
            if self._arm_dialog is not None:
                return
            dlg = QDialog(self)
            dlg.setWindowTitle(bridge.tr.get("settings.translator", "ARM Translator"))
            dlg.resize(540, 430)
            lay = QVBoxLayout(dlg)
            lay.setContentsMargins(18, 18, 18, 18)
            lay.setSpacing(12)

            self._arm_title_lbl = QLabel(bridge.tr.get("settings.translator", "ARM Translator"))
            self._arm_title_lbl.setStyleSheet("font-size: 16px; font-weight: bold;")
            lay.addWidget(self._arm_title_lbl)

            self._arm_active_lbl = QLabel("")
            self._arm_active_lbl.setStyleSheet("color: #2ED573; font-size: 12px; font-weight: bold;")
            lay.addWidget(self._arm_active_lbl)

            self._arm_combo = QComboBox()
            self._arm_combo.setStyleSheet(
                "QComboBox { background-color: #1A2336; color: #F1F5F9; border: 1px solid #29354D; "
                "border-radius: 6px; padding: 8px; font-size: 13px; }"
            )
            self._arm_combo.currentIndexChanged.connect(self._refresh_arm_bundle_badge)
            lay.addWidget(self._arm_combo)

            self._arm_bundle_lbl = QLabel("")
            self._arm_bundle_lbl.setStyleSheet(
                "background-color: #121928; border: 1px solid #29354D; border-radius: 6px; padding: 8px; font-size: 12px;"
            )
            lay.addWidget(self._arm_bundle_lbl)

            self._arm_apply_btn = QPushButton("")
            self._arm_apply_btn.setStyleSheet(
                "QPushButton { background-color: #38BDF8; color: #081018; border-radius: 6px; padding: 10px; "
                "font-weight: bold; font-size: 13px; } "
                "QPushButton:disabled { background-color: #1A2336; color: #64748B; }"
            )
            self._arm_apply_btn.clicked.connect(self._on_apply_arm_clicked)
            lay.addWidget(self._arm_apply_btn)

            self._arm_log = QPlainTextEdit()
            self._arm_log.setReadOnly(True)
            self._arm_log.setStyleSheet(
                "background-color: #05080F; color: #F1F5F9; border: 1px solid #29354D; "
                "border-radius: 6px; font-family: monospace; font-size: 11px;"
            )
            lay.addWidget(self._arm_log, 1)

            btn_row = QHBoxLayout()
            btn_row.addStretch(1)
            self._arm_close_btn = QPushButton(bridge.tr.get("btn.close", "Close"))
            self._arm_close_btn.setProperty("class", "actionBtn")
            self._arm_close_btn.clicked.connect(dlg.accept)
            btn_row.addWidget(self._arm_close_btn)
            lay.addLayout(btn_row)

            self._arm_dialog = dlg
            self._refresh_arm_dialog()

        def _refresh_arm_bundle_badge(self) -> None:
            if self._arm_dialog is None:
                return
            tr = bridge.tr
            sel = self._arm_combo.currentData() or "libhoudini"
            bundles = bridge.status.get("bundledTranslators") or {}
            ready = sel == "none" or bool(bundles.get(f"{sel}:13"))
            status_txt = (
                tr.get("installer.bundle_ready", "Local archive ready")
                if ready
                else tr.get("installer.bundle_missing", "Local archive missing")
            )
            color = "#2ED573" if ready else "#F59E0B"
            prefix = tr.get("installer.bundle_status", "Local Installer Bundle")
            self._arm_bundle_lbl.setText(f"<span style='color:#94A3B8'>{prefix}:</span> <b style='color:{color}'>{status_txt}</b>")

        def _refresh_arm_dialog(self) -> None:
            if self._arm_dialog is None:
                return
            tr = bridge.tr
            self._arm_dialog.setWindowTitle(tr.get("settings.translator", "ARM Translator"))
            self._arm_title_lbl.setText(tr.get("settings.translator", "ARM Translator"))
            active = bridge.status.get("activeTranslator", "none")
            self._arm_active_lbl.setText(f"{tr.get('settings.translator', 'ARM Translator')}: {active.upper()}")

            prev_sel = self._arm_combo.currentData() or active
            self._arm_combo.blockSignals(True)
            self._arm_combo.clear()
            options = [
                ("libhoudini", tr.get("installer.arm_libhoudini", "libhoudini (Best compatibility)")),
                ("libndk", tr.get("installer.arm_libndk", "libndk (Developed by Google, may have bugs)")),
                ("none", tr.get("installer.arm_none", "Native x86 / x86_64 (No ARM translator)")),
            ]
            target_idx = 0
            for idx, (arm_id, label) in enumerate(options):
                self._arm_combo.addItem(label, arm_id)
                if arm_id == prev_sel:
                    target_idx = idx
            self._arm_combo.setCurrentIndex(target_idx)
            self._arm_combo.blockSignals(False)

            self._arm_apply_btn.setText(tr.get("btn.switch_translator", "Apply ARM Translator"))
            self._arm_apply_btn.setEnabled(not bridge.installerBusy)
            self._arm_close_btn.setText(tr.get("btn.close", "Close"))
            self._arm_log.setPlainText(bridge.installerLog)
            sb = self._arm_log.verticalScrollBar()
            sb.setValue(sb.maximum())
            self._refresh_arm_bundle_badge()

        def _on_apply_arm_clicked(self) -> None:
            sel = self._arm_combo.currentData() or "libhoudini"
            tr = bridge.tr
            box = QMessageBox(self._arm_dialog)
            box.setWindowTitle(tr.get("confirm.arm_title", "Restart Emulator & Container?"))
            box.setText(
                tr.get(
                    "confirm.arm_msg",
                    "Switching ARM translator to '{arm}' requires restarting the Android container and emulator. Restart now?",
                ).replace("{arm}", str(sel))
            )
            btn_ok = box.addButton(
                tr.get("confirm.restart_apply", "Restart & Apply"),
                QMessageBox.ButtonRole.AcceptRole,
            )
            box.addButton(tr.get("btn.cancel", "Cancel"), QMessageBox.ButtonRole.RejectRole)
            box.exec()
            if box.clickedButton() == btn_ok:
                bridge.switchTranslator(str(sel), "13")

        def _open_arm_modal(self) -> None:
            self._ensure_arm_dialog()
            self._refresh_arm_dialog()
            self._arm_dialog.show()
            self._arm_dialog.raise_()

        def _close_arm_modal(self) -> None:
            if self._arm_dialog is not None:
                self._arm_dialog.accept()

        def closeEvent(self, event) -> None:
            self._scaled_canvas._gl_win.setMouseGrabEnabled(False)
            if self._allow_direct_exit or not bridge.status.get("containerInitialized"):
                event.accept()
                return

            box = QMessageBox(self)
            box.setWindowTitle(bridge.tr.get("close.title", "Close Waydroid Gaming?"))
            box.setText(
                bridge.tr.get(
                    "close.message",
                    "Do you want to close the emulator including the Android container?",
                )
            )
            btn_all = box.addButton(
                bridge.tr.get("close.with_container", "Close Emulator & Stop Container"),
                QMessageBox.ButtonRole.DestructiveRole,
            )
            btn_win = box.addButton(
                bridge.tr.get("close.window_only", "Close Window Only"),
                QMessageBox.ButtonRole.AcceptRole,
            )
            box.addButton(
                bridge.tr.get("btn.cancel", "Cancel"),
                QMessageBox.ButtonRole.RejectRole,
            )
            box.exec()
            clicked = box.clickedButton()
            if clicked == btn_all:
                self._scaled_canvas.stop_capture()
                bridge.closeEmulator(True)
                self._allow_direct_exit = True
                event.accept()
            elif clicked == btn_win:
                self._scaled_canvas.stop_capture()
                bridge.closeEmulator(False)
                self._allow_direct_exit = True
                event.accept()
            else:
                event.ignore()

    win = EmulatorWindow()
    win.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
