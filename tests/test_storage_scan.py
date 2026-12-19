import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'storage-analyzer/scripts'))
import scan


class WindowsScanRootTests(unittest.TestCase):
    def test_link_roots_are_not_opened(self):
        with tempfile.TemporaryDirectory(prefix='扫描入口-') as root:
            for tag in (0xA0000003, 0xA000000C):
                st = SimpleNamespace(st_mode=stat.S_IFDIR, st_reparse_tag=tag)
                with self.subTest(tag=hex(tag)), patch.object(os, 'lstat', return_value=st), \
                        patch.object(os, 'scandir') as walk, patch.object(os, 'listdir') as listing:
                    self.assertEqual(scan.dir_size_bytes(root), 0)
                    self.assertEqual(scan.scandir_children(root), [])
                    walk.assert_not_called()
                    listing.assert_not_called()

    def test_non_link_reparse_point_is_still_counted(self):
        with tempfile.TemporaryDirectory(prefix='云文件-') as root:
            (Path(root) / '资料').write_bytes(b'x' * 1024)
            st = SimpleNamespace(st_mode=stat.S_IFDIR, st_reparse_tag=0x9000001A)
            with patch.object(os, 'lstat', return_value=st):
                self.assertEqual(scan.dir_size_bytes(root), 1024)
                rows = scan.scandir_children(root, min_kb=1)
            self.assertEqual([(r['name'], r['size_kb']) for r in rows], [('资料', 1)])

    def test_regular_directory_still_counts_files_and_reuses_sizes(self):
        with tempfile.TemporaryDirectory(prefix='普通目录-') as root:
            folder = Path(root) / '资料'
            folder.mkdir()
            (folder / '数据').write_bytes(b'x' * 2048)
            sizes = {}
            self.assertEqual(scan.dir_size_bytes(root, sizes), 2048)
            with patch.object(os, 'scandir', side_effect=AssertionError('rescanned')):
                rows = scan.scandir_children(root, min_kb=1, sizes=sizes)
            self.assertEqual([(r['name'], r['size_kb']) for r in rows], [('资料', 2)])

    def test_missing_cache_is_quiet_but_read_errors_are_reported(self):
        with tempfile.TemporaryDirectory(prefix='缓存-') as tmp, patch.object(scan, 'SCAN_ERRORS', set()):
            path = Path(tmp) / '.cache'
            self.assertEqual(scan.dir_size_bytes(path), 0)
            self.assertEqual(scan.SCAN_ERRORS, set())
            with patch.object(os, 'lstat', side_effect=PermissionError('拒绝访问')):
                self.assertEqual(scan.dir_size_bytes(path), 0)
            self.assertEqual(scan.SCAN_ERRORS, {'拒绝访问'})

    @unittest.skipUnless(sys.platform == 'win32', 'Windows junction')
    def test_junction_as_root_and_as_child(self):
        with tempfile.TemporaryDirectory(prefix='联接测试-') as tmp:
            root = Path(tmp) / '用户'
            target = Path(tmp) / '迁移目录'
            root.mkdir()
            target.mkdir()
            (root / '本地文件').write_bytes(b'local')
            (target / '资料').write_bytes(b'x' * 2048)
            link = root / 'Downloads'
            subprocess.run(['cmd.exe', '/d', '/c', 'mklink', '/J', '用户\\Downloads', '迁移目录'],
                           cwd=tmp, check=True, capture_output=True)
            try:
                self.assertTrue(os.path.samefile(link, target))
                self.assertEqual(scan.dir_size_bytes(root), 5)
                self.assertEqual(scan.dir_size_bytes(link), 0)
                self.assertEqual(scan.scandir_children(str(link) + os.sep, min_kb=1), [])
                self.assertEqual(scan.dir_size_bytes(target), 2048)
            finally:
                link.rmdir()
