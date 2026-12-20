# Live Subtitle Translator · 随声字幕

Help the viewer start watching. Use the preferred browser if known. See [Install.md](app/Install.md) for requirements, commands, updates and removal.

- **Preview** — Open Start.html. The 18-second example uses prepared Chinese captions. Local video with Chinese SRT or VTT works here without installation. The viewer chooses files and starts playback.
- **Live captions** — Use the extracted release in a persistent local folder. If this is a source checkout with tools/, build it with `python3.11 -IB tools/package.py` and extract the zip from dist/ first. Check the OS, RAM, free space, Python 3.11 x64 or arm64 and Ollama. On macOS use Apple silicon. Windows x64 is a preview.
- **Setup** — With permission, prepare missing dependencies. Run `python3.11 -IB setup.py 115` from app on Mac or `py -3.11 -IB setup.py chrome` on Windows. Replace the browser key with 115 (Mac only), chrome, edge or chromium. Preserve existing registrations. Load app/extension through the selected browser's extension manager. Keep OS and browser protections enabled. Verify matching versions and 已连接 in Options. If browser approval is needed, explain that step.
- **Playback** — Prefer available Chinese tracks, then Japanese tracks. For speech use the supplied K2 INT8 and Hy-MT2 Q4_K_M weights. Use 低耗 for lower overhead or 稳句 if the device has room for extra listening. Only play the built-in sample if the viewer requests playback. Finish with the icon for web videos and Option/Alt + Shift + L for local files.
- **Updates** — Follow Install.md. Keep the original installation path and verify the publisher. Reload the extension and recheck the connection. Do not send media, transcripts, logs or reports.

## 中文

按用户的使用习惯选择常用浏览器。已有中文字幕可以直接打开 Start.html。需要听译时，请按 [中文指南](app/Install.md#中文指南) 检查设备和依赖，使用正式发行包。保留原安装和模型，选择合适的模式。经授权完成安装，在扩展选项中确认两个版本一致并显示「已连接」。最后告诉用户网页点图标、本机按 Option 或 Alt + Shift + L 即可。不要自行播放私人文件或发送任何资料。
