# epub2ear 使用指南

[English](guide.md) · [简体中文](guide.zh-CN.md) · **繁體中文**

本指南介紹 [README](../README.zh-TW.md) 中沒有的詳細內容。安裝 epub2ear、轉換第一本書和連接手機，請先看 README。

## 目錄

- [手動安裝](#手動安裝)
- [選用部分](#選用部分)
- [命令列用法](#命令列用法)
- [設定](#設定)
- [Android 應用程式](#android-應用程式)
- [介面語言](#介面語言)
- [更多疑難排解](#更多疑難排解)

## 手動安裝

`install.ps1` 會自動完成這些步驟（見[安裝](../README.zh-TW.md#安裝電腦)）。如需手動安裝，請在專案資料夾中使用 Python 3.10、3.11 或 3.12 執行：

```powershell
py -3.10 -m venv .venv
.venv\Scripts\pip install torch==2.6.0+cu124 --index-url https://download.pytorch.org/whl/cu124   # 先安裝支援 CUDA 的 PyTorch
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\pip install -e .            # 安裝 epub2ear-server、epub2ear-normalize 和 epub2ear-convert 指令
```

模型會在第一次使用時下載到專案內的 `models/` 資料夾。設定 `HF_HOME` / `DOCTR_CACHE_DIR` 可以把它們放到其他位置。

## 選用部分

### 掃描版 PDF 的 OCR

```powershell
# 掃描版 PDF 的 OCR（docTR，保留 CUDA 版 PyTorch）
.venv\Scripts\pip install -r requirements-ocr.txt

# 中文掃描版 PDF 的 OCR（PaddleOCR，使用獨立的虛擬環境，約 4 GB）。
# 更簡單：在電腦端網頁的 ⚙ 設定 ▸ 中文 OCR ▸ 下載（也可在那裡刪除）。手動安裝：
python -m venv .venv-ocr-zh
.venv-ocr-zh\Scripts\pip install -r requirements-ocr-zh.txt
```

中文 OCR 在獨立的虛擬環境 `.venv-ocr-zh` 中執行 PaddleOCR，因為它的相依套件與主環境衝突；伺服器只在讀取中文掃描版時才啟動它。需要 NVIDIA 顯示卡（CUDA 12.6）才夠快：每頁約 1–3 秒，只用 CPU 時每頁約一分鐘。「設定」中的下載在找到 NVIDIA 驅動程式時安裝 GPU 版，否則安裝 CPU 版（`requirements-ocr-zh-cpu.txt`）。設定 `EPUB2EAR_OCR_ZH_PYTHON` 可以使用其他位置的 Python，此時「設定」不會更動那個安裝。

### 更好的中文語音

中文書不需額外安裝，使用 Kokoro 內建的 8 個華語語音即可朗讀。想要明顯更好的語音，請開啟網頁右上角的 **⚙ 設定**，找到 **更好的中文語音（Kokoro v1.1-zh）**，按 **安裝**（下載約 330 MB，也會多占用一些顯示記憶體）。之後中文語音清單會顯示它的 100 個語音。按 **移除** 可以再刪除。

### 更多 Kokoro 語音

Kokoro 有 28 個英語語音，語音清單一開始只提供其中 14 個。在 **⚙ 設定** ▸ **Kokoro 語音** 中勾選你想要的語音；勾選前可以按 ▶ 試聽。

### Piper

[Piper](https://github.com/OHF-Voice/piper1-gpl) 是第二個本機引擎，不需要 GPU，在 CPU 上合成一章的時間遠少於朗讀時長。把它裝進同一個 venv，然後重新啟動伺服器：

```powershell
.venv\Scripts\pip install -r requirements-piper.txt
```

接著開啟 **⚙ 設定**，在 **語音引擎** 中選擇 **Piper**（或用 `--tts piper` 啟動），下面會出現 **Piper 語音**。在那裡下載你想要的語音（約 30 個英語（美國、英國）和中文語音，每個 60–120 MB）。下載第一個語音之前，書可以清理，但不能轉換。你自己的 Piper 語音（`.onnx` 及其 `.onnx.json`）放進 `models/piper/` 也會依檔名列出。

Piper 是 **GPL-3.0** 軟體。本專案不附帶 Piper：由你自行安裝，只有選取 Piper 時應用程式才會載入它，所以本專案仍是 MIT 授權。每個語音另有自己的授權，顯示在語音旁邊，並附有模型卡連結；有些語音僅限非商業或研究用途。

### Azure AI 語音

**實驗性：尚未在真實服務上測試。** 想用微軟的雲端神經網路語音取代 Kokoro，請先在 Azure 入口網站建立語音資源，然後在啟動伺服器前設定它的金鑰和區域：

```powershell
$env:AZURE_SPEECH_KEY = "<你的金鑰>"
$env:AZURE_SPEECH_REGION = "eastasia"
epub2ear-server
```

接著在網頁右上角 **⚙ 設定** 的 **語音引擎** 中選擇 **Azure AI Speech**（或用 `--tts azure` 啟動）。提供英語（美國、英國）和中文（中國大陸、台灣）的神經網路語音。請注意：使用 Azure 時，**書的文字會傳送給微軟**，並按字元計費（免費額度每月約 50 萬字元，超過後約每百萬字元 15 美元，大約一本書）。已合成的句子會快取，所以取消後繼續轉換不會重複計費。

## 命令列用法

不啟動伺服器也可以清理和轉換：

```powershell
epub2ear-normalize path\to\book.epub                   # 產生 book.std.epub 和 book.std.report.txt
epub2ear-convert path\to\book.std.epub --voice af_heart   # 中文書：例如 --voice zf_xiaoxiao
epub2ear-convert path\to\book.std.epub --list-chapters # 列出編號的章節
epub2ear-convert path\to\book.std.epub --chapters 1    # 只轉換一章（也可以 2-4 或 1,3,5-6）
```

| 指令 | 主要參數 |
|---|---|
| `epub2ear-server` | `--port`（預設 8000）、`--host 127.0.0.1`（只允許本機連線）、`--max-upload-mb MB`（預設 1024）、`--open`（開啟網頁）、`--advertise ADDRESS`、`--new-token`、`--tts BACKEND` |
| `epub2ear-normalize` | `--out`、`--ocr auto\|always\|never`、`--ocr-lang en\|zh`（掃描語言）、`--ignore-language` |
| `epub2ear-convert` | `--voice`、`--speed`、`--chapters`、`--list-chapters`、`--out`、`--ignore-language`、`--tts BACKEND` |

每本轉換好的書是一個資料夾 `library/<book_id>/`，每章一個 AAC 音訊檔（`ch000.m4a`、`ch001.m4a`……），另有一個
`book.json` 清單。清單列出章節及其句子的 `start_ms` / `end_ms`，所以時間對齊不需要強制對齊（forced alignment）。

本專案原名 Ebook Audio。舊的指令名稱（`ebook-server`、`ebook-normalize`、`ebook-convert`）和環境變數
（`EBOOK_AUDIO_DATA`、`EBOOK_AUDIO_ADVERTISE`、`EBOOK_AUDIO_TTS`）仍然可用；新舊變數同時設定時，以新的為準。
更新程式碼後請重新執行一次 `install.ps1`（或 `pip install -e .`），才會裝上新指令。

**升級舊書庫：** 如果伺服器提示有書是舊格式，請在專案資料夾中執行 `.venv\Scripts\python -m desktop.tts.migrate_library`
查看會有哪些變更，然後加上 `--apply` 再執行一次。它會先把每個 `book.json` 備份到資料資料夾的 `backups/` 中，不會更動音訊。

## 設定

| 設定 | 用途 |
|---|---|
| `EPUB2EAR_DATA=<資料夾>` | 把 `library/`、`cache/`、`drafts/` 和配對權杖放在專案資料夾之外 |
| `EPUB2EAR_ADVERTISE=<位址>` / `--advertise` | 配對 QR 碼預設顯示的位址 |
| `EPUB2EAR_TTS=<引擎>` / `--tts` | 語音引擎：`kokoro`（Kokoro-82M，本機）、`piper`（Piper，本機，需另行安裝）或 `azure`（Azure AI 語音，雲端）。未設定時，使用網頁「語音引擎」中選擇的引擎 |
| `AZURE_SPEECH_KEY`、`AZURE_SPEECH_REGION` | 你的 Azure AI 語音資源的金鑰和區域（例如 `eastasia`）。只有 `azure` 引擎需要 |
| `HF_HOME`、`DOCTR_CACHE_DIR` | 語音和 OCR 模型的存放位置 |
| `EPUB2EAR_OCR_ZH_PYTHON=<python.exe>` | 中文 OCR 虛擬環境的 Python（不在專案內的 `.venv-ocr-zh` 時設定） |
| `epub2ear-server --new-token` | 產生新的配對權杖，所有手機都會解除配對 |

## Android 應用程式

下載和安裝應用程式，請見[取得 APK](../README.zh-TW.md#取得-apk)。

### 透過 USB 安裝

除了把 APK 複製到手機上，也可以用 adb 安裝。開啟*開發人員選項*（設定 → 關於手機 → 連續輕觸 **版本號碼** 7 次），開啟 **USB 偵錯**，接上傳輸線，然後執行下面的指令，把路徑換成你下載的 APK：

```powershell
adb install -r path\to\epub2ear.apk
```

<details>
<summary>各品牌透過 USB 安裝的注意事項</summary>

| 品牌 | 說明 |
|---|---|
| 小米 / Redmi / POCO（HyperOS、MIUI） | 開發人員選項：在*我的裝置* / *所有規格*中連續輕觸 **OS 版本**（MIUI 為 **MIUI 版本**）7 次。還要開啟 **透過 USB 安裝**（需要小米帳號），並在 10 秒內輕觸手機上的 **安裝** 提示 |
| OPPO / OnePlus / realme（ColorOS） | 如果安裝被阻擋，在開發人員選項中關閉 **權限監控** |
| vivo / iQOO（OriginOS） | 在開發人員選項中開啟 **USB 安裝** |
| 華為 / 榮耀 | 如果電腦偵測不到手機，開啟 **「僅充電」模式下允許 ADB 偵錯** |

</details>

### 使用

- **書庫：** 電腦上的書可以串流播放或下載，下載的書可離線播放。
- **轉換：** 網頁能做的事這裡都能做。新增書籍（`.epub`、`.azw3`、`.mobi`、`.pdf`、`.txt`，或已清理的 `.std.epub`），審閱清理報告和章節，
  選擇語音、速度和章節，轉換，查看進度，取消或捨棄。也可以在檔案管理員、通訊軟體或瀏覽器中用 **開啟方式** 或 **分享** 把書傳送到本應用程式。
- **轉換通知：** 應用程式會在通知中顯示轉換進度，並在轉換完成或失敗時提醒你。輕觸「轉換完成」通知上的**下載**，只會下載這次轉換的章節
  （如果轉換的是整本書，或電腦上的版本較舊，則會下載手機上缺少或有更新的所有章節）。應用程式會追蹤在應用程式中開始的轉換，
  以及開啟**轉換**畫面時看到的其他轉換。請允許本應用程式傳送通知。手機可能會延遲通知或下載，或停止檢查，例如為了省電（見下文），
  重新開啟應用程式後可能會繼續。如果轉換過程中電腦上的伺服器重新啟動，則不會有通知。
- **播放器：** 顯示本章文字並標示目前的句子，輕觸句子即可從那裡播放。提供上一句 / 下一句按鈕、文字大小、封面檢視，
  以及**睡眠定時**（15–60 分鐘、任意分鐘數或播完本章，最後 10 秒漸弱）。顯示文字時螢幕保持開啟。

### 背景播放

Android 系統，尤其是許多廠商的客製化系統，會為了省電停止背景應用程式。如果關閉螢幕後播放停止，請把本應用程式從電池最佳化中排除。
應用程式的**設定**畫面會依手機品牌顯示對應步驟，並提供按鈕開啟本應用程式的系統設定。

| 品牌 | 需要修改的設定 |
|---|---|
| 小米 / Redmi / POCO（HyperOS、MIUI） | 省電策略 → **無限制**；開啟 **自動啟動**；在最近使用的應用程式中鎖定 |
| 華為 / 榮耀（HarmonyOS、EMUI、MagicOS） | 應用程式啟動管理 → 關閉*自動管理*，允許背景活動 |
| 三星（One UI） | 電池 → **不受限制**；不要把應用程式加入*休眠中的應用程式* / *深度休眠中的應用程式* |
| OPPO / OnePlus / realme | 耗電管理 → 允許背景活動與自動啟動 |
| vivo / iQOO | 背景耗電管理 → **允許**；開啟自動啟動 |
| Pixel 及原生 Android | 電池 → **不受限制** |

其他裝置可參考 [dontkillmyapp.com](https://dontkillmyapp.com/)。

## 介面語言

| | English | 简体中文 | 繁體中文 |
|---|:---:|:---:|:---:|
| Android 應用程式 | ✓ | ✓ | ✓ |
| 網頁 | ✓ | ✓ | ✓ |
| README 和本指南 | ✓ | ✓ | ✓ |
| 朗讀（語音） | ✓ | ✓（華語） | ✓（華語） |

- **Android：** 應用程式跟隨手機的系統語言。想換成其他語言，請在應用程式內開啟 **設定 → 語言**。小米等隱藏了系統「應用程式語言」頁面的手機也可以使用。此功能已在 Android 14 上測試；Android 8–12 尚未測試，在這些版本上下載通知可能仍顯示手機的系統語言。
- **網頁：** 跟隨瀏覽器語言，也可以用頂端的語言下拉選單（English / 简体中文 / 繁體中文）切換，瀏覽器會記住你的選擇。
- **書籍：** 支援英文和中文，從內文辨識。繁體中文書以華語朗讀，螢幕上的文字仍是繁體。如果所選語音不會說這本書的語言，會換成該語言的預設語音。
- **語音名稱：** 網頁和 App 以各自的介面語言描述每個語音，例如「Nicole · 美式英語女聲，低沉，舒緩（af_nicole）」。「低沉/明亮」和「舒緩/輕快」是測量每個語音的音高和語速得出，與同一模型、同一語言、同一性別的其他語音相比；居中的語音不加描述。
- 來自電腦的訊息（錯誤詳情、清理報告項目）目前仍是英文。

## 更多疑難排解

連線、播放和速度方面的問題，請見 README 的[疑難排解](../README.zh-TW.md#疑難排解)。

| 問題 | 解決方法 |
|---|---|
| 轉換過程中電腦進入睡眠 | 在 Windows 上，伺服器在清理或轉換時會讓電腦保持喚醒，最後一次轉換結束後還會再保持 30 分鐘，方便手機下載（螢幕仍可關閉）。下載時間更長也不會延長這段時間。請接上電源，因為使用電池時 Windows 仍可能讓電腦睡眠。闔上上蓋或選擇「睡眠」也可能中斷工作；命令列工具不會讓電腦保持喚醒 |
| 書被判定為「不是英文或中文」 | 目前只有英文和中文語音。如果書確實是其中一種語言，可在命令列使用 `--ignore-language` |
| 顯示「The upload is too large」（上傳的檔案太大） | 啟動伺服器時提高上限，例如 `--max-upload-mb 2048` |
| AZW3 或 MOBI 書被拒絕 | 不支援有 DRM 保護的書、KFX 格式和 Print Replica（固定版面）的書 |
| 更新後 `epub2ear-normalize` 顯示「cannot import name 'main'」 | 重新執行 `install.ps1`（或 `.venv\Scripts\pip install -e .`） |
| 更新後顯示「No module named 'mobi'」 | 停止伺服器，重新執行 `install.ps1`（或 `.venv\Scripts\pip install -r requirements.txt`） |
| 掃描版 PDF 沒有文字 | 安裝 `requirements-ocr.txt`，並把 OCR 設為 **一律** |
| 中文掃描版被拒絕或出現亂碼 | 把掃描語言設為 **中文**，並安裝中文 OCR（⚙ 設定 ▸ 中文 OCR ▸ 下載） |
