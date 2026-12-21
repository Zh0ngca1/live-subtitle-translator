# Live Subtitle Translator · 随声字幕

**Read Simplified Chinese captions as you watch Japanese videos, follow live streams or listen to audio.**

No subtitle file needed. The browser extension puts captions on the video. The desktop app floats them over your favorite player. Speech recognition and translation run on your computer, without an account or microphone.

[**Download for Mac and Windows**](https://github.com/Zh0ngca1/live-subtitle-translator/releases/latest/download/LiveSubtitleTranslator.zip) · [简体中文](README.zh-CN.md) · [Installation guide](app/Install.md) · [Changelog](CHANGELOG.md)

## Choose how to watch

| What you’re watching | Install | How to start |
| --- | --- | --- |
| A video in your browser | Web | Play the video and click the extension icon in the toolbar. |
| A video saved on your computer | Web | Press **Option + Shift + L** on Mac or **Alt + Shift + L** on Windows, then choose a video. |
| A live stream, audio or video in another player | Desktop | Click **译** in the menu bar or notification area. Captions float over your player. Click again to stop. |

Install either option or both. They share one set of models. When you switch, the previous session stops listening automatically.

## Reading and replay

- **Time to finish reading.** Longer lines stay on screen while the next line appears below. Drag captions out of the way and the app remembers their position.
- **Click a caption to look back.** In the browser, select a line to replay it. On desktop, scroll through the last 80 lines while your stream keeps playing.
- **Save your subtitles.** Choose **回看 → 保存 SRT** in the extension. Next time, drop the video and saved subtitles onto **Start.html** to reuse those captions.

## Live translation

- **Audio read-ahead.** On Mac, the extension can translate a few seconds ahead on compatible 115 videos at normal speed. Captions appear in sync with the video. Some local MP4 files also support read-ahead in **低耗** mode. Seeking or changing speed switches back to live listening.
- **Context across sentences.** In Japanese, the subject can go unstated, and a single word at the end can turn a statement into a negative. The app uses nearby dialogue to interpret each line, including the next one when read-ahead is available.
- **Word choices that fit the scene.** For example, ゴム can mean a hair tie when someone is tying up their hair, or a condom in an intimate scene. The translator is tuned for colloquial adult dialogue and favors that interpretation when the context is unclear.
- **Low power mode by default.** To reduce the load on your computer, the app spends less time rechecking the same audio. For quiet dialogue, click **低耗** at the top right of the video in your browser. Choose **稳句** to let the app recheck unclear speech.

## First-time setup

1. Extract **LiveSubtitleTranslator.zip** to a folder you can keep in place. Open **Start.html** for an 18-second preview with prepared captions.
2. Open the **app** folder. Double-click **Mac.command** on Mac or **Windows.cmd** on Windows.
3. Choose **Web**, **Desktop** or **Both** and follow the prompts to install. Setup needs internet access to download missing components and models.

**Desktop** is ready when **译** appears. Click it to start. By default it hears all system playback, including notifications. Right-click **译** and choose **只听某个应用** to listen to one app. If that app is missing next time, Desktop shows a notice and switches back to all system audio. On Mac, allow system audio recording when prompted.

**Web** needs one more step. In your browser’s extension manager, enable **Developer mode**, click **Load unpacked** and select **app/extension**. To try live translation, right-click the extension icon and choose **Options → 听听效果**. Playback controls and captions are in Chinese.

## Supported devices

| Computer | System requirements | Browsers for Web |
| --- | --- | --- |
| Apple silicon Mac | macOS 14 or later for Web, 14.2 or later for Desktop | 115, Chrome, Edge, Chromium |
| Windows PC (preview) | x64, Windows 10 22H2 or later | Chrome, Edge, Chromium |

Desktop works without the browser extension. Windows 11 is recommended for listening to a single app. Protected videos and some fullscreen players may block audio capture or captions.

## Updates and privacy

Audio and captions stay on your computer. When idle, the public extension checks GitHub for updates at most once a day. You can turn this off in Options.

Stop listening and select **一键更新** (Update) in extension Options or the desktop menu. If the extension cannot connect, reopen the original installer and choose **检查并修复** (Check and repair).

[Upgrade from 1.24.0 and keep your models](app/Install.md#updates) · [Changelog](CHANGELOG.md)

<details>
<summary>Build from source</summary>

With Python 3.11 and Node installed, run `python3.11 -IB tools/check.py` then `python3.11 -IB tools/package.py`. Extract the zip from **dist**. The extension is in **app/extension**, the local engine in **app/host** and desktop clients in **desktop**.

</details>
