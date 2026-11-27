# -*- coding: utf-8 -*-
"""把 PYZ 归档里的每个 Python 模块解成裸 marshal 字节码。

PYZ 是 PyInstaller 用来存放 Python 模块的压缩包。解出来之后，
build_free.py 才能替换其中的 ``util.api_util`` 和 ``view.login_view``。

用法：
    python tools/extract_pyz.py --pyz work/extracted/z_PYZ.pyz --out work/modules
"""
import argparse
import marshal
import os
import struct
import zlib


def module_filename(name):
    """把模块名转成安全的文件名，build_free.py 也用同样的规则。"""
    return name.replace('.', '_').replace('/', '_').replace('\\', '_') + '.marshal'


def extract(pyz_path, out_dir):
    """解包 PYZ，返回模块数量。"""
    data = open(pyz_path, 'rb').read()
    if len(data) < 12:
        raise RuntimeError('PYZ 文件太短')

    # 头部：4 字节 PYZ 标识 + 4 字节 pyc magic + 4 字节 TOC 偏移。
    toc_pos = struct.unpack('!i', data[8:12])[0]
    toc = marshal.loads(data[toc_pos:])

    os.makedirs(out_dir, exist_ok=True)
    count = 0
    for name, info in toc:
        typ, off, length = info
        raw = data[off:off + length]
        try:
            raw = zlib.decompress(raw)
        except zlib.error:
            # 极少数条目未压缩，原始字节直接用。
            pass
        with open(os.path.join(out_dir, module_filename(name)), 'wb') as fh:
            fh.write(raw)
        count += 1

    print('解出模块数: {}'.format(count))
    print('输出目录: {}'.format(out_dir))
    return count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pyz', required=True, help='z_PYZ.pyz 路径')
    parser.add_argument('--out', required=True, help='模块输出目录')
    args = parser.parse_args()
    extract(args.pyz, args.out)


if __name__ == '__main__':
    main()
