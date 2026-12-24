# guitartab

> **This repo is for guitar music only.** 這個 repo 只處理吉他音樂。

把本機的吉他錄音或影片轉成 TAB **草稿**，輸出文字檔（`.tab.txt`）和 Guitar Pro 檔（`.gp5`）。

請用在自己的演奏，或你有權使用的素材。工具只讀本機檔案，不會下載影片。

## 範圍

- **處理**：六弦吉他的獨奏錄音，以及吉他專用的 TAB、調弦、capo 和指法。
- **不處理**：其他樂器（鋼琴、貝斯、烏克麗麗、鼓等）、人聲，以及樂團混音。

工具不會檢查輸入是不是吉他；放入其他聲音仍會產生 TAB，但結果沒有意義。

## 安裝

需要 Python 3.10 或 3.11。不必另外安裝 ffmpeg。

```sh
python3 -m venv .venv
.venv/bin/pip install -e '.[dev]'
```

## 使用

```sh
.venv/bin/guitartab 我的錄音.m4a
.venv/bin/guitartab 練習.mp4 --start 0:10 --end 0:30 --capo 2 --bpm 92
```

| 參數 | 用途 |
|---|---|
| `--start` / `--end` | 只處理一段 |
| `--capo` | capo 位置；TAB 的格數從 capo 起算 |
| `--tuning` | `standard`、`drop-d`、`dadgad`、`open-g`、`half-down` |
| `--bpm` | 固定速度，第一個音放在第 1 拍。有跟節拍器錄音時請用這個 |
| `--beats-per-bar` | 每小節拍數（以四分音符計） |
| `--grid` | 最短音符：`8` 或 `16` |
| `--sensitivity` | 音太多就調低，漏音就調高（0.1–0.9，預設 0.5） |
| `-o` | 輸出路徑，不含副檔名 |

同名的輸出檔會被覆寫；修改過的 `.gp5` 請另存新檔。

## 流程

解碼音訊 → basic-pitch 偵測音高 → 合併被切開的延音 → 對齊節拍 → 動態規劃選指法 → 輸出

## 已知限制

- 低音的泛音常被誤認成高八度的音。
- 同一個音快速重複時，可能被併成一個。
- 不支援三連音、搥勾弦、滑音、推弦、泛音和拍弦的標記。
- 指法是推算「最省力」的彈法，不一定是演奏者實際的把位。
- 自動偵測的速度可能是實際的一半或兩倍；彈性速度請分段處理。

## 測試

```sh
.venv/bin/pytest tests/test_unit.py        # 快
.venv/bin/pytest tests/test_e2e.py -rP     # 含模型，會印出準確度
```

準確度是用合成的撥弦聲測的，真實錄音通常會更低。
