"""Simplified Chinese (简体中文) templates for `taslation.messages` (see `taslation.message_texts`): 您, as the window;
its buttons as the window names them (“停止”). Counts take a measure word with spaces around
the number (“{bubbles} 个气泡”), as in the window.

Machine-translated; no native review."""

TEMPLATES: dict[str, str] = {
    "batch.reply_unusable": "无法使用模型的回复",
    "batch.note_gave_up": "{units} 个页面单元多次失败后已放弃；将在阅读该页时翻译",
    "batch.note_retry_failed": "{bubbles} 行的请求失败（{error}）；分成两半重试",
    "batch.note_retry_unusable": "{bubbles} 行的请求返回的结果无法使用；分成两半重试",
    "batch.note_unit_failed": "页面单元 {unit}：{error}；将在阅读该页时翻译",
    "batch.note_incomplete": "{units} 个页面单元中有 {incomplete} 个返回不完整；正在重新请求这些单元",
    "batch.note_unit_incomplete": "页面单元 {unit}：译文不完整；缺少的部分将在阅读该页时翻译",
    "viewer.gone": "TASlation 看不到查看器窗口。请确认窗口已打开且未最小化。",
    "viewer.no_area": "TASlation 看不到查看器窗口。请确认窗口已打开且未最小化。",
    "viewer.windows_only": "窗口捕获仅在 Windows 上可用",
    "viewer.api_failed": "TASlation 看不到查看器窗口。请确认窗口已打开且未最小化。",
    "viewer.window_api_failed": "TASlation 看不到查看器窗口。请确认窗口已打开且未最小化。",
    "viewer.empty_rect": "TASlation 看不到查看器窗口。请确认窗口已打开且未最小化。",
    "viewer.error": "{detail}",
    "viewer.wayland_full_screen": "请让查看器占满整个屏幕：在 Wayland 下，TASlation 只在查看器占满屏幕时读取它。",
    "viewer.wayland_asking": "请在桌面的共享对话框中选择查看器窗口。",
    "viewer.wayland_stopped": "查看器窗口已不再共享。请在 TASlation 中重新选择查看器以共享它。",
    "viewer.wayland_not_shared": "没有共享任何窗口。请在 TASlation 中重新选择查看器以共享它。",
    "viewer.wayland_no_portal": "此桌面没有屏幕共享门户，而 TASlation 在 Wayland 下需要它。",
    "viewer.wayland_no_window_source": "此桌面只能共享整个屏幕，不能共享单个窗口，而 TASlation 在 Wayland 下需要共享窗口。",
    "viewer.wayland_share_failed": "桌面没有共享该窗口。请在 TASlation 中重新选择查看器以再试一次。",
    "viewer.wayland_asking_both": "请在桌面的共享对话框中选择查看器窗口；除非查看器将占满整个屏幕，否则请同时选择它所在的屏幕。",
    "viewer.wayland_asking_screen": "请在桌面的共享对话框中选择查看器所在的屏幕：TASlation 只在那里查找其窗口的位置。",
    "viewer.wayland_fill_or_share": "请让查看器占满整个屏幕，或在 TASlation 中重新选择查看器，以同时共享它所在的屏幕：TASlation 随后会在那里找到它的窗口。",
    "viewer.wayland_not_found": "TASlation 在共享的屏幕上找不到查看器窗口。请检查它是否在该屏幕上，且没有被任何东西遮挡。",
    "viewer.wayland_screen_only": "只共享了屏幕，没有共享查看器窗口。请在 TASlation 中重新选择查看器，并在对话框中选择它的窗口。",
    "viewer.wayland_screen_unseen": "TASlation 收不到共享屏幕的画面，因此无法在该屏幕上找到查看器的窗口。请让查看器占满整个屏幕：TASlation 随后会在没有屏幕画面的情况下读取它。",
    "pipeline.stage_finding": "正在查找气泡...",
    "pipeline.stage_reading": "正在读取文字 {done}/{total}...",
    "pipeline.stage_translating": "正在用 {translator} 翻译 {bubbles} 个气泡...",
    "pipeline.stage_rendering": "正在绘制页面...",
    "pipeline.no_translator": "未配置翻译器",
    "pipeline.cancelled": "已取消",
    "pipeline.from_cache": "已显示以前翻译的 {bubbles} 行。",
    "pipeline.translated": "已翻译 {bubbles} 行，用时 {seconds:.0f} 秒。",
    "pipeline.to_review": "有 {review} 处值得看一下：“检查 > 检查译文（页面）...”。",
    "pipeline.page_error": "{error}",
    "pipeline.no_content": "在查看器中找不到页面。请确认书已打开，或使用“文件 > 手动设置读取区域...”。",
    "ollama.unreachable": "TASlation 无法连接翻译程序。请稍后按“翻译”；它会自动启动。",
    "ollama.model_missing": "未安装翻译模型 {model}。请再次运行 install.cmd 进行安装。",
    "ollama.http_error": "翻译程序拒绝了请求（{status}）。请按“翻译”重试；如果反复出现，请重启电脑。",
    "ollama.timeout": "翻译用时过长。请按“翻译”重试。",
    "ollama.connection_failed": "翻译程序不再响应。请按“翻译”重试。",
    "ollama.bad_json": "翻译程序给出的回答 TASlation 无法使用。请按“翻译”重试。",
    "ollama.reported_error": "翻译程序给出的回答 TASlation 无法使用。请按“翻译”重试。",
    "ollama.broke_off": "翻译程序给出的回答 TASlation 无法使用。请按“翻译”重试。",
    "ollama.bad_answer": "翻译程序给出的回答 TASlation 无法使用。请按“翻译”重试。",
    "ollama.not_loopback": "翻译程序的地址必须是本机回环（loopback）的 http 地址，收到的是：“{url}”",
    "ollama.slow": "翻译程序响应较慢（可能仍在加载）。“停止”可取消此页。",
    "ollama.no_answer": "翻译程序 {seconds:.0f} 秒没有响应，TASlation 正在重新询问。",
    "ollama.restarting": "翻译程序仍无响应，TASlation 正在重新启动它...",
    "ollama.not_answering": "这台电脑上的翻译程序没有响应。请重新启动它（或重新启动 TASlation），然后按“翻译”。",
    "ollama.loaded": "翻译已就绪。",
    "ollama.loading": "正在准备翻译...",
    "ollama.gpu_unusable": "翻译程序无法使用显卡（显卡驱动可能太旧），因此翻译在处理器上运行，速度较慢。",
    "translator.failed": "{detail}",
    "ocr.model_missing": "缺少读取日文的部分。请双击 TASlation 文件夹中的 install.cmd。已翻译的页面仍可显示。",
    "ocr.error": "{detail}",
    "ocr.one_reader": "日文读取正以基础方式运行。双击 install.cmd 可以读得更好。",
    "layout.classical": "画面上的文字正以基础方式查找。双击 install.cmd 可以找到更多。",
    "health.ollama_not_installed": "翻译程序尚未安装。请双击 TASlation 文件夹中的 install.cmd。",
    "health.ollama_no_answer": "翻译程序没有启动。请重启电脑，然后重新打开 TASlation。已翻译的页面仍可阅读。",
    "health.engine_library_missing": "翻译程序无法启动：缺少系统库 {library}。请用系统的软件包管理器安装它，然后重新打开 TASlation。已翻译的页面仍可阅读。",
    "health.ocr_missing": "缺少读取日文的部分。请双击 TASlation 文件夹中的 install.cmd。已翻译的页面仍可显示。",
    "pipeline.no_text": "此页没有文字。",
    "rename.unreadable": "无法读取 {path}。请将其移出 {folder}，然后重试。",
    "rename.busy": "目前无法打开 {path}。请关闭占用它的程序，然后重试。",
    "rename.in_way": "{path} 挡住了去路。请将其移出 {folder}，然后重试。",
    "rename.no_name": "该名称不能指代一本书；请给书起一个专属的名称。",
    "rename.same_name": "这本书已经叫 {book} 了。",
    "store.protected": "已保护 {files} 个保存的文件：今后只有这个 Windows 用户能在这台电脑上打开它们。",
    "store.not_protected": "还有 {files} 个保存的文件未能保护：另一个程序正在使用它们。TASlation 会在下次启动时再试。",
    "store.not_here": "有 {files} 个保存的文件无法由这个 Windows 用户在这台电脑上打开：它们由另一个 Windows 用户或在另一台电脑上保存，或已损坏。TASlation 绝不会覆盖它们：这样的书会从头开始，原文件改名后保留在旁边。要把某本书的译文带到这里，请在保存它的地方导出（文件 > 翻译书架... > 导出译文...），再在这里导入该文件（导入...）。",
    "store.set_aside": "这本书的一个保存的文件无法由这个 Windows 用户在这台电脑上打开：它由另一个 Windows 用户或在另一台电脑上保存，或已损坏。它已保留为 {path}，这本书在这里从头开始。要把译文带到这里，请在保存它的地方导出（文件 > 翻译书架... > 导出译文...），再在这里导入该文件（导入...）。",
    # the translation model the target language chooses (translate/models.py, translate/plamo.py)
    "translator.model_missing": "未安装此语言的翻译模型 {name}。请再次运行 install.cmd 进行安装。",
    "translator.other_model": "未安装此语言的翻译模型 {name}；暂时使用 {used} 翻译。要安装 {name}，请再次运行 install.cmd。",
    "plamo.cannot_write": "设置中选择的模型无法翻译成此语言。请从设置文件中删除 translator_model，TASlation 会自动选择合适的模型。",
}

