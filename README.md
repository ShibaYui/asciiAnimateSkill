# ASCII Animate

把 YouTube 或本地影片轉成黑底白字剪影的終端機 ASCII 動畫，給想在命令列直接播放影片剪影的人使用，省去手動拆影格與排版的麻煩。

本文件對應版本 `2026-12-13`（`SKILL.md` 與 `scripts/` 的最後修訂日）。完整流程與參數調整方式見 [SKILL.md](SKILL.md)。

## 白話版：這是什麼、怎麼用

把它想成一台「翻頁書放映機」：把影片每一格畫面依明暗換成鍵盤符號畫成一頁，再一頁頁快速翻給你看。它讀入一支本地影片或 YouTube 網址，產出一個純文字幀檔，最後在終端機（打指令的黑色視窗）裡連播成剪影動畫。

它做的幾件事：

1. **準備影片**：抓回 YouTube 最低畫質的 mp4，或複製電腦裡的影片檔。
2. **轉成字元畫**：把每格畫面縮小，越亮的位置換成越密的符號（` .:-=+*#%@`），存成文字檔。
3. **終端機放映**：黑底白字循環播放，底部顯示播放時間與進度百分比。

裝好並轉好檔以後（見下面的「安裝」與「快速上手」），每次播放只要打：

```bash
python3 scripts/play_frames.py frames.txt
```

終端機會開始循環播放動畫，按 `Ctrl+C` 停止。常用的其他指令：

```bash
python3 scripts/download_video.py ./sample.mp4 assets/video.mp4       # 準備本地影片（或換成 YouTube 網址）
python3 scripts/convert_frames.py assets/video.mp4 frames.txt 160 70  # 畫得更細（寬 160、高 70）
python3 scripts/play_frames.py frames.txt 24                          # 改以每秒 24 格播放
```

它不做的事：不播放聲音；不輸出彩色畫面、影片檔或 GIF；不會跟著視窗大小自動縮放，視窗太小畫面會折行錯位。要先有的東西：電腦已裝好 Python 3 與 `ffmpeg`（拆影片畫面用的工具），要抓 YouTube 影片再加裝 `yt-dlp`。

## 支援平台與下載

