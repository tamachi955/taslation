"""Traditional Chinese (繁體中文, "zh-tw") templates for `taslation.messages` (see `taslation.message_texts`): 您, as
the window; its buttons as the window names them (「停止」). Counts take a measure word with
spaces around the number (「{bubbles} 個氣泡」), as in the window.

Machine-translated; no native review."""

TEMPLATES: dict[str, str] = {
    "batch.reply_unusable": "無法使用模型的回覆",
    "batch.note_gave_up": "{units} 個頁面單元多次失敗後已放棄；將在閱讀該頁時翻譯",
    "batch.note_retry_failed": "{bubbles} 行的請求失敗（{error}）；分成兩半重試",
    "batch.note_retry_unusable": "{bubbles} 行的請求傳回的結果無法使用；分成兩半重試",
    "batch.note_unit_failed": "頁面單元 {unit}：{error}；將在閱讀該頁時翻譯",
    "batch.note_incomplete": "{units} 個頁面單元中有 {incomplete} 個傳回不完整；正在重新請求這些單元",
    "batch.note_unit_incomplete": "頁面單元 {unit}：譯文不完整；缺少的部分將在閱讀該頁時翻譯",
    "viewer.gone": "TASlation 看不到檢視器視窗。請確認視窗已開啟且未最小化。",
    "viewer.no_area": "TASlation 看不到檢視器視窗。請確認視窗已開啟且未最小化。",
    "viewer.windows_only": "視窗擷取僅在 Windows 上可用",
    "viewer.api_failed": "TASlation 看不到檢視器視窗。請確認視窗已開啟且未最小化。",
    "viewer.window_api_failed": "TASlation 看不到檢視器視窗。請確認視窗已開啟且未最小化。",
    "viewer.empty_rect": "TASlation 看不到檢視器視窗。請確認視窗已開啟且未最小化。",
    "viewer.error": "{detail}",
    "viewer.wayland_full_screen": "請讓檢視器佔滿整個螢幕：在 Wayland 下，TASlation 只在檢視器佔滿螢幕時讀取它。",
    "viewer.wayland_asking": "請在桌面的分享對話框中選擇檢視器視窗。",
    "viewer.wayland_stopped": "檢視器視窗已不再分享。請在 TASlation 中重新選擇檢視器以分享它。",
    "viewer.wayland_not_shared": "沒有分享任何視窗。請在 TASlation 中重新選擇檢視器以分享它。",
    "viewer.wayland_no_portal": "此桌面沒有螢幕分享入口，而 TASlation 在 Wayland 下需要它。",
    "viewer.wayland_no_window_source": "此桌面只能分享整個螢幕，不能分享單一視窗，而 TASlation 在 Wayland 下需要分享視窗。",
    "viewer.wayland_share_failed": "桌面沒有分享該視窗。請在 TASlation 中重新選擇檢視器以再試一次。",
    "viewer.wayland_asking_both": "請在桌面的分享對話框中選擇檢視器視窗；除非檢視器將佔滿整個螢幕，否則請一併選擇它所在的螢幕。",
    "viewer.wayland_asking_screen": "請在桌面的分享對話框中選擇檢視器所在的螢幕：TASlation 只在那裡尋找其視窗的位置。",
    "viewer.wayland_fill_or_share": "請讓檢視器佔滿整個螢幕，或在 TASlation 中重新選擇檢視器，以一併分享它所在的螢幕：TASlation 隨後會在那裡找到它的視窗。",
    "viewer.wayland_not_found": "TASlation 在分享的螢幕上找不到檢視器視窗。請檢查它是否在該螢幕上，且沒有被任何東西遮住。",
    "viewer.wayland_screen_only": "只分享了螢幕，沒有分享檢視器視窗。請在 TASlation 中重新選擇檢視器，並在對話框中選擇它的視窗。",
    "viewer.wayland_screen_unseen": "TASlation 收不到分享螢幕的畫面，因此無法在該螢幕上找到檢視器視窗。請讓檢視器佔滿整個螢幕：TASlation 隨後會在沒有螢幕畫面的情況下讀取它。",
    "pipeline.stage_finding": "正在尋找氣泡...",
    "pipeline.stage_reading": "正在讀取文字 {done}/{total}...",
    "pipeline.stage_translating": "正在用 {translator} 翻譯 {bubbles} 個氣泡...",
    "pipeline.stage_rendering": "正在繪製頁面...",
    "pipeline.no_translator": "未設定翻譯器",
    "pipeline.cancelled": "已取消",
    "pipeline.from_cache": "已顯示先前翻譯的 {bubbles} 行。",
    "pipeline.translated": "已翻譯 {bubbles} 行，用時 {seconds:.0f} 秒。",
    "pipeline.to_review": "有 {review} 處值得看一下：「檢查 > 檢查譯文（頁面）...」。",
    "pipeline.page_error": "{error}",
    "pipeline.no_content": "在檢視器中找不到頁面。請確認書已開啟，或使用「檔案 > 手動設定讀取區域...」。",
    "ollama.unreachable": "TASlation 無法連線翻譯程式。請稍後按「翻譯」；它會自動啟動。",
    "ollama.model_missing": "尚未安裝翻譯模型 {model}。請再次執行 install.cmd 進行安裝。",
    "ollama.http_error": "翻譯程式拒絕了要求（{status}）。請按「翻譯」重試；如果反覆出現，請重新啟動電腦。",
    "ollama.timeout": "翻譯用時過長。請按「翻譯」重試。",
    "ollama.connection_failed": "翻譯程式不再回應。請按「翻譯」重試。",
    "ollama.bad_json": "翻譯程式給出的回答 TASlation 無法使用。請按「翻譯」重試。",
    "ollama.reported_error": "翻譯程式給出的回答 TASlation 無法使用。請按「翻譯」重試。",
    "ollama.broke_off": "翻譯程式給出的回答 TASlation 無法使用。請按「翻譯」重試。",
    "ollama.bad_answer": "翻譯程式給出的回答 TASlation 無法使用。請按「翻譯」重試。",
    "ollama.not_loopback": "翻譯程式的位址必須是本機回送（loopback）的 http 位址，收到的是：「{url}」",
    "ollama.slow": "翻譯程式回應較慢（可能仍在載入）。「停止」可取消此頁。",
    "ollama.no_answer": "翻譯程式 {seconds:.0f} 秒沒有回應，TASlation 正在重新詢問。",
    "ollama.restarting": "翻譯程式仍無回應，TASlation 正在重新啟動它...",
    "ollama.not_answering": "這台電腦上的翻譯程式沒有回應。請重新啟動它（或重新啟動 TASlation），然後按「翻譯」。",
    "ollama.loaded": "翻譯已就緒。",
    "ollama.loading": "正在準備翻譯...",
    "ollama.gpu_unusable": "翻譯程式無法使用顯示卡（顯示卡驅動程式可能太舊），因此翻譯在處理器上執行，速度較慢。",
    "translator.failed": "{detail}",
    "ocr.model_missing": "缺少讀取日文的部分。請雙擊 TASlation 資料夾中的 install.cmd。已翻譯的頁面仍可顯示。",
    "ocr.error": "{detail}",
    "ocr.one_reader": "日文讀取正以基礎方式執行。雙擊 install.cmd 可以讀得更好。",
    "layout.classical": "畫面上的文字正以基礎方式尋找。雙擊 install.cmd 可以找到更多。",
    "health.ollama_not_installed": "翻譯程式尚未安裝。請雙擊 TASlation 資料夾中的 install.cmd。",
    "health.ollama_no_answer": "翻譯程式沒有啟動。請重新啟動電腦，然後重新開啟 TASlation。已翻譯的頁面仍可閱讀。",
    "health.engine_library_missing": "翻譯程式無法啟動：缺少系統函式庫 {library}。請用系統的套件管理員安裝它，然後重新開啟 TASlation。已翻譯的頁面仍可閱讀。",
    "health.ocr_missing": "缺少讀取日文的部分。請雙擊 TASlation 資料夾中的 install.cmd。已翻譯的頁面仍可顯示。",
    "pipeline.no_text": "此頁沒有文字。",
    "rename.unreadable": "無法讀取 {path}。請將其移出 {folder}，然後重試。",
    "rename.busy": "目前無法開啟 {path}。請關閉佔用它的程式，然後重試。",
    "rename.in_way": "{path} 擋住了去路。請將其移出 {folder}，然後重試。",
    "rename.no_name": "該名稱不能指稱一本書；請為書取一個專屬的名稱。",
    "rename.same_name": "這本書已經叫 {book} 了。",
    "store.protected": "已保護 {files} 個儲存的檔案：今後只有這個 Windows 使用者能在這台電腦上開啟它們。",
    "store.not_protected": "還有 {files} 個儲存的檔案未能保護：另一個程式正在使用它們。TASlation 會在下次啟動時再試。",
    "store.not_here": "有 {files} 個儲存的檔案無法由這個 Windows 使用者在這台電腦上開啟：它們由另一個 Windows 使用者或在另一台電腦上儲存，或已損毀。TASlation 絕不會覆寫它們：這樣的書會從頭開始，原檔案改名後保留在旁邊。要把某本書的譯文帶到這裡，請在儲存它的地方匯出（檔案 > 翻譯書架... > 匯出譯文...），再在這裡匯入該檔案（匯入...）。",
    "store.set_aside": "這本書的一個儲存的檔案無法由這個 Windows 使用者在這台電腦上開啟：它由另一個 Windows 使用者或在另一台電腦上儲存，或已損毀。它已保留為 {path}，這本書在這裡從頭開始。要把譯文帶到這裡，請在儲存它的地方匯出（檔案 > 翻譯書架... > 匯出譯文...），再在這裡匯入該檔案（匯入...）。",
    # the translation model the target language chooses (translate/models.py, translate/plamo.py)
    "translator.model_missing": "尚未安裝此語言的翻譯模型 {name}。請再次執行 install.cmd 進行安裝。",
    "translator.other_model": "尚未安裝此語言的翻譯模型 {name}；暫時使用 {used} 翻譯。要安裝 {name}，請再次執行 install.cmd。",
    "plamo.cannot_write": "設定中選擇的模型無法翻譯成此語言。請從設定檔中刪除 translator_model，TASlation 會自動選擇合適的模型。",
}

