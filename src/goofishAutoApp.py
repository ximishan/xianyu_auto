# -*- coding: utf-8 -*-
"""免费版程序入口：跳过登录窗口，直接打开主界面。

原版入口会先显示 ``LoginView`` 让用户输卡密；免费版完全没有这一步，
启动时直接构造 ``MainView`` 并把假的“卡信息”传进去，让界面正常显示。
"""
from datetime import datetime

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

# 资源模块必须在最前面导入，它把图标等资源注册进 Qt 资源系统。
import image_lib_rc
from util import logger_config

# 这里仍然导入 login_view：
# 1. 保持和原工程一致的导入顺序；
# 2. 原工程里 main_view 与 login_view 之间存在循环导入，先导入
#    login_view 可以让 MainView 正常被解析出来。
from view.login_view import LoginView, MainView

# 免费版界面上显示的“卡信息”。值本身不参与任何授权判断。
FREE_CARD_INFO = {
    'expiration_date': datetime(2099, 12, 31, 23, 59, 59),
    'card_number': 'FREE',
    'hwid': 'FREE',
}


if __name__ == '__main__':
    # 初始化日志（日志目录由原项目决定，一般是“文档/goofishAutoData”）。
    logger = logger_config.setup_logger()

    app = QApplication([])

    # 设置窗口图标；如果资源里找不到图标就跳过，不影响启动。
    icon = QIcon(':/icon/icon.png')
    if not icon.isNull():
        app.setWindowIcon(icon)

    # MainView 的参数顺序保持和原工程一致：
    # card_info, wei_yi_biao_shi, key_code
    window = MainView(FREE_CARD_INFO, 'FREE', '')
    window.show()

    # 进入 Qt 事件循环。
    app.exec()