本專案為純文字與腳本目錄（`SKILL.md` 與三支 Python 腳本），不需編譯；請從 [GitHub repo](https://github.com/ShibaYui/asciiAnimateSkill) 以 `git clone` 下載，或在頁面點 **Code → Download ZIP** 解壓即可，各平台共用同一份檔案。

| 平台 | 取得方式 |
|------|------|
| Apple Silicon Mac、Intel Mac、Linux x86_64 | `asciiAnimateSkill`（`git clone` 或 GitHub ZIP） |
| Windows x64（建議於 WSL 或 Git Bash 執行） | `asciiAnimateSkill`（`git clone` 或 GitHub ZIP） |

執行期需有 `python3`（不需第三方套件）與 `ffmpeg` 在 `PATH` 上；輸入 YouTube 網址時另需 `yt-dlp`。Windows 原生環境沒有 `cp` 執行檔，複製本地影片會失敗，請改在 WSL 或 Git Bash 執行。

## 校驗

沒有預編譯二進位檔與 `SHA256SUMS`；下載或 `git clone` 後可確認檔案齊全且未被更動：

```bash
# macOS / Linux
ls SKILL.md scripts/download_video.py scripts/convert_frames.py scripts/play_frames.py
git status --short   # 若以 git clone 取得，無任何輸出代表檔案未遭更動
```

```powershell
# Windows：確認檔案齊全；執行腳本請改至 WSL 或 Git Bash
Get-ChildItem SKILL.md, scripts\download_video.py, scripts\convert_frames.py, scripts\play_frames.py
git status --short
```

## 安裝

本專案同時支援直接執行腳本，以及掛載為 AI Agent Skill（`name: ascii-animate`）：

| AI 工具 | 全域 Skill 目錄 | 單一專案 Skill 目錄 |
|---|---|---|
| Antigravity CLI（`agy`） | `~/.agents/skills/ascii-animate/` | `專案/.agents/skills/ascii-animate/` |
| Claude Code（`claude`） | `~/.claude/skills/ascii-animate/` | `專案/.claude/skills/ascii-animate/` |
| Codex CLI / Cursor | `~/.codex/skills/ascii-animate/`、`~/.cursor/skills/ascii-animate/` | — |

```bash
# 1. 下載專案並進入目錄
git clone https://github.com/ShibaYui/asciiAnimateSkill.git && cd asciiAnimateSkill

# 2. 導入 AI CLI（依使用的工具擇一或並用軟連結；直接手動跑腳本可略過此步）
mkdir -p ~/.agents/skills && ln -s "$(pwd)" ~/.agents/skills/ascii-animate     # agy
mkdir -p ~/.claude/skills && ln -s "$(pwd)" ~/.claude/skills/ascii-animate     # claude

# 3. 確認執行環境就緒（只用本地影片可略過 yt-dlp）
which python3 ffmpeg yt-dlp
```

導入後重開 `agy` 或 `claude`，就能直接用自然語言請 AI 幫你把影片轉成 ASCII 動畫，或在支援 slash command 的工具輸入 `/ascii-animate` 呼叫。

## 快速上手

```bash
# 1. 準備影片（可填 YouTube 網址或本地影片路徑）
python3 scripts/download_video.py "https://www.youtube.com/watch?v=<VIDEO_ID>" assets/video.mp4

# 2. 逐格轉成 ASCII 幀檔（預設寬 100、高 44）
python3 scripts/convert_frames.py assets/video.mp4 frames.txt

# 3. 清空畫面後開始循環播放（預設每秒 30 格，按 Ctrl+C 結束）
clear && python3 scripts/play_frames.py frames.txt
```

播放前請把終端機視窗拉到至少「寬 × (高 + 1)」個字元（預設 100 × 45）。播放器不會自動偵測原影片幀率：原影片不是每秒 30 格時，請把實際幀率當第二個參數傳給 `play_frames.py`。幀檔體積偏大屬正常（100x44、約 6500 格的影片約 29 MB）。

## 畫面

以下兩張為依腳本實際輸出訊息與播放版面重繪的示意圖，不是臨時截圖；若輸出訊息或版面有異動，請執行 `python3 docs/images/build_screens.py` 重新產生。

![依序執行下載複製、逐格轉檔與啟動播放三支腳本的終端機輸出畫面](docs/images/workflow.png)

![黑底亮白字元播放影繪剪影動畫與底部時間進度百分比的終端機畫面](docs/images/player.png)

## 設定檔

| 設定檔 | 路徑 | 用途 |
|------|------|------|
| （無） | — | 不讀取外部設定檔，參數皆由命令列傳入 |

亮度梯度符號（`RAMP`）定義在 [scripts/convert_frames.py](scripts/convert_frames.py)，黑底白字配色（`ANSI_BLACK_BG`、`ANSI_WHITE`）定義在 [scripts/play_frames.py](scripts/play_frames.py)，修改方式見 [SKILL.md](SKILL.md)。

## 結束碼

三支腳本共用以下結束碼：

| 代碼 | 意義 | 常見原因 |
|------|------|------|
| 0 | 正常結束 | 下載或轉檔完成；播放途中按 `Ctrl+C` |
| 1 | 參數不足或執行失敗 | 缺少必要參數（印出 `用法: ...`）；找不到 `ffmpeg`、`yt-dlp` 或 `cp`；下載、複製或讀取幀檔失敗 |
| 130 | 使用者中斷 | 下載或轉檔途中按 `Ctrl+C` |

> [!Important]
> **轉檔失敗仍會回傳 0**
>
> 影片路徑錯誤或 `ffmpeg` 無法解碼時，`convert_frames.py` 仍會印出 `完成: 0 幀` 並以代碼 0 結束。請檢查輸出訊息中的幀數是否大於 0；若拿 0 幀的檔案執行 `play_frames.py` 會以代碼 1 失敗。

## 版本紀錄

- `2026-12-13`：首版釋出；含 `SKILL.md` 與 `download_video.py`、`convert_frames.py`、`play_frames.py` 三支腳本。
- 查版本：腳本無 `-version` 旗標，以本文件開頭的對應版本日期為準。
- 變更紀錄：目前沒有 `CHANGELOG.md`，請見 [GitHub commits](https://github.com/ShibaYui/asciiAnimateSkill/commits/main)。

## 授權

本專案採 **MIT License** 授權，作者為 **Yu1**（詳見 [LICENSE](LICENSE)）。

## 回報問題

請至 [GitHub Issues](https://github.com/ShibaYui/asciiAnimateSkill/issues) 提交 Issue。回報時請附上版本（本文件開頭的對應版本日期或 `git rev-parse --short HEAD`）、作業系統與架構、`python3 --version` 與 `ffmpeg -version` 的輸出，以及完整錯誤訊息。