# Linux and macOS: the codes whose text above names install.cmd, as said where TASlation is installed again with
# install.sh, run in a terminal in its folder (`taslation.messages.TEMPLATES_ELSEWHERE`, `taslation.systemtexts`)
TEMPLATES_ELSEWHERE: dict[str, str] = {
    "ollama.model_missing": "未安装翻译模型 {model}。要安装它，请在 TASlation 文件夹中打开终端，再次运行 ./install.sh。",
    "translator.model_missing": "未安装此语言的翻译模型 {name}。要安装它，请在 TASlation 文件夹中打开终端，再次运行 ./install.sh。",
    "translator.other_model": "未安装此语言的翻译模型 {name}；暂时使用 {used} 翻译。要安装 {name}，请在 TASlation 文件夹中打开终端，再次运行 ./install.sh。",
    "ocr.model_missing": "缺少读取日文的部分。请在 TASlation 文件夹中打开终端，运行 ./install.sh。已翻译的页面仍可显示。",
    "ocr.one_reader": "日文读取正以基础方式运行。在 TASlation 文件夹中打开终端并运行 ./install.sh，可以读得更好。",
    "layout.classical": "画面上的文字正以基础方式查找。在 TASlation 文件夹中打开终端并运行 ./install.sh，可以找到更多。",
    "health.ollama_not_installed": "翻译程序尚未安装。请在 TASlation 文件夹中打开终端，运行 ./install.sh。",
    "health.ocr_missing": "缺少读取日文的部分。请在 TASlation 文件夹中打开终端，运行 ./install.sh。已翻译的页面仍可显示。",
}