# Linux and macOS: the codes whose text above names install.cmd, as said where TASlation is installed again with
# install.sh, run in a terminal in its folder (`taslation.messages.TEMPLATES_ELSEWHERE`, `taslation.systemtexts`)
TEMPLATES_ELSEWHERE: dict[str, str] = {
    "ollama.model_missing": "尚未安裝翻譯模型 {model}。要安裝它，請在 TASlation 資料夾中開啟終端機，再次執行 ./install.sh。",
    "translator.model_missing": "尚未安裝此語言的翻譯模型 {name}。要安裝它，請在 TASlation 資料夾中開啟終端機，再次執行 ./install.sh。",
    "translator.other_model": "尚未安裝此語言的翻譯模型 {name}；暫時使用 {used} 翻譯。要安裝 {name}，請在 TASlation 資料夾中開啟終端機，再次執行 ./install.sh。",
    "ocr.model_missing": "缺少讀取日文的部分。請在 TASlation 資料夾中開啟終端機，執行 ./install.sh。已翻譯的頁面仍可顯示。",
    "ocr.one_reader": "日文讀取正以基礎方式執行。在 TASlation 資料夾中開啟終端機並執行 ./install.sh，可以讀得更好。",
    "layout.classical": "畫面上的文字正以基礎方式尋找。在 TASlation 資料夾中開啟終端機並執行 ./install.sh，可以找到更多。",
    "health.ollama_not_installed": "翻譯程式尚未安裝。請在 TASlation 資料夾中開啟終端機，執行 ./install.sh。",
    "health.ocr_missing": "缺少讀取日文的部分。請在 TASlation 資料夾中開啟終端機，執行 ./install.sh。已翻譯的頁面仍可顯示。",
}

