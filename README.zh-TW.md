<p align="center">
  <img src="docs/hero.svg" alt="吉他錄音的波形，以及 guitartab 轉出的六線譜" width="100%">
</p>

<p align="center">
  <a href="README.md">English</a> · <b>繁體中文</b>
</p>

**把吉他獨奏錄音變成六線譜：PDF 可以直接列印，Guitar Pro 檔可以播放和修改。**
給它一個音訊或影片檔，它會找出每個音、選好彈哪一弦哪一格，再排成小節。

```sh
guitartab 我的錄音.mp4 --capo 2 --tap
```

## 為什麼用 guitartab

- 🎸 **專為吉他設計**：只選手真的按得到的指法，支援 capo 和五種調弦。
- 🥁 **自己打拍子**：邊播放邊在每小節第一拍按空白鍵，忽快忽慢的演奏也能排好小節線。
- 👂 **用聽的檢查**：`--check` 會在錄音上疊加節拍聲，不會看譜也聽得出小節線對不對。
- 🎼 **能印也能改**：輸出排好版的 PDF、含三連音和連結線的 `.gp5`，另附純文字 TAB。
- 🔒 **錄音不外流**：全程在你的電腦上執行，不用註冊，也不用上傳。
- 📏 **用真實吉他錄音測過**：下面的成績好壞都列出來。

## 快速開始

需要 Python 3.10 或 3.11，ffmpeg 已內含。

```sh
python3 -m venv guitartab-env
guitartab-env/bin/pip install git+https://github.com/jenting/music-guitar
guitartab-env/bin/guitartab 我的錄音.mp4
```

會在錄音旁邊產生 `.pdf`、`.gp5` 和 `.tab.txt`，同名的舊檔會被覆寫。

## 實際效果

〈Romance〉，取自 Alisa Gladyseva 演奏的[公有領域影片](https://commons.wikimedia.org/wiki/File:Alisa_Gladyseva-Romanza_Espa%C3%B1ola.ogv)。小節時間由 `--downbeat` 提供，音和指法完全沒有修過：

```
   [2]                 [3]
    1     2     3       1     2     3
e |-7-----5-----3-----|-3-----2-----0-----|
B |---0-----0-----0---|---0-----0-----0---|
G |-----0-----0-------|-----0-----0-----0-|
D |-------------------|-2-----------------|
A |-7-----------------|-------------------|
E |-0-----------------|-0-----------------|
```

旋律和小節線都與出版的樂譜一致。它並不完美：第 5 弦的 7 是泛音造成的，也漏了一個第 3 弦空弦。這就是一份好草稿的樣子。

## 三步驟得到更好的譜

1. **把你知道的告訴它**：`--capo`、`--tuning`，以及 `--position`（左手食指大約在第幾格）。
2. **打拍子，再聽一次**：
   ```sh
   guitartab 我的錄音.mp4 --tap --check
   ```
   高音的「叮」應該落在每小節第一拍。
3. **剩下的邊聽邊修**：用 Guitar Pro、MuseScore 或任何能開 `.gp5` 的軟體。

## 準確度

**抓音與選弦**：12 段沒拿來調參數的 [GuitarSet](https://zenodo.org/records/3371780) 錄音。

| | 伴奏 | 獨奏 |
|---|---|---|
| 寫出的音有多少是對的 | 82% | **86%** |
| 實際的音有多少被抓到 | 70% | **92%** |
| 選對弦，沒給 `--position` | 68% | 33% |
| 選對弦，`--position` 準確 | 79% | **83%** |

**小節線**：四首完整的古典吉他錄音，與出版樂譜比對。數字是抓對的音當中，在小節裡位置也正確的比例。

| | 全自動 | 每小節標一次 |
|---|---|---|
| Carcassi Op. 26 No. 3 | 8% | **90%** |
| Carcassi Op. 60 No. 1 | 89% | **93%** |
| Carcassi Op. 60 No. 6 | 11% | **89%** |
| Romance | 29% | **78%** |

<details>
<summary>測量方式</summary>

- 選弦是在音高和拍點都正確的前提下測的。獨奏時 `--position` 低估 2 格會降到 72%，高估 2 格會降到 45%，不確定時寧可填低。
- 負責抓音的 basic-pitch 可能用 GuitarSet 訓練過，所以抓音成績可能偏樂觀。
- 小節標記是把樂譜與錄音對齊後，再加上約 60 毫秒的隨機誤差來模擬，並不是真人按的。
- 樂譜來自 [Mutopia Project](https://www.mutopiaproject.org)，錄音來自 Wikimedia Commons。

</details>

## 參數

| 參數 | 用途 |
|---|---|
| `--start`、`--end` | 只轉其中一段，例如 `--start 0:10 --end 0:30` |
| `--capo` | capo 位置；譜上的格數從 capo 起算 |
| `--tuning` | `standard`、`drop-d`、`dadgad`、`open-g`、`half-down` |
| `--position` | 左手食指大約在第幾格（1–15），對選弦幫助最大 |
| `--tap` | 播放錄音，在每小節第一拍按空白鍵 |
| `--check` | 另外輸出 `.check.wav`，在錄音上疊加節拍聲 |
| `--downbeat` | 已知小節開始時間時直接填，例如 `0:06,0:14.5,0:23` |
| `--mark-every` | 每兩個標記之間有幾小節 |
| `--bpm` | 固定速度，適合跟節拍器錄的音 |
| `--beats-per-bar` | 每小節有幾個四分音符拍（2–7） |
| `--grid` | 最短音符：`8`、`12`（八分三連音）或 `16` |
| `--sensitivity` | 多餘的音太多就調低，漏音太多就調高（預設 0.35） |
| `-o` | 輸出路徑，不含副檔名 |

打拍子時：Backspace 取消上一下，`q` 提早結束，Ctrl-C 放棄。漏按一下會自動補上。藍牙延遲會讓標記偏掉，請用喇叭或有線耳機。

## 限制

- **只支援六弦吉他獨奏**，不支援樂團、人聲或其他樂器。工具不會擋下這類檔案，但轉出來沒有意義。
- 產出是**草稿**：有些泛音會被當成音，還在響的弦可能被寫兩次。
- 不會標記滑音、推弦、搥弦、泛音和拍弦。
- 每次只能用一種 `--grid`，三連音和十六分音符不能混用。
- PDF 只標出音何時開始，不標延長多久。在 Guitar Pro 裡改過譜後，請從那裡重新匯出 PDF。
- 影片只會用到聲音。
- 在 macOS 上測試過。`--tap` 需要 macOS 或 Linux 終端機，尚未支援 Windows。

請用在自己的演奏，或你有權使用的錄音。工具只讀本機檔案，不會下載影片。

## 開發

```sh
git clone https://github.com/jenting/music-guitar && cd music-guitar
python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'
.venv/bin/pytest
```

轉得特別糟的錄音，歡迎[開 issue](https://github.com/jenting/music-guitar/issues)，附上你用的指令和預期結果。

## 授權

[MIT](LICENSE)
