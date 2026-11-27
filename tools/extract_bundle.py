# -*- coding: utf-8 -*-
"""从 PyInstaller onedir 的 exe 中拆出 CArchive 内容。

这是重建免费版的第一步：把一个带 ``_internal`` 的 PyInstaller 程序
还原成可修改的中间文件（其中 ``z_PYZ.pyz`` 再交给 extract_pyz.py 处理）。

用法：
    python tools/extract_bundle.py --exe "原程序.exe" --out work/extracted
"""
import argparse
import os
import struct
import zlib

# PyInstaller CArchive 结束标志（cookie magic）。
MAGIC = b'MEI\x0c\x0b\x0a\x0b\x0e'


def extract(exe_path, out_dir):
    """把 exe 末尾的 CArchive 解包到 out_dir，返回解出的条目数。"""
    data = open(exe_path, 'rb').read()
    cookie_pos = data.rfind(MAGIC)
    if cookie_pos < 0:
        raise RuntimeError('没有找到 PyInstaller CArchive 标志，exe 可能不是 PyInstaller 打包的')

    # cookie 格式：8s magic + 4 个 uint32 + 64 字节 Python 库名。
    _, pkg_len, toc_off, toc_len, py_ver, py_lib = struct.unpack(
        '!8sIIII64s', data[cookie_pos:cookie_pos + 88]
    )
    overlay_start = len(data) - pkg_len
    toc = data[overlay_start + toc_off: overlay_start + toc_off + toc_len]

    entries = []
    pos = 0
    while pos < len(toc):
        entry_size = struct.unpack('!i', toc[pos:pos + 4])[0]
        epos, csize, usize = struct.unpack('!III', toc[pos + 4:pos + 16])
        cflag = toc[pos + 16]
        typ = toc[pos + 17:pos + 18].decode('latin1')
        name = toc[pos + 18:pos + entry_size].rstrip(b'\0').decode('utf-8', 'replace')
        entries.append((name, typ, epos, csize, usize, cflag))
        pos += entry_size

    os.makedirs(out_dir, exist_ok=True)
    for name, typ, epos, csize, usize, cflag in entries:
        raw = data[overlay_start + epos: overlay_start + epos + csize]
        if cflag:
            raw = zlib.decompress(raw)

        # 条目名里可能有路径分隔符，统一换成下划线当文件名。
        safe = name.replace('/', '_').replace('\\', '_') or 'unnamed'
        out_path = os.path.join(out_dir, '{}_{}'.format(typ, safe))
        with open(out_path, 'wb') as fh:
            fh.write(raw)

    print('Python 版本: {} / {}'.format(py_ver, py_lib.rstrip(b'\0').decode('utf-8', 'replace')))
    print('解出条目数: {}'.format(len(entries)))
    print('输出目录: {}'.format(out_dir))
    return len(entries)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--exe', required=True, help='原始 PyInstaller exe 路径')
    parser.add_argument('--out', required=True, help='解包输出目录')
    args = parser.parse_args()
    extract(args.exe, args.out)


if __name__ == '__main__':
    main()
