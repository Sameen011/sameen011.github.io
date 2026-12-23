# FCSONG1 — 初音ミク「羅密歐與仙杜瑞拉」紅白機動畫

任天堂紅白機（FC / NES）**NROM（Mapper 0）**的小型動畫卡帶：一位初音 like 的女歌手在舞台上唱
doriko「ロミオとシンデレラ」的 **2A03 電子音粉絲編曲**，並以 **類似 Live2D 的分層作法**即時變換表情與對嘴。

硬體設定參考 [ORGFCSF001_Claude（斬魂）](https://github.com/yl01inve/ORGFCSF001_Claude)：**32KB PRG + 8KB CHR-ROM、
無 mapper、無擴充音源、無卡帶 RAM**。

![封面](docs/cover.png)
![畫面](docs/screenshot.png)

## 怎麼看 / 玩

**線上試玩：<https://yl01inve.github.io/fcsong1/demo/>**（GitHub Pages）

| 方式 | 作法 |
|---|---|
| 瀏覽器（最簡單） | 開上面的線上 demo，或下載 `docs/demo/` 整個資料夾離線開。單一頁面 |
| 本機伺服器 | `python3 -m http.server -d docs/demo 8000`，開 <http://127.0.0.1:8000/> |
| 模擬器 | 用支援 NROM 的模擬器開 `fcsong1.nes`（已測 jsnes） |

| 按鍵 | 作用 |
|---|---|
| START / Enter | 暫停 / 繼續（音樂也停） |
| A / K | 讓歌手下一個表情（笑、眨眼、星星眼、驚訝…） |

表情平時會**自動**隨歌曲段落變化：主歌普通眼、偶爾眨眼，副歌星星眼、單眼、笑眼；嘴巴每幾幀抽換五、六種嘴型做對嘴。

## 內容

- **歌手的立繪頭像來自 OpenVINO SDXL 生成的插畫**：先用本機的 Stable Diffusion XL 畫出一張正面、
  大眼的初音 like 少女，再由 `tools/img2nes.py`（OKLab 調色盤擬合 + 圖塊預算）以**平塗（不抖動）**
  的方式縮成紅白機的 128×128 立繪，貼進背景 nametable。立繪畫在背景（不受每掃描線 8 精靈限制）。
  純黑背景讓立繪自然融入畫面，不需硬邊方框。
- **類似 Live2D 的分層作法**：插畫本身（含漂亮的眼睛）維持原樣；**嘴巴**與**閉眼系表情**另外用
  sprite 疊上去。普通表情直接顯示插畫的眼睛，眨眼／笑眼／單眼時才蓋上膚色眼皮 sprite，所以平常
  看得到插畫的眼睛、變表情時又乾淨。
  - 眼睛表情 6 種：正常（插畫眼）、笑（^ ^）、單眼、眨眼、星星眼、驚訝。
  - 嘴巴 6 種：閉嘴微笑、小 o、中 o、大 a、i、圓 o；由主旋律的發聲狀態驅動。
- **歌曲**：`tools/song.py` 以音名譜寫主旋律 / 襯腔 / 三角波貝斯 / 雜訊鼓，輸出四條 byte stream；
  `src/sound.s` 是播放器（顫音、合唱失諧、鼓）。
- **畫面**：跑馬燈標題與會換行的歌詞畫在上下色帶。
- **飄浮音符**：6 顆 sprite 音譜與愛心由下往上飄，循環再利用。

## 建置

開發環境：Python 3（`pip install -r requirements.txt`）、[cc65](https://github.com/cc65/cc65)（`ca65`/`ld65`）、Node.js（jsnes 測試用）。OpenVINO 繪圖需一個含 `openvino`+`torch`+`diffusers` 的 venv（本機為 `_fcwork/sd`）。

```bash
make            # 產生 fcsong1.nes 並複製到 docs/demo/
make test       # node tools/test.js：檔頭、精靈分層、表情變化、音訊
```

立繪插畫用**目錄下的 OpenVINO SDXL**（`_fcwork/ovm` 的 `step_int8` + `vae_decoder`）繪製；文字編碼器（CLIP-L + OpenCLIP-bigG）走 PyTorch。輸出固定 896×1152：

```bash
P="upper body portrait, 1girl, solo, hatsune miku, very long teal twintails, large aqua eyes, \
calm smile, front view, head centered, plain solid dark background, flat cel shading, retro 1990s anime style"
python3 tools/ov_draw.py "$P" art/bust_5.png 5 26 5.5 896x1152
```

`tools/art.py` 會自動挑 `art/bust_5.png`（其次 `bust_8.png`、`face_21.png`、`portrait_7.png`）當立繪來源，
以模糊膚色補掉插畫自己的眼睛／嘴巴，再疊上 sprite 表情。（`make` 不需要 OpenVINO；沒有模型時用已附的 `art/*.png` 即可。）

## 目錄

```
fcsong1.nes       遊戲 ROM（NROM，PRG 32KB，CHR 8KB）
src/              6502 組語（main.s 場面 / sound.s 播放器 / nes.cfg）
tools/            art.py 圖、img2nes.py 插畫轉 NES、song.py 曲、ov_draw.py OpenVINO 圖、emu.js / test.js 測試
docs/demo/        網頁版模擬器（jsnes）
docs/             封面與截圖
```

## 已知限制

- 未在實機或燒錄卡測試，只用 jsnes 驗證。
- 每條掃描線 8 個 sprite 的上限：眼睛每眼 3 個圖塊（左右共 6 顆），嘴巴 2 顆；飄浮音符經過臉部時
  可能被優先權較高的臉部 sprite 排掉（音符偶爾閃爍，臉不會破）。
- 立繪是把 SDXL 插畫壓成 4 個背景調色盤、16×16 屬性的紅白機色塊，細節已大幅簡化。
- 對嘴是節奏式循環，非真實音素對嘴。
- 編曲為粉絲致敬，非官方原曲；版權屬原作者 doriko / 其發行方。

## 版權與授權

程式與原創美術以 [GPL-3.0](LICENSE) 授權，散布或修改須保留署名（見 [NOTICE](NOTICE)）。
原作「ロミオとシンデレラ」詞曲為 doriko，本作僅為非商業粉絲編曲。網頁模擬器核心
[jsnes](https://github.com/bfirsh/jsnes)（Apache-2.0，授權檔在 `docs/demo/`）。
