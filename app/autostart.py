"""开机自启：通过注册表 HKCU Run 管理。"""
import sys
import winreg
from pathlib import Path

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE_NAME = "ClipboardHistory"


def _launch_command() -> str:
    """返回注册表启动命令：优先使用打包后的 exe，避免以 pythonw 名义自启。"""
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    exe = Path(__file__).resolve().parent.parent / "dist" / "历史剪贴板.exe"
    if exe.is_file():
        return f'"{exe}"'
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    launcher = pythonw if pythonw.exists() else Path(sys.executable)
    script = Path(__file__).resolve().parent / "main.py"
    return f'"{launcher}" "{script}"'


def is_enabled() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            value, _ = winreg.QueryValueEx(key, VALUE_NAME)
            return bool(value)
    except (FileNotFoundError, OSError):
        return False


def set_enabled(enabled: bool) -> bool:
    try:
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
            if enabled:
                winreg.SetValueEx(key, VALUE_NAME, 0, winreg.REG_SZ, _launch_command())
            else:
                try:
                    winreg.DeleteValue(key, VALUE_NAME)
                except FileNotFoundError:
                    pass
        return True
    except OSError:
        return False
