# Windows 上的目录联接怎么算

把下载目录迁到另一个盘后，有人会在原处留一个目录联接（junction）。以前，扫描用户目录时会跳过这个联接，单独统计 `Downloads` 或 `.cache` 时却会把目标目录里的文件算进来。

现在 [扫描脚本](./storage-analyzer/scripts/scan.py) 先用 `os.lstat` 检查入口。入口本身是联接或符号链接时，大小按 0 字节计，子项列表为空。直接扫描目标目录仍能看到文件的实际大小。此检查只针对入口本身，不逐级检查上层目录。

## 复现和验证

请用 `git clone` 获取本仓库，再在仓库根目录运行[回归测试](./tests/test_storage_scan.py)。GitHub 下载的 ZIP 可能按 [`.gitattributes`](./.gitattributes) 的规则省略 `tests/`。测试只读写临时目录里的样本，不启动整机扫描或清理服务。

```powershell
python -I -B -S -X utf8 -m unittest discover -s tests -p test_storage_scan.py -v
```

Windows 用例在临时目录里创建一个指向“迁移目录”的 `Downloads` 联接。目标里有一个 2,048 字节的文件。修复前，直接统计联接得到 2,048 字节。修复后得到 0，目标仍为 2,048 字节。父目录里的 5 字节普通文件始终只计一次。其他系统跳过真实联接用例。

本分支基于数字生命卡兹克的 [KKKKhazix/khazix-skills 版本 `d7d6b2b`](https://github.com/KKKKhazix/khazix-skills/tree/d7d6b2b20e6372e9be012d57897b7113d49b4f96)，沿用 [MIT 许可](./LICENSE)。
