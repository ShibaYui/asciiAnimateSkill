#!/usr/bin/env python3
"""Play a video as 24-bit terminal quadrants, with automatic or manual sampling."""

import argparse
import json
import math
import os
import shutil
import signal
import subprocess
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager, nullcontext
from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache
from pathlib import Path
from types import FrameType

Grid = tuple[int, int]
RGB = tuple[int, int, int]
QUADRANTS = " ▘▝▀▖▌▞▛▗▚▐▜▄▙▟█"


@dataclass(frozen=True)
class Video:
    native: Grid
    aspect: float
    duration: float


def probe(path: Path) -> Video:
    args = ["ffprobe", "-v", "error", "-select_streams", "V:0", "-show_entries",
            "stream=width,height,sample_aspect_ratio,duration:stream_side_data=rotation:format=duration",
            "-of", "json", str(path)]
    info = json.loads(subprocess.check_output(args))
    if not info.get("streams"):
        raise ValueError("No playable video stream found")
    stream = info["streams"][0]
    width, height = stream["width"], stream["height"]
    try:
        sar = Fraction(stream.get("sample_aspect_ratio", "1:1").replace(":", "/"))
    except (ValueError, ZeroDivisionError):
        sar = Fraction(1)
    aspect = width * float(sar if sar > 0 else 1) / height
    rotation = next((s["rotation"] for s in stream.get("side_data_list", []) if "rotation" in s), 0)
    if math.isclose(abs(rotation) % 180, 90, abs_tol=0.01):
        width, height, aspect = height, width, 1 / aspect
    duration = stream.get("duration")
    if duration in (None, "N/A"):
        duration = info.get("format", {}).get("duration", 0)
    return Video((width, height), aspect, float(duration) if duration not in (None, "N/A") else 0)


def grid_arg(value: str) -> Grid:
    try:
        width, height = map(int, value.lower().split("x"))
        if min(width, height) > 0:
            return width, height
    except ValueError:
        pass
    raise argparse.ArgumentTypeError("expected positive columns x rows, e.g. 36x18")


def precision_arg(value: str) -> str:
    if value in ("auto", "native"):
        return value
    try:
        factor = float(value.removesuffix("x"))
        if math.isfinite(factor) and factor > 0:
            return str(factor)
    except ValueError:
        pass
    raise argparse.ArgumentTypeError("expected auto, native, or a positive sample-count multiplier")


def fit_cells(box: Grid, video_aspect: float, cell_aspect: float) -> Grid:
    ratio = video_aspect / cell_aspect
    return (max(1, min(box[0], round(box[1] * ratio))),
            max(1, min(box[1], round(box[0] / ratio))))


def sample_grid(native: Grid, dots: Grid, factor: str) -> Grid:
    if factor == "native":
        return native
    scale = math.sqrt(min(1.0, float(factor) * math.prod(dots) / math.prod(native)))
    return tuple(max(1, round(side * scale)) for side in native)


def filters(sample: Grid, dots: Grid) -> str:
    return (f"scale={sample[0]}:{sample[1]}:flags=lanczos,format=rgb24,"
            f"scale={dots[0]}:{dots[1]}:flags=area,setsar=1")


@lru_cache(maxsize=32768)
def fit_tile(tile: tuple[RGB, ...]) -> tuple[int, RGB, RGB]:
    axis = max(zip(*tile), key=lambda channel: max(channel) - min(channel))
    total = sum(axis)
    mask = sum(1 << bit for bit, value in enumerate(axis) if 4 * value > total)
    ink = [rgb for bit, rgb in enumerate(tile) if mask & (1 << bit)]
    paper = [rgb for bit, rgb in enumerate(tile) if not mask & (1 << bit)]
    bg = tuple(round(sum(c) / len(paper)) for c in zip(*paper))
    fg = tuple(round(sum(c) / len(ink)) for c in zip(*ink)) if ink else bg
    return mask, fg, bg


def tiles(raw: bytes, width: int) -> Iterator[tuple[RGB, ...]]:
    pixels = list(zip(raw[::3], raw[1::3], raw[2::3]))
    for start in range(0, len(pixels), 2 * width):
        top = pixels[start:start + width]
        bottom = pixels[start + width:start + 2 * width]
        yield from zip(top[::2], top[1::2], bottom[::2], bottom[1::2])


def rendered_error(frame: bytes, reference: bytes, width: int) -> int:
    error = 0
    for tile, original in zip(tiles(frame, width), tiles(reference, width)):
        mask, fg, bg = fit_tile(tile)
        for bit, pixel in enumerate(original):
            color = fg if mask & (1 << bit) else bg
            error += sum((a - b) ** 2 for a, b in zip(color, pixel))
    return error


