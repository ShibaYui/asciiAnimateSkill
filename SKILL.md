---
name: ascii-animate
description: 將本地影片或 YouTube 影片轉為終端機動畫。可依與原片的視覺相似度自動選擇取樣精度，或手動指定精度，在 Apple Terminal 播放彩色字元動畫，也可匯出黑底白字的 ASCII 影繪幀檔。
---

# ASCII Animate

使用者要求「跟原片一樣」、「精細度」或指定畫面大小時，優先用彩色播放器。它以原片完整構圖、色彩和播放時間為目標。要求純 ASCII、黑白剪影或文字幀檔時，使用下方的影繪流程。範例指令在 skill 目錄執行，影片可使用絕對路徑。

## 彩色播放與取樣

需要 Python 3.10+、`ffmpeg` 和 `ffprobe`。使用可取得的高品質原片。本地影片直接讀取；YouTube 來源可用 `yt-dlp -f 'bv*/b' URL` 下載影片，將實際下載檔交給播放器。

```bash
python3 scripts/play_video.py video.mp4
python3 scripts/play_video.py video.mp4 --cells 36x18 --precision auto --plan
python3 scripts/play_video.py video.mp4 --cells 36x18 --precision 8x
```

- **播放大小**由 `--cells 欄x列` 指定外框，預設使用可用終端機空間。依原片顯示比例等比放入框內，保留完整構圖。計算時讀取來源尺寸、非方形像素比例（SAR）與直角旋轉資訊。字格寬高比優先採用終端機回報值，無資料時以 0.5 估算，可用 `--cell-aspect` 覆寫。
- **取樣精度**由 `--precision` 指定。`1x` 以輸出字格的四分格總數為取樣點預算，`4x`、`8x` 等正數調整每幀總取樣點數。手動模式會略過評分，依來源比例取整，單軸最高到原片像素數。`native` 直接使用來源解析度。調整精度時維持同一個播放外框。
- **自動判斷**預設為 `auto`。在片首、中段及後段取可解碼的同一批影格；無時長資訊時使用片首。將各候選精度按實際播放器的 24-bit RGB 前景、背景與四分格字元重建，再與等比縮到同一輸出網格的原片參照比較。取 RGB 均方根誤差（RMSE）最低者，同分選較少取樣點。候選範圍隨原片解析度和顯示格數調整，最高包含 `native`。
- **檢查結果**用 `--plan` 查看來源尺寸、輸出格數、中間取樣尺寸與各候選誤差。交付前以實際觀看尺寸檢查主體輪廓、重要色彩、小字或臉部及運動節奏。色差分數是字元重建的近似指標，字型與終端機更新速度也會影響觀看效果。

### Apple Terminal 的固定視覺大小

已確認有效的方式是用較小字級增加同一塊螢幕區域內的字格，再用 24-bit 實心四分格呈現色彩。若使用者要固定視覺大小且接受暫時縮字，可執行：

```bash
python3 scripts/play_video.py video.mp4 --cells 12x6 --dense-font --precision auto
```

此處 `12x6` 是縮字前的外框。播放器依目前 TTY 找到對應分頁，先量字格、暫時縮小字級，換算新格數後才選取樣精度。未回報像素時用字級比例估算；退出時還原分頁字級。這個方形影片的外框只是用例，橫式、直式、低解析度與高解析度來源都要依各自的顯示比例及實際輸出重新評估。若要的是固定字元數，直接使用 `--cells` 即可。

## 純 ASCII 影繪幀檔

```bash
python3 scripts/download_video.py "https://www.youtube.com/watch?v=VIDEO_ID" assets/video.mp4
python3 scripts/convert_frames.py assets/video.mp4 frames.txt 100 44
python3 scripts/play_frames.py frames.txt 30
```

- `download_video.py` 也接受本地影片路徑；URL 模式用 `yt-dlp` 取低解析度版本以節省空間。
- `convert_frames.py` 以亮度梯度 ` .:-=+*#%@` 產生文字幀檔，預設 100×44。可手動指定寬、高；為保持比例，依影片顯示比例乘以字格高寬比計算欄列比。幀檔前三行為幀數、寬、高，每幀接著寫入對應行數。
- `play_frames.py` 使用黑底白字、循環播放，`Ctrl+C` 結束。第二個參數為整數 fps，預設 30。需依原片時間戳呈現節奏時使用彩色播放器。文字播放器整檔載入記憶體；終端機高度需預留一行顯示進度。
