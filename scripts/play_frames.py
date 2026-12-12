#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
步驟 3: 播放 ASCII 幀檔 (終端機動畫播放器)。
用法: python3 play_frames.py <幀檔> [fps]
配色: 黑底白剪影 (原作 PV 風格); 空格=黑底, 其他字元=亮白
依賴: 無 (純 ANSI escape)
"""
import time
import sys

FPS_DEFAULT = 30
ANSI_BLACK_BG = '\x1b[40m'
ANSI_WHITE = '\x1b[97m'
ANSI_RESET = '\x1b[0m'

def load_frames(path):
    with open(path) as f:
        n = int(f.readline())
        w = int(f.readline())
        h = int(f.readline())
        data = f.read()
    lines = data.split('\n')
    frames = [lines[i * h:(i + 1) * h] for i in range(n)]
    return frames, w, h

def colorize(frame):
    out = []
    for row in frame:
        buf = []
        for ch in row:
            if ch == ' ':
                buf.append(ANSI_BLACK_BG + ' ')
            else:
                buf.append(ANSI_BLACK_BG + ANSI_WHITE + ch)
        out.append(''.join(buf))
    return ANSI_RESET + '\n'.join(out) + ANSI_RESET

def main():
    if len(sys.argv) < 2:
        print('用法: python3 play_frames.py <幀檔> [fps]')
        sys.exit(1)
    path = sys.argv[1]
    fps = int(sys.argv[2]) if len(sys.argv) > 2 else FPS_DEFAULT
    frames, w, h = load_frames(path)
    total = len(frames)
    total_sec = total // fps
    print(f'載入 {total} 幀 ({w}x{h}), {fps}fps, 播放中... Ctrl+C 結束')
    frame = 0
    try:
        while True:
            t0 = time.time()
            sys.stdout.write('\x1b[H')
            sys.stdout.write(colorize(frames[frame]))
            mm, ss = divmod(frame // fps, 60)
            tmm, tss = divmod(total_sec, 60)
            sys.stdout.write(f'\x1b[{h + 1};1H {mm:02d}:{ss:02d} / {tmm:02d}:{tss:02d}  [{frame * 100 // total}%]')
            sys.stdout.flush()
            frame = (frame + 1) % total
            elapsed = time.time() - t0
            time.sleep(max(0, 1 / fps - elapsed))
    except KeyboardInterrupt:
        print('\n結束')

if __name__ == '__main__':
    main()
