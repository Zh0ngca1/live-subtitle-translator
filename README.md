# Live Subtitle Translator · 随声字幕

**[Download the latest version](https://github.com/Zh0ngca1/live-subtitle-translator/releases/latest/download/LiveSubtitleTranslator.zip)** · [All releases](https://github.com/Zh0ngca1/live-subtitle-translator/releases)

Extract the zip and open **Start.html**. The preview works offline.

[简体中文](README.zh-CN.md) · [Installation and playback](app/Install.md)

Read **Simplified Chinese subtitles** as Japanese dialogue plays in your browser or in a local video. Two lines can stay visible together. Missed something? Open **回看** to pause and jump back to a line.

## Start watching

1. On the project page open **Releases → Latest → Assets** and download **LiveSubtitleTranslator.zip**. If a friend sent you that file, you already have it.
2. Extract the entire zip into a folder you can keep. Open **Start.html** for a short preview or drop in a video with its Chinese SRT or VTT. No installation needed for either.
3. For live captions, install [Python 3.11](https://www.python.org/downloads/release/python-3119/) and [Ollama](https://ollama.com/download). Open **app/Mac.command** or **app/Windows.cmd**, choose your browser, then load **app/extension** from the browser's extensions page. [Step-by-step guide](app/Install.md)

| Where you watch | How to start |
| --- | --- |
| A browser tab | Play the video and click 随声字幕. Click again to stop. |
| A local video | Press **Option + Shift + L** on Mac or **Alt + Shift + L** on Windows. Drop in a video, optionally with a Japanese or Chinese subtitle file. |
| A repeat viewing | Choose **回看 → 保存 SRT** during the first viewing. Next time, open the video with that file. Only captured lines are saved. |

**Apple silicon Mac, macOS 14+** supports 115, Chrome, Edge and Chromium. **Windows x64** is a preview for Chrome, Edge and Chromium. Windows 115 is unsupported. Protected players, native fullscreen and embedded browsers can prevent captioning. The overlay controls and output are in Chinese.

Speech and translation run locally. Setup downloads models. No microphone, account or cloud transcription is needed. Soft speech and overlapping voices can lead to missed or wrong subtitles. Speech translation defaults to an adult dialogue context. Explicit travel and everyday cues take priority. With enough buffered audio, the extension can use the next phrase to clarify a short reply or recover a clipped ending. Ambiguous words may still be mistranslated.

Live captions use recent Japanese dialogue to interpret ambiguous words, denials and questions. Seeking or changing the subject resets that context. No extra model is required.

**Watching on 115.** Start playback and click the extension as usual. At normal speed, compatible unencrypted streams can supply audio a few seconds early. Playback stays in sync. Seeking cancels old results immediately. Rewinding uses recent captions where available. During startup, speed changes or a buffer gap, captions use live audio. If the sound stops reaching the recognizer, the extension checks for new audio and tries to reconnect. If the icon shows **!**, click it to start a new session.

### Local playback on Mac

The default **低耗** mode limits CPU threads used by the translator on Apple silicon. For normal-speed MP4 files with one supported AAC-LC audio track, **音频预读** means the app can listen a few seconds ahead. Text follows the player. Other local formats use live audio. If you upgraded from an older release, run **app/Mac.command** once to add the optional audio component.

If the next line changes the meaning of an ambiguous word, the previous line can be corrected once in place. A line that has left the screen stays in the review list. Speech recognition can still miss names and quiet speech.

## Updates

The public edition shows **新** on the toolbar when an update is available. Right-click the icon and choose **Options** for release details, **忽略此版** to skip one version or **新版本提醒** to turn off automatic checks. When idle, the app checks GitHub at most once every 24 hours on browser startup, installation or opening Options. No video, subtitles or browsing history are sent. It never installs updates automatically. Offline copies skip these requests.

In a public release, close playback, run **app/Update.command** or **app/Update.cmd** and reload the extension when prompted. Offline copies use a [downloaded release](app/Install.md#updates). Only install code from a publisher you trust.

**Mac update check failed?** If the download link works in your browser but Python reports `CERTIFICATE_VERIFY_FAILED`, open **Applications → Python 3.11 → Install Certificates.command** for the installer from python.org, then retry. [Python installation guide](https://docs.python.org/3/using/mac.html). To use the macOS certificate bundle for one update only, open Terminal in the installed **app** folder and run `SSL_CERT_FILE=/etc/ssl/cert.pem python3.11 -IB update.py`. Keep HTTPS verification enabled. You can also download the zip above and use the offline update steps.

## Source files

`app/extension` contains the browser player. `app/host` runs recognition and translation. `tools` builds the download. To build from source with Python 3.11 and Node installed, run `python3.11 -IB tools/check.py` and then `python3.11 -IB tools/package.py`. Extract the archive from `dist` to install. The source tree does not include downloaded models or a configured update channel.
