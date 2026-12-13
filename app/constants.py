"""项目共享常量与通用格式化函数（纯标准库，不依赖 PySide6）。"""
import time

DEFAULT_RETENTION_DAYS = 5
MIN_RETENTION_DAYS = 1
MAX_RETENTION_DAYS = 3650
VALID_TYPES = ("text", "image")
SECONDS_PER_DAY = 86400.0
MAX_IMAGE_FILE_BYTES = 20 * 1024 * 1024  # 20 MB

IMAGE_EXTENSIONS: frozenset[str] = frozenset(
    {"png", "jpg", "jpeg", "gif", "bmp", "webp", "ico", "tif", "tiff"}
)
IMAGE_FILE_SUFFIXES: frozenset[str] = frozenset(f".{ext}" for ext in IMAGE_EXTENSIONS)

# (模式值, 统一中文展示文案, 图标名称)
RECORD_MODE_OPTIONS: tuple[tuple[str, str, str], ...] = (
    ("all", "正常记录", "history"),
    ("text", "仅记录文字", "text"),
    ("image", "仅记录图片", "image"),
    ("paused", "暂停记录", "pause"),
)
RECORD_MODES: tuple[str, ...] = tuple(mode for mode, _, _ in RECORD_MODE_OPTIONS)


def format_time(ts: float) -> str:
    """将 Unix 时间戳格式化为本地日期时间字符串。"""
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(ts))
