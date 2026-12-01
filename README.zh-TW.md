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
- [連接手機](#連接手機)
- [取得 APK](#取得-apk)
- [疑難排解](#疑難排解)
- [更多文件](#更多文件)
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
| **本機、私密的語音合成** | 在 NVIDIA 顯示卡上執行 Kokoro-82M（也可以用 CPU，但較慢），也可以選用在 CPU 上就很快的 Piper。除非選用可選的 Azure 引擎，書籍不會離開你自己的裝置。 |
| **清理書籍並審閱** | 自動移除頁首、頁尾、頁碼、註腳標記等雜項，並分割章節。轉換前可以先審閱結果。 |
| **掃描版 PDF** | 可選用的 OCR，用於只有圖片或文字層亂碼的 PDF：英文用 docTR，中文用 PaddleOCR（上傳時選擇掃描語言）。 |
| **逐句精確的跟讀** | 文字隨音訊逐句標示，手機和瀏覽器上都可以。 |
| **部分轉換** | 先轉換一章試聽語音，之後再加入更多章節；可以取消並從中斷處繼續。 |
| **Android 播放器** | 離線播放、背景與鎖定畫面控制、睡眠定時（依分鐘或播完本章）、播放速度、文字大小。 |
| **支援所有 Android 手機** | Android 8.0 以上，不需要 Google Play 服務。 |
| **中英文書籍** | 英文書由英文語音朗讀，中文書（簡體或繁體）由華語語音朗讀，語言從內文自動辨識。可選：約 100 個更好的華語語音（Kokoro v1.1-zh）。 |
| **中英文介面** | 應用程式和網頁都提供英文、簡體中文和繁體中文。 |
| **開放的 API** | 網頁的所有操作都透過有文件的 JSON API 完成（`/api/v1`，OpenAPI 請見 `/docs`）。 |

> **注意：** 其他語言的書會被拒絕。中文掃描版 PDF 需要安裝選用的中文 OCR（見[使用指南](docs/guide.zh-TW.md#掃描版-pdf-的-ocr)），而且只支援橫排文字，不支援直排。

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

## 系統需求

| 元件 | 需求 |
|---|---|
| 電腦作業系統 | Windows 10/11（開發與測試平台） |
| Python | 3.10、3.11 或 3.12 |
| ffmpeg | 已加入 `PATH` |
| 顯示卡 | 建議使用支援 CUDA 的 NVIDIA 顯示卡；CPU 也能用，但慢很多 |
| 磁碟 | 模型約 450 MB（Kokoro 約 313 MB，OCR 約 120 MB），可選的中文語音另需約 330 MB，另加有聲書本身 |
| 手機 | 任何 Android 8.0（API 26）以上的手機 |

## 安裝（電腦）

請先安裝 Python 和 ffmpeg（見[系統需求](#系統需求)），然後在 PowerShell 中執行：

```powershell
git clone https://github.com/Fgkl10/epub2ear.git
cd epub2ear
powershell -ExecutionPolicy Bypass -File install.ps1
```

`install.ps1` 會先檢查電腦，在做任何變更之前告訴你缺少什麼。接著把所有內容安裝到此資料夾的 `.venv` 中：PyTorch（有 NVIDIA 顯示卡時約 2.5 GB，否則安裝較小的 CPU 版），以及 `constraints.txt` 中固定版本的相依套件。`-CheckOnly` 只檢查不安裝，`-Cpu` 選擇 CPU 版。`-ExecutionPolicy Bypass` 只對這一次執行有效。如需手動安裝，請見[使用指南](docs/guide.zh-TW.md#手動安裝)。

**更新：** 先安裝最新的應用程式（見[取得 APK](#取得-apk)）。然後停止伺服器，執行 `git pull`，再次執行同一條 `install.ps1` 指令。要從目前的伺服器串流播放或顯示電腦上的封面，需要 0.9.0 或更新版本的應用程式；舊版應用程式仍然可以下載。如果瀏覽器中已開啟網頁，請重新整理。

**選用：** [掃描版 PDF 的 OCR](docs/guide.zh-TW.md#掃描版-pdf-的-ocr)、[更好的中文語音](docs/guide.zh-TW.md#更好的中文語音)、[更多 Kokoro 語音](docs/guide.zh-TW.md#更多-kokoro-語音)，以及 [Piper](docs/guide.zh-TW.md#piper) 和 [Azure](docs/guide.zh-TW.md#azure-ai-語音) 語音引擎。

## 快速上手

按兩下 **`start.bat`**，它會啟動伺服器並在瀏覽器中開啟 <http://localhost:8000>。使用期間請保持它的視窗開啟，在視窗中按 Ctrl+C 可停止伺服器。也可以在終端機中啟動，並加上需要的[參數](docs/guide.zh-TW.md#命令列用法)：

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

## 連接手機

1. 啟動 `epub2ear-server`，在電腦上開啟 <http://localhost:8000>。
2. 在[應用程式](#取得-apk)中掃描該頁面上的 QR 碼。QR 碼包含伺服器位址和存取權杖；沒有權杖時 API 會回傳 `401`。電腦本身的瀏覽器不需要權杖。
3. **防火牆：** 為手機使用的網路開放伺服器連接埠（預設 8000）的輸入 TCP 連線。

**手機連不到電腦？** 有些路由器會隔離 Wi-Fi 裝置（「AP 隔離」）。這時可以用 [ZeroTier](https://www.zerotier.com/)
等 VPN 把兩部裝置連起來，然後在頁面上展開 **其他位址**，選擇 VPN 位址（或輸入位址後按 **顯示 QR 碼**），再掃描一次。

**安全性：** 伺服器使用未加密的 HTTP。能夠監聽網路流量的人可以看到存取權杖和你的書籍，還能用權杖刪除書籍。所有已配對的裝置共用一個權杖。
請只在信任的網路中使用，或透過 ZeroTier 等會加密流量的 VPN 使用，切勿將連接埠開放到網際網路。如果不用手機，請以 `--host 127.0.0.1` 啟動。

## 取得 APK

從[最新版本](https://github.com/Fgkl10/epub2ear/releases/latest)下載 `epub2ear-<版本>.apk`，複製到手機上並開啟。需要允許開啟它的那個應用程式「安裝不明應用程式」。不需要自己編譯。
所有 APK 都以本專案的金鑰簽署，所以新版本可以直接覆蓋安裝舊版本，下載的書和設定都會保留。

上次發布之後 `master` 的最新建置在
[Actions → APK](https://github.com/Fgkl10/epub2ear/actions/workflows/apk.yml)：開啟最近一次執行，下載其中的建置成品（一個內含 APK 的 zip，需要登入 GitHub）。
它的版本號（例如 `0.8.0-3-gabc1234`）表示 0.8.0 之後的第 3 個提交，由提交 `abc1234` 建置。

使用指南介紹了[透過 USB 安裝](docs/guide.zh-TW.md#透過-usb-安裝)、[使用應用程式](docs/guide.zh-TW.md#使用)和[背景播放](docs/guide.zh-TW.md#背景播放)。本應用程式**不使用任何 Google 服務**（QR 碼掃描使用 ZXing），因此在沒有 Google Play 的手機上也能正常使用。

## 疑難排解

| 問題 | 解決方法 |
|---|---|
| 手機顯示無法連線到電腦 | 檢查 8000 連接埠的防火牆規則，確認兩部裝置在同一個網路，或使用 VPN 位址（請見[連接手機](#連接手機)） |
| 「電腦拒絕了這個配對碼」 | 權杖已更換（`--new-token`），請重新掃描 QR 碼 |
| 關閉螢幕後播放停止 | 請見[背景播放](docs/guide.zh-TW.md#背景播放) |
| 轉換很慢 | 檢查 PyTorch 是否偵測到顯示卡：`python -c "import torch; print(torch.cuda.is_available())"` |

書被拒絕、上傳的檔案太大、掃描版 PDF 或更新後出錯等問題，請見[更多疑難排解](docs/guide.zh-TW.md#更多疑難排解)。

## 更多文件

- [使用指南](docs/guide.zh-TW.md)：手動安裝、選用部分、命令列、設定、Android 應用程式和介面語言。
- [開發文件](docs/development.md)（英文）：專案結構、測試、編譯應用程式、發布和發展藍圖。
- [API](desktop/docs/api.md)（英文）：HTTP API 的路由。伺服器執行時，API 文件在 <http://localhost:8000/docs>。

## 授權條款

原始碼以 [MIT 授權條款](LICENSE)釋出。

第三方元件遵循各自的授權條款。Kokoro-82M 和 Kokoro-82M-v1.1-zh 模型為 Apache-2.0。部分 Python 相依套件為 **AGPL-3.0**，主要是
[PyMuPDF](https://pymupdf.readthedocs.io/) 和 [EbookLib](https://github.com/aerkalov/ebooklib)。用於讀取 AZW3 和 MOBI 的 [mobi](https://github.com/iscc/mobi)（KindleUnpack）為 **GPL-3.0-only**。
如果你要散布打包後的版本，請確認這些條款符合你的用途。可選的 Piper 引擎（`requirements-piper.txt`）為 **GPL-3.0**，不屬於本專案；每個 Piper 語音另有自己的授權，見其模型卡。