# Linux and macOS: the codes whose text above names a part of Windows (the PC, a Windows user), as said there
# (`taslation.messages.TEMPLATES_WORDS`, `taslation.systemtexts`); macOS's own words after them
TEMPLATES_WORDS: dict[str, str] = {
    "ollama.http_error": "翻译程序拒绝了请求（{status}）。请按“翻译”重试；如果反复出现，请重启电脑。",
    "health.ollama_no_answer": "翻译程序没有启动。请重启电脑，然后重新打开 TASlation。已翻译的页面仍可阅读。",
    "store.protected": "已保护 {files} 个保存的文件：今后只有这个用户能在这台电脑上打开它们。",
    "store.not_here": "有 {files} 个保存的文件无法由这个用户在这台电脑上打开：它们由另一个用户或在另一台电脑上保存，或已损坏。TASlation 绝不会覆盖它们：这样的书会从头开始，原文件改名后保留在旁边。要把某本书的译文带到这里，请在保存它的地方导出（文件 > 翻译书架... > 导出译文...），再在这里导入该文件（导入...）。",
    "store.set_aside": "这本书的一个保存的文件无法由这个用户在这台电脑上打开：它由另一个用户或在另一台电脑上保存，或已损坏。它已保留为 {path}，这本书在这里从头开始。要把译文带到这里，请在保存它的地方导出（文件 > 翻译书架... > 导出译文...），再在这里导入该文件（导入...）。",
}
TEMPLATES_MAC_WORDS: dict[str, str] = {
    "ollama.http_error": "翻译程序拒绝了请求（{status}）。请按“翻译”重试；如果反复出现，请重新启动 Mac。",
    "health.ollama_no_answer": "翻译程序没有启动。请重新启动 Mac，然后重新打开 TASlation。已翻译的页面仍可阅读。",
}

# in an installed package (`taslation.messages.TEMPLATES_PACKAGED`): no install.cmd there
TEMPLATES_PACKAGED: dict[str, str] = {
    "ollama.model_missing": "未安装翻译模型 {model}。请关闭 TASlation 后重新启动：届时会提供下载。",
    "translator.model_missing": "未安装此语言的翻译模型 {name}。可通过“文件 > 下载模型”安装。",
    "translator.other_model": "未安装此语言的翻译模型 {name}；暂时使用 {used} 翻译。可通过“文件 > 下载模型”安装 {name}。",
    "ocr.model_missing": "缺少读取日文的部分。请关闭 TASlation 后重新启动：届时会提供下载。已翻译的页面仍可显示。",
    "ocr.one_reader": "日文读取正以基础方式运行。请关闭 TASlation 后重新启动：届时会提供下载所缺的部分。",
    "layout.classical": "画面上的文字正以基础方式查找。",
    "health.ollama_not_installed": "TASlation 的文件中缺少翻译程序。请在“设置 > 应用”中修复或重新安装 TASlation。",
    "health.ocr_missing": "缺少读取日文的部分。请关闭 TASlation 后重新启动：届时会提供下载。已翻译的页面仍可显示。",
}
