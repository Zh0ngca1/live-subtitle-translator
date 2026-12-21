# Live Subtitle Translator · 随声字幕

**Read live Simplified Chinese captions for Japanese dialogue, even when the video has no subtitles.**

Use the browser extension to see translations on the video, or float captions over your favorite player with the desktop app. Both recognize speech and translate it on your computer. Your audio stays local. No account or microphone required.

[**Download for Mac and Windows**](https://github.com/Zh0ngca1/live-subtitle-translator/releases/latest/download/LiveSubtitleTranslator.zip) · [简体中文](README.zh-CN.md) · [Installation guide](app/Install.md) · [Changelog](CHANGELOG.md)

## Choose how you watch or listen

| What you’re playing | Use | What you can do |
| --- | --- | --- |
| A Japanese video in your browser | Web | Click the extension icon to start. Missed a line? Open the caption history and select it to hear it again. |
| A film or series saved on your computer | Web | Translate as you watch, then save the captions as an SRT file to use next time. |
| A live stream, radio show or audio drama | Desktop | Click **译** to start or stop. Listen to one app and scroll through the last 80 lines while the stream keeps playing. |

Install either option or both. They share one set of models. Switching between Web and Desktop stops the previous listening session automatically.

## Follow fast conversations

- **Time to finish reading.** Longer lines can stay on screen while the next line appears below. Drag captions out of the way and the app remembers their position.
- **Audio read-ahead.** On Mac, the extension can translate a few seconds ahead on compatible 115 videos at normal speed. Captions appear when the speaker reaches that line. Some local MP4 files also support read-ahead in **低耗** mode. When you seek, change speed or run out of buffered audio, the extension switches to live listening.
- **Context across sentences.** Japanese speakers often leave out the subject, and a negative can come at the very end. The translator uses earlier dialogue and, when available, the next line to interpret short replies and work out who did what.
- **Word choices that fit the scene.** For example, ゴム can mean a hair tie when someone is tying up their hair, or a condom in an intimate scene. The translator is tuned for colloquial adult dialogue and favors that interpretation when the context is unclear.
- **Low power mode by default.** The app spends less time rechecking the same audio to reduce the load on your computer. For quiet dialogue, click **低耗** at the top right of the video in your browser and choose **稳句** to let the app recheck unclear speech.

## First-time setup

1. Extract **LiveSubtitleTranslator.zip** to a folder you can keep in place. Open **Start.html** for an 18-second preview with prepared captions.
2. Open the **app** folder. Double-click **Mac.command** on Mac or **Windows.cmd** on Windows.
3. Choose **Web**, **Desktop** or **Both** and follow the prompts to install. Setup needs internet access to download missing components and models.

**Desktop** is ready when **译** appears. Click it to start. By default it hears all system playback, including notifications. Right-click **译** and choose **只听某个应用** to listen to one app. If that app is missing next time, Desktop shows a notice and switches back to all system audio. On Mac, allow system audio recording when prompted.

**Web** needs one more step. In your browser’s extension manager, enable **Developer mode**, click **Load unpacked** and select **app/extension**. To try live translation, right-click the extension icon and choose **Options → 听听效果**. Playback controls and captions are in Chinese.

## Watch a local video in the extension

- **Open a video.** Press **Option + Shift + L** on Mac or **Alt + Shift + L** on Windows and choose a file.
- **Keep the subtitles.** Choose **回看 → 保存 SRT** to save the lines collected so far. Next time, drop the video and the saved subtitle file onto **Start.html** to reuse those captions.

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
