# 随声字幕 · Live Subtitle Translator

**[下载最新版](https://github.com/Zh0ngca1/live-subtitle-translator/releases/latest/download/LiveSubtitleTranslator.zip)** · [查看历史版本](https://github.com/Zh0ngca1/live-subtitle-translator/releases)

完整解压后双击 **Start.html**，无需安装即可先试听。

[English](README.md) · [安装与使用详解](app/Install.md#中文指南)

看网页视频用插件，听日语音声、看直播用桌面悬浮字幕。两种都能实时显示简体中文，任选一种或两种都装。长句会多留一会儿，下一句先排在下方。在网页插件里，错过一句就点 **回看**，选中那句跳回去。

**Windows 第一次用**　完整解压 **LiveSubtitleTranslator.zip**。装好 [Python 3.11 x64](https://www.python.org/downloads/release/python-3119/) 和 [Ollama](https://ollama.com/download)，双击 **app 里的 Windows.cmd**。听音声、看直播选 **2**，询问登录启动时回车默认关闭。播放时点任务栏右下角的「译」，找不到就点 **∧**。[Windows 安装和首次使用](app/Install.md#windows-快速上手)

**已经在用 1.23.0？**　先关闭听译，右键插件 → 选项 → 检查更新。在原安装目录的 **app** 里运行 **Update.command** 或 **Update.cmd**，完成后重新加载插件。桌面版自愿选装。[查看升级方法及离线包说明](app/Install.md#从-1230-升级)

听译会根据相邻的日语对白区分同音词，保留否定和反问的语气。话题改变或跳转进度后，会重新判断语境。后一句说明前一句的意思有误时，原句最多原位更正一次。消失的字幕只在回看中更新。无需下载新模型。

默认「低耗」模式在苹果芯片 Mac 上会减少翻译占用的 CPU 线程。原速播放支持的单音轨 AAC-LC MP4 时，看到「音频预读」就表示字幕已在提前准备，文字会跟着画面出现。其他本机格式继续实时听译。旧版升级后，重新运行一次 **app/Mac.command** 即可补装可选的预读组件。

**在 115 网页上观看**　播放后点扩展图标即可。原速播放兼容的未加密视频时，字幕会利用新到的音频提前准备。中途打开、变速或遇到缓冲缺口时，先实时听译。快进后旧位置的结果会被丢弃，回看优先复用本次已译好的字幕。声音中断会自动尝试恢复，若图标显示 **!**，点图标重新开启。

## 第一次打开

1. 在项目页点 **Releases（发行版）→ 最新版本 → Assets（附件）**，下载 **LiveSubtitleTranslator.zip**。朋友已经把这个包发给你，就直接解压。
2. 完整解压到一个以后不挪动的文件夹，双击 **Start.html**。可以先试听 18 秒示例，或拖入自己的视频和中文字幕，不用安装。
3. 想听译无字幕视频，准备 [Python 3.11](https://www.python.org/downloads/release/python-3119/) 和 [Ollama](https://ollama.com/download)。按 Start.html 提示打开 **app/Mac.command** 或 **app/Windows.cmd**。按 **1 网页**、**2 桌面** 或 **3 都装**。只在选了网页插件时才要选浏览器、加载 **app/extension**。[查看详细步骤](app/Install.md#中文指南)

| 想做什么 | 点哪里 |
| --- | --- |
| 听音声、看直播 | 点菜单栏或任务栏的「译」，再点停止。右键可选应用 |
| 看网页视频 | 打开实际播放页面，点「随声字幕」图标，再点一次停止 |
| 看本机视频 | Mac 按 **Option + Shift + L**，Windows 按 **Alt + Shift + L**，拖入视频 |
| 已有字幕 | 把视频与 SRT 或 VTT 一起拖进扩展播放器。中文直接看，日文只翻译文字 |
| 下次接着看 | 在「回看」点「保存 SRT」，下次连同原视频一起打开。只包含已经收录的内容 |

**桌面字幕**　默认听全部系统播放声音，包括其他应用和通知。右键「译」可改听单个应用。默认记住选择，下次找不到该应用会显示名称并切回全部系统声音。首次安装可选「登录时启动」，默认关闭。登录后只显示图标，点击才听译。Mac 需要 Apple 芯片、macOS 14.2 起和 Apple 命令行工具，首次听译需允许系统音频录制。Windows 为预览版。两端共用模型，同一时间开一个即可。

**网页插件**　支持 macOS 14 以上的 Apple 芯片 Mac，浏览器可选 115、Chrome、Edge、Chromium。Windows x64 是预览版，支持 Chrome、Edge、Chromium，网页插件暂未适配 Windows 版 115。桌面字幕可单独使用，无需浏览器扩展。受保护视频、内嵌浏览器和某些全屏模式可能无法使用。

首次安装联网下载模型，日常听译在本机完成，不需要账号或麦克风。轻声、多人同时说话时仍可能漏译或误译。语音听译默认按成人对白理解多义词，遇到明确的出行、日用品等语境时优先采用日常含义。网页预读有余量时，程序会参考邻近对白、补听被截断的短句。多义词和动作方向仍可能译错。

公开发行版有更新时，图标会显示 **新**。看视频时移到右上角才会看到「有新版」。右键图标打开「选项」可查看新版、忽略这一版或关闭「新版本提醒」。安装、浏览器启动或打开选项时，空闲状态下每 24 小时最多自动向 GitHub 查询一次。不会上传视频、字幕或浏览记录，不自动安装。离线包跳过查询。

公开发行版可在关闭听译后运行 **app/Update.command** 或 **app/Update.cmd**，完成后到浏览器里重新加载扩展。从 1.23 升级不会自动安装桌面版。看到介绍可选「暂不安装」，以后右键扩展 → 选项 → 了解并安装。同一目录已有桌面版时，不重复邀请。离线包请参考[手动升级](app/Install.md#中文指南)。

**Mac 检查更新失败？** 若浏览器能正常下载，Python 显示 `CERTIFICATE_VERIFY_FAILED`，且使用的是 python.org 安装包，打开「应用程序 → Python 3.11 → Install Certificates.command」，完成后再试。[Python 安装说明](https://docs.python.org/3/using/mac.html)。若只想本次使用 macOS 系统证书，在已安装的 **app** 文件夹打开终端，运行 `SSL_CERT_FILE=/etc/ssl/cert.pem python3.11 -IB update.py`。请保持 HTTPS 验证开启，也可以下载页面顶部的压缩包，按手动升级步骤操作。
