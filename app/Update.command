#!/bin/sh
cd "$(dirname "$0")" || exit 1
if command -v python3.11 >/dev/null; then
  python3.11 -IB update.py
else
  printf '\nInstall Python 3.11 first / 请先准备 Python 3.11，也可以请你的智能助手帮忙。\n'
fi
printf '\nPress Return to close / 按回车关闭这个窗口。'
read -r answer
