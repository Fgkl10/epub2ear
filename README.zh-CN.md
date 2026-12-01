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
- [连接手机](#连接手机)
- [获取 APK](#获取-apk)
- [常见问题](#常见问题)
- [更多文档](#更多文档)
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
| **本地、私密的语音合成** | 在 NVIDIA 显卡上运行 Kokoro-82M（也可以用 CPU，但较慢），也可以选用在 CPU 上就很快的 Piper。除非选用可选的 Azure 引擎，书籍不会离开你自己的设备。 |
| **清理书籍并审阅** | 自动去除页眉、页脚、页码、脚注标记等杂项，并拆分章节。转换前可以先审阅结果。 |
| **扫描版 PDF** | 可选的 OCR，用于只有图片或文字层乱码的 PDF：英文用 docTR，中文用 PaddleOCR（上传时选择扫描语言）。 |
| **逐句精确的跟读** | 文字随音频逐句高亮，手机和浏览器上都可以。 |
| **部分转换** | 先转换一章试听声音，之后再添加更多章节；可以取消并从中断处继续。 |
| **Android 播放器** | 离线播放、后台与锁屏控制、睡眠定时（按分钟或播完本章）、倍速、文字大小。 |
| **支持所有 Android 手机** | Android 8.0 及以上，不需要 Google Play 服务。 |
| **中英文书籍** | 英文书由英文声音朗读，中文书（简体或繁体）由普通话声音朗读，语言从正文自动识别。可选：约 100 个更好的普通话声音（Kokoro v1.1-zh）。 |
| **中英文界面** | 应用和网页都提供英文、简体中文和繁体中文。 |
| **开放的 API** | 网页的所有操作都通过有文档的 JSON API 完成（`/api/v1`，OpenAPI 见 `/docs`）。 |

> **注意：** 其他语言的书会被拒绝。中文扫描版 PDF 需要安装可选的中文 OCR（见[使用指南](docs/guide.zh-CN.md#扫描版-pdf-的-ocr)），并且只支持横排文字，不支持竖排。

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

## 系统要求

| 组件 | 要求 |
|---|---|
| 电脑操作系统 | Windows 10/11（开发与测试平台） |
| Python | 3.10、3.11 或 3.12 |
| ffmpeg | 已加入 `PATH` |
| 显卡 | 推荐支持 CUDA 的 NVIDIA 显卡；CPU 也能用，但慢很多 |
| 磁盘 | 模型约 450 MB（Kokoro 约 313 MB，OCR 约 120 MB），可选的中文声音另需约 330 MB，另加有声书本身 |
| 手机 | 任意 Android 8.0（API 26）及以上的手机 |

## 安装（电脑）

请先安装 Python 和 ffmpeg（见[系统要求](#系统要求)），然后在 PowerShell 中运行：

```powershell
git clone https://github.com/Fgkl10/epub2ear.git
cd epub2ear
powershell -ExecutionPolicy Bypass -File install.ps1
```

`install.ps1` 会先检查电脑，在做任何改动之前告诉你缺少什么。然后把所有内容安装到此文件夹的 `.venv` 中：PyTorch（有 NVIDIA 显卡时约 2.5 GB，否则安装较小的 CPU 版），以及 `constraints.txt` 中固定版本的依赖包。`-CheckOnly` 只检查不安装，`-Cpu` 选择 CPU 版。`-ExecutionPolicy Bypass` 只对这一次运行有效。如需手动安装，见[使用指南](docs/guide.zh-CN.md#手动安装)。

**更新：** 先安装最新的应用（见[获取 APK](#获取-apk)）。然后停止服务器，运行 `git pull`，再次运行同一条 `install.ps1` 命令。要从当前服务器在线播放或显示电脑上的封面，需要 0.9.0 或更高版本的应用；旧版应用仍然可以下载。如果浏览器中已打开网页，请刷新。

**可选：** [扫描版 PDF 的 OCR](docs/guide.zh-CN.md#扫描版-pdf-的-ocr)、[更好的中文声音](docs/guide.zh-CN.md#更好的中文声音)、[更多 Kokoro 声音](docs/guide.zh-CN.md#更多-kokoro-声音)，以及 [Piper](docs/guide.zh-CN.md#piper) 和 [Azure](docs/guide.zh-CN.md#azure-ai-语音) 语音引擎。

## 快速上手

双击 **`start.bat`**，它会启动服务器并在浏览器中打开 <http://localhost:8000>。使用期间请保持它的窗口打开，在窗口中按 Ctrl+C 可停止服务器。也可以在终端中启动，并加上需要的[参数](docs/guide.zh-CN.md#命令行用法)：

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

## 连接手机

1. 启动 `epub2ear-server`，在电脑上打开 <http://localhost:8000>。
2. 在[应用](#获取-apk)中扫描该页面上的二维码。二维码包含服务器地址和访问令牌；没有令牌时 API 返回 `401`。电脑自己的浏览器不需要令牌。
3. **防火墙：** 为手机所用的网络放行服务器端口（默认 8000）的入站 TCP 连接。

**手机连不上电脑？** 有些路由器会隔离 Wi-Fi 设备（“AP 隔离”）。这时可以用 [ZeroTier](https://www.zerotier.com/)
等 VPN 把两台设备连起来，然后在页面上展开 **其他地址**，选择 VPN 地址（或输入地址后点 **显示二维码**），再扫描一次。

**安全：** 服务器使用未加密的 HTTP。能够监听网络流量的人可以看到访问令牌和你的图书，还能用令牌删除图书。所有已配对的设备共用一个令牌。
请只在可信任的网络中使用，或通过 ZeroTier 等会加密流量的 VPN 使用，切勿将端口开放到互联网。如果不用手机，请用 `--host 127.0.0.1` 启动。

## 获取 APK

从[最新版本](https://github.com/Fgkl10/epub2ear/releases/latest)下载 `epub2ear-<版本>.apk`，复制到手机上并打开。需要允许打开它的那个应用“安装未知应用”。无需自己编译。
所有 APK 都使用本项目的密钥签名，所以新版本可以直接覆盖安装旧版本，下载的书和设置都会保留。

上次发布之后 `master` 的最新构建在
[Actions → APK](https://github.com/Fgkl10/epub2ear/actions/workflows/apk.yml)：打开最近一次运行，下载其中的构建产物（一个内含 APK 的 zip，需要登录 GitHub）。
它的版本号（例如 `0.8.0-3-gabc1234`）表示 0.8.0 之后的第 3 个提交，由提交 `abc1234` 构建。

使用指南介绍了[通过 USB 安装](docs/guide.zh-CN.md#通过-usb-安装)、[使用应用](docs/guide.zh-CN.md#使用)和[后台播放](docs/guide.zh-CN.md#后台播放)。本应用**不使用任何 Google 服务**（二维码扫描用的是 ZXing），因此在没有 Google Play 的手机上也能正常使用。

## 常见问题

| 问题 | 解决办法 |
|---|---|
| 手机提示无法连接电脑 | 检查 8000 端口的防火墙规则，确认两台设备在同一网络，或者使用 VPN 地址（见[连接手机](#连接手机)） |
| “电脑拒绝了此配对码” | 令牌已更换（`--new-token`），请重新扫描二维码 |
| 熄屏后播放停止 | 见[后台播放](docs/guide.zh-CN.md#后台播放) |
| 转换很慢 | 检查 PyTorch 是否识别到显卡：`python -c "import torch; print(torch.cuda.is_available())"` |

书被拒绝、上传的文件太大、扫描版 PDF 或更新后出错等问题，见[更多常见问题](docs/guide.zh-CN.md#更多常见问题)。

## 更多文档

- [使用指南](docs/guide.zh-CN.md)：手动安装、可选部分、命令行、配置、Android 应用和界面语言。
- [开发文档](docs/development.md)（英文）：项目结构、测试、编译应用、发布和路线图。
- [API](desktop/docs/api.md)（英文）：HTTP API 的路由。服务器运行时，API 文档在 <http://localhost:8000/docs>。

## 许可证

源代码以 [MIT 许可证](LICENSE)发布。

第三方组件遵循各自的许可证。Kokoro-82M 和 Kokoro-82M-v1.1-zh 模型为 Apache-2.0。部分 Python 依赖为 **AGPL-3.0**，主要是
[PyMuPDF](https://pymupdf.readthedocs.io/) 和 [EbookLib](https://github.com/aerkalov/ebooklib)。用于读取 AZW3 和 MOBI 的 [mobi](https://github.com/iscc/mobi)（KindleUnpack）为 **GPL-3.0-only**。
如果你要分发打包后的版本，请确认这些条款适合你的用途。可选的 Piper 引擎（`requirements-piper.txt`）为 **GPL-3.0**，不属于本项目；每个 Piper 声音另有自己的许可，见其模型卡。
