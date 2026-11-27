# -*- coding: utf-8 -*-
"""从已有的 PyInstaller onedir 程序重建“免费版”。

这个脚本不打包 exe，而是做三件事：
1. 把 ``src/util/api_util.py`` 编译后替换掉 PYZ 里的原授权模块；
2. 把 ``src/goofishAutoApp.py`` 编译后替换掉程序入口，跳过登录窗口；
3. 清掉登录界面里破解者留下的联系方式，重新生成 exe 和 config.ini。

重要：必须用 **Python 3.10** 运行，因为原程序是 3.10 编译的，
pyc 字节码版本不一致会导致程序启动失败。

用法：
    python tools/build_free.py \
        --bundle-dir "D:\\原程序目录" \
        --output "D:\\免费版目录"
"""
import argparse
import marshal
import os
import shutil
import struct
import sys
import zlib

# 让脚本可以直接以 `python tools/build_free.py` 的方式运行。
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from extract_bundle import MAGIC, extract as extract_bundle
from extract_pyz import extract as extract_pyz, module_filename

# 破解者在 login_view 里留的广告文字，必须清掉再分发。
CRACKER_CONTACT = '更多软件 微信 326248 网址 minglou.top'

# 免费版 config.ini 内容：不保存卡密，只留一个 FREE 标识。
FREE_CONFIG = '[SETTINGS]\nwei_yi_biao_shi = FREE\nbei_zhu = \nkey_code = \n'


def compile_source(path, compiled_filename):
    """把 .py 源码编译成可直接塞进 PYZ 的裸 marshal 字节码。

    ``compiled_filename`` 会写进 pyc 的 co_filename。这里用相对路径，
    避免把本机的绝对路径泄漏到发布包里。
    """
    source = open(path, 'r', encoding='utf-8').read()
    return marshal.dumps(compile(source, compiled_filename, 'exec'))


def parse_carchive(exe_path):
    """读取 exe 末尾的 cookie，返回 (前缀字节, 原始 TOC 条目列表)。"""
    data = open(exe_path, 'rb').read()
    cookie_pos = data.rfind(MAGIC)
    if cookie_pos < 0:
        raise RuntimeError('exe 不是 PyInstaller 格式')

    _, pkg_len, toc_off, toc_len, py_ver, py_lib = struct.unpack(
        '!8sIIII64s', data[cookie_pos:cookie_pos + 88]
    )
    overlay_start = len(data) - pkg_len
    toc_bytes = data[overlay_start + toc_off: overlay_start + toc_off + toc_len]

    entries = []
    pos = 0
    while pos < len(toc_bytes):
        entry_size = struct.unpack('!i', toc_bytes[pos:pos + 4])[0]
        epos, csize, usize = struct.unpack('!III', toc_bytes[pos + 4:pos + 16])
        cflag = toc_bytes[pos + 16]
        typ = toc_bytes[pos + 17:pos + 18].decode('latin1')
        name = toc_bytes[pos + 18:pos + entry_size].rstrip(b'\0').decode('utf-8', 'replace')
        entries.append((name, typ, epos, csize, usize, cflag))
        pos += entry_size

    return data[:overlay_start], data, entries, py_ver, py_lib


def rebuild_pyz(pyz_path, modules_dir, overrides):
    """重建 PYZ：用 overrides 里的字节码替换指定模块。"""
    pyz = open(pyz_path, 'rb').read()
    magic, pyc_magic = pyz[:4], pyz[4:8]
    toc_pos = struct.unpack('!i', pyz[8:12])[0]
    toc = marshal.loads(pyz[toc_pos:])

    data_blob = bytearray()
    new_toc = []
    for name, info in toc:
        typ, off, length = info
        if name in overrides:
            # 替换模块直接用我们编译好的字节码。
            raw = overrides[name]
        else:
            # 其他模块原样取回，不重新编译，避免字节码差异。
            raw = open(os.path.join(modules_dir, module_filename(name)), 'rb').read()
        comp = zlib.compress(raw, 9)
        # PYZ 里的 offset 是相对“数据区起点”的，而数据区前面有 12 字节头。
        new_toc.append((name, (typ, 12 + len(data_blob), len(comp))))
        data_blob.extend(comp)

    result = bytearray()
    result.extend(magic)
    result.extend(pyc_magic)
    result.extend(struct.pack('!i', 12 + len(data_blob)))
    result.extend(data_blob)
    result.extend(marshal.dumps(new_toc))
    return bytes(result)


