# 咸鱼采集上品助手 · 免费版源码

这个仓库只包含**源码和构建脚本**，用来把原本带卡密验证、且被第三方篡改过的
`咸鱼采集上品助手` 恢复成一个**打开即用、无需卡密、不联网验证**的免费版本。

> **仓库里没有 `.exe`，也没有 `_internal` 运行依赖目录。**
> 完整可运行目录约 **177 MB**（exe 约 12 MB + `_internal` 约 166 MB），
> 本仓库源码只有约 **25 KB**（磁盘占用约 41 KB），适合直接作为开源项目分发。

## 这个版本做了什么

- 删除卡密验证：`coupon_verify()` 永远返回成功，启动后直接进入主界面。
- 删除授权服务器：不再访问任何第三方卡密验证接口。
- 清除破解者信息：登录界面里破解者留下的广告联系方式已被清掉。
- 保留原有界面和业务逻辑：只替换授权模块和程序入口，其他功能不变。
- 不生成、不上传卡密或机器码；`config.ini` 里只留一个 `FREE` 标识。

## 目录结构

```text
free_repo/
├── README.md                     # 本说明文档
├── .gitignore                    # 忽略 exe、_internal、中间文件等
├── src/
│   ├── goofishAutoApp.py         # 免费版程序入口：跳过登录窗口
│   └── util/
│       └── api_util.py           # 免费版授权模块：所有验证本地放行
└── tools/
    ├── extract_bundle.py         # 拆开 PyInstaller 的 exe（第一步）
    ├── extract_pyz.py            # 拆开 PYZ 里的 Python 模块（第二步）
    └── build_free.py             # 替换模块并重新生成免费版 exe（第三步）
```

## 体积说明

| 内容 | 大小 | 是否入库 |
| --- | --- | --- |
| 本仓库源码 | 约 25 KB（磁盘占用 41 KB） | 是 |
| 免费版 exe | 约 12 MB | **否** |
| `_internal` 运行依赖 | 约 166 MB | **否** |
| 完整可运行目录 | 约 177 MB | **否** |

所以不要把 `exe` 或 `_internal` 提交到 Git；别人拿到源码后按下面的步骤自己生成。

## 使用方法

### 方式一：你有原始 Python 工程（推荐）

如果你手里还有原项目的源码，直接做两处替换即可：

1. 用本仓库的 `src/util/api_util.py` 覆盖原工程的 `util/api_util.py`。
2. 用本仓库的 `src/goofishAutoApp.py` 覆盖原工程的入口文件 `goofishAutoApp.py`。
3. 确认入口里不再实例化 `LoginView`，而是直接 `MainView(...).show()`。
4. 按原项目的方式用 PyInstaller 重新打包，例如：

```bat
pyinstaller --noconfirm --onedir --name 咸鱼采集上品助手_免费版 goofishAutoApp.py
```

这种方式生成的代码最干净，也最容易长期维护。

### 方式二：你只有 PyInstaller 打包好的程序（exe + _internal）

1. 安装 **Python 3.10**（必须和原程序版本一致，否则 pyc 字节码不兼容）。
2. 把原程序目录准备成这样：

```text
D:\原程序\
├── 咸鱼采集上品助手.exe
└── _internal\
```

3. 在本仓库根目录执行：

```bat
python tools/build_free.py --bundle-dir "D:\原程序" --output "D:\免费版"
```

脚本会自动完成：拆包 → 替换授权模块 → 清广告 → 重建 exe → 复制 `_internal`
→ 写入干净的 `config.ini`。

生成的 `D:\免费版\` 就是可以直接运行的免费程序。

> 如果 `--bundle-dir` 里同时有多个 exe，请再加 `--exe "具体路径.exe"` 明确指定。

## 代码注释说明

- `src/util/api_util.py`：每个函数都写明了“为什么免费版要这么做”，
  参数保留但全部不参与判断，方便对照原模块阅读。
- `src/goofishAutoApp.py`：说明了为什么仍然要导入 `LoginView`
  （原工程里 `main_view` 和 `login_view` 有循环导入）。
- `tools/*.py`：每一步都有中文注释，包括 PyInstaller 的 TOC 16 字节对齐、
  PYZ 偏移量要包含 12 字节头这两个容易踩坑的地方。

## 注意事项

- `config.ini` 里不要写任何真实卡密；免费版不需要它。
- 不要把 `exe`、`_internal`、`work/`、日志目录提交到仓库，`.gitignore` 已配置。
- 本项目只做本地放行，不再访问任何外部授权或广告服务。
- 如果你手里有原始工程，优先用“方式一”，不要长期依赖对二进制的补丁脚本。
