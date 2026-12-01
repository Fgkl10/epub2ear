<div align="center">

# epub2ear（電子書聽書）

**在自己的電腦上把電子書轉換成有聲書，然後在任何 Android 手機上收聽，唸到哪一句就標示哪一句。**

[![CI](https://github.com/Fgkl10/epub2ear/actions/workflows/ci.yml/badge.svg)](https://github.com/Fgkl10/epub2ear/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
![Python 3.10–3.12](https://img.shields.io/badge/Python-3.10–3.12-3776AB)
![Android 8.0+](https://img.shields.io/badge/Android-8.0%2B-3DDC84)

[English](README.md) · [简体中文](README.zh-CN.md) · **繁體中文**

</div>

---

## 目錄

- [簡介](#簡介)
- [功能](#功能)
- [運作方式](#運作方式)
- [系統需求](#系統需求)
- [安裝（電腦）](#安裝電腦)
- [快速上手](#快速上手)
- [命令列用法](#命令列用法)
- [設定](#設定)
- [連接手機](#連接手機)
- [Android 應用程式](#android-應用程式)
- [介面語言](#介面語言)
- [疑難排解](#疑難排解)
- [專案結構](#專案結構)
- [開發](#開發)
- [發展藍圖](#發展藍圖)
- [授權條款](#授權條款)

## 簡介

epub2ear（電子書聽書）在**本機**把電子書轉換為有聲書。名稱裡雖然有 epub，但不只支援 EPUB：**EPUB、AZW3、MOBI、PDF 和 TXT 都能轉**（Kindle 書必須沒有 DRM 保護；掃描版 PDF 需安裝選用的 OCR）。它使用
[Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) 語音合成模型，不需要雲端服務，也不需要註冊帳號。另有兩個可選引擎：同樣在本機執行的
[Piper](https://github.com/OHF-Voice/piper1-gpl)，以及需要你自己金鑰的雲端服務 Azure AI 語音。每個句子各自合成，
所以應用程式知道每一句的準確起訖時間。Android 應用程式藉此**標示正在朗讀的句子**，輕觸任何句子即可跳到那裡。

電腦上執行一個小型伺服器來管理書庫，可以透過網頁或手機操作。手機透過 Wi-Fi（或 VPN）下載書籍，下載後即可離線播放。

## 功能

| | |
|---|---|
| **本機、私密的語音合成** | 在 NVIDIA 顯示卡上執行 Kokoro-82M（也可以用 CPU，但較慢）。書籍不會離開你自己的裝置。 |
| **清理書籍並審閱** | 自動移除頁首、頁尾、頁碼、註腳標記等雜項，並分割章節。轉換前可以先審閱結果。 |
| **掃描版 PDF** | 可選用的 OCR，用於只有圖片或文字層亂碼的 PDF：英文用 docTR，中文用 PaddleOCR（上傳時選擇掃描語言）。 |
| **逐句精確的跟讀** | 文字隨音訊逐句標示，手機和瀏覽器上都可以。 |
| **部分轉換** | 先轉換一章試聽語音，之後再加入更多章節；可以取消並從中斷處繼續。 |
| **Android 播放器** | 離線播放、背景與鎖定畫面控制、睡眠定時（依分鐘或播完本章）、播放速度、文字大小。 |
| **支援所有 Android 手機** | Android 8.0 以上，不需要 Google Play 服務。 |
| **中英文書籍** | 英文書由英文語音朗讀，中文書（簡體或繁體）由華語語音朗讀，語言從內文自動辨識。可選：約 100 個更好的華語語音（Kokoro v1.1-zh）。 |
| **中英文介面** | 應用程式和網頁都提供英文、簡體中文和繁體中文。 |
| **開放的 API** | 網頁的所有操作都透過有文件的 JSON API 完成（`/api/v1`，OpenAPI 請見 `/docs`）。 |

> **注意：** 其他語言的書會被拒絕。中文掃描版 PDF 需要安裝選用的中文 OCR（見[安裝](#安裝電腦)），而且只支援橫排文字，不支援直排。

## 運作方式

```mermaid
flowchart LR
  subgraph PC["Windows 電腦"]
    SRC["EPUB / AZW3 / MOBI / PDF / TXT"] --> CLEAN["清理與分章<br/>(desktop/core, desktop/ocr)"]
    CLEAN --> REVIEW["審閱<br/>(網頁或手機)"]
    REVIEW --> TTS["Kokoro 語音合成<br/>逐句產生<br/>(desktop/tts)"]
    TTS --> LIB[("library/<br/>chNNN.m4a + book.json")]
    LIB --> API["epub2ear-server<br/>FastAPI /api/v1"]
    API --> WEB["網頁"]
  end
  API -- "Wi-Fi 或 VPN<br/>(權杖保護)" --> APP["Android 應用程式<br/>下載 · 播放 · 跟讀"]
```

每本轉換好的書是一個資料夾 `library/<book_id>/`，每章一個 AAC 音訊檔（`ch000.m4a`、`ch001.m4a`……），另有一個
`book.json` 清單。清單列出章節及其句子的 `start_ms` / `end_ms`，所以時間對齊不需要強制對齊（forced alignment）。

## 系統需求

| 元件 | 需求 |
|---|---|
| 電腦作業系統 | Windows 10/11（開發與測試平台） |
| Python | 3.10、3.11 或 3.12 |
| ffmpeg | 已加入 `PATH` |
| 顯示卡 | 建議使用支援 CUDA 的 NVIDIA 顯示卡；CPU 也能用，但慢很多 |
| 磁碟 | 模型約 450 MB（Kokoro 約 313 MB，OCR 約 120 MB），可選的中文語音另需約 330 MB，另加有聲書本身 |
| 手機 | 任何 Android 8.0（API 26）以上的手機 |
| 編譯應用程式（選用；[發布頁面](https://github.com/Fgkl10/epub2ear/releases/latest)提供 APK） | JDK 21（例如 Android Studio 內建的 `jbr`）和 Android SDK |

## 安裝（電腦）

請先安裝 Python 和 ffmpeg（見[系統需求](#系統需求)），然後在 PowerShell 中執行：

```powershell
git clone https://github.com/Fgkl10/epub2ear.git
cd epub2ear
powershell -ExecutionPolicy Bypass -File install.ps1
```

`install.ps1` 會先檢查電腦，在做任何變更之前告訴你缺少什麼。接著把所有內容安裝到此資料夾的 `.venv` 中：PyTorch（有 NVIDIA 顯示卡時約 2.5 GB，否則安裝較小的 CPU 版），以及 `constraints.txt` 中固定版本的相依套件。`-CheckOnly` 只檢查不安裝，`-Cpu` 選擇 CPU 版。`-ExecutionPolicy Bypass` 只對這一次執行有效。

**更新：** 先安裝最新的應用程式（見[取得 APK](#取得-apk)）。然後停止伺服器，執行 `git pull`，再次執行同一條 `install.ps1` 指令。0.8.0 及更早的應用程式無法從目前的伺服器串流播放，也無法顯示電腦上的封面，但下載仍然可用。在更新的正式版本發布之前，請使用 Actions 中的 `master` 建置。如果瀏覽器中已開啟網頁，請重新整理。

不使用 `install.ps1`，手動安裝（Python 3.10、3.11 或 3.12）：

```powershell
py -3.10 -m venv .venv
.venv\Scripts\pip install torch==2.6.0+cu124 --index-url https://download.pytorch.org/whl/cu124   # 先安裝支援 CUDA 的 PyTorch
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\pip install -e .            # 安裝 epub2ear-server、epub2ear-normalize 和 epub2ear-convert 指令
```

選用部分：

```powershell
# 掃描版 PDF 的 OCR（docTR，保留 CUDA 版 PyTorch）
.venv\Scripts\pip install -r requirements-ocr.txt

# 中文掃描版 PDF 的 OCR（PaddleOCR，使用獨立的虛擬環境，約 4 GB）。
# 更簡單：在電腦端網頁的 ⚙ 設定 ▸ 中文 OCR ▸ 下載（也可在那裡刪除）。手動安裝：
python -m venv .venv-ocr-zh
.venv-ocr-zh\Scripts\pip install -r requirements-ocr-zh.txt
```

模型會在第一次使用時下載到專案內的 `models/` 資料夾。設定 `HF_HOME` / `DOCTR_CACHE_DIR` 可以把它們放到其他位置。

中文 OCR 在獨立的虛擬環境 `.venv-ocr-zh` 中執行 PaddleOCR，因為它的相依套件與主環境衝突；伺服器只在讀取中文掃描版時才啟動它。需要 NVIDIA 顯示卡（CUDA 12.6）才夠快：每頁約 1–3 秒，只用 CPU 時每頁約一分鐘。「設定」中的下載在找到 NVIDIA 驅動程式時安裝 GPU 版，否則安裝 CPU 版（`requirements-ocr-zh-cpu.txt`）。設定 `EPUB2EAR_OCR_ZH_PYTHON` 可以使用其他位置的 Python，此時「設定」不會更動那個安裝。

**更好的中文語音（可選）。** 中文書不需額外安裝，使用 Kokoro 內建的 8 個華語語音即可朗讀。想要明顯更好的語音，請開啟網頁右上角的 **⚙ 設定**，找到 **更好的中文語音（Kokoro v1.1-zh）**，按 **安裝**（下載約 330 MB，也會多占用一些顯示記憶體）。之後中文語音清單會顯示它的 100 個語音。按 **移除** 可以再刪除。

**更多 Kokoro 語音。** Kokoro 有 28 個英語語音，語音清單一開始只提供其中 14 個。在 **⚙ 設定** ▸ **Kokoro 語音** 中勾選你想要的語音；勾選前可以按 ▶ 試聽。

**Piper（可選，本機，CPU）。** [Piper](https://github.com/OHF-Voice/piper1-gpl) 是第二個本機引擎，不需要 GPU，在 CPU 上合成一章的時間遠少於朗讀時長。把它裝進同一個 venv，然後重新啟動伺服器：

```powershell
.venv\Scripts\pip install -r requirements-piper.txt
```

接著開啟 **⚙ 設定**，在 **語音引擎** 中選擇 **Piper**（或用 `--tts piper` 啟動），下面會出現 **Piper 語音**。在那裡下載你想要的語音（約 30 個英語（美國、英國）和中文語音，每個 60–120 MB）。下載第一個語音之前，書可以清理，但不能轉換。你自己的 Piper 語音（`.onnx` 及其 `.onnx.json`）放進 `models/piper/` 也會依檔名列出。

Piper 是 **GPL-3.0** 軟體。本專案不附帶 Piper：由你自行安裝，只有選取 Piper 時應用程式才會載入它，所以本專案仍是 MIT 授權。每個語音另有自己的授權，顯示在語音旁邊，並附有模型卡連結；有些語音僅限非商業或研究用途。

**Azure AI 語音（可選，雲端，實驗性：尚未在真實服務上測試）。** 想用微軟的神經網路語音取代 Kokoro，請先在 Azure 入口網站建立語音資源，然後在啟動伺服器前設定它的金鑰和區域：

```powershell
$env:AZURE_SPEECH_KEY = "<你的金鑰>"
$env:AZURE_SPEECH_REGION = "eastasia"
epub2ear-server
```

接著在網頁右上角 **⚙ 設定** 的 **語音引擎** 中選擇 **Azure AI Speech**（或用 `--tts azure` 啟動）。提供英語（美國、英國）和中文（中國大陸、台灣）的神經網路語音。請注意：使用 Azure 時，**書的文字會傳送給微軟**，並按字元計費（免費額度每月約 50 萬字元，超過後約每百萬字元 15 美元，大約一本書）。已合成的句子會快取，所以取消後繼續轉換不會重複計費。

## 快速上手

按兩下 **`start.bat`**，它會啟動伺服器並在瀏覽器中開啟 <http://localhost:8000>。使用期間請保持它的視窗開啟，在視窗中按 Ctrl+C 可停止伺服器。也可以在終端機中啟動，並加上需要的參數：

```powershell
.venv\Scripts\activate
epub2ear-server --open
```

然後依序使用各個分頁：

1. **清理**：上傳一本書。它會被清理並分割章節，完成後會移到「轉換」分頁。勾選「略過審閱」（並選好語音）則清理後立即轉換。
2. **轉換**：選擇語言和語音（▶ 可試聽）和速度，然後按已清理的書旁邊的 **轉換**。想先查看報告和各章文字或挑選章節，按 **審閱**。進度即時顯示，可以取消，之後再繼續。
3. **書庫**：在瀏覽器中播放並逐句標示，或在手機上開啟。


右上角的 **⚙ 設定** 裡有語音引擎、已儲存的語音樣本，以及可選的更好的中文語音。

> **提示：** 想試聽某個語音時，先只轉換一章。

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

伺服器執行時，API 文件在 <http://localhost:8000/docs>。完整的路由表請見
[`desktop/docs/api.md`](desktop/docs/api.md)。

## 連接手機

1. 啟動 `epub2ear-server`，在電腦上開啟 <http://localhost:8000>。
2. 在應用程式中掃描該頁面上的 QR 碼。QR 碼包含伺服器位址和存取權杖；沒有權杖時 API 會回傳 `401`。電腦本身的瀏覽器不需要權杖。
3. **防火牆：** 為手機使用的網路開放伺服器連接埠（預設 8000）的輸入 TCP 連線。

**手機連不到電腦？** 有些路由器會隔離 Wi-Fi 裝置（「AP 隔離」）。這時可以用 [ZeroTier](https://www.zerotier.com/)
等 VPN 把兩部裝置連起來，然後在頁面上展開 **其他位址**，選擇 VPN 位址（或輸入位址後按 **顯示 QR 碼**），再掃描一次。

**安全性：** 伺服器使用未加密的 HTTP。能夠監聽網路流量的人可以看到存取權杖和你的書籍，還能用權杖刪除書籍。所有已配對的裝置共用一個權杖。
請只在信任的網路中使用，或透過 ZeroTier 等會加密流量的 VPN 使用，切勿將連接埠開放到網際網路。如果不用手機，請以 `--host 127.0.0.1` 啟動。

## Android 應用程式

### 取得 APK

從[最新版本](https://github.com/Fgkl10/epub2ear/releases/latest)下載 `epub2ear-<版本>.apk`，不需要自己編譯。
所有 APK 都以本專案的金鑰簽署，所以新版本可以直接覆蓋安裝舊版本，下載的書和設定都會保留。

上次發布之後 `master` 的最新建置在
[Actions → APK](https://github.com/Fgkl10/epub2ear/actions/workflows/apk.yml)：開啟最近一次執行，下載其中的建置成品（一個內含 APK 的 zip，需要登入 GitHub）。
它的版本號（例如 `0.8.0-3-gabc1234`）表示 0.8.0 之後的第 3 個提交，由提交 `abc1234` 建置。

也可以自己編譯：

```powershell
$env:JAVA_HOME = "C:\Program Files\Android\Android Studio\jbr"   # Android Studio 的安裝位置
cd android
.\gradlew :app:assembleDebug        # -> app\build\outputs\apk\debug\app-debug.apk
```

沒有使用本專案金鑰編譯的 APK 不能覆蓋安裝下載的 APK，反之亦然。這時 Android 會要求先解除安裝，應用程式內下載的書和設定都會被刪除。

### 安裝

兩種方式擇一即可：

- **複製 APK** 到手機上並開啟。需要允許開啟它的那個應用程式「安裝不明應用程式」。
- **透過 USB 用 adb 安裝：** 開啟*開發人員選項*（設定 → 關於手機 → 連續輕觸 **版本號碼** 7 次），開啟 **USB 偵錯**，接上傳輸線，然後執行：
  ```powershell
  adb install -r app\build\outputs\apk\debug\app-debug.apk
  ```

<details>
<summary>各品牌透過 USB 安裝的注意事項</summary>

| 品牌 | 說明 |
|---|---|
| 小米 / Redmi / POCO（HyperOS、MIUI） | 開發人員選項：在*我的裝置* / *所有規格*中連續輕觸 **OS 版本**（MIUI 為 **MIUI 版本**）7 次。還要開啟 **透過 USB 安裝**（需要小米帳號），並在 10 秒內輕觸手機上的 **安裝** 提示 |
| OPPO / OnePlus / realme（ColorOS） | 如果安裝被阻擋，在開發人員選項中關閉 **權限監控** |
| vivo / iQOO（OriginOS、Funtouch OS） | 在開發人員選項中開啟 **USB 安裝** |
| 華為 / 榮耀 | 如果電腦偵測不到手機，開啟 **「僅充電」模式下允許 ADB 偵錯** |

</details>

### 使用

- **書庫：** 電腦上的書可以串流播放或下載，下載的書可離線播放。
- **轉換：** 網頁能做的事這裡都能做。新增書籍（`.epub`、`.azw3`、`.mobi`、`.pdf`、`.txt`，或已清理的 `.std.epub`），審閱清理報告和章節，
  選擇語音、速度和章節，轉換，查看進度，取消或捨棄。也可以在檔案管理員、通訊軟體或瀏覽器中用 **開啟方式** 或 **分享** 把書傳送到本應用程式。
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

本應用程式**不使用任何 Google 服務**（QR 碼掃描使用 ZXing），因此在沒有 Google Play 的手機上也能正常使用。

## 介面語言

| | English | 简体中文 | 繁體中文 |
|---|:---:|:---:|:---:|
| Android 應用程式 | ✓ | ✓ | ✓ |
| 網頁 | ✓ | ✓ | ✓ |
| 文件（README） | ✓ | ✓ | ✓ |
| 朗讀（語音） | ✓ | ✓（華語） | ✓（華語） |

- **Android：** 應用程式跟隨手機的系統語言。想換成其他語言，請在應用程式內開啟 **設定 → 語言**。小米等隱藏了系統「應用程式語言」頁面的手機也可以使用。此功能已在 Android 14 上測試；Android 8–12 尚未測試，在這些版本上下載通知可能仍顯示手機的系統語言。
- **網頁：** 跟隨瀏覽器語言，也可以用頂端的語言下拉選單（English / 简体中文 / 繁體中文）切換，瀏覽器會記住你的選擇。
- **書籍：** 支援英文和中文，從內文辨識。繁體中文書以華語朗讀，螢幕上的文字仍是繁體。如果所選語音不會說這本書的語言，會換成該語言的預設語音。
- **語音名稱：** 網頁和 App 以各自的介面語言描述每個語音，例如「Nicole · 美式英語女聲，低沉，舒緩（af_nicole）」。「低沉/明亮」和「舒緩/輕快」是測量每個語音的音高和語速得出，與同一模型、同一語言、同一性別的其他語音相比；居中的語音不加描述。
- 來自電腦的訊息（錯誤詳情、清理報告項目）目前仍是英文。

## 疑難排解

| 問題 | 解決方法 |
|---|---|
| 手機顯示無法連線到電腦 | 檢查 8000 連接埠的防火牆規則，確認兩部裝置在同一個網路，或使用 VPN 位址（請見[連接手機](#連接手機)） |
| 「電腦拒絕了這個配對碼」 | 權杖已更換（`--new-token`），請重新掃描 QR 碼 |
| 書被判定為「不是英文或中文」 | 目前只有英文和中文語音。如果書確實是其中一種語言，可在命令列使用 `--ignore-language` |
| 顯示「The upload is too large」（上傳的檔案太大） | 啟動伺服器時提高上限，例如 `--max-upload-mb 2048` |
| 關閉螢幕後播放停止 | 請見[背景播放](#背景播放) |
| AZW3 或 MOBI 書被拒絕 | 不支援有 DRM 保護的書、KFX 格式和 Print Replica（固定版面）的書 |
| 更新後顯示「No module named 'mobi'」 | 停止伺服器，重新執行 `install.ps1`（或 `.venv\Scripts\pip install -r requirements.txt`） |
| 掃描版 PDF 沒有文字 | 安裝 `requirements-ocr.txt`，並把 OCR 設為 **一律** |
| 中文掃描版被拒絕或出現亂碼 | 把掃描語言設為 **中文**，並安裝中文 OCR（⚙ 設定 ▸ 中文 OCR ▸ 下載） |
| 轉換很慢 | 檢查 PyTorch 是否偵測到顯示卡：`python -c "import torch; print(torch.cuda.is_available())"` |

## 專案結構

| 路徑 | 內容 |
|---|---|
| `desktop/core/` | 書籍文字：解析、分章、清理（不含網頁或 GPU 程式碼） |
| `desktop/ocr/` | 掃描版 PDF 的 OCR（選用：英文用 docTR，中文用 `.venv-ocr-zh` 中的 PaddleOCR） |
| `desktop/tts/` | 語音引擎（Kokoro、Piper、Azure）、句子時間、轉換器 |
| `desktop/server/` | 後端和 `/api/v1` 下的 JSON API |
| `desktop/web/` | 網頁（HTML/JS/CSS）及其翻譯（`i18n/`） |
| `android/` | Android 應用程式（Kotlin、Jetpack Compose、Media3） |
| `tests/` | Python 測試（pytest），包含伺服器與應用程式之間的契約測試 |

每個元件都有自己的文件，記錄工作流程、架構、設計決策和測試案例（英文）：

- 電腦端：[`desktop/docs/`](desktop/docs/)（[工作流程](desktop/docs/workflow.md) ·
  [架構](desktop/docs/architecture.md) · [設計決策](desktop/docs/decisions.md) ·
  [測試案例](desktop/docs/test-cases.md)）
- Android：[`android/docs/`](android/docs/)（[工作流程](android/docs/workflow.md) ·
  [架構](android/docs/architecture.md) · [設計決策](android/docs/decisions.md) ·
  [測試案例](android/docs/test-cases.md)）

## 開發

```powershell
# Python：測試（不需要顯示卡，使用模擬的 TTS）
.venv\Scripts\python -m pytest tests/ -v

# Python：用真正的 Kokoro 轉換一章虛構內容（需要顯示卡，或加 --cpu；中文加 --lang zh）
.venv\Scripts\python -m tests.smoke

# Python：程式碼檢查和型別檢查
.venv\Scripts\pip install -r requirements-dev.txt
.venv\Scripts\python -m ruff check .
.venv\Scripts\python -m mypy

# Android：單元測試、lint、偵錯版 APK
cd android
.\gradlew :app:testDebugUnitTest :app:lintDebug :app:assembleDebug
```

CI（GitHub Actions）會在每個 Pull Request 上執行以上所有檢查（真正的 Kokoro 轉換除外）。開發流程是每個里程碑一個分支、一個 Pull Request。
凡是改變流程、模組邊界、資料格式或設計決策的修改，都會在同一個 Pull Request 中更新元件文件（`desktop/docs/`、`android/docs/`）。

**發布應用程式：** 每次推送到 `master` 且修改了 `android/` 時，都會建置一個已簽署的 APK（工作流程 `apk.yml`）。要發布正式版本，替提交加上標籤並推送：

```powershell
git tag v0.5.0
git push origin v0.5.0      # -> 產生附有 epub2ear-0.5.0.apk 的 GitHub Release
```

## 發展藍圖

- [x] M1 語音合成原型 · M2 轉換命令列 · M3 伺服器與網頁
- [x] M4a Android 播放器（配對、下載、背景播放） · M4b 在手機上管理轉換
- [x] M5 手機跟讀、睡眠定時、網頁閱讀器控制
- [x] M6a 簡體與繁體中文介面；支援所有 Android 手機
- [x] M7 中文語音：轉換中文書籍（簡體與繁體），可選 Kokoro v1.1-zh 語音
- [x] M8 語音引擎統一介面（首個為 Kokoro），依測量的音高和語速為語音命名
- [x] M9 Azure AI 語音：可選的雲端語音引擎
- [x] M10 更簡單的網頁流程：清理好的書直接進入「轉換」；「設定」改為彈出視窗
- [x] M11 Piper：可選的本機語音引擎，在設定中下載語音
- [x] M12 Android 應用程式採用與網頁相同的流程：清理好的書在「可以轉換」中等待，輕觸「轉換」時選擇語音，電腦的語音引擎在「設定」中
- [x] M13 中文掃描版 PDF：中文 OCR（PaddleOCR），上傳時選擇掃描語言
- [ ] 進一步改善

## 授權條款

原始碼以 [MIT 授權條款](LICENSE)釋出。

第三方元件遵循各自的授權條款。Kokoro-82M 和 Kokoro-82M-v1.1-zh 模型為 Apache-2.0。部分 Python 相依套件為 **AGPL-3.0**，主要是
[PyMuPDF](https://pymupdf.readthedocs.io/) 和 [EbookLib](https://github.com/aerkalov/ebooklib)。用於讀取 AZW3 和 MOBI 的 [mobi](https://github.com/iscc/mobi)（KindleUnpack）為 **GPL-3.0-only**。
如果你要散布打包後的版本，請確認這些條款符合你的用途。可選的 Piper 引擎（`requirements-piper.txt`）為 **GPL-3.0**，不屬於本專案；每個 Piper 語音另有自己的授權，見其模型卡。