def choose_sample(path: Path, video: Video, dots: Grid, precision: str) -> tuple[Grid, dict]:
    if precision != "auto":
        return sample_grid(video.native, dots, precision), {}
    factors = ["1", "4", "8"]
    factor = 16
    while factor * math.prod(dots) < math.prod(video.native):
        factors.append(str(factor))
        factor *= 4
    candidates = list(dict.fromkeys(sample_grid(video.native, dots, f) for f in [*factors, "native"]))
    # Decode each timestamp once. All branches see the same source frame and RGB grid.
    paths = [f"format=rgb24,scale={dots[0]}:{dots[1]}:flags=area,setsar=1"]
    paths.extend(filters(grid, dots) for grid in candidates)
    graph = ["[0:V:0]split=" + str(len(paths)) + "".join(f"[s{i}]" for i in range(len(paths)))]
    graph.extend(f"[s{i}]{chain}[v{i}]" for i, chain in enumerate(paths))
    graph.append("".join(f"[v{i}]" for i in range(len(paths))) + f"vstack=inputs={len(paths)}[out]")
    size = math.prod(dots) * 3
    errors = dict.fromkeys(candidates, 0)
    seen = 0
    for timestamp in dict.fromkeys([0.0, video.duration / 2, video.duration * 0.85]):
        command = ["ffmpeg", "-nostdin", "-v", "error", "-ss", str(timestamp), "-i", str(path),
                   "-filter_complex", ";".join(graph), "-map", "[out]", "-frames:v", "1",
                   "-pix_fmt", "rgb24", "-f", "rawvideo", "pipe:1"]
        stack = subprocess.check_output(command)
        if not stack:
            continue
        if len(stack) != size * len(paths):
            raise ValueError("Incomplete calibration frame")
        reference = stack[:size]
        for i, grid in enumerate(candidates, start=1):
            errors[grid] += rendered_error(stack[i * size:(i + 1) * size], reference, dots[0])
        seen += 1
    if not seen:
        raise ValueError("Could not decode a calibration frame")
    winner = min(candidates, key=lambda grid: (errors[grid], math.prod(grid)))
    scores = {f"{w}x{h}": round(math.sqrt(e / (seen * size)), 4) for (w, h), e in errors.items()}
    return winner, {"frames_compared": seen, "rgb_rmse": scores}


def render(frame: bytes, dots: Grid) -> str:
    output = ["\x1b[H"]
    columns = dots[0] // 2
    previous = None
    for i, tile in enumerate(tiles(frame, dots[0])):
        if i and i % columns == 0:
            output.append("\r\n")
        mask, fg, bg = fit_tile(tile)
        if (fg, bg) != previous:
            output.append(f"\x1b[38;2;{fg[0]};{fg[1]};{fg[2]};48;2;{bg[0]};{bg[1]};{bg[2]}m")
            previous = fg, bg
        output.append(QUADRANTS[mask])
    return "".join(output)


def cell_pixels() -> tuple[float, float] | None:
    if not sys.stdout.isatty() or os.name != "posix":
        return None
    import fcntl
    import struct
    import termios

    rows, cols, width, height = struct.unpack(
        "HHHH", fcntl.ioctl(sys.stdout.fileno(), termios.TIOCGWINSZ, bytes(8))
    )
    if min(rows, cols, width, height) > 0:
        return width / cols, height / rows
    return None


TAB_FONT_SCRIPT = """
on run argv
    set deviceName to item 1 of argv
    tell application id "com.apple.Terminal"
        repeat with win in windows
            set tabsHere to (every tab of win whose tty is deviceName)
            if (count of tabsHere) = 1 then
                set targetTab to item 1 of tabsHere
                if (count of argv) = 2 then
                    set newSize to (item 2 of argv) as integer
                    set font size of targetTab to newSize
                end if
                return (font size of targetTab) as integer
            end if
        end repeat
    end tell
    error "No Apple Terminal tab matches " & deviceName
end run
"""


def tab_font(device: str, points: int | None = None) -> int:
    args = ["/usr/bin/osascript", "-", device]
    if points is not None:
        args.append(str(points))
    result = subprocess.run(args, input=TAB_FONT_SCRIPT, capture_output=True, text=True,
                            start_new_session=True)
    if result.returncode:
        raise OSError(result.stderr.strip() or "Apple Terminal font adjustment failed")
    size = int(result.stdout.strip())
    if size < 1:
        raise ValueError("Apple Terminal reported an invalid font size")
    return size


@contextmanager
def smaller_cells(original_cells: Grid) -> Iterator[Grid]:
    """Temporarily reduce this TTY's font and preserve the previous drawing footprint."""
    device = os.ttyname(sys.stdout.fileno())
    original = tab_font(device)
    target = min(original, max(4, round(original / 3)))
    if target == original:
        yield original_cells
        return

    before = cell_pixels()
    try:
        actual = tab_font(device, target)
        after = cell_pixels()
        if before:
            # Let the terminal publish the new cell metrics after changing its font.
            deadline = time.monotonic() + 0.4
            while (after is None or after == before) and time.monotonic() < deadline:
                time.sleep(0.02)
                after = cell_pixels()
        if before and after and after != before:
            scale_x, scale_y = before[0] / after[0], before[1] / after[1]
        else:
            scale_x = scale_y = original / actual
        target_cols = max(1, round(original_cells[0] * scale_x))
        target_rows = max(1, round(original_cells[1] * scale_y))
        yield target_cols, target_rows
    finally:
        tab_font(device, original)


