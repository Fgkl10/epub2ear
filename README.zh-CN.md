<div align="center">

# epub2ear（电子书听书）

**在自己的电脑上把电子书转换成有声书，然后在任意 Android 手机上收听，朗读到哪一句就高亮哪一句。**

[![CI](https://github.com/Fgkl10/epub2ear/actions/workflows/ci.yml/badge.svg)](https://github.com/Fgkl10/epub2ear/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
![Python 3.10–3.12](https://img.shields.io/badge/Python-3.10–3.12-3776AB)
![Android 8.0+](https://img.shields.io/badge/Android-8.0%2B-3DDC84)

[English](README.md) · **简体中文** · [繁體中文](README.zh-TW.md)

</div>

---

## 目录

- [简介](#简介)
- [功能](#功能)
- [工作原理](#工作原理)
- [系统要求](#系统要求)
- [安装（电脑）](#安装电脑)
- [快速上手](#快速上手)
- [命令行用法](#命令行用法)
- [配置](#配置)
- [连接手机](#连接手机)
- [Android 应用](#android-应用)
- [界面语言](#界面语言)
- [常见问题](#常见问题)
- [项目结构](#项目结构)
- [开发](#开发)
- [路线图](#路线图)
- [许可证](#许可证)

## 简介

epub2ear（电子书听书）在**本地**把电子书转换为有声书。名字里虽然有 epub，但不只支持 EPUB：**EPUB、AZW3、MOBI、PDF 和 TXT 都能转**（Kindle 书必须没有 DRM 保护；扫描版 PDF 需安装可选的 OCR）。它使用
[Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) 语音合成模型，不需要云服务，也不需要注册账号。另有两个可选引擎：同样在本地运行的
[Piper](https://github.com/OHF-Voice/piper1-gpl)，以及需要你自己密钥的云服务 Azure AI 语音。每个句子单独合成，
所以应用知道每一句的准确起止时间。Android 应用借此**高亮正在朗读的句子**，点按任意句子即可跳转到那里。

电脑上运行一个小型服务器来管理书库，可以通过网页或手机来操作。手机通过 Wi-Fi（或 VPN）下载书籍，下载后可离线播放。

## 功能

| | |
|---|---|
| **本地、私密的语音合成** | 在 NVIDIA 显卡上运行 Kokoro-82M（也可以用 CPU，但较慢）。书籍不会离开你自己的设备。 |
| **清理书籍并审阅** | 自动去除页眉、页脚、页码、脚注标记等杂项，并拆分章节。转换前可以先审阅结果。 |
| **扫描版 PDF** | 可选的 OCR，用于只有图片或文字层乱码的 PDF：英文用 docTR，中文用 PaddleOCR（上传时选择扫描语言）。 |
| **逐句精确的跟读** | 文字随音频逐句高亮，手机和浏览器上都可以。 |
| **部分转换** | 先转换一章试听声音，之后再添加更多章节；可以取消并从中断处继续。 |
| **Android 播放器** | 离线播放、后台与锁屏控制、睡眠定时（按分钟或播完本章）、倍速、文字大小。 |
| **支持所有 Android 手机** | Android 8.0 及以上，不需要 Google Play 服务。 |
| **中英文书籍** | 英文书由英文声音朗读，中文书（简体或繁体）由普通话声音朗读，语言从正文自动识别。可选：约 100 个更好的普通话声音（Kokoro v1.1-zh）。 |
| **中英文界面** | 应用和网页都提供英文、简体中文和繁体中文。 |
| **开放的 API** | 网页的所有操作都通过有文档的 JSON API 完成（`/api/v1`，OpenAPI 见 `/docs`）。 |

> **注意：** 其他语言的书会被拒绝。中文扫描版 PDF 需要安装可选的中文 OCR（见[安装](#安装电脑)），并且只支持横排文字，不支持竖排。

## 工作原理

```mermaid
flowchart LR
  subgraph PC["Windows 电脑"]
    SRC["EPUB / AZW3 / MOBI / PDF / TXT"] --> CLEAN["清理与分章<br/>(desktop/core, desktop/ocr)"]
    CLEAN --> REVIEW["审阅<br/>(网页或手机)"]
    REVIEW --> TTS["Kokoro 语音合成<br/>逐句生成<br/>(desktop/tts)"]
    TTS --> LIB[("library/<br/>chNNN.m4a + book.json")]
    LIB --> API["epub2ear-server<br/>FastAPI /api/v1"]
    API --> WEB["网页"]
  end
  API -- "Wi-Fi 或 VPN<br/>(令牌保护)" --> APP["Android 应用<br/>下载 · 播放 · 跟读"]
```

每本转换好的书是一个文件夹 `library/<book_id>/`，每章一个 AAC 音频文件（`ch000.m4a`、`ch001.m4a`……），外加一个
`book.json` 清单。清单列出章节及其句子的 `start_ms` / `end_ms`，所以时间对齐不需要强制对齐（forced alignment）。

## 系统要求

| 组件 | 要求 |
|---|---|
| 电脑操作系统 | Windows 10/11（开发与测试平台） |
| Python | 3.10、3.11 或 3.12 |
| ffmpeg | 已加入 `PATH` |
| 显卡 | 推荐支持 CUDA 的 NVIDIA 显卡；CPU 也能用，但慢很多 |
| 磁盘 | 模型约 450 MB（Kokoro 约 313 MB，OCR 约 120 MB），可选的中文声音另需约 330 MB，另加有声书本身 |
| 手机 | 任意 Android 8.0（API 26）及以上的手机 |
| 编译应用（可选；[发布页](https://github.com/Fgkl10/epub2ear/releases/latest)提供 APK） | JDK 21（例如 Android Studio 自带的 `jbr`）和 Android SDK |

## 安装（电脑）

请先安装 Python 和 ffmpeg（见[系统要求](#系统要求)），然后在 PowerShell 中运行：

```powershell
git clone https://github.com/Fgkl10/epub2ear.git
cd epub2ear
powershell -ExecutionPolicy Bypass -File install.ps1
```

`install.ps1` 会先检查电脑，在做任何改动之前告诉你缺少什么。然后把所有内容安装到此文件夹的 `.venv` 中：PyTorch（有 NVIDIA 显卡时约 2.5 GB，否则安装较小的 CPU 版），以及 `constraints.txt` 中固定版本的依赖包。`-CheckOnly` 只检查不安装，`-Cpu` 选择 CPU 版。`-ExecutionPolicy Bypass` 只对这一次运行有效。

**更新：** 先安装最新的应用（见[获取 APK](#获取-apk)）。然后停止服务器，运行 `git pull`，再次运行同一条 `install.ps1` 命令。0.8.0 及更早的应用无法从当前服务器在线播放，也无法显示电脑上的封面，但下载仍然可用。在更新的正式版本发布之前，请使用 Actions 中的 `master` 构建。如果浏览器中已打开网页，请刷新。

不使用 `install.ps1`，手动安装（Python 3.10、3.11 或 3.12）：

```powershell
py -3.10 -m venv .venv
.venv\Scripts\pip install torch==2.6.0+cu124 --index-url https://download.pytorch.org/whl/cu124   # 先安装带 CUDA 的 PyTorch
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\pip install -e .            # 安装 epub2ear-server、epub2ear-normalize 和 epub2ear-convert 命令
```

可选部分：

```powershell
# 扫描版 PDF 的 OCR（docTR，保留 CUDA 版 PyTorch）
.venv\Scripts\pip install -r requirements-ocr.txt

# 中文扫描版 PDF 的 OCR（PaddleOCR，使用独立的虚拟环境，约 4 GB）。
# 更简单：在电脑端网页的 ⚙ 设置 ▸ 中文 OCR ▸ 下载（也可在那里删除）。手动安装：
python -m venv .venv-ocr-zh
.venv-ocr-zh\Scripts\pip install -r requirements-ocr-zh.txt
```

模型会在首次使用时下载到项目内的 `models/` 文件夹。设置 `HF_HOME` / `DOCTR_CACHE_DIR` 可以把它们放到别处。

中文 OCR 在独立的虚拟环境 `.venv-ocr-zh` 中运行 PaddleOCR，因为它的依赖包与主环境冲突；服务器只在读取中文扫描版时才启动它。需要 NVIDIA 显卡（CUDA 12.6）才够快：每页约 1–3 秒，只用 CPU 时每页约一分钟。“设置”中的下载在找到 NVIDIA 驱动时安装 GPU 版，否则安装 CPU 版（`requirements-ocr-zh-cpu.txt`）。设置 `EPUB2EAR_OCR_ZH_PYTHON` 可以使用其他位置的 Python，此时“设置”不会改动那个安装。

**更好的中文声音（可选）。** 中文书无需额外安装，使用 Kokoro 自带的 8 个普通话声音即可朗读。想要明显更好的声音，打开网页右上角的 **⚙ 设置**，找到 **更好的中文声音（Kokoro v1.1-zh）**，点 **安装**（下载约 330 MB，也会多占一些显存）。之后中文声音列表会显示它的 100 个声音。点 **移除** 可以再删掉。

**更多 Kokoro 声音。** Kokoro 有 28 个英语声音，声音列表一开始只提供其中 14 个。在 **⚙ 设置** ▸ **Kokoro 声音** 里勾选你想要的声音；勾选前可以按 ▶ 试听。

**Piper（可选，本地，CPU）。** [Piper](https://github.com/OHF-Voice/piper1-gpl) 是第二个本地引擎，不需要 GPU，在 CPU 上合成一章的时间远少于朗读时长。把它装进同一个 venv，然后重启服务器：

```powershell
.venv\Scripts\pip install -r requirements-piper.txt
```

然后打开 **⚙ 设置**，在 **语音引擎** 里选 **Piper**（或用 `--tts piper` 启动），下面会出现 **Piper 声音**。在那里下载你想要的声音（约 30 个英语（美国、英国）和中文声音，每个 60–120 MB）。下载第一个声音之前，书可以清理，但不能转换。你自己的 Piper 声音（`.onnx` 及其 `.onnx.json`）放进 `models/piper/` 也会按文件名列出。

Piper 是 **GPL-3.0** 软件。本项目不附带 Piper：由你自己安装，只有选中 Piper 时应用才会加载它，所以本项目仍是 MIT 许可。每个声音另有自己的许可，显示在声音旁边，并附有模型卡链接；有些声音仅限非商业或研究用途。

**Azure AI 语音（可选，云端，实验性：尚未在真实服务上测试）。** 想用微软的神经网络声音代替 Kokoro，先在 Azure 门户创建一个语音资源，然后在启动服务器前设置它的密钥和区域：

```powershell
$env:AZURE_SPEECH_KEY = "<你的密钥>"
$env:AZURE_SPEECH_REGION = "eastasia"
epub2ear-server
```

然后在网页右上角 **⚙ 设置** 的 **语音引擎** 里选 **Azure AI Speech**（或用 `--tts azure` 启动）。提供英语（美国、英国）和中文（大陆、台湾）的神经网络声音。注意：使用 Azure 时，**书的文字会发送给微软**，并按字符计费（免费额度每月约 50 万字符，超出后约每百万字符 15 美元，大约一本书）。已合成的句子会缓存，所以取消后继续转换不会重复计费。

## 快速上手

双击 **`start.bat`**，它会启动服务器并在浏览器中打开 <http://localhost:8000>。使用期间请保持它的窗口打开，在窗口中按 Ctrl+C 可停止服务器。也可以在终端中启动，并加上需要的参数：

```powershell
.venv\Scripts\activate
epub2ear-server --open
```

然后依次使用各个标签页：

1. **清理**：上传一本书。它会被清理并拆分章节，完成后会移到“转换”标签页。勾选“跳过审阅”（并选好声音）则清理后立即转换。
2. **转换**：选择语言和声音（▶ 可试听）和语速，然后点已清理的书旁边的 **转换**。想先查看报告和各章文字或挑选章节，点 **审阅**。进度实时显示，可以取消，之后再继续。
3. **书库**：在浏览器中播放并逐句高亮，或者在手机上打开。


右上角的 **⚙ 设置** 里有语音引擎、已保存的声音样本，以及可选的更好的中文声音。

> **提示：** 想试听某个声音时，先只转换一章。

## 命令行用法

不启动服务器也可以清理和转换：

```powershell
epub2ear-normalize path\to\book.epub                   # 生成 book.std.epub 和 book.std.report.txt
epub2ear-convert path\to\book.std.epub --voice af_heart   # 中文书：例如 --voice zf_xiaoxiao
epub2ear-convert path\to\book.std.epub --list-chapters # 列出带编号的章节
epub2ear-convert path\to\book.std.epub --chapters 1    # 只转换一章（也可以 2-4 或 1,3,5-6）
```

| 命令 | 主要参数 |
|---|---|
| `epub2ear-server` | `--port`（默认 8000）、`--host 127.0.0.1`（只允许本机连接）、`--max-upload-mb MB`（默认 1024）、`--open`（打开网页）、`--advertise ADDRESS`、`--new-token`、`--tts BACKEND` |
| `epub2ear-normalize` | `--out`、`--ocr auto\|always\|never`、`--ocr-lang en\|zh`（扫描语言）、`--ignore-language` |
| `epub2ear-convert` | `--voice`、`--speed`、`--chapters`、`--list-chapters`、`--out`、`--ignore-language`、`--tts BACKEND` |

本项目原名 Ebook Audio。旧的命令名（`ebook-server`、`ebook-normalize`、`ebook-convert`）和环境变量
（`EBOOK_AUDIO_DATA`、`EBOOK_AUDIO_ADVERTISE`、`EBOOK_AUDIO_TTS`）仍然可用；新旧变量同时设置时，以新的为准。
更新代码后请重新运行一次 `install.ps1`（或 `pip install -e .`），才会装上新命令。

**升级旧书库：** 如果服务器提示有书是旧格式，请在项目文件夹中运行 `.venv\Scripts\python -m desktop.tts.migrate_library`
查看会有哪些改动，然后加上 `--apply` 再运行一次。它会先把每个 `book.json` 备份到数据文件夹的 `backups/` 中，不会改动音频。

## 配置

| 设置 | 作用 |
|---|---|
| `EPUB2EAR_DATA=<文件夹>` | 把 `library/`、`cache/`、`drafts/` 和配对令牌放在项目文件夹之外 |
| `EPUB2EAR_ADVERTISE=<地址>` / `--advertise` | 配对二维码默认显示的地址 |
| `EPUB2EAR_TTS=<引擎>` / `--tts` | 语音引擎：`kokoro`（Kokoro-82M，本地）、`piper`（Piper，本地，需另行安装）或 `azure`（Azure AI 语音，云端）。不设置时，使用网页“语音引擎”里选的引擎 |
| `AZURE_SPEECH_KEY`、`AZURE_SPEECH_REGION` | 你的 Azure AI 语音资源的密钥和区域（例如 `eastasia`）。只有 `azure` 引擎需要 |
| `HF_HOME`、`DOCTR_CACHE_DIR` | 语音和 OCR 模型的存放位置 |
| `EPUB2EAR_OCR_ZH_PYTHON=<python.exe>` | 中文 OCR 虚拟环境的 Python（不在项目内的 `.venv-ocr-zh` 时设置） |
| `epub2ear-server --new-token` | 生成新的配对令牌，所有手机都会解除配对 |

服务器运行时，API 文档在 <http://localhost:8000/docs>。完整的路由表见
[`desktop/docs/api.md`](desktop/docs/api.md)。

## 连接手机

1. 启动 `epub2ear-server`，在电脑上打开 <http://localhost:8000>。
2. 在应用中扫描该页面上的二维码。二维码包含服务器地址和访问令牌；没有令牌时 API 返回 `401`。电脑自己的浏览器不需要令牌。
3. **防火墙：** 为手机所用的网络放行服务器端口（默认 8000）的入站 TCP 连接。

**手机连不上电脑？** 有些路由器会隔离 Wi-Fi 设备（“AP 隔离”）。这时可以用 [ZeroTier](https://www.zerotier.com/)
等 VPN 把两台设备连起来，然后在页面上展开 **其他地址**，选择 VPN 地址（或输入地址后点 **显示二维码**），再扫描一次。

**安全：** 服务器使用未加密的 HTTP。能够监听网络流量的人可以看到访问令牌和你的图书，还能用令牌删除图书。所有已配对的设备共用一个令牌。
请只在可信任的网络中使用，或通过 ZeroTier 等会加密流量的 VPN 使用，切勿将端口开放到互联网。如果不用手机，请用 `--host 127.0.0.1` 启动。

## Android 应用

### 获取 APK

从[最新版本](https://github.com/Fgkl10/epub2ear/releases/latest)下载 `epub2ear-<版本>.apk`，无需自己编译。
所有 APK 都使用本项目的密钥签名，所以新版本可以直接覆盖安装旧版本，下载的书和设置都会保留。

上次发布之后 `master` 的最新构建在
[Actions → APK](https://github.com/Fgkl10/epub2ear/actions/workflows/apk.yml)：打开最近一次运行，下载其中的构建产物（一个内含 APK 的 zip，需要登录 GitHub）。
它的版本号（例如 `0.8.0-3-gabc1234`）表示 0.8.0 之后的第 3 个提交，由提交 `abc1234` 构建。

也可以自己编译：

```powershell
$env:JAVA_HOME = "C:\Program Files\Android\Android Studio\jbr"   # Android Studio 的安装位置
cd android
.\gradlew :app:assembleDebug        # -> app\build\outputs\apk\debug\app-debug.apk
```

没有使用本项目密钥编译的 APK 不能覆盖安装下载的 APK，反之亦然。这时 Android 会要求先卸载，应用内下载的书和设置都会被删除。

### 安装

两种方式任选其一：

- **复制 APK** 到手机上并打开。需要允许打开它的那个应用“安装未知应用”。
- **通过 USB 用 adb 安装：** 打开*开发者选项*（设置 → 关于手机 → 连续点按 **版本号** 7 次），开启 **USB 调试**，连接数据线，然后运行：
  ```powershell
  adb install -r app\build\outputs\apk\debug\app-debug.apk
  ```

<details>
<summary>各品牌通过 USB 安装的注意事项</summary>

| 品牌 | 说明 |
|---|---|
| 小米 / Redmi / POCO（HyperOS、MIUI） | 开发者选项：在*我的设备* / *全部参数*中连续点按 **OS 版本**（MIUI 为 **MIUI 版本**）7 次。还要开启 **USB 安装**（需要小米账号），并在 10 秒内点按手机上的 **安装** 提示 |
| OPPO / 一加 / realme（ColorOS） | 如果安装被拦截，在开发者选项中关闭 **权限监控** |
| vivo / iQOO（OriginOS） | 在开发者选项中开启 **USB 安装** |
| 华为 / 荣耀 | 如果电脑识别不到手机，开启 **“仅充电”模式下允许 ADB 调试** |

</details>

### 使用

- **书库：** 电脑上的书可以在线播放或下载，下载的书可离线播放。
- **转换：** 网页能做的事这里都能做。添加书籍（`.epub`、`.azw3`、`.mobi`、`.pdf`、`.txt`，或已清理的 `.std.epub`），审阅清理报告和章节，
  选择声音、语速和章节，转换，查看进度，取消或丢弃。也可以在文件管理器、聊天应用或浏览器中用 **打开方式** 或 **分享** 把书发送到本应用。
- **播放器：** 显示本章文字并高亮当前句子，点按句子即可从那里播放。提供上一句 / 下一句按钮、文字大小、封面视图，
  以及**睡眠定时**（15–60 分钟、任意分钟数或播完本章，最后 10 秒渐弱）。显示文字时屏幕保持常亮。

### 后台播放

Android 系统，尤其是很多厂商定制系统，会为了省电停止后台应用。如果熄屏后播放停止，请把本应用从电池优化中排除。
应用的**设置**页面会根据手机品牌显示对应步骤，并提供按钮打开本应用的系统设置。

| 品牌 | 需要修改的设置 |
|---|---|
| 小米 / Redmi / POCO（HyperOS、MIUI） | 省电策略 → **无限制**；开启 **自启动**；在最近任务中锁定应用 |
| 华为 / 荣耀（HarmonyOS、EMUI、MagicOS） | 启动管理 → 关闭*自动管理*，允许后台活动 |
| 三星（One UI） | 电池 → **不受限制**；不要把应用加入*休眠应用* / *深度休眠应用* |
| OPPO / 一加 / realme | 耗电管理 → 允许后台行为和自动启动 |
| vivo / iQOO | 后台耗电管理 → **允许**；开启自启动 |
| Pixel 及原生 Android | 电池 → **不受限制** |

其他设备可参考 [dontkillmyapp.com](https://dontkillmyapp.com/)。

本应用**不使用任何 Google 服务**（二维码扫描用的是 ZXing），因此在没有 Google Play 的手机上也能正常使用。

## 界面语言

| | English | 简体中文 | 繁體中文 |
|---|:---:|:---:|:---:|
| Android 应用 | ✓ | ✓ | ✓ |
| 网页 | ✓ | ✓ | ✓ |
| 文档（README） | ✓ | ✓ | ✓ |
| 朗读（声音） | ✓ | ✓（普通话） | ✓（普通话） |

- **Android：** 应用跟随手机的系统语言。想换成其他语言，请在应用内打开 **设置 → 语言**。小米等隐藏了系统“应用语言”页面的手机也可以使用。此功能已在 Android 14 上测试；Android 8–12 尚未测试，在这些版本上下载通知可能仍显示手机的系统语言。
- **网页：** 跟随浏览器语言，也可以用顶部的语言下拉菜单（English / 简体中文 / 繁體中文）切换，浏览器会记住你的选择。
- **书籍：** 支持英文和中文，从正文识别。繁体中文书用普通话朗读，屏幕上的文字仍是繁体。如果所选声音不会说这本书的语言，会换成该语言的默认声音。
- **声音名称：** 网页和应用用各自的界面语言描述每个声音，例如“Nicole · 美式英语女声，低沉，舒缓（af_nicole）”。“低沉/明亮”和“舒缓/轻快”是测量每个声音的音高和语速得出的，与同一模型、同一语言、同一性别的其他声音相比较；居中的声音不加描述。
- 来自电脑的消息（错误详情、清理报告条目）目前仍是英文。

## 常见问题

| 问题 | 解决办法 |
|---|---|
| 手机提示无法连接电脑 | 检查 8000 端口的防火墙规则，确认两台设备在同一网络，或者使用 VPN 地址（见[连接手机](#连接手机)） |
| “电脑拒绝了此配对码” | 令牌已更换（`--new-token`），请重新扫描二维码 |
| 书被判定为“不是英文或中文” | 目前只有英文和中文声音。如果书确实是其中一种语言，可在命令行使用 `--ignore-language` |
| 提示 “The upload is too large”（上传的文件太大） | 启动服务器时提高上限，例如 `--max-upload-mb 2048` |
| 熄屏后播放停止 | 见[后台播放](#后台播放) |
| AZW3 或 MOBI 书被拒绝 | 不支持有 DRM 保护的书、KFX 格式和 Print Replica（固定版面）的书 |
| 更新后提示 “No module named 'mobi'” | 停止服务器，重新运行 `install.ps1`（或 `.venv\Scripts\pip install -r requirements.txt`） |
| 扫描版 PDF 没有文字 | 安装 `requirements-ocr.txt`，并把 OCR 设为 **始终** |
| 中文扫描版被拒绝或出现乱码 | 把扫描语言设为 **中文**，并安装中文 OCR（⚙ 设置 ▸ 中文 OCR ▸ 下载） |
| 转换很慢 | 检查 PyTorch 是否识别到显卡：`python -c "import torch; print(torch.cuda.is_available())"` |

## 项目结构

| 路径 | 内容 |
|---|---|
| `desktop/core/` | 书籍文字：解析、分章、清理（不含网页或 GPU 代码） |
| `desktop/ocr/` | 扫描版 PDF 的 OCR（可选：英文用 docTR，中文用 `.venv-ocr-zh` 中的 PaddleOCR） |
| `desktop/tts/` | 语音引擎（Kokoro、Piper、Azure）、句子时间、转换器 |
| `desktop/server/` | 后端和 `/api/v1` 下的 JSON API |
| `desktop/web/` | 网页（HTML/JS/CSS）及其翻译（`i18n/`） |
| `android/` | Android 应用（Kotlin、Jetpack Compose、Media3） |
| `tests/` | Python 测试（pytest），包括服务器与应用之间的契约测试 |

每个组件都有自己的文档，记录工作流程、架构、设计决策和测试用例（英文）：

- 电脑端：[`desktop/docs/`](desktop/docs/)（[工作流程](desktop/docs/workflow.md) ·
  [架构](desktop/docs/architecture.md) · [设计决策](desktop/docs/decisions.md) ·
  [测试用例](desktop/docs/test-cases.md)）
- Android：[`android/docs/`](android/docs/)（[工作流程](android/docs/workflow.md) ·
  [架构](android/docs/architecture.md) · [设计决策](android/docs/decisions.md) ·
  [测试用例](android/docs/test-cases.md)）

## 开发

```powershell
# Python：测试（无需显卡，使用模拟的 TTS）
.venv\Scripts\python -m pytest tests/ -v

# Python：用真实的 Kokoro 转换一章虚构内容（需要显卡，或加 --cpu；中文加 --lang zh）
.venv\Scripts\python -m tests.smoke

# Python：代码检查和类型检查
.venv\Scripts\pip install -r requirements-dev.txt
.venv\Scripts\python -m ruff check .
.venv\Scripts\python -m mypy

# Android：单元测试、lint、调试版 APK
cd android
.\gradlew :app:testDebugUnitTest :app:lintDebug :app:assembleDebug
```

CI（GitHub Actions）会在每个拉取请求上运行以上所有检查（真实的 Kokoro 转换除外）。开发流程是每个里程碑一个分支、一个拉取请求。
凡是改变流程、模块边界、数据格式或设计决策的修改，都会在同一个拉取请求中更新组件文档（`desktop/docs/`、`android/docs/`）。

**发布应用：** 每次推送到 `master` 且修改了 `android/` 时，都会构建一个已签名的 APK（工作流 `apk.yml`）。要发布正式版本，给提交打上标签并推送：

```powershell
git tag v0.5.0
git push origin v0.5.0      # -> 生成附带 epub2ear-0.5.0.apk 的 GitHub Release
```

## 路线图

- [x] M1 语音合成原型 · M2 转换命令行 · M3 服务器与网页
- [x] M4a Android 播放器（配对、下载、后台播放） · M4b 在手机上管理转换
- [x] M5 手机跟读、睡眠定时、网页阅读器控制
- [x] M6a 简体与繁体中文界面；支持所有 Android 手机
- [x] M7 中文声音：转换中文书籍（简体与繁体），可选 Kokoro v1.1-zh 声音
- [x] M8 语音引擎统一接口（首个为 Kokoro），根据测量的音高和语速给声音命名
- [x] M9 Azure AI 语音：可选的云端语音引擎
- [x] M10 更简单的网页流程：清理好的书直接进入“转换”；“设置”改为弹出窗口
- [x] M11 Piper：可选的本地语音引擎，在设置里下载声音
- [x] M12 Android 应用采用与网页相同的流程：清理好的书在“可以转换”中等待，点击“转换”时选择声音，电脑的语音引擎在“设置”中
- [x] M13 中文扫描版 PDF：中文 OCR（PaddleOCR），上传时选择扫描语言
- [ ] 进一步完善

## 许可证

源代码以 [MIT 许可证](LICENSE)发布。

第三方组件遵循各自的许可证。Kokoro-82M 和 Kokoro-82M-v1.1-zh 模型为 Apache-2.0。部分 Python 依赖为 **AGPL-3.0**，主要是
[PyMuPDF](https://pymupdf.readthedocs.io/) 和 [EbookLib](https://github.com/aerkalov/ebooklib)。用于读取 AZW3 和 MOBI 的 [mobi](https://github.com/iscc/mobi)（KindleUnpack）为 **GPL-3.0-only**。
如果你要分发打包后的版本，请确认这些条款适合你的用途。可选的 Piper 引擎（`requirements-piper.txt`）为 **GPL-3.0**，不属于本项目；每个 Piper 声音另有自己的许可，见其模型卡。