def rebuild_carchive(exe_path, new_pyz, new_entry):
    """重建 CArchive：只替换 PYZ.pyz 和入口脚本，其他条目字节不变。"""
    prefix, data, entries, py_ver, py_lib = parse_carchive(exe_path)

    # 重新算 overlay 起点（parse_carchive 没返回，这里再读一次 cookie）。
    cookie_pos = data.rfind(MAGIC)
    _, pkg_len, _, _, _, _ = struct.unpack('!8sIIII64s', data[cookie_pos:cookie_pos + 88])
    overlay_start = len(data) - pkg_len

    blob = bytearray()
    new_entries = []
    for name, typ, epos, csize, usize, cflag in entries:
        if name == 'PYZ.pyz':
            raw = new_pyz
            cflag = 0
        elif name == 'goofishAutoApp':
            raw = new_entry
            cflag = 1
        else:
            # 未改动条目：连同压缩状态一起原样复制。
            out_raw = data[overlay_start + epos: overlay_start + epos + csize]
            new_entries.append((name, typ, len(blob), len(out_raw), usize, cflag))
            blob.extend(out_raw)
            continue

        out_raw = zlib.compress(raw, 9) if cflag else raw
        new_entries.append((name, typ, len(blob), len(out_raw), len(raw), cflag))
        blob.extend(out_raw)

    # PyInstaller 要求 TOC 每个条目按 16 字节对齐。
    toc_bytes = bytearray()
    for name, typ, epos, csize, usize, cflag in new_entries:
        name_bytes = name.encode('utf-8') + b'\0'
        entry_size = 18 + len(name_bytes)
        entry_size = (entry_size + 15) // 16 * 16
        toc_bytes.extend(
            struct.pack('!iIIIBB', entry_size, epos, csize, usize, cflag, ord(typ))
        )
        toc_bytes.extend(name_bytes)
        toc_bytes.extend(b'\0' * (entry_size - 18 - len(name_bytes)))

    pkg_len = len(blob) + len(toc_bytes) + 88
    cookie = struct.pack('!8sIIII64s', MAGIC, pkg_len, len(blob), len(toc_bytes), py_ver, py_lib)
    return prefix + bytes(blob) + bytes(toc_bytes) + cookie


def find_exe(bundle_dir, exe_arg):
    """定位原始 exe：优先用 --exe 指定，否则在目录里自动找。"""
    if exe_arg:
        return exe_arg
    candidates = [
        os.path.join(bundle_dir, name)
        for name in os.listdir(bundle_dir)
        if name.lower().endswith('.exe') and '免费版' not in name
    ]
    if len(candidates) != 1:
        raise RuntimeError(
            '在 {} 里找到 {} 个 exe，请用 --exe 明确指定'.format(bundle_dir, len(candidates))
        )
    return candidates[0]


def build(repo_root, bundle_dir, output_dir, exe_arg, work_dir):
    """完整构建流程。"""
    if sys.version_info[:2] != (3, 10):
        raise RuntimeError(
            '必须用 Python 3.10 运行本脚本，当前是 {}.{}'.format(*sys.version_info[:2])
        )

    exe_path = find_exe(bundle_dir, exe_arg)
    extracted_dir = os.path.join(work_dir, 'extracted')
    modules_dir = os.path.join(work_dir, 'modules')
    os.makedirs(work_dir, exist_ok=True)

    print('[1/5] 解包原始 exe ...')
    extract_bundle(exe_path, extracted_dir)

    print('[2/5] 解包 PYZ 模块 ...')
    pyz_path = os.path.join(extracted_dir, 'z_PYZ.pyz')
    extract_pyz(pyz_path, modules_dir)

    print('[3/5] 编译替换模块 ...')
    api_code = compile_source(
        os.path.join(repo_root, 'src', 'util', 'api_util.py'), 'util/api_util.py'
    )
    entry_code = compile_source(
        os.path.join(repo_root, 'src', 'goofishAutoApp.py'), 'goofishAutoApp.py'
    )

    # 清掉破解者留在登录界面的广告文字（等长替换，避免改坏字符串长度）。
    login_path = os.path.join(modules_dir, module_filename('view.login_view'))
    login_data = bytearray(open(login_path, 'rb').read())
    old_bytes = CRACKER_CONTACT.encode('utf-8')
    new_bytes = b' ' * len(old_bytes)
    login_data = bytearray(bytes(login_data).replace(old_bytes, new_bytes))
    with open(login_path, 'wb') as fh:
        fh.write(login_data)

    overrides = {
        'util.api_util': api_code,
        'view.login_view': bytes(login_data),
    }

    print('[4/5] 重建 PYZ 和 exe ...')
    new_pyz = rebuild_pyz(pyz_path, modules_dir, overrides)
    new_exe = rebuild_carchive(exe_path, new_pyz, entry_code)

    print('[5/5] 输出免费版目录 ...')
    os.makedirs(output_dir, exist_ok=True)
    out_exe_name = os.path.basename(exe_path).replace('.exe', '_免费版.exe')
    out_exe_path = os.path.join(output_dir, out_exe_name)
    with open(out_exe_path, 'wb') as fh:
        fh.write(new_exe)

    src_internal = os.path.join(os.path.dirname(exe_path), '_internal')
    dst_internal = os.path.join(output_dir, '_internal')
    if os.path.isdir(src_internal):
        shutil.copytree(src_internal, dst_internal, dirs_exist_ok=True)
    else:
        print('警告：没有找到 _internal 目录，请手动复制运行依赖。')

    with open(os.path.join(output_dir, 'config.ini'), 'w', encoding='utf-8') as fh:
        fh.write(FREE_CONFIG)

    print('完成！')
    print('  新 exe: {} ({:.1f} MB)'.format(out_exe_path, len(new_exe) / 1024 / 1024))
    print('  输出目录: {}'.format(output_dir))


def main():
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle-dir', required=True, help='原程序所在目录（含 exe 和 _internal）')
    parser.add_argument('--exe', default='', help='明确指定原 exe 路径（可选）')
    parser.add_argument('--output', required=True, help='免费版输出目录')
    parser.add_argument('--work', default=os.path.join(repo_root, 'work'), help='中间文件目录')
    args = parser.parse_args()

    build(repo_root, args.bundle_dir, args.output, args.exe, args.work)


if __name__ == '__main__':
    main()
