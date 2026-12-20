# Live Subtitle Translator · 随声字幕

Help the viewer start watching or listening. Offer Web for video controls and Desktop for audio players or live streams. Install both only when requested. See [Install.md](app/Install.md) for requirements, commands, updates and removal.

- **Preview** — Open Start.html. The 18-second example uses prepared Chinese captions. Local video with Chinese SRT or VTT works here without installation. The viewer chooses files and starts playback.
- **Live captions** — Use the extracted release in a persistent local folder. If this is a source checkout with tools/, build it with `python3.11 -IB tools/package.py` and extract the zip from dist/ first. Check the OS, RAM, free space, Python 3.11 x64 or arm64 and Ollama. On macOS use Apple silicon. Windows x64 is a preview.
- **Desktop** — From app run `python3.11 -IB setup.py --mode desktop` on Apple silicon macOS 14.2+ with Apple Command Line Tools or `py -3.11 -IB setup.py --mode desktop` on Windows x64. For both clients add a browser key and use `--mode both`. Leave launch at login off unless requested. Only use `--login` with explicit consent. Check the idle 译 icon without starting capture. Explain that clicking it starts system playback capture including other apps and notifications. Right-click for one app and login settings. Let the viewer handle macOS permissions. No extension is needed for desktop only.
- **Web setup** — With permission, prepare missing dependencies. Run `python3.11 -IB setup.py 115` from app on Mac or `py -3.11 -IB setup.py chrome` on Windows. Replace the browser key with 115 (Mac only), chrome, edge or chromium. Preserve existing registrations. Load app/extension through the selected browser's extension manager. Keep OS and browser protections enabled. Verify matching versions and 已连接 in Options. If browser approval is needed, explain that step.
- **Playback** — Prefer available Chinese tracks, then Japanese tracks. For speech use the supplied K2 INT8 and Hy-MT2 Q4_K_M weights. Use 低耗 for lower overhead or 稳句 if the device has room for extra listening. Only play the built-in sample if the viewer requests playback. Finish with the icon for web videos and Option/Alt + Shift + L for local files.
- **Updates** — Follow Install.md. Keep the original installation path and verify the publisher. Reload the extension when installed. Quit 译 before updating a desktop installation. Preserve its login preference. Do not send media, transcripts, logs or reports.

## 中文

先确认用户想装网页插件、桌面字幕还是两者都装。桌面版点「译」启停，默认听全部系统声音，右键可选应用。登录启动默认关闭，只有用户同意才启用。已有中文字幕可以直接打开 Start.html。需要听译时，请按 [中文指南](app/Install.md#中文指南) 检查设备和依赖，使用正式发行包。保留原安装和模型，选择合适的模式。经授权完成安装，装了网页插件时，在扩展选项中确认两个版本一致并显示「已连接」。最后告诉用户网页点图标、本机按 Option 或 Alt + Shift + L 即可。不要自行播放私人文件或发送任何资料。