def terminal_size() -> Grid:
    if sys.stdout.isatty():
        return tuple(os.get_terminal_size(sys.stdout.fileno()))
    return tuple(shutil.get_terminal_size((80, 24)))


def plan(path: Path, video: Video, box: Grid, cell_aspect: float, precision: str) -> dict:
    cells = fit_cells(box, video.aspect, cell_aspect)
    dots = (cells[0] * 2, cells[1] * 2)
    sample, comparison = choose_sample(path, video, dots, precision)
    return {"source": video.native, "display_aspect": video.aspect, "cells": cells,
            "dots": dots, "sample": sample, "precision": precision, **comparison}


def play(path: Path, video: Video, box: Grid, aspect: float, precision: str) -> None:
    position = 0.0
    last_box = None
    while True:
        viewport = tuple(min(a, b) for a, b in zip(box, terminal_size()))
        if viewport != last_box:
            settings = plan(path, video, viewport, aspect, precision)
            last_box = viewport
        dots = settings["dots"]
        size = math.prod(dots) * 3
        chain = filters(settings["sample"], dots) + ",realtime=limit=86400"
        args = ["ffmpeg", "-nostdin", "-v", "error", "-stream_loop", "-1",
                "-ss", str(position), "-i", str(path),
                "-map", "0:V:0", "-an", "-vf", chain, "-fps_mode", "passthrough", "-threads:v", "1", "-flush_packets", "1",
                "-pix_fmt", "rgb24", "-f", "rawvideo", "pipe:1"]
        with subprocess.Popen(args, stdout=subprocess.PIPE) as decoder:
            try:
                start = None
                sys.stdout.write("\x1b[2J")
                while tuple(min(a, b) for a, b in zip(box, terminal_size())) == viewport:
                    frame = decoder.stdout.read(size)
                    if not frame:
                        if decoder.wait() or (start is None and position == 0):
                            raise ValueError("FFmpeg could not decode the video")
                        position = 0.0
                        break
                    if len(frame) != size:
                        raise ValueError("Incomplete video frame")
                    if start is None:
                        start = time.monotonic()
                    sys.stdout.write(render(frame, dots))
                    sys.stdout.flush()
                else:
                    if start is not None:
                        position += time.monotonic() - start
                        if video.duration > 0:
                            position %= video.duration
            finally:
                if decoder.poll() is None:
                    decoder.kill()
                    decoder.wait()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", type=Path)
    parser.add_argument("--precision", type=precision_arg, default="auto",
                        help="auto compares rendered frames; 1x, 4x, 8x etc. multiply sample count; native uses source pixels")
    parser.add_argument("--cells", type=grid_arg, help="maximum display footprint in columns x rows")
    parser.add_argument("--cell-aspect", type=float, help="cell width divided by height (default: measure or 0.5)")
    parser.add_argument("--dense-font", action="store_true", help="temporarily shrink the current Apple Terminal tab font at the same footprint")
    parser.add_argument("--plan", action="store_true", help="print the sampling decision as JSON without playing")
    args = parser.parse_args()
    if args.cell_aspect is not None and not (math.isfinite(args.cell_aspect) and args.cell_aspect > 0):
        parser.error("--cell-aspect must be positive and finite")
    if args.plan and args.dense_font:
        parser.error("--plan uses current cell metrics; pass the post-adjustment --cells to preview a dense layout")
    if not args.plan and not sys.stdout.isatty():
        parser.error("playback requires a terminal; use --plan for noninteractive output")
    if args.dense_font and (sys.platform != "darwin" or os.environ.get("TERM_PROGRAM") != "Apple_Terminal"):
        parser.error("--dense-font requires an Apple Terminal tab")
    path = args.video.resolve()
    try:
        video = probe(path)
        original_box = args.cells or terminal_size()
        metrics = cell_pixels()
        aspect = args.cell_aspect or (metrics[0] / metrics[1] if metrics else 0.5)
        if args.plan:
            print(json.dumps(plan(path, video, original_box, aspect, args.precision), indent=2))
            return 0
        original_box = tuple(min(a, b) for a, b in zip(original_box, terminal_size()))
        context = smaller_cells(original_box) if args.dense_font else nullcontext(original_box)
        with context as box:
            metrics = cell_pixels()
            aspect = args.cell_aspect or (metrics[0] / metrics[1] if metrics else aspect)
            try:
                sys.stdout.write("\x1b[?1049h\x1b[?25l")
                sys.stdout.flush()
                play(path, video, box, aspect, args.precision)
            finally:
                sys.stdout.write("\x1b[0m\x1b[?25h\x1b[?1049l")
                sys.stdout.flush()
    except KeyboardInterrupt:
        return 0
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f"Cannot process video: {error}", file=sys.stderr)
        return 1
    return 0


def stop_playback(signum: int, frame: FrameType | None) -> None:
    raise SystemExit(128 + signum)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, stop_playback)
    if hasattr(signal, "SIGHUP"):
        signal.signal(signal.SIGHUP, stop_playback)
    sys.exit(main())
