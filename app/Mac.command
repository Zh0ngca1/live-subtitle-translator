#!/bin/sh
cd "$(dirname "$0")" || exit 1
if command -v python3.11 >/dev/null; then
  python3.11 -IB setup.py
else
  printf '\nInstall Python 3.11 first / 请先安装 Python 3.11，也可以请你的智能助手按 AGENTS.md 帮你安装。\n'
fi
printf '\nPress Return to close / 按回车关闭这个窗口。'
read -r answer
