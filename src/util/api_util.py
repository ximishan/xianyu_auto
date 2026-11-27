# -*- coding: utf-8 -*-
"""免费版授权模块（无卡密、无服务器、无设备绑定）。

这个文件用来替换原项目里的 ``util/api_util.py``。
设计目标：
1. 任何情况下都返回“验证成功”，让程序直接进入主界面；
2. 不访问任何授权服务器，原破解者留下的 ``an.bdznt.help`` 地址彻底移除；
3. 保留原模块的函数名和返回结构，避免改动上层业务代码。

注意：本文件只负责“本地放行”，不包含任何真正的授权判断。
"""
from datetime import datetime
import subprocess

# 界面上显示的到期时间。选一个足够远的日期，等价于“永久免费”。
FREE_EXPIRATION = datetime(2099, 12, 31, 23, 59, 59)

# 卡号字段统一显示为 FREE，方便用户一眼看出这是免费版。
FREE_CARD_NUMBER = 'FREE'


def get_server_url():
    """返回授权服务器地址。

    免费版没有任何服务器，返回空字符串即可。
    保留这个函数是为了兼容原有调用方。
    """
    return ''


def get_hwid():
    """获取机器码，仅用于界面展示，不参与任何校验。

    这里只做“尽力而为”的尝试：读不到 CPU ID 时返回 ``FREE``，
    绝不能因为取不到硬件信息而阻断程序启动。
    """
    try:
        # Windows 下隐藏 PowerShell 窗口，避免启动程序时一闪而过。
        creation_flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
        output = subprocess.check_output(
            [
                'powershell',
                '-NoProfile',
                '-Command',
                '(Get-CimInstance Win32_Processor | '
                'Select-Object -First 1 -ExpandProperty ProcessorId).Trim()',
            ],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=10,
            creationflags=creation_flags,
        ).strip()
        return output or FREE_CARD_NUMBER
    except Exception:
        # 任何异常都视为“取不到”，返回一个无害的占位值。
        return FREE_CARD_NUMBER


def _parse_expiration(value=None):
    """兼容原模块的到期时间解析函数；免费版直接返回固定日期。

    参数 ``value`` 被保留是为了保持函数签名一致，实际不使用。
    """
    return FREE_EXPIRATION


def _failure(message=''):
    """兼容原模块的失败返回构造函数。

    在免费版里它同样返回成功结构，防止上层代码误判为验证失败。
    """
    return _success_result()


def _success_result():
    """构造统一的“验证成功”返回结构。

    上层界面依赖 ``card_info.expiration_date`` 显示到期时间，
    依赖 ``card_info.card_number`` 显示卡号，所以这里必须给全。
    """
    return {
        'success': True,
        'message': '验证成功',
        'card_info': {
            'expiration_date': FREE_EXPIRATION,
            'card_number': FREE_CARD_NUMBER,
            'hwid': get_hwid(),
        },
    }


def coupon_verify(card_number='', bind_windows_id='', is_po_jie=0, wei_yi_biao_shi=''):
    """卡密验证入口：免费版永远返回成功。

    参数说明（全部保留以兼容原调用方，但都不参与判断）：
    - card_number: 用户输入的卡密，忽略；
    - bind_windows_id: 设备绑定标识，忽略；
    - is_po_jie: 破解标记，忽略；
    - wei_yi_biao_shi: 唯一标识，忽略。
    """
    return _success_result()


def unbind_coupon(*args, **kwargs):
    """解绑卡密：免费版没有卡密，自然也不需要解绑。"""
    return {'success': False, 'message': '免费版无需解绑'}


def get_notice():
    """获取服务器公告：免费版联网，返回空字符串。"""
    return ''


def get_latest_version():
    """获取最新版本信息：免费版不检查更新，返回空字典。"""
    return {}


def list_latest_version():
    """获取版本列表：免费版不检查更新，返回空字典。"""
    return {}


def up_data_to_server(*args, **kwargs):
    """上报数据到服务器：免费版不上传任何数据。"""
    return None