# Linux and macOS: the codes whose text above names a part of Windows (the PC, a Windows user), as said there
# (`taslation.messages.TEMPLATES_WORDS`, `taslation.systemtexts`); macOS's own words after them
TEMPLATES_WORDS: dict[str, str] = {
    "ollama.http_error": "翻譯程式拒絕了要求（{status}）。請按「翻譯」重試；如果反覆出現，請重新啟動電腦。",
    "health.ollama_no_answer": "翻譯程式沒有啟動。請重新啟動電腦，然後重新開啟 TASlation。已翻譯的頁面仍可閱讀。",
    "store.protected": "已保護 {files} 個儲存的檔案：今後只有這個使用者能在這台電腦上開啟它們。",
    "store.not_here": "有 {files} 個儲存的檔案無法由這個使用者在這台電腦上開啟：它們由另一個使用者或在另一台電腦上儲存，或已損毀。TASlation 絕不會覆寫它們：這樣的書會從頭開始，原檔案改名後保留在旁邊。要把某本書的譯文帶到這裡，請在儲存它的地方匯出（檔案 > 翻譯書架... > 匯出譯文...），再在這裡匯入該檔案（匯入...）。",
    "store.set_aside": "這本書的一個儲存的檔案無法由這個使用者在這台電腦上開啟：它由另一個使用者或在另一台電腦上儲存，或已損毀。它已保留為 {path}，這本書在這裡從頭開始。要把譯文帶到這裡，請在儲存它的地方匯出（檔案 > 翻譯書架... > 匯出譯文...），再在這裡匯入該檔案（匯入...）。",
}
TEMPLATES_MAC_WORDS: dict[str, str] = {
    "ollama.http_error": "翻譯程式拒絕了要求（{status}）。請按「翻譯」重試；如果反覆出現，請重新啟動 Mac。",
    "health.ollama_no_answer": "翻譯程式沒有啟動。請重新啟動 Mac，然後重新開啟 TASlation。已翻譯的頁面仍可閱讀。",
}

