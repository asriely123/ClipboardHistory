"""自启模块测试：启动命令优先使用打包 exe，避免以 pythonw 名义显示。"""
import sys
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
        cmd = autostart._launch_command()
        self.assertIn("历史剪贴板.exe", cmd)
        self.assertNotIn("pythonw", cmd)

    def test_dev_falls_back_to_pythonw_when_no_exe(self):
        with patch.object(Path, "is_file", return_value=False):
            cmd = autostart._launch_command()
            self.assertIn("pythonw", cmd)


if __name__ == "__main__":
    unittest.main()
