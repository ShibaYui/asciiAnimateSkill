#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
步驟 2: 把影片逐幀取樣並轉成 ASCII 亮度圖。
用法: python3 convert_frames.py <影片檔> <輸出檔> [寬] [高]
預設: 100x44
原理: ffmpeg scale 到 WxH -> rawvideo gray -> 每 byte(0-255) 映射到 RAMP 字元
輸出格式: 前三行標頭 (幀數/寬/高), 之後每幀 H 行 x W 字元
"""
import subprocess
import sys

RAMP = ' .:-=+*#%@'  # 暗 -> 亮

def main():
    if len(sys.argv) < 3:
        print('用法: python3 convert_frames.py <影片檔> <輸出檔> [寬] [高]')
        sys.exit(1)
    video = sys.argv[1]
    out = sys.argv[2]
    w = int(sys.argv[3]) if len(sys.argv) > 3 else 100
    h = int(sys.argv[4]) if len(sys.argv) > 4 else 44

    cmd = [
        'ffmpeg', '-i', video,
        '-vf', f'scale={w}:{h}',
        '-f', 'rawvideo', '-pix_fmt', 'gray',
        '-'
    ]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    frame_size = w * h
    frames = []
    while True:
        data = proc.stdout.read(frame_size)
        if len(data) < frame_size:
            break
        rows = []
        for y in range(h):
            row = data[y * w:(y + 1) * w]
            rows.append(''.join(RAMP[b // 26] for b in row))
        frames.append('\n'.join(rows))
    proc.wait()
    with open(out, 'w') as f:
        f.write(f'{len(frames)}\n{w}\n{h}\n')
        f.write('\n'.join(frames))
    print(f'完成: {len(frames)} 幀 -> {out} ({w}x{h})')

if __name__ == '__main__':
    main()
