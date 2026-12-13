"""全局快捷键：基于 Windows 原生 RegisterHotKey 注册 Ctrl+Alt+V 呼出 / 隐藏主窗口。"""
from collections.abc import Callable
import ctypes
from ctypes import wintypes
import logging
import sys

from PySide6.QtCore import QAbstractNativeEventFilter, QCoreApplication, QObject, Signal

logger = logging.getLogger(__name__)

HOTKEY = "ctrl+alt+v"
WM_HOTKEY = 0x0312
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_NOREPEAT = 0x4000
VK_V = 0x56
DEFAULT_HOTKEY_ID = 0xC10B
DEFAULT_MODIFIERS = MOD_CONTROL | MOD_ALT | MOD_NOREPEAT


def _load_user32():
    """加载 Windows user32.dll 并配置 RegisterHotKey / UnregisterHotKey 原型。"""
    if sys.platform != "win32" or not hasattr(ctypes, "WinDLL"):
        return None
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
    user32.RegisterHotKey.restype = wintypes.BOOL
    user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.UnregisterHotKey.restype = wintypes.BOOL
    return user32


class _WinHotkeyEventFilter(QAbstractNativeEventFilter):
    """拦截 Qt 原生 Windows 事件队列中的 WM_HOTKEY 消息。"""

    def __init__(self, hotkey_id: int, callback: Callable[[], None]):
        super().__init__()
        self._hotkey_id = hotkey_id
        self._callback = callback

    def nativeEventFilter(self, eventType, message):  # noqa: N802 (Qt 虚函数命名)
        if bytes(eventType) in (b"windows_generic_MSG", b"windows_dispatcher_MSG"):
            try:
                msg = wintypes.MSG.from_address(int(message))
            except (TypeError, ValueError):
                return False, 0
            if msg.message == WM_HOTKEY and msg.wParam == self._hotkey_id:
                self._callback()
                return True, 0
        return False, 0


class HotkeyManager(QObject):
    """使用 Windows 原生 API 注册全局快捷键，触发 toggle 信号。"""

    toggled = Signal()

    def __init__(
        self,
        parent: QObject | None = None,
        *,
        hotkey_id: int = DEFAULT_HOTKEY_ID,
        modifiers: int = DEFAULT_MODIFIERS,
        vk: int = VK_V,
    ):
        super().__init__(parent)
        self._hotkey_id = hotkey_id
        self._modifiers = modifiers
        self._vk = vk
        self._registered = False
        self._user32 = None
        self._event_filter: _WinHotkeyEventFilter | None = None

    def start(self) -> bool:
        if self._registered:
            return True
        app = QCoreApplication.instance()
        if app is None:
            logger.warning("注册全局快捷键 %s 失败：Qt 应用尚未初始化", HOTKEY)
            return False
        try:
            user32 = _load_user32()
            if user32 is None:
                logger.warning("当前平台不支持 Windows 原生全局快捷键 %s", HOTKEY)
                return False
            ctypes.set_last_error(0)
            if not user32.RegisterHotKey(None, self._hotkey_id, self._modifiers, self._vk):
                err = ctypes.get_last_error()
                logger.warning("注册全局快捷键 %s 失败（Win32 错误码 %d）", HOTKEY, err)
                return False
            self._user32 = user32
            self._event_filter = _WinHotkeyEventFilter(self._hotkey_id, self._on_hotkey)
            app.installNativeEventFilter(self._event_filter)
            self._registered = True
            return True
        except Exception as exc:
            logger.warning("注册全局快捷键 %s 异常：%s", HOTKEY, exc)
            self._registered = False
            return False

    def stop(self) -> None:
        if not self._registered:
            return
        self._registered = False
        app = QCoreApplication.instance()
        if app is not None and self._event_filter is not None:
            app.removeNativeEventFilter(self._event_filter)
        self._event_filter = None
        if self._user32 is not None:
            try:
                self._user32.UnregisterHotKey(None, self._hotkey_id)
            except Exception as exc:
                logger.warning("移除全局快捷键 %s 失败：%s", HOTKEY, exc)
            self._user32 = None

    def _on_hotkey(self) -> None:
        self.toggled.emit()
