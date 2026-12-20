# Changelog · 更新日志

## 1.25.0

- 新增图形安装向导、一键更新和故障修复，升级时沿用已有模型。
- 网页和桌面字幕支持拖动并记住位置，桌面端可回看最近 80 句。
- 网页和桌面之间切换听译时，原来的取音会自动停止。
- 更新 Mac 本机视频预读组件，旧版组件可从插件选项修复。

- Added guided setup, one-click updates and repair. Updates reuse existing models.
- Added draggable captions with saved positions and a desktop history of the last 80 lines.
- Switching between web and desktop captions now stops the previous audio capture.
- Updated the Mac audio decoder for local video read-ahead. Older installations can repair it from Options.

## 1.24.0

- 新增可选的 Mac 和 Windows 桌面悬浮字幕，与网页插件共用模型。
- 支持记住音源、只听一个应用和登录时启动。

- Added optional floating captions for Mac and Windows using the same models as the extension.
- Added per-app audio, saved source selection and optional launch at login.

## 1.23.0

- 利用相邻对白修正多义词翻译，新增可忽略的更新提醒。

- Improved ambiguous translations using nearby dialogue and added dismissible update notices.

## 1.22.0

- 利用预读的后续对白补全句意，减少断句造成的漏字。

- Used upcoming speech to clarify incomplete sentences and recover words cut off at pauses.

## 1.21.0

- 新增 115 网页音频预读和断流恢复，跳转进度后重新对齐字幕。

- Added audio read-ahead and stall recovery for 115 web videos. Captions resync after seeking.

## 1.20.0

- 改进日语多义词和简短回答中否定语气的翻译。

- Improved translations of ambiguous words and negation in short replies.

## 1.19.0

- 降低 Apple 芯片 Mac 上翻译时的 CPU 占用，支持部分本地 MP4 的音频预读。

- Reduced translation CPU use on Apple silicon and added audio read-ahead for compatible local MP4 files.

## 1.18.0

- 支持网页和本地视频的日语实时听译、中文字幕回看和 SRT 导出。

- Added live Japanese-to-Chinese captions for web and local videos, caption history and SRT export.
