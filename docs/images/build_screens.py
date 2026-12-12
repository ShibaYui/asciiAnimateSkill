#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
依據 scripts/*.py 的實際輸出格式與版面重繪 README「畫面」示意圖。
用法: python3 docs/images/build_screens.py
輸出:
  - docs/images/workflow.png  三步驟終端機指令與輸出訊息示意圖
  - docs/images/player.png    黑底亮白字元剪影播放畫面與底部進度列示意圖
"""
import html
import math
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import convert_frames  # noqa: E402
import play_frames  # noqa: E402

CHROME_CANDIDATES = [
    os.environ.get("CHROME", ""),
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "google-chrome",
    "google-chrome-stable",
    "chromium",
    "chromium-browser",
]


def find_chrome() -> str:
    for candidate in CHROME_CANDIDATES:
        if not candidate:
            continue
        if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
        found = shutil.which(candidate)
        if found:
            return found
    raise SystemExit("找不到可用的 Chrome / Chromium，請設定環境變數 CHROME 指向瀏覽器執行檔")


def synth_silhouette_frame(w: int = 100, h: int = 44) -> list[str]:
    """用灰階幾何剪影經 convert_frames.RAMP 映射出 100x44 的影繪風格影格。"""
    ramp = convert_frames.RAMP
    rows: list[str] = []
    # 座標正規化為 x in [-1.15, 1.15], y in [-1.0, 1.0]（考量終端機字元高寬比約 2:1）
    for py in range(h):
        ny = (py / (h - 1)) * 2.0 - 1.0
        chars: list[str] = []
        for px in range(w):
            nx = ((px / (w - 1)) * 2.0 - 1.0) * 1.18
            val = 0.0

            # 右上方新月剪影
            d_outer = math.hypot(nx - 0.68, ny + 0.54)
            d_inner = math.hypot(nx - 0.58, ny + 0.58)
            if d_outer < 0.25 and d_inner > 0.21:
                edge = min(0.25 - d_outer, d_inner - 0.21) / 0.04
                val = max(val, min(1.0, 0.55 + 0.45 * edge))

            # 遠景緩坡地面剪影
            hill = 0.72 + 0.10 * math.sin(nx * 2.4 + 0.6)
            if ny > hill:
                depth = min(1.0, (ny - hill) / 0.14)
                val = max(val, 0.35 + 0.50 * depth)

            # 左側人物剪影（帽沿、頭部、披肩裙擺、伸手托起蘋果）
            head = math.hypot((nx + 0.22) * 1.05, (ny + 0.28) * 0.95)
            brim = ((nx + 0.23) / 0.25) ** 2 + ((ny + 0.37) / 0.065) ** 2
            torso = ((nx + 0.23) / 0.14) ** 2 + ((ny - 0.03) / 0.24) ** 2
            # 裙擺梯形
            skirt_in = (0.12 <= ny <= 0.64) and (
                abs(nx + 0.23 - 0.03 * math.sin(ny * 8)) <= 0.11 + (ny - 0.12) * 0.52
            )
            # 向右伸出的手臂
            arm_t = (nx + 0.14) / 0.32
            arm_y = -0.06 - 0.12 * max(0.0, min(1.0, arm_t))
            arm_in = (0.0 <= arm_t <= 1.0) and (abs(ny - arm_y) <= 0.042)
            # 雙腿
            leg1 = (0.60 <= ny <= 0.80) and (abs(nx + 0.30) <= 0.036)
            leg2 = (0.60 <= ny <= 0.80) and (abs(nx + 0.15) <= 0.036)

            if head < 0.135 or brim < 1.0 or torso < 1.0 or skirt_in or arm_in or leg1 or leg2:
                val = max(val, 0.95)
            elif head < 0.165 or brim < 1.32 or torso < 1.22:
                val = max(val, 0.48)

            # 手掌上方懸浮的蘋果剪影（帶高光層次展示 RAMP 灰階梯度）
            ax, ay = nx - 0.24, ny + 0.26
            apple_r = math.hypot(ax * 0.95, (ay - 0.03 * abs(ax) * 6) * 1.05)
            if apple_r < 0.115:
                shade = 0.62 + 0.38 * (1.0 - apple_r / 0.115)
                val = max(val, shade)
            elif apple_r < 0.14:
                val = max(val, 0.28)
            # 蘋果梗與葉片
            if (-0.015 <= ax <= 0.015) and (-0.17 <= ay <= -0.10):
                val = max(val, 0.80)
            if ((ax - 0.048) / 0.05) ** 2 + ((ay + 0.145) / 0.025) ** 2 < 1.0:
                val = max(val, 0.72)

            # 飄散的光點／花瓣（展示 .:-=+* 細節字元）
            for sx, sy, sr, sv in [
                (-0.78, -0.48, 0.038, 0.60),
                (-0.56, -0.12, 0.032, 0.45),
                (0.08, -0.58, 0.034, 0.52),
                (0.42, 0.06, 0.042, 0.65),
                (0.76, 0.22, 0.035, 0.48),
                (0.26, 0.38, 0.030, 0.42),
            ]:
                if math.hypot(nx - sx, ny - sy) < sr:
                    val = max(val, sv)

            b = max(0, min(255, int(round(val * 255))))
            chars.append(ramp[b // 26])
        rows.append("".join(chars))
    return rows


TERMINAL_CSS = """
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body {
  background: #0d1117;
  font-family: "SF Mono", "Menlo", "Monaco", "Consolas", "Liberation Mono",
               "PingFang TC", "Noto Sans Mono CJK TC", monospace;
  -webkit-font-smoothing: antialiased;
}
.stage {
  padding: 18px;
  display: inline-block;
}
.window {
  background: #0b0e14;
  border: 1px solid #2b313c;
  border-radius: 10px;
  overflow: hidden;
  box-shadow: 0 10px 28px rgba(0, 0, 0, 0.55);
}
.titlebar {
  height: 32px;
  background: #171b24;
  border-bottom: 1px solid #262c36;
  display: flex;
  align-items: center;
  padding: 0 14px;
  position: relative;
}
.dots { display: flex; gap: 7px; }
.dot { width: 11px; height: 11px; border-radius: 50%; }
.dot.r { background: #ff5f56; }
.dot.y { background: #ffbd2e; }
.dot.g { background: #27c93f; }
.title {
  position: absolute;
  left: 0; right: 0;
  text-align: center;
  color: #8b949e;
  font-size: 12px;
  letter-spacing: 0.2px;
}
"""


def build_workflow_html() -> str:
    return f"""<!doctype html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8">
<style>
{TERMINAL_CSS}
.body {{
  padding: 16px 20px 18px;
  color: #d8dee9;
  font-size: 13px;
  line-height: 1.58;
  width: 784px;
}}
.line {{ white-space: pre; }}
.p {{ color: #7ee787; }}
.d {{ color: #79c0ff; }}
.c {{ color: #f0f6fc; }}
.m {{ color: #8b949e; }}
.o {{ color: #c9d1d9; }}
.ok {{ color: #a5d6ff; }}
</style>
</head>
<body>
<div class="stage">
  <div class="window">
    <div class="titlebar">
      <div class="dots"><span class="dot r"></span><span class="dot y"></span><span class="dot g"></span></div>
      <div class="title">you@mac: /Users/you/ascii-animate — zsh</div>
    </div>
    <div class="body">
      <div class="line"><span class="m"># 1. 下載影片（或複製本地影片至 assets/video.mp4）</span></div>
      <div class="line"><span class="p">you@mac</span>:<span class="d">~/ascii-animate</span>$ <span class="c">python3 scripts/download_video.py ./sample.mp4 assets/video.mp4</span></div>
      <div class="line"><span class="ok">本地檔複製: ./sample.mp4 -&gt; assets/video.mp4</span></div>
      <div class="line"> </div>
      <div class="line"><span class="m"># 2. 逐格取樣並轉成 100x44 ASCII 亮度文字檔</span></div>
      <div class="line"><span class="p">you@mac</span>:<span class="d">~/ascii-animate</span>$ <span class="c">python3 scripts/convert_frames.py assets/video.mp4 frames.txt</span></div>
      <div class="line"><span class="ok">完成: 6572 幀 -&gt; frames.txt (100x44)</span></div>
      <div class="line"> </div>
      <div class="line"><span class="m"># 3. 啟動黑底白剪影循環播放器（預設 30fps，按 Ctrl+C 結束）</span></div>
      <div class="line"><span class="p">you@mac</span>:<span class="d">~/ascii-animate</span>$ <span class="c">python3 scripts/play_frames.py frames.txt</span></div>
      <div class="line"><span class="o">載入 6572 幀 (100x44), 30fps, 播放中... Ctrl+C 結束</span></div>
      <div class="line"><span class="m">^C</span></div>
      <div class="line"><span class="o">結束</span></div>
    </div>
  </div>
</div>
</body>
</html>
"""


def build_player_html() -> str:
    w, h = 100, 44
    fps = play_frames.FPS_DEFAULT
    total = 6572
    frame_idx = 1260  # 00:42 / 03:39  [19%]
    mm, ss = divmod(frame_idx // fps, 60)
    tmm, tss = divmod(total // fps, 60)
    # 與 play_frames.py 第 57 行完全一致的狀態列格式
    status_line = f" {mm:02d}:{ss:02d} / {tmm:02d}:{tss:02d}  [{frame_idx * 100 // total}%]"

    rows = synth_silhouette_frame(w, h)
    escaped_rows = "\n".join(html.escape(r) for r in rows)
    escaped_status = html.escape(status_line.ljust(w))

    return f"""<!doctype html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8">
<style>
{TERMINAL_CSS}
.screen {{
  background: #000000;
  padding: 10px 14px 12px;
}}
pre.canvas {{
  font-family: "SF Mono", "Menlo", "Monaco", "Consolas", "Liberation Mono", monospace;
  font-size: 10.5px;
  line-height: 11.5px;
  letter-spacing: 0;
  background: #000000;
  color: #ffffff;
  font-weight: 600;
  white-space: pre;
}}
pre.status {{
  font-family: "SF Mono", "Menlo", "Monaco", "Consolas", "Liberation Mono", monospace;
  font-size: 10.5px;
  line-height: 13px;
  background: #000000;
  color: #d8dee9;
  white-space: pre;
}}
</style>
</head>
<body>
<div class="stage">
  <div class="window">
    <div class="titlebar">
      <div class="dots"><span class="dot r"></span><span class="dot y"></span><span class="dot g"></span></div>
      <div class="title">python3 scripts/play_frames.py frames.txt — 100×45</div>
    </div>
    <div class="screen">
      <pre class="canvas">{escaped_rows}</pre>
      <pre class="status">{escaped_status}</pre>
    </div>
  </div>
</div>
</body>
</html>
"""


def render_png(chrome: str, html_text: str, out_png: Path, width: int, height: int) -> None:
    out_png.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="ascii_animate_screens_") as tmp:
        tmp_dir = Path(tmp)
        html_path = tmp_dir / "page.html"
        profile_dir = tmp_dir / "profile"
        html_path.write_text(html_text, encoding="utf-8")
        cmd = [
            chrome,
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--hide-scrollbars",
            f"--user-data-dir={profile_dir}",
            f"--window-size={width},{height}",
            "--force-device-scale-factor=2",
            f"--screenshot={out_png}",
            html_path.as_uri(),
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def main() -> None:
    chrome = find_chrome()
    targets = [
        ("workflow.png", build_workflow_html(), 822, 390),
        ("player.png", build_player_html(), 694, 628),
    ]
    for name, doc, w, h in targets:
        out = HERE / name
        render_png(chrome, doc, out, w, h)
        size_kb = out.stat().st_size / 1024
        print(f"產生 {out.relative_to(ROOT)} ({size_kb:.1f} KB)")


if __name__ == "__main__":
    main()