# in an installed package (`taslation.messages.TEMPLATES_PACKAGED`): no install.cmd there
TEMPLATES_PACKAGED: dict[str, str] = {
    "ollama.model_missing": "尚未安裝翻譯模型 {model}。請關閉 TASlation 後重新啟動：屆時會提供下載。",
    "translator.model_missing": "尚未安裝此語言的翻譯模型 {name}。可透過「檔案 > 下載模型」安裝。",
    "translator.other_model": "尚未安裝此語言的翻譯模型 {name}；暫時使用 {used} 翻譯。可透過「檔案 > 下載模型」安裝 {name}。",
    "ocr.model_missing": "缺少讀取日文的部分。請關閉 TASlation 後重新啟動：屆時會提供下載。已翻譯的頁面仍可顯示。",
    "ocr.one_reader": "日文讀取正以基礎方式執行。請關閉 TASlation 後重新啟動：屆時會提供下載所缺的部分。",
    "layout.classical": "畫面上的文字正以基礎方式尋找。",
    "health.ollama_not_installed": "TASlation 的檔案中缺少翻譯程式。請在「設定 > 應用程式」中修復或重新安裝 TASlation。",
    "health.ocr_missing": "缺少讀取日文的部分。請關閉 TASlation 後重新啟動：屆時會提供下載。已翻譯的頁面仍可顯示。",
}
