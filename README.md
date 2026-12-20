# Live Subtitle Translator · 随声字幕

[**Download for Mac and Windows**](https://github.com/Zh0ngca1/live-subtitle-translator/releases/latest/download/LiveSubtitleTranslator.zip) · [简体中文](README.zh-CN.md) · [Installation guide](app/Install.md) · [Changelog](CHANGELOG.md)

Get Simplified Chinese captions for Japanese video, live streams and audio. Speech recognition and translation run on your computer. You can install either client or both. They share the same models.

## Get started

1. Extract **LiveSubtitleTranslator.zip** to a folder you can keep. Open **Start.html** to try the 18-second preview with prepared captions.
2. For live captions, open **app/Mac.command** on Mac or **app/Windows.cmd** on Windows. Choose **Web**, **Desktop** or **Both** and click **Install**. Setup downloads missing components and models.
3. For **Web**, select your browser and load **app/extension** once using **Developer mode → Load unpacked** in the extension manager. For **Desktop**, look for **译** in the menu bar or notification area.

| What you want | What to do |
| --- | --- |
| Watch a web video | Start playback and click the extension icon. Click a caption to review or jump back. |
| Watch a local video | Press **Option + Shift + L** on Mac or **Alt + Shift + L** on Windows and choose a file. |
| Listen to an app or live stream | Click **译** to start or stop. Right-click to choose a single app. The default includes all system playback and notifications. |
| Move or review captions | Drag a line to move it. On desktop, click to review the last 80 lines and click again to return to live captions. |

Starting one client stops the other. Launch at login is optional and leaves capture off.

## Already using 1.24.0?

Stop captions and quit **译**. In the original **app** folder run **Update.command** or **Update.cmd** and confirm. Reload the extension. If you already have Desktop, open the original **Mac.command** or **Windows.cmd** once to finish. Your models stay in place.

For future releases, use **一键更新** in extension Options or the desktop menu. For a connection problem, open the original installer and choose **检查并修复**. [Offline upgrades and troubleshooting](app/Install.md#updates)

## Compatibility and privacy

- Apple silicon Mac with macOS 14+ for Web or 14.2+ for Desktop. Windows x64 preview requires Windows 10 22H2 or later. Web supports Chrome, Edge and Chromium, plus 115 on Mac.
- No microphone or account is required. The public extension checks GitHub for updates when idle, at most once per day automatically. This can be disabled. Audio and subtitles stay local.
- Controls and captions are in Chinese. Translation favors adult dialogue when the context is ambiguous. Quiet or overlapping speech can be missed. Protected players and some fullscreen modes may block captions.

## Build from source

With Python 3.11 and Node installed, run `python3.11 -IB tools/check.py` then `python3.11 -IB tools/package.py`. Extract the zip from **dist**. The extension is in **app/extension**, the local engine in **app/host** and desktop clients in **desktop**.
