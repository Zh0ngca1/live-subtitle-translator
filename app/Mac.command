#!/bin/sh
set -eu
cd "$(dirname "$0")"
fail() {
    printf '\n%s\n' '请确认网络可用、文件已完整解压且有写入权限，再双击重试。 / Check the network and extracted folder, then retry.'
    read -r answer || :
}
trap 'if [ "$?" -ne 0 ]; then fail; fi' EXIT
case "$(uname -m)" in arm64) ;; *) echo "需要 Apple 芯片 Mac / Apple silicon required"; exit 1;; esac
case "${1:-install}" in update|repair) action=$1;; *) action=install;; esac
checkpy(){ test -x "$1" && "$1" -IB -c 'import sys,platform,venv,tkinter,ssl;assert platform.machine()=="arm64" and sys.version_info[:2]==(3,11)' >/dev/null 2>&1; }
py="$PWD/.tools/python/bin/python3.11"
if ! checkpy "$py"; then
    if checkpy "$(command -v python3.11 || :)"; then
        py=$(command -v python3.11)
    elif checkpy "$PWD/.venv/bin/python3.11"; then
        py="$PWD/.venv/bin/python3.11"
    else
        echo '正在准备随声字幕 · 下载独立运行环境，约 25 MB / Preparing private runtime…'
        test ! -L .tools
        mkdir -p .tools
        stage=$(mktemp -d "$PWD/.tools/install.XXXXXX")
        trap 'code=$?; /bin/rm -rf -- "$stage"; if [ "$code" -ne 0 ]; then fail; fi' EXIT
        /usr/bin/curl -q -fL --proto '=https' --proto-redir '=https' --connect-timeout 18 --retry 2 --max-time 600 --max-filesize 24648928 --progress-bar -o "$stage/runtime.tgz" 'https://github.com/astral-sh/python-build-standalone/releases/download/20261215/cpython-3.11.18%2B20261215-aarch64-apple-darwin-install_only.tar.gz'
        (cd "$stage"; echo 'd9fcb9ccd4e3bc66bc775bdf595789bc5bd1a12716d2742a0f071e7f8502446f  runtime.tgz' | /usr/bin/shasum -a 256 -c -)
        /usr/bin/tar -xzf "$stage/runtime.tgz" -C "$stage"
        checkpy "$stage/python/bin/python3.11"
        test ! -e .tools/python || mv .tools/python ".tools/old-python-$$"
        mv "$stage/python" .tools/python
    fi
fi
"$py" -IB setup.py --wizard "$action"
