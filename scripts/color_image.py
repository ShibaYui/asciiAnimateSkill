#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
使用 ffmpeg 讀取圖片 (rgb24) 作為輸入判斷，轉成等比例像素風格的 ANSI 24-bit 彩色 ASCII Art。
用法: python3 scripts/color_image.py <圖片檔> [寬(像素格)] [高(像素格)] [--ramp]
預設: 64x64 像素格 (每格以 2 字元 '##' 維持正方形像素比例，輸出約 122x62 字元)
依賴: ffmpeg, ffprobe
"""
from collections import deque
import json
import subprocess
import sys

PIXEL_RAMP = "+*#%@"  # 暗 -> 亮 (--ramp 模式使用)
ANSI_RESET = "\x1b[0m"


def probe_size(path):
    out = subprocess.check_output([
        "ffprobe", "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "stream=width,height",
        "-of", "json", path,
    ])
    stream = json.loads(out)["streams"][0]
    return int(stream["width"]), int(stream["height"])


def read_rgb_grid(path, gw, gh):
    iw, ih = probe_size(path)
    # 若底部附帶白底編號文字條（如 450x469），裁取上方正方形主圖區
    crop_h = iw if (ih > iw and (ih - iw) <= iw // 8) else ih
    vf = f"crop={iw}:{crop_h}:0:0,scale={gw}:{gh}:flags=neighbor"
    raw = subprocess.check_output([
        "ffmpeg", "-v", "error",
        "-i", path,
        "-vf", vf,
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
    ])
    grid = []
    i = 0
    for _ in range(gh):
        row = []
        for _ in range(gw):
            row.append((raw[i], raw[i + 1], raw[i + 2]))
            i += 3
        grid.append(row)
    return grid


def is_near_white(rgb):
    r, g, b = rgb
    return r >= 240 and g >= 236 and b >= 240 and (r - g) <= 14


def detect_background(grid):
    """
    由四邊與大面積鏤空區 Flood-fill 判斷透明背景，
    保留角色內部小面積純白像素（眼神高光、眼白、蝴蝶結白邊）為亮白前景。
    """
    gh, gw = len(grid), len(grid[0])
    visited = [[False] * gw for _ in range(gh)]
    bg = [[False] * gw for _ in range(gh)]
    outer_bg = [[False] * gw for _ in range(gh)]

    for sy in range(gh):
        for sx in range(gw):
            if visited[sy][sx] or not is_near_white(grid[sy][sx]):
                continue
            comp = []
            touches_border = False
            q = deque([(sx, sy)])
            visited[sy][sx] = True
            while q:
                x, y = q.popleft()
                comp.append((x, y))
                if x == 0 or y == 0 or x == gw - 1 or y == gh - 1:
                    touches_border = True
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < gw and 0 <= ny < gh and not visited[ny][nx] and is_near_white(grid[ny][nx]):
                        visited[ny][nx] = True
                        q.append((nx, ny))
            if touches_border or len(comp) >= 20:
                for x, y in comp:
                    bg[y][x] = True
                    if touches_border:
                        outer_bg[y][x] = True

    # 清除與外圍白底直接相鄰的 WebP 壓縮淺色邊緣暈點（不影響深色輪廓線內的膚色）
    for y in range(gh):
        for x in range(gw):
            if bg[y][x]:
                continue
            r, g, b = grid[y][x]
            if r >= 230 and g >= 185 and b >= 215:
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < gw and 0 <= ny < gh and outer_bg[ny][nx]:
                        bg[y][x] = True
                        break
    return bg


def pick_char(r, g, b, use_ramp=False):
    if not use_ramp:
        return "##"
    lum = int(0.299 * r + 0.587 * g + 0.114 * b)
    idx = min(len(PIXEL_RAMP) - 1, max(0, (lum - 45) * len(PIXEL_RAMP) // 200))
    return PIXEL_RAMP[idx] * 2


def render_ansi(grid, use_ramp=False):
    bg = detect_background(grid)
    gh, gw = len(grid), len(grid[0])
    active_rows = [y for y in range(gh) if any(not bg[y][x] for x in range(gw))]
    if not active_rows:
        return ""
    y0, y1 = min(active_rows), max(active_rows)
    x0 = min(x for y in range(y0, y1 + 1) for x in range(gw) if not bg[y][x])

    lines = []
    for y in range(y0, y1 + 1):
        row_xs = [x for x in range(x0, gw) if not bg[y][x]]
        if not row_xs:
            lines.append("")
            continue
        x_last = max(row_xs)
        buf = []
        prev_rgb = None
        for x in range(x0, x_last + 1):
            if bg[y][x]:
                if prev_rgb is not None:
                    buf.append(ANSI_RESET)
                    prev_rgb = None
                buf.append("  ")
            else:
                rgb = grid[y][x]
                ch = pick_char(*rgb, use_ramp=use_ramp)
                if rgb != prev_rgb:
                    buf.append(f"\x1b[38;2;{rgb[0]};{rgb[1]};{rgb[2]}m")
                    prev_rgb = rgb
                buf.append(ch)
        if prev_rgb is not None:
            buf.append(ANSI_RESET)
        lines.append("".join(buf))
    return "\n".join(lines)


def main():
    args = [a for a in sys.argv[1:] if a != "--ramp"]
    use_ramp = "--ramp" in sys.argv[1:]
    if not args:
        print("用法: python3 scripts/color_image.py <圖片檔> [寬] [高] [--ramp]")
        sys.exit(1)
    path = args[0]
    gw = int(args[1]) if len(args) > 1 else 64
    gh = int(args[2]) if len(args) > 2 else 64
    grid = read_rgb_grid(path, gw, gh)
    print(render_ansi(grid, use_ramp=use_ramp))


if __name__ == "__main__":
    main()
