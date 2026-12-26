# epub2ear 使用指南

[English](guide.md) · **简体中文** · [繁體中文](guide.zh-TW.md)

本指南介绍 [README](../README.zh-CN.md) 中没有的详细内容。安装 epub2ear、转换第一本书和连接手机，请先看 README。

## 目录

- [手动安装](#手动安装)
- [可选部分](#可选部分)
- [命令行用法](#命令行用法)
- [配置](#配置)
- [Android 应用](#android-应用)
- [界面语言](#界面语言)
- [更多常见问题](#更多常见问题)

## 手动安装

`install.ps1` 会自动完成这些步骤（见[安装](../README.zh-CN.md#安装电脑)）。如需手动安装，请在项目文件夹中使用 Python 3.10、3.11 或 3.12 运行：

```powershell
py -3.10 -m venv .venv
.venv\Scripts\pip install torch==2.6.0+cu124 --index-url https://download.pytorch.org/whl/cu124   # 先安装带 CUDA 的 PyTorch
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\pip install -e .            # 安装 epub2ear-server、epub2ear-normalize 和 epub2ear-convert 命令
```

模型会在首次使用时下载到项目内的 `models/` 文件夹。设置 `HF_HOME` / `DOCTR_CACHE_DIR` 可以把它们放到别处。

## 可选部分

### 扫描版 PDF 的 OCR

```powershell
# 扫描版 PDF 的 OCR（docTR，保留 CUDA 版 PyTorch）
.venv\Scripts\pip install -r requirements-ocr.txt

# 中文扫描版 PDF 的 OCR（PaddleOCR，使用独立的虚拟环境，约 4 GB）。
# 更简单：在电脑端网页的 ⚙ 设置 ▸ 中文 OCR ▸ 下载（也可在那里删除）。手动安装：
python -m venv .venv-ocr-zh
.venv-ocr-zh\Scripts\pip install -r requirements-ocr-zh.txt
```

中文 OCR 在独立的虚拟环境 `.venv-ocr-zh` 中运行 PaddleOCR，因为它的依赖包与主环境冲突；服务器只在读取中文扫描版时才启动它。需要 NVIDIA 显卡（CUDA 12.6）才够快：每页约 1–3 秒，只用 CPU 时每页约一分钟。“设置”中的下载在找到 NVIDIA 驱动时安装 GPU 版，否则安装 CPU 版（`requirements-ocr-zh-cpu.txt`）。设置 `EPUB2EAR_OCR_ZH_PYTHON` 可以使用其他位置的 Python，此时“设置”不会改动那个安装。

### 更好的中文声音

中文书无需额外安装，使用 Kokoro 自带的 8 个普通话声音即可朗读。想要明显更好的声音，打开网页右上角的 **⚙ 设置**，找到 **更好的中文声音（Kokoro v1.1-zh）**，点 **安装**（下载约 330 MB，也会多占一些显存）。之后中文声音列表会显示它的 100 个声音。点 **移除** 可以再删掉。

### 更多 Kokoro 声音

Kokoro 有 28 个英语声音，声音列表一开始只提供其中 14 个。在 **⚙ 设置** ▸ **Kokoro 声音** 里勾选你想要的声音；勾选前可以按 ▶ 试听。

### Piper

[Piper](https://github.com/OHF-Voice/piper1-gpl) 是第二个本地引擎，不需要 GPU，在 CPU 上合成一章的时间远少于朗读时长。把它装进同一个 venv，然后重启服务器：

```powershell
.venv\Scripts\pip install -r requirements-piper.txt
```

然后打开 **⚙ 设置**，在 **语音引擎** 里选 **Piper**（或用 `--tts piper` 启动），下面会出现 **Piper 声音**。在那里下载你想要的声音（约 30 个英语（美国、英国）和中文声音，每个 60–120 MB）。下载第一个声音之前，书可以清理，但不能转换。你自己的 Piper 声音（`.onnx` 及其 `.onnx.json`）放进 `models/piper/` 也会按文件名列出。

Piper 是 **GPL-3.0** 软件。本项目不附带 Piper：由你自己安装，只有选中 Piper 时应用才会加载它，所以本项目仍是 MIT 许可。每个声音另有自己的许可，显示在声音旁边，并附有模型卡链接；有些声音仅限非商业或研究用途。

### Azure AI 语音

**实验性：尚未在真实服务上测试。** 想用微软的云端神经网络声音代替 Kokoro，先在 Azure 门户创建一个语音资源，然后在启动服务器前设置它的密钥和区域：

```powershell
$env:AZURE_SPEECH_KEY = "<你的密钥>"
$env:AZURE_SPEECH_REGION = "eastasia"
epub2ear-server
```

然后在网页右上角 **⚙ 设置** 的 **语音引擎** 里选 **Azure AI Speech**（或用 `--tts azure` 启动）。提供英语（美国、英国）和中文（大陆、台湾）的神经网络声音。注意：使用 Azure 时，**书的文字会发送给微软**，并按字符计费（免费额度每月约 50 万字符，超出后约每百万字符 15 美元，大约一本书）。已合成的句子会缓存，所以取消后继续转换不会重复计费。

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

每本转换好的书是一个文件夹 `library/<book_id>/`，每章一个 AAC 音频文件（`ch000.m4a`、`ch001.m4a`……），外加一个
`book.json` 清单。清单列出章节及其句子的 `start_ms` / `end_ms`，所以时间对齐不需要强制对齐（forced alignment）。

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

## Android 应用

下载和安装应用，见[获取 APK](../README.zh-CN.md#获取-apk)。

### 通过 USB 安装

除了把 APK 复制到手机上，也可以用 adb 安装。打开*开发者选项*（设置 → 关于手机 → 连续点按 **版本号** 7 次），开启 **USB 调试**，连接数据线，然后运行下面的命令，把路径换成你下载的 APK：

```powershell
adb install -r path\to\epub2ear.apk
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
- **转换通知：** 应用会在通知中显示转换进度，并在转换完成或失败时提醒你。点按“转换完成”通知上的**下载**，只会下载这次转换的章节
  （如果转换的是整本书，或电脑上的版本较旧，则会下载手机上缺少或有更新的所有章节）。应用会跟踪在应用中开始的转换，
  以及打开**转换**页面时看到的其他转换。请允许本应用发送通知。手机可能会延迟通知或下载，或停止检查，例如为了省电（见下文），
  重新打开应用后可能会继续。如果转换过程中电脑上的服务器重启，则不会有通知。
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

## 界面语言

| | English | 简体中文 | 繁體中文 |
|---|:---:|:---:|:---:|
| Android 应用 | ✓ | ✓ | ✓ |
| 网页 | ✓ | ✓ | ✓ |
| README 和本指南 | ✓ | ✓ | ✓ |
| 朗读（声音） | ✓ | ✓（普通话） | ✓（普通话） |

- **Android：** 应用跟随手机的系统语言。想换成其他语言，请在应用内打开 **设置 → 语言**。小米等隐藏了系统“应用语言”页面的手机也可以使用。此功能已在 Android 14 上测试；Android 8–12 尚未测试，在这些版本上下载通知可能仍显示手机的系统语言。
- **网页：** 跟随浏览器语言，也可以用顶部的语言下拉菜单（English / 简体中文 / 繁體中文）切换，浏览器会记住你的选择。
- **书籍：** 支持英文和中文，从正文识别。繁体中文书用普通话朗读，屏幕上的文字仍是繁体。如果所选声音不会说这本书的语言，会换成该语言的默认声音。
- **声音名称：** 网页和应用用各自的界面语言描述每个声音，例如“Nicole · 美式英语女声，低沉，舒缓（af_nicole）”。“低沉/明亮”和“舒缓/轻快”是测量每个声音的音高和语速得出的，与同一模型、同一语言、同一性别的其他声音相比较；居中的声音不加描述。
- 来自电脑的消息（错误详情、清理报告条目）目前仍是英文。

## 更多常见问题

连接、播放和速度方面的问题，见 README 的[常见问题](../README.zh-CN.md#常见问题)。

| 问题 | 解决办法 |
|---|---|
| 转换过程中电脑进入睡眠 | 在 Windows 上，服务器在清理或转换时会让电脑保持唤醒，最后一次转换结束后还会再保持 30 分钟，方便手机下载（屏幕仍可关闭）。下载时间更长也不会延长这段时间。请接通电源，因为使用电池时 Windows 仍可能让电脑睡眠。合上盖子或选择“睡眠”也可能中断工作；命令行工具不会让电脑保持唤醒 |
| 书被判定为“不是英文或中文” | 目前只有英文和中文声音。如果书确实是其中一种语言，可在命令行使用 `--ignore-language` |
| 提示 “The upload is too large”（上传的文件太大） | 启动服务器时提高上限，例如 `--max-upload-mb 2048` |
| AZW3 或 MOBI 书被拒绝 | 不支持有 DRM 保护的书、KFX 格式和 Print Replica（固定版面）的书 |
| 更新后 `epub2ear-normalize` 提示 “cannot import name 'main'” | 重新运行 `install.ps1`（或 `.venv\Scripts\pip install -e .`） |
| 更新后提示 “No module named 'mobi'” | 停止服务器，重新运行 `install.ps1`（或 `.venv\Scripts\pip install -r requirements.txt`） |
| 扫描版 PDF 没有文字 | 安装 `requirements-ocr.txt`，并把 OCR 设为 **始终** |
| 中文扫描版被拒绝或出现乱码 | 把扫描语言设为 **中文**，并安装中文 OCR（⚙ 设置 ▸ 中文 OCR ▸ 下载） |
