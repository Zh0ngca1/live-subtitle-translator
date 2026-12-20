# Watch Japanese videos with Chinese captions

[中文指南](#中文指南) · [English](#first-install)

[Windows quick start](#windows-quick-start) · [Upgrade from 1.23.0](#upgrading-from-1230) · [Windows 快速上手](#windows-快速上手) · [从 1.23.0 升级](#从-1230-升级)

## Windows quick start

1. Download **LiveSubtitleTranslator.zip** under **Releases → Assets**. Use **Extract All** and keep the folder in a writable location. Open **Start.html** to preview. GitHub’s **Source code** downloads are for developers.
2. Use Windows 10 22H2 or newer, x64. Install [Python 3.11 x64](https://www.python.org/downloads/release/python-3119/) with the **py** launcher and [Ollama](https://ollama.com/download). Start Ollama once. Allow about 4 GB free. First setup needs internet.
3. Open **app/Windows.cmd**. Choose **2** for desktop captions alone, **1** for the browser extension alone or **3** for both. For desktop, press Enter to leave sign-in launch off or type Y to keep the icon available after sign-in. Wait for setup to finish.
4. Play Japanese audio. Click **译** by the clock or inside **∧**, then click it again to stop. The default source includes all playback and notifications. On Windows 11 you can right-click to choose one application. For Web, follow steps 4–5 below in Chrome, Edge or Chromium. The Windows extension does not support 115.

**If something is missing** · Enable file name extensions if you only see “Windows”. If the launcher reports missing Python, install the Python launcher and verify `py -3.11 --version`. If setup cannot compile or load a component, check .NET Framework 4.8 and the [VC++ x64 runtime](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist). Reopen **app/Desktop/Captions.exe** if you quit the tray app. If captions stay blank, make sure the player uses the default output device and try **全部系统声音**. The Windows build is a preview. Audio capture still needs verification on physical devices.

## First install

Open **Start.html** in the extracted folder for an 18-second preview with prepared captions. This page can also play a local video with Chinese subtitles. Use Web for browser video and Japanese subtitle files. Use Desktop to caption whatever your player is playing. Both use the same local models.

1. **Keep the whole folder together.** Extract LiveSubtitleTranslator.zip to a permanent, writable location. Moving it after setup breaks the browser connection. Allow about 4 GB free. The first setup downloads approximately 150 MB of speech files and a translation model of about 1 GB, plus dependencies.
2. **Check compatibility.** Use Apple silicon with macOS 14 or later, or the Windows x64 preview on Windows 10 22H2 or later with the .NET Framework 4 compiler and [Visual C++ x64 runtime](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist). For Web only, use a desktop Chromium browser version 116 or later with extension, tab capture, offscreen and native messaging support. The Mac build includes 115. Use Chrome, Edge or Chromium on Windows. Windows is unverified on physical hardware.
3. **Install prerequisites.** Use 64-bit [Python 3.11](https://www.python.org/downloads/release/python-3119/) and [Ollama](https://ollama.com/download). On Windows include the Python launcher. Open Ollama once. In **app**, open the launcher shown by Start.html (**Mac.command** or **Windows.cmd**). Choose **1 Web**, **2 Desktop** or **3 Both**. Only Web asks for a browser. If you choose Desktop only, skip to [Desktop captions](#desktop-captions). If blocked by your computer's policy, keep protections enabled. See [connection help](#connection-help).
4. **Connect your browser.** In 115 open 应用管理. In Chrome open `chrome://extensions` or in Edge `edge://extensions`. Review permissions. Enable Developer mode, select **Load unpacked** and choose the folder named **extension** inside **app**. It contains manifest.json. Pin 随声字幕. Open its **Options** and check that both versions match and the label ends with **已连接** (connected).
5. **Watch.** Click the icon on the video tab or use **Option + Shift + J**. To watch a file use **Option + Shift + L** and drop it into the extension player. On Windows substitute Alt for Option. If a shortcut is taken, use the icon or Options. In Options you can play the sample through the actual models.

## Desktop captions

On an Apple silicon Mac use macOS 14.2 or later with Apple Command Line Tools. If needed, run `xcode-select --install` and finish the Apple installer. On Windows x64 use .NET Framework 4.8. The Windows preview uses the default playback device on Windows 10 22H2. Choosing a single process and its children requires build 20348 or later. Windows 11 is recommended for that option.

- First install asks **Start idle at login?** Press Enter to leave it off or Y to enable it. Existing installations keep their choice. Right-click **译 → 登录时启动** to change it. Signing in only shows the icon.
- Play audio. Click **译** in the Mac menu bar or Windows notification area (check the hidden icons) to start. On Mac allow system audio recording when prompted. Click again to stop. If the icon is missing, open **app/Desktop/随声字幕.app** or **app/Desktop/Captions.exe**.
- The default hears all system playback including other applications and notifications. Right-click **译 → 只听某个应用** for one app. Multiple tabs in that app may be audible. The default **记住这次选择** remembers the app. If it is missing on the next start, a brief notice names it and captions use all system playback. Uncheck to forget it.
- Use one client at a time. Desktop follows audible playback. Rewind by line, read-ahead and SRT export are browser features. For setup checks run `python3.11 -IB setup.py --mode desktop --check` from app. On Windows use `py -3.11` instead of `python3.11`.
- To update an installed desktop app, quit **译**, update the package, then run the installer and choose **2**. To remove it, turn off launch at login, quit **译** and remove only **app/Desktop**. Keep the shared folder while either client is installed.

## Local audio read-ahead on Mac

Mac setup also tries to install the optional PyAV 18.1.0 audio decoder from PyPI in the private environment. On an existing installation, update first, then run **Mac.command** again and select the same browser. If the component is unavailable, real-time listening still works.

**Watching on 115.** Start playback and click the extension as usual. At normal speed, compatible unencrypted streams can supply audio a few seconds early. Playback stays in sync. Seeking cancels old results immediately. Rewinding uses recent captions where available. During startup, speed changes or a buffer gap, captions use live audio. If the sound stops reaching the recognizer, the extension checks for new audio and tries to reconnect. If the icon shows **!**, click it to start a new session.

**Storage.** The extension keeps a bounded in-memory queue of audio and up to 2,500 recent lines per session. Audio is never saved by the extension. A subtitle file is written only when you choose **保存 SRT**. Settings, downloaded models and up to 40 diagnostic events remain on the device. The browser manages its own media cache.

Drop in a progressive MP4 with a single AAC-LC audio track. Use normal speed and **低耗**. The label **音频预读** means read-ahead is active. It feeds the same local recognizer a few seconds early. Captions wait for the matching part of the video. A speed or listening mode change returns to real-time listening. Restore normal speed and 低耗, then stop and restart captions to try read-ahead again.

## Captions and controls

Move the pointer to the upper right of the video. **低耗** is the default, with fewer repeat passes. Click it to cycle through **稳句** (allow more retries) and **抢先** (earlier previews that can change). Use A−, A+ and the arrows to adjust the text. **ⓘ** shows the current source and recent display latency. **回看** pauses and lists up to 80 recent lines. Select a line to seek, or choose **保存 SRT** to save up to 2,500 captured lines, including lines outside the list. This file stays in your downloads. Closing captions or switching videos clears the session history.

For lower load, open a video and its Chinese SRT/VTT together. This bypasses both models. Japanese tracks skip speech recognition. Use UTF-8 and the suffix .ja.srt or .zh-CN.srt to disambiguate. Use **改作日文翻译** or **改作中文原文** to override detection. **改用听译** returns to listening. Burned-in subtitles cannot be read as a track. Use a browser-playable file such as MP4 with H.264 and AAC. Click **全屏** inside the extension for fullscreen.

Use one video at normal speed on memory-constrained hardware. The supplied speech and translation models are the same in all three listening modes. A fast computer can use 稳句 for difficult dialogue. If memory pressure is high, use 低耗 or a text track. Avoid swapping in an unrelated model with the same name.

Click × to stop listening. Switching tabs does not stop a playing session. The analysis pauses when playback pauses. Captions end after about five minutes paused or eleven seconds after playback ends. The extension does not record to disk. Local status files contain timing and event counts. The extension remembers display preferences. A separately running Ollama service manages its own lifetime.

## Upgrading from 1.23.0

1. In the GitHub edition, stop listening and right-click the extension → **Options → 检查更新**. Look for **新** or **有新版 · 随声字幕 1.24.0**. The automatic check can take until the next eligible browser start or Options visit. You can check manually without waiting.
2. Keep the existing folder and models. Run **app/Update.cmd** on Windows or **app/Update.command** on Mac in that folder. Check the publisher and version, then enter **Y**. Reload the existing extension in the extension manager. In Options look for **1.24.0** on both sides and **已连接**.
3. Desktop is optional. Choose **暂不安装** to keep using Web. Return to **Options → 桌面悬浮字幕 → 了解并安装** later. You can also run the updated launcher and choose **2** in the original folder.

An offline copy does not check GitHub. To switch to public updates, use the official release zip once with the offline command below. The 1.23 updater preserves your original Start.html and local manual. Use this online guide for the new features.

## Updates

Public releases can check GitHub for a newer stable release while idle at browser startup, after installation or when Options opens. Automatic checks are limited to one per 24 hours. GitHub receives a request for the public release metadata. Video, captions and browser history stay local. **新** on the icon means there is a new version. Right-click the icon, open Options and use **忽略此版** to skip it, or clear **新版本提醒** to disable automated checks. **检查更新** checks immediately when idle. Installation remains manual. The offline package skips these requests.

Close the player, stop captions and quit the desktop app if present. In public releases, run Update.command or Update.cmd in **app**, check the publisher and version, and type Y to apply. The updater contacts GitHub on demand. If Web is installed, reload the extension on its management page. An upgrade from 1.23 may offer Desktop once. Choose **暂不安装** to skip. Open **Options → 了解并安装** at any time. No desktop app installs automatically. Check both versions in Options. If they differ, **重新加载扩展** reloads installed files when the local package matches the service. You can also explicitly open `chrome-extension://ccmoabknaggkdaekphicedipnolfafkj/help.html#reload` after closing captions to request that same local reload. No update is downloaded.

For a trusted offline archive or a first migration, unpack the new release separately. From its **app** folder run `python3.11 -IB update.py --archive "/path/to/LiveSubtitleTranslator.zip" --target "/path/to/old/app"`. Substitute the real paths, including the old folder name 应用 if applicable. On Windows use `py -3.11` in place of `python3.11`. Keep using the original installed folder. To restore the previous application files, run `python3.11 -IB update.py --rollback` there and reload the extension. If the installer reports changed dependencies or permissions, follow the release notes before proceeding.

## Connection help

Check that Ollama is available, the folder has not moved and the selected browser matches. In **app** run `python3.11 -IB setup.py 115 --check` on Mac or `py -3.11 -IB setup.py chrome --check` on Windows. Substitute your browser key. If opening the launcher fails, omit --check to run setup directly. To remove, remove the extension and run `python3.11 -IB install.py remove 115` with the same browser key. Remove the folder only after all registrations are removed. Shared models are left alone.

## 中文指南

### Windows 快速上手

1. 在发行页的 **Assets** 下载 **LiveSubtitleTranslator.zip**，右键「全部解压」到有写入权限且以后不挪动的位置。打开 **Start.html** 可先试听。名为 **Source code** 的压缩包供开发者使用。
2. 使用 Windows 10 22H2 或以上的 x64 电脑。安装 [Python 3.11 x64](https://www.python.org/downloads/release/python-3119/)，保留 **py 启动器**。安装 [Ollama](https://ollama.com/download) 并打开一次。留约 4 GB 空间，首次准备模型需要联网。
3. 双击 **app 里的 Windows.cmd**。只想听音声或看直播，选 **2 桌面**。只用网页插件选 **1**，两个都装选 **3**。桌面版会问是否登录启动，直接回车默认关闭，输入 Y 则登录时显示图标。等安装结束。
4. 播放日语音频，点任务栏时钟旁的「译」，再点停止。找不到图标就点 **∧**。默认听全部播放声音，可能包括通知。Windows 11 可以右键选单个应用。网页插件请按下方第 4、5 步在 Chrome、Edge 或 Chromium 里加载。Windows 版 115 暂不支持网页插件。

**常见问题**　只看到「Windows」时可在资源管理器里显示文件扩展名。若提示找不到 Python，检查是否安装了 py 启动器，运行 `py -3.11 --version` 确认。组件编译或加载失败时检查 .NET Framework 4.8 和 [VC++ x64 运行库](https://learn.microsoft.com/zh-cn/cpp/windows/latest-supported-vc-redist)。退出后从 **app/Desktop/Captions.exe** 再开。没有字幕时确认播放器使用了系统默认输出设备，再试「全部系统声音」。Windows 版为预览，实际取音仍需在真实设备上验证。

### 从 1.23.0 升级

1. GitHub 正式版先关闭听译，右键插件 → **选项 → 检查更新**。看到「新」或「有新版 · 随声字幕 1.24.0」即可更新。自动检查每 24 小时最多一次，需在空闲时启动浏览器或打开选项才触发。手动检查不用等。
2. 保留原安装文件夹与模型。打开原来的 **app** 文件夹，Windows 双击 **Update.cmd**，Mac 双击 **Update.command**。核对来源和版本，输入 **Y** 确认。完成后在扩展管理页重新加载原来的插件，打开选项确认两边都显示 **1.24.0** 和「已连接」。
3. 桌面版需自己选择安装。选「暂不安装」后可随时右键插件 → **选项 → 桌面悬浮字幕 → 了解并安装**，也可以在原目录重新运行更新后的安装程序，选 **2**。

以前的离线包不会联网提醒。想启用正式版更新，可下载一次官方发行包，按上方 [Updates](#updates) 的离线命令升级。1.23 更新器会保留原目录的 Start.html 和手册，新功能请参阅在线版说明。

### 首次安装

**先看示例。** 解压后打开 Start.html。这里是预先配好的字幕，可直接播放视频和已有中文字幕。要实时听译或翻译日文字幕，按下面步骤安装。

1. 将整个文件夹放在本机一个长期使用的位置，安装后不要移动。建议空出 4 GB，首次下载约 150 MB 的识别文件、约 1 GB 的翻译模型和运行依赖。
2. Apple 芯片 Mac 要求 macOS 14 或更新版本。Windows x64 预览版需要 Windows 10 22H2 或更新版本、.NET Framework 4 编译器和 [VC++ x64 运行库](https://learn.microsoft.com/zh-cn/cpp/windows/latest-supported-vc-redist)。仅网页插件需要选择支持扩展、标签页取音和本机通信的桌面 Chromium 116 以上版本。Windows 版 115 尚未适配。
3. 安装 64 位 [Python 3.11](https://www.python.org/downloads/release/python-3119/) 和 [Ollama](https://ollama.com/download)，打开一次 Ollama。按 Start.html 提示双击 app 里的 Mac.command 或 Windows.cmd。选 **1 网页插件**、**2 桌面字幕** 或 **3 两者都装**，两者共用一套模型。只装桌面版请跳过第 4、5 步。装网页插件才需选浏览器。若系统有管理限制，请保留系统保护。
4. 在 115 打开「应用管理」，Chrome 打开 `chrome://extensions`，Edge 打开 `edge://extensions`。了解权限后打开开发者模式，选「加载已解压的扩展程序」，选 **app 里的 extension 文件夹**。固定图标，右键打开「选项」，确认两个版本相同并显示「已连接」。这里的示例会真实运行模型。
5. 网页打开播放器后点随声图标，或按 **Option + Shift + J**。本机视频按 **Option + Shift + L**，拖进视频，建议 H.264 + AAC 的 MP4。Windows 把 Option 换成 Alt。快捷键冲突时可直接打开扩展选项。

**确认更新**　请先关闭字幕与播放器。选项页的两个版本应当一致。若显示「重新加载扩展」，点一下即可加载已安装的文件。也可以主动在地址栏打开 `chrome-extension://ccmoabknaggkdaekphicedipnolfafkj/help.html#reload`。只有磁盘中的扩展与本机服务版本匹配且浏览器仍在运行另一版本时才会重新加载。此操作不下载更新。

### 桌面悬浮字幕

- Apple 芯片 Mac 需 macOS 14.2 或更新版本和 Apple 命令行工具。若提示缺少工具，在终端运行 `xcode-select --install`，完成后重试。Windows x64 预览版需要 .NET Framework 4.8，Windows 10 22H2 可以听默认播放设备，单应用需系统内部版本 20348 以上，建议用 Windows 11。
- 首次安装会问「登录时启动桌面字幕？」。直接回车默认关闭，输入 Y 则开启。通过插件安装时可勾选「登录时启动」。以后右键「译」也能改。登录只显示图标，点击才听译。
- 先播放声音，点菜单栏或任务栏右下角的「译」开始，再点停止。Mac 首次使用请允许系统音频录制。Windows 可在 ∧ 里找图标。退出后可从 **app/Desktop** 打开「随声字幕.app」或 Captions.exe。
- 默认听全部系统播放声音，可能包括通知。右键「译」选「只听某个应用」，同一浏览器的多个标签页仍可能一起听到。「记住这次选择」默认开启，找不到上次应用会提示名称并切回全部系统声音。取消勾选会清除记忆。
- 桌面字幕跟随播放的声音。回看、预读和保存 SRT 请用网页插件。两种听译一次开一个即可。
- 从 1.23 更新并重新加载网页插件时，可能会看到一次桌面版介绍。选「暂不安装」就继续用网页插件，以后右键插件 → 选项 → 了解并安装。同一目录已安装桌面版就不再邀请。
- 更新已有桌面版时，先右键「译」退出，更新主程序后再打开安装程序选 2，保留登录启动设置。只卸载桌面版时，先关闭「登录时启动」并退出，删除 **app/Desktop** 即可，保留网页插件共用的文件。

### 网页插件

**本机视频预读**　Mac 安装程序会尝试从 PyPI 将可选的 PyAV 18.1.0 安装到应用自己的环境。旧版用户更新后再运行一次 Mac.command，选 1 和原来的浏览器。装不上也能正常实时听译。

在「低耗」模式下原速打开普通 MP4，支持单条 AAC-LC 音轨。看到「音频预读」即已生效，字幕会按画面时间出现。变速或切换模式后改用实时听译。想再试预读，恢复原速和低耗后重新开启听译即可。

**在 115 网页上观看**　播放后点扩展图标即可。原速播放兼容的未加密视频时，字幕会利用新到的音频提前准备。中途打开、变速或遇到缓冲缺口时，先实时听译。快进后旧位置的结果会被丢弃，回看优先复用本次已译好的字幕。声音中断会自动尝试恢复，若图标显示 **!**，点图标重新开启。

**存储**　预读音频只放在内存里，压缩分段最多 5 MiB。每次会话最多保留 2500 条近期字幕。关闭字幕会释放这些数据，只有点「保存 SRT」才会生成字幕文件。设置、已安装的模型和最多 40 条不含台词的运行事件会留在本机。浏览器自身的网页缓存由浏览器管理。

**节省资源。** 已有中文 SRT 或 VTT 就和视频一起拖进来，两套模型都不用。日文字幕只翻译文字。建议使用 UTF-8，文件名可用 .ja.srt 或 .zh-CN.srt，判断错误时点「改作日文翻译」或「改作中文原文」。点「改用听译」可重新听声音。压进画面的字幕无法单独读取。内存紧张时建议原速、单视频和「低耗」。对白难听清时试「稳句」，允许更多补听。「抢先」会提前显示可能修改的预览。三种模式使用相同主模型。

**阅读和保存。** 鼠标移到画面右上角调字号和位置。点 ⓘ 看上屏耗时。点「回看」暂停并查看最近 80 句，点一句返回原处。「保存 SRT」可将本次已收录的最多 2500 句存到下载目录，未看的部分不会自动生成。关闭或换视频会清空回看。点 × 停止听译，切换标签页不会自动停止。暂停约五分钟或播完约十一秒会自动停止。本机状态文件记录耗时和事件计数，扩展记住显示偏好。外部启动的 Ollama 不受插件控制。

**版本提醒**　公开发行版在安装、启动浏览器或打开选项时检查 GitHub 正式发行版。仅空闲时检查，自动查询每 24 小时最多一次。视频、字幕和浏览记录留在本机。图标显示“新”时，右键打开选项，可查看详情、忽略本版、手动检查或取消“新版本提醒”。不会自动安装，离线包不查询。

**更新和移除。** 关闭听译后运行 app 里的 Update.command 或 Update.cmd，核对来源和版本后按 Y。回到扩展管理页重新加载，检查两个版本。离线升级需从新版 app 目录执行上方 [Updates](#updates) 的命令，target 指向旧安装里的 app 或「应用」。连接失败先检查 Ollama 和安装路径，再按 [Connection help](#connection-help) 检查。卸载时先移除浏览器扩展，再运行对应的 remove 命令。其他程序可能共用模型，请保留共用文件。

## Model sources · 模型来源

[ReazonSpeech K2 INT8](https://huggingface.co/reazon-research/reazonspeech-k2-v2) · [Tencent Hy-MT2 1.8B Q4_K_M](https://huggingface.co/tencent/Hy-MT2-1.8B-GGUF) · [GTCRN](https://github.com/Xiaobin-Rong/gtcrn) · [Silero VAD](https://github.com/snakers4/silero-vad). Each project has its own terms. 请遵守各项目的使用许可。
