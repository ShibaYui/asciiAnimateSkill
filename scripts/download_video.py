#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
步驟 1: 下載 YouTube 影片 (或複製本地影片檔) 供 ASCII 動畫使用。
用法: python3 download_video.py <URL|本地檔> [輸出檔]
預設輸出: assets/video.mp4
依賴: yt-dlp (僅 URL 時需要)
"""
import subprocess
import sys
import os

def main():
    if len(sys.argv) < 2:
        print('用法: python3 download_video.py <URL|本地檔> [輸出檔]')
        sys.exit(1)
    src = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else 'assets/video.mp4'
    os.makedirs(os.path.dirname(out) or '.', exist_ok=True)

    if os.path.isfile(src):
        subprocess.run(['cp', src, out], check=True)
        print(f'本地檔複製: {src} -> {out}')
        return

    cmd = [
        'yt-dlp', '-f', 'worst[ext=mp4]/worst',
        '--merge-output-format', 'mp4',
        '-o', out, src
    ]
    subprocess.run(cmd, check=True)
    print(f'下載完成: {out}')

if __name__ == '__main__':
    main()
