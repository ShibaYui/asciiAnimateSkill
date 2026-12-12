---
name: ascii-animate
description: 將影片（YouTube 或本地檔）轉成可播放的 ASCII art 終端機動畫。流程：下載原版影片 → 逐幀取樣轉 ASCII 亮度圖 → 黑底白剪影播放器。當使用者要求把某個影片/動畫做成 ASCII 動畫、影繪風格動畫、或終端機動畫時使用。
---

# ASCII Animate Skill

把影片轉成 ASCII art 終端機動畫的三步驟流程。

## 前置需求

- `ffmpeg`（逐幀取樣與灰階轉換）
- `yt-dlp`（僅下載 YouTube 時需要；本地檔可跳過）
- Python 3（無第三方套件依賴）

檢查方式：

```bash
which ffmpeg yt-dlp python3
```

## 流程

### 步驟 1: 下載原版影片

```bash
python3 scripts/download_video.py <YouTube_URL|本地影片檔> assets/video.mp4
```

- URL 會用 `yt-dlp` 下載（取最低解析度 mp4 減小體積）
- 本地檔直接複製
- 建議解析度 480p 以下即可，ASCII 動畫不需要高解析

### 步驟 2: 逐幀取樣 → ASCII 亮度圖

```bash
python3 scripts/convert_frames.py assets/video.mp4 frames.txt [寬] [高]
```

- 預設 100x44；寬高影響檔案大小與細節（每幀約 W×H 字元）
- 原理：`ffmpeg scale=W:H` → `rawvideo gray` → 每 byte(0-255) 映射到亮度梯度 `' .:-=+*#%@'`（`RAMP[b // 26]`）
- 輸出格式：前三行標頭（幀數/寬/高），之後每幀 H 行 × W 字元

### 步驟 3: 播放

```bash
python3 scripts/play_frames.py frames.txt [fps]
```

- 預設 30fps，與原影片幀率一致
- 配色：黑底（`ESC[40m`）+ 亮白剪影（`ESC[97m`），空格畫黑底
- 自動 Loop，`Ctrl+C` 結束，底部顯示時間與進度

## 完整一鍵流程

```bash
python3 scripts/download_video.py "https://www.youtube.com/watch?v=VIDEO_ID" assets/video.mp4
python3 scripts/convert_frames.py assets/video.mp4 frames.txt 100 44
python3 scripts/play_frames.py frames.txt 30
```

## 調整要點

| 需求 | 做法 |
|---|---|
| 更高細節 | 加大 W/H（如 160x70），檔案線性變大 |
| 白底黑剪影 | 把 `play_frames.py` 的 `ANSI_BLACK_BG` 改 `'\x1b[47m'`、`ANSI_WHITE` 改 `'\x1b[30m'` |
| 不同亮度梯度 | 改 `convert_frames.py` 的 `RAMP` 字串（暗→亮） |
| 播放速度 | `play_frames.py` 第二個參數 fps |

## 已知注意事項

- macOS zsh 無 `timeout` 指令；測試播放請用背景任務或手動 `Ctrl+C`
- 幀檔很大（100x44 × 6572 幀 ≈ 29MB），屬正常
- 播放器每次啟動會整檔載入幀檔，記憶體約數倍檔案大小
