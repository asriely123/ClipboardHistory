"""自启模块测试：启动命令优先使用打包 exe，避免以 pythonw 名义显示。"""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import autostart


class AutostartTestCase(unittest.TestCase):
    def test_frozen_uses_sys_executable(self):
        with patch.object(sys, "frozen", True, create=True):
            with patch.object(sys, "executable", r"C:\demo\历史剪贴板.exe"):
                self.assertEqual(
                    autostart._launch_command(),
                    '"C:\\demo\\历史剪贴板.exe"',
                )

    def test_dev_uses_packaged_exe_when_exists(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fake_module = root / "app" / "autostart.py"
            fake_module.parent.mkdir(parents=True, exist_ok=True)
            fake_module.write_text("", encoding="utf-8")
            fake_exe = root / "dist" / "历史剪贴板.exe"
            fake_exe.parent.mkdir(parents=True, exist_ok=True)
            fake_exe.write_bytes(b"exe")
            with patch.object(autostart, "__file__", str(fake_module)):
                cmd = autostart._launch_command()
                self.assertEqual(cmd, f'"{fake_exe}"')
                self.assertNotIn("pythonw", cmd)

    def test_dev_falls_back_to_pythonw_when_no_exe(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fake_module = root / "app" / "autostart.py"
            fake_module.parent.mkdir(parents=True, exist_ok=True)
            fake_module.write_text("", encoding="utf-8")
            with patch.object(autostart, "__file__", str(fake_module)):
                cmd = autostart._launch_command()
                self.assertIn("pythonw", cmd)


if __name__ == "__main__":
    unittest.main()
