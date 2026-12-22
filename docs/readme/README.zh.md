# TASlation

[English](../../README.md) · [日本語](../../README.ja.md) · [Español](README.es.md) · [Português (Brasil)](README.pt.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · [Italiano](README.it.md) · [Nederlands](README.nl.md) · [Polski](README.pl.md) · [Русский](README.ru.md) · [Türkçe](README.tr.md) · [Bahasa Indonesia](README.id.md) · [Tiếng Việt](README.vi.md) · [简体中文](README.zh.md) · [繁體中文](README.zh-tw.md) · [한국어](README.ko.md) · [ไทย](README.th.md)

本文为机器翻译，未经母语者审校（Machine-translated; no native review.）。日文文本 [README.ja.md](../../README.ja.md) 为原文，两者不一致时以日文为准。本文链接的手册、安装说明和法律定位均为英文。

**在自己的电脑上，边翻译边阅读自己的漫画的工具**

TASlation（Tool Assisting Self-translation of manga）读取您的查看器正在显示的漫画页面，在这台电脑上翻译，并把译文叠加显示在查看器的页面上。TASlation 没有自己的窗口，只有查看器上方的一个透明层和页面旁边的两个窗格。

* **没有上限**：页数和次数都没有上限，也不需要账户。
* **不离开您的电脑**：页面、台词以及您读过什么，都不会离开这台电脑。
* **照常阅读**：在平常的查看器里，用平常的按键翻页即可。

https://github.com/user-attachments/assets/5c046a79-19c0-4df8-aae2-bd92cf994990

上面视频中的页面来自 [OpenMantra 数据集](https://github.com/mantra-inc/open-mantra-dataset)（Mantra Inc. 发布；Hinami, Ishiwatari, Yasuda, Matsui，“Towards Fully Automated Manga Translation”，AAAI 2021）收录的《バルーンドリーム》（朽鷹みつき 著），该数据集以 [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/)（署名—非商业性使用）提供（视频中有改动）。

## 功能

* **实时翻译**：在查看器中翻页后，页面上的气泡会按阅读顺序（从右上角的气泡开始）当场替换为译文。在推荐配置下，从翻页到第一个气泡约 0.8 秒（双页显示时也一样），之后翻译的速度一般比阅读速度更快。
* **叠加在查看器上**：译文以透明层的形式显示在查看器所显示的页面上。按键照样传给查看器，所以翻页方式仍是查看器自己的（TASlation 只接收少数几个按键：F2 显示或隐藏译文，Shift+F2 翻译页面，Ctrl+F2 打开菜单；编辑时，Insert 添加要翻译的位置，Delete 删除所选区域，Ctrl+Z 和 Ctrl+Y 撤销和重做。可在“工具”→“快捷键...”中更改）。在左侧窗格中勾选“读者模式”后，点击和滚轮也都会传给查看器。在读者模式下，把指针停在译文上，只有那个气泡会显示原文，旁边的窗格会显示原文和译文，可以复制或重新翻译。
* **后台翻译**：译文完成前就翻过去的页面，也会在后台继续读取和翻译（查看器显示了 0.8 秒以上的页面）。回到那一页时，译文已经准备好了。进度显示在右侧窗格中。
* **没有上限**：无论读多少页、重新翻译多少次，都是免费的。没有账户，也没有次数配额。
* **完全本地**：读取和翻译都在这台电脑内进行，页面和译文都不会发送到外部。读过什么的记录只存在于这台电脑上。也不会对 AI 进行追加训练。
* **任何查看器**：通过截取查看器窗口的屏幕画面来读取。凡是能截图的查看器都支持。TASlation 既不会向查看器发送按键或点击，也不会移动查看器的窗口。
* **多语言**：可翻译成 20 种语言（英语、西班牙语、葡萄牙语（巴西）、法语、德语、意大利语、俄语、波兰语、荷兰语、土耳其语、印度尼西亚语、越南语、泰语、简体中文、繁体中文、韩语、阿拉伯语、希伯来语、印地语、孟加拉语）。窗格和对话框支持 17 种语言。
* **准确的翻译**：文字由 3 个 OCR 模型读取，读取结果不一致时，采用与另外 2 个最接近的结果。文字擦除分两种方式（白色气泡用纸张的颜色填充；画面上的文字则由图像修复模型 LaMa 补全画面）。翻译使用翻译专用模型 PLaMo 3 Translate 2B，并向其提供前面页面的上下文以及名字和术语的词典。在细长的竖向气泡中横排放不下的译文，会把行旋转 90 度，沿着气泡排列。不会为了放得下而缩短译文。能识别出的手写拟声词会作为拟声词排版。
* **翻译编辑工具**：启动时处于编辑状态，可以直接在查看器上修改（只阅读时请切换到“读者模式”）。单击选择区域，拖动可移动或改变大小，双击打开区域编辑器，按 Delete 删除，指针停在上面时可以看到原文。可以添加区域、调整阅读顺序、改写译文、指定字体、粗体和斜体、指定画在画面上的文字的擦除方式和新文字的效果、使用名字和术语的词典（系列词典）、查找和替换。译文和系列词典可以导出为 `.mangamod` 文件，也可以从这些文件导入。更改可以用“编辑”→“撤销”（Ctrl+Z）撤回。
* **免费**：作者不通过本程序获得任何收益。免费，没有广告，不接受捐赠，也没有付费版。
* **在普通电脑上运行**：显存 6 GB 的 NVIDIA GPU 即可运行。4 GB 的 GPU 上，除第 3 个 OCR 模型外全部在 GPU 上运行（未在 4 GB 的 GPU 上试过）。没有 GPU 也能运行，但双页的画面约需 4 倍的时间。

## 不做的事

TASlation 没有以下功能：

* 保存页面图像
* 自动操作查看器
* 解除截屏保护

## 安装

1. [下载 ZIP](https://github.com/tamachi955/taslation/archive/refs/heads/main.zip) 并全部解压。
2. 双击 `install.cmd`。
3. 在查看器中打开书，从“开始”菜单的“TASlation”启动。退出时，使用左侧窗格的“文件”→“退出”，或任务栏上 TASlation 的按钮。

问题（翻译的目标语言、是否同意模型的许可证等）会在开始时一并询问。之后大约 15～60 分钟完成。

### 更新

在左侧窗格中选择“帮助”→“检查更新...”，然后点击“立即更新”。或者下载新的 ZIP，关闭 TASlation 后双击 `update.cmd`。0.8.1 及更早版本的 TASlation，请用 ZIP 更新一次。

从 TASlation 1.x 更新到 2.0.0 及以后版本后无法还原。由于 2.0.0 不使用 Ollama，此次更新会从 Ollama 中删除 TASlation 的模型。因此，在做任何更改之前会确认一次。

### 卸载

双击 `uninstall.cmd`，完成后删除文件夹。

### Linux 和 macOS（试验性）

Linux 和 macOS 版 TASlation 在 2.8.0 中是试验性的。只在 GitHub 托管的机器上、只用处理器验证过：完整的测试套件，以及用替代查看器在使用 X11 的 Linux、使用 Wayland 的 Linux（GNOME，查看器窗口处于任何状态）和 macOS 上从头到尾运行程序。还没有在真实的 Linux 电脑或真实的 Mac 上运行过，也没有在它们的 GPU 上运行过。经过验证的系统是 Windows。

1. 下载 ZIP 并全部解压，在终端中进入该文件夹，运行 `bash install.sh`（只用英语显示，不向系统安装任何东西，缺少的东西会告诉你如何获取）。
2. 在 Linux 上，从应用程序菜单中的“TASlation”或用 `./TASlation.sh` 启动（需要 X11 或 Wayland 会话）。在 macOS 上，先给安装程序最后指出的程序授予那里指出的两项权限（屏幕录制和辅助功能），然后双击 `TASlation.command`。在 Mac 上，页面上的按键是 ⌃⌥ 加字母键（⌃⌥S 显示或隐藏译文）。

在 Wayland 下，TASlation 通过桌面的屏幕共享对话框读取查看器。在不发送共享屏幕画面的桌面上，只有查看器占满整个屏幕时才能使用；在 KDE Plasma 上，未能验证普通窗口中的查看器。

用“帮助”→“检查更新...”或 `./update.sh` 更新。其他不同之处以及尚未验证的内容，见 [docs/INSTALL.md](../INSTALL.md)。

## 系统要求

| 项目 | 需要的条件 |
|---|---|
| 操作系统 | Windows 10（版本 1903 及以上）/ 11（64 位）。试验性：Linux（x86-64，X11 或 Wayland 会话）和 macOS 14 及以上（Apple 芯片） |
| GPU | 推荐 NVIDIA 的 GPU（显存 6 GB）。4 GB 或没有 GPU 也能运行 |
| 显卡驱动 | 使用 NVIDIA 的 GPU 时，需要最新的 NVIDIA 驱动（已用 2026 年 12 月的 621.47 确认）。驱动较旧时，在更新之前翻译在处理器上运行 |
| 屏幕 | 推荐 1920×1080 及以上。更小的屏幕或 16:10 的屏幕也能使用。页面旁空间较少时，窗格会变窄 |
| 内存 | 推荐 16 GB |
| 可用磁盘空间 | 约 4.6 GB（含约 1.8 GB 的翻译模型）。有 NVIDIA GPU 的电脑还需约 3.7 GB |
| 网络 | 仅在安装和更新时使用 |
| 查看器 | 显示书籍的应用或浏览器 |

TASlation 启动的翻译程序只在这台电脑内响应 TASlation，关闭 TASlation 后即停止。

使用 NVIDIA 以外厂商的 GPU 时，翻译在该厂商的最新驱动下通过 Vulkan 在该 GPU 上运行。在 Windows 上，页面读取（OCR 和文字擦除）如果通过 TASlation 启动时的检查，也通过 Vulkan 在该 GPU 上运行，否则在处理器上运行。在装有 Intel Arc GPU，或者部分 Radeon RX 7000 / RX 9000 或部分 Ryzen AI 内置 GPU 的电脑上，`install.cmd` 会询问是否使用把页面读取也放到该 GPU 上进行的试验性版本（适用的 GPU 列表见 [docs/INSTALL.md](../INSTALL.md)）。本项目没有在这类硬件上做过任何测量。在设置文件（“工具”→“打开设置文件”）中设为 `translator_device = "cpu"` 后，翻译会在处理器上运行。

窗格变窄后仍然放不下时（例如在显示缩放 200 % 的 16:10 屏幕上全屏显示双页时），可以用“打开菜单”的按键打开菜单。按键可在“工具”→“快捷键...”中查看（未更改时为 Ctrl+F2）。

翻译成葡萄牙语（巴西）和土耳其语时会使用另一个翻译模型（约 2.7 GB），因此需要约 5.5 GB 的可用磁盘空间。

| 处理 | 有 GPU | 无 GPU |
|---|---|---|
| 一屏显示 1 页（约 7 行） | 约 2 秒 | 约 8 秒 |
| 一屏显示 2 页（约 17 行） | 约 4 秒 | 约 18 秒 |

测量环境为 Intel Core i7-9700F、内存 48 GB、GeForce GTX 1660 Ti（6 GB）。

## 文档

* [手册](../MANUAL.md)：使用方法、设置、限制事项
* [安装和运行环境详情](../INSTALL.md)
* [法律定位](../LEGAL.md)：各国概况
* [隐私](../../PRIVACY.md)：留在电脑上的内容，以及何时使用网络（英文）
* [更新日志](../../CHANGELOG.md)

## 许可证

TASlation 的代码采用 MIT 许可证（`LICENSE`）。所使用的项目和模型及其许可证见 [docs/THIRD_PARTY.md](../THIRD_PARTY.md)。3 个 OCR 模型的权重采用 CC BY-NC-SA 4.0，由每个人在安装时自行同意并获取。翻译程序是 llama.cpp 的服务器（MIT 许可证），由安装程序从 llama.cpp 的官方发布下载。

Built with PLaMo：翻译使用 Preferred Networks 的 PLaMo 3 Translate 2B（PLaMo Community License，2026 年 11 月 17 日修订）。葡萄牙语（巴西）和土耳其语使用 Qwen3.5 4B（Apache-2.0）。
