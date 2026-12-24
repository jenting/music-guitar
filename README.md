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
| `--position` | 左手食指大約在第幾格（1–15，從 capo 起算）。對選弦幫助最大；不確定時寧可填低一點 |
| `--tuning` | `standard`、`drop-d`、`dadgad`、`open-g`、`half-down` |
| `--bpm` | 固定速度，第一個音放在第 1 拍。有跟節拍器錄音時請用這個 |
| `--beats-per-bar` | 每小節拍數（以四分音符計） |
| `--grid` | 最短音符：`8` 或 `16` |
| `--sensitivity` | 音太多就調低，漏音就調高（0.1–0.9，預設 0.35） |
| `-o` | 輸出路徑，不含副檔名 |

同名的輸出檔會被覆寫；修改過的 `.gp5` 請另存新檔。

## 流程

解碼音訊 → basic-pitch 偵測音高 → 對齊節拍 → 動態規劃選指法 → 輸出

## 已知限制

- 低音的泛音常被誤認成高八度的音。
- 還在響的弦有時會被寫成又彈了一次。
- 不支援三連音、搥勾弦、滑音、推弦、泛音和拍弦的標記。
- 指法是推算的。沒有給 `--position` 時，高把位的獨奏多半會選錯弦。
- 自動偵測的速度可能是實際的一半或兩倍；彈性速度請分段處理。

## 測試

```sh
.venv/bin/pytest tests/test_unit.py        # 快
.venv/bin/pytest tests/test_e2e.py -rP     # 含模型，會印出準確度
```

測試用的是合成撥弦聲，只用來防止退步。

## 真實錄音的準確度

用 12 段沒拿來調參數的 [GuitarSet](https://zenodo.org/records/3371780)（CC BY 4.0）木吉他錄音測得：

| | 伴奏 | 獨奏 |
|---|---|---|
| 寫出的音有多少是對的 | 82% | 86% |
| 實際的音有多少被抓到 | 70% | 92% |
| 選對弦，沒給 `--position` | 68% | 33% |
| 選對弦，`--position` 準確 | 79% | 83% |
| 選對弦，`--position` 低 2 格 / 高 2 格 | 74% / 68% | 72% / 45% |

選弦是在音高和拍點都正確的前提下測的。basic-pitch 的訓練資料可能包含 GuitarSet，所以抓音的數字可能偏樂觀。
