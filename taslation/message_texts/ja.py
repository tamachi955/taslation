"""Japanese (日本語) templates for `taslation.messages` (see `taslation.message_texts`).

Terms: the series sheet is 「シリーズ辞書」; buttons are named as the window names them (「停止」).
Counts take a counter with spaces around the number (「吹き出し 6 個」, 「3 ページ」, 「2 件」).

Machine-translated; no native review.
"""

TEMPLATES: dict[str, str] = {
    "batch.reply_unusable": "モデルの応答を使えませんでした",
    "batch.note_gave_up": "失敗が続いたため {units} ページの翻訳を見送りました。読むときに翻訳します",
    "batch.note_retry_failed": "{bubbles} 行のリクエストが失敗しました（{error}）。半分ずつに分けてやり直します",
    "batch.note_retry_unusable": "{bubbles} 行のリクエストの応答が使えませんでした。半分ずつに分けてやり直します",
    "batch.note_unit_failed": "ページ {unit}: {error}。読むときに翻訳します",
    "batch.note_incomplete": "{units} ページ中 {incomplete} ページの訳が不完全でした。そのページをもう一度依頼します",
    "batch.note_unit_incomplete": "ページ {unit}: 訳が不完全なため、足りない分は読むときに翻訳します",
    "viewer.gone": "TASlation からビューアのウィンドウが見えません。開いていて、最小化されていないか確かめてください。",
    "viewer.no_area": "TASlation からビューアのウィンドウが見えません。開いていて、最小化されていないか確かめてください。",
    "viewer.windows_only": "ウィンドウのキャプチャは Windows でしか使えません",
    "viewer.api_failed": "TASlation からビューアのウィンドウが見えません。開いていて、最小化されていないか確かめてください。",
    "viewer.window_api_failed": "TASlation からビューアのウィンドウが見えません。開いていて、最小化されていないか確かめてください。",
    "viewer.empty_rect": "TASlation からビューアのウィンドウが見えません。開いていて、最小化されていないか確かめてください。",
    "viewer.error": "{detail}",
    "viewer.wayland_full_screen": "ビューアを画面全体に表示してください。Wayland では、TASlation はビューアが画面全体を占めている間だけ読み取ります。",
    "viewer.wayland_asking": "デスクトップの共有ダイアログで、ビューアのウィンドウを選んでください。",
    "viewer.wayland_stopped": "ビューアのウィンドウはもう共有されていません。共有するには、TASlation でビューアをもう一度選んでください。",
    "viewer.wayland_not_shared": "ウィンドウが共有されませんでした。共有するには、TASlation でビューアをもう一度選んでください。",
    "viewer.wayland_no_portal": "このデスクトップには画面共有のポータルがありません。Wayland では TASlation に必要です。",
    "viewer.wayland_no_window_source": "このデスクトップは画面全体しか共有できず、ウィンドウ一つを共有できません。Wayland では TASlation に必要です。",
    "viewer.wayland_share_failed": "デスクトップがウィンドウを共有しませんでした。もう一度試すには、TASlation でビューアをもう一度選んでください。",
    "viewer.wayland_asking_both": "デスクトップの共有ダイアログで、ビューアのウィンドウを選んでください。ビューアを画面全体に表示しない場合は、ビューアのある画面も選んでください。",
    "viewer.wayland_asking_screen": "デスクトップの共有ダイアログで、ビューアのある画面を選んでください。TASlation はそこでウィンドウの位置を探すだけです。",
    "viewer.wayland_fill_or_share": "ビューアを画面全体に表示するか、TASlation でビューアをもう一度選んで、ビューアのある画面も共有してください。TASlation がその画面でウィンドウを見つけます。",
    "viewer.wayland_not_found": "TASlation は共有された画面でビューアのウィンドウを見つけられません。ウィンドウがその画面にあり、何にも覆われていないか確認してください。",
    "viewer.wayland_screen_only": "画面だけが共有され、ビューアのウィンドウは共有されませんでした。TASlation でビューアをもう一度選び、ダイアログでそのウィンドウを選んでください。",
    "viewer.wayland_screen_unseen": "共有された画面の映像が TASlation に届かないため、その画面でビューアのウィンドウを見つけられません。ビューアを画面全体に表示してください。TASlation は画面の映像なしでビューアを読み取ります。",
    "pipeline.stage_finding": "吹き出しを検出中...",
    "pipeline.stage_reading": "文字を読み取り中 {done}/{total}...",
    "pipeline.stage_translating": "{translator} で吹き出し {bubbles} 個を翻訳中...",
    "pipeline.stage_rendering": "ページを描画中...",
    "pipeline.no_translator": "翻訳エンジンが設定されていません",
    "pipeline.cancelled": "中止しました",
    "pipeline.from_cache": "{bubbles} 行を以前の翻訳から表示しました。",
    "pipeline.translated": "{bubbles} 行を翻訳しました（{seconds:.0f} 秒）。",
    "pipeline.to_review": "確認するとよいものが {review} 件: 「レビュー」>「訳文確認（ページ）...」。",
    "pipeline.page_error": "{error}",
    "pipeline.no_content": "ビューアにページが見つかりません。本が開いているか確かめるか、「ファイル」>「読み取る範囲を手動で設定...」を使ってください。",
    "ollama.unreachable": "TASlation から翻訳プログラムに接続できませんでした。少し待って「翻訳」を押してください。プログラムは自動で起動します。",
    "ollama.model_missing": "翻訳モデル {model} がインストールされていません。install.cmd をもう一度実行してインストールしてください。",
    "ollama.http_error": "翻訳プログラムが要求を断りました（{status}）。「翻訳」を押してもう一度試してください。繰り返すときはパソコンを再起動してください。",
    "ollama.timeout": "翻訳に時間がかかりすぎました。「翻訳」を押してもう一度試してください。",
    "ollama.connection_failed": "翻訳プログラムが応答しなくなりました。「翻訳」を押してもう一度試してください。",
    "ollama.bad_json": "翻訳プログラムの答えを TASlation が使えませんでした。「翻訳」を押してもう一度試してください。",
    "ollama.reported_error": "翻訳プログラムの答えを TASlation が使えませんでした。「翻訳」を押してもう一度試してください。",
    "ollama.broke_off": "翻訳プログラムの答えを TASlation が使えませんでした。「翻訳」を押してもう一度試してください。",
    "ollama.bad_answer": "翻訳プログラムの答えを TASlation が使えませんでした。「翻訳」を押してもう一度試してください。",
    "ollama.not_loopback": "翻訳プログラムのアドレスはこのパソコン自身（ループバック）を指す http アドレスにしてください（指定されたアドレス: {url}）",
    "ollama.slow": "翻訳プログラムの応答が遅れています（読み込み中かもしれません）。「停止」でこのページを取り消せます。",
    "ollama.no_answer": "翻訳プログラムが {seconds:.0f} 秒間応答しなかったため、TASlation がもう一度問い合わせています。",
    "ollama.restarting": "翻訳プログラムがまだ応答しないため、TASlation が起動し直しています...",
    "ollama.not_answering": ("このコンピューターの翻訳プログラムが応答しません。翻訳プログラム（または TASlation）を再起動してから「翻訳」を押してください。"),
    "ollama.loaded": "翻訳の準備ができました。",
    "ollama.loading": "翻訳の準備をしています...",
    "ollama.gpu_unusable": "翻訳プログラムがグラフィックボードを使えなかったため、翻訳は CPU で動いています（グラフィックボードのドライバーが古い可能性があります）。翻訳に時間がかかります。",
    "translator.failed": "{detail}",
    "ocr.model_missing": ("日本語を読み取る部分がありません。TASlation フォルダーの install.cmd をダブルクリックしてください。翻訳済みのページは表示できます。"),
    "ocr.error": "{detail}",
    "ocr.one_reader": "日本語の読み取りは簡易版で動いています。install.cmd をダブルクリックすると、読み取りがよくなります。",
    "layout.classical": "絵の上の文字は簡易な方法で探しています。install.cmd をダブルクリックすると、より多く見つかります。",
    "health.ollama_not_installed": "翻訳プログラムがインストールされていません。TASlation フォルダーの install.cmd をダブルクリックしてください。",
    "health.ollama_no_answer": "翻訳プログラムが起動しませんでした。パソコンを再起動してから、もう一度 TASlation を開いてください。翻訳済みのページは読めます。",
    "health.engine_library_missing": "翻訳プログラムを起動できません。システムのライブラリ {library} がありません。システムのパッケージマネージャーでインストールしてから、もう一度 TASlation を開いてください。翻訳済みのページは読めます。",
    "health.ocr_missing": "日本語を読み取る部分がありません。TASlation フォルダーの install.cmd をダブルクリックしてください。翻訳済みのページは表示できます。",
    "pipeline.no_text": "このページに文字はありません。",
    "rename.unreadable": "{path} を読めません。{folder} の外に移してから、もう一度試してください。",
    "rename.busy": "{path} を今は開けません。そのファイルを使っているプログラムを閉じてから、もう一度試してください。",
    "rename.in_way": "{path} がじゃまをしています。{folder} の外に移してから、もう一度試してください。",
    "rename.no_name": "その名前では本を指せません。本に固有の名前を付けてください。",
    "rename.same_name": "この本の名前はすでに {book} です。",
    "store.protected": "保存ファイル {files} 件を保護しました。今後は、この Windows ユーザーだけが、このパソコンでだけ開けます。",
    "store.not_protected": "保存ファイル {files} 件はまだ保護できていません。ほかのプログラムが使用中です。次の起動時に TASlation がもう一度試します。",
    "store.not_here": "保存ファイル {files} 件は、この Windows ユーザーではこのパソコンで開けません。別の Windows ユーザーか別のパソコンで保存されたか、壊れています。TASlation がこれを上書きすることはありません。その本は最初からになり、元のファイルは名前を変えて横に残します。本の翻訳をここへ移すには、保存した側で書き出して（ファイル > 翻訳本棚... > 訳文を書き出す...）、そのファイルをここで取り込んでください（取り込む...）。",
    "store.set_aside": "この本の保存ファイルを、この Windows ユーザーではこのパソコンで開けません。別の Windows ユーザーか別のパソコンで保存されたか、壊れています。ファイルは {path} として残し、この本はここでは最初からになります。翻訳をここへ移すには、保存した側で書き出して（ファイル > 翻訳本棚... > 訳文を書き出す...）、そのファイルをここで取り込んでください（取り込む...）。",
    # the translation model the target language chooses (translate/models.py, translate/plamo.py)
    "translator.model_missing": "この言語の翻訳モデル {name} がインストールされていません。install.cmd をもう一度実行してインストールしてください。",
    "translator.other_model": "この言語の翻訳モデル {name} がインストールされていないため、当面は {used} で翻訳します。{name} をインストールするには、install.cmd をもう一度実行してください。",
    "plamo.cannot_write": "設定で選ばれたモデルはこの言語に翻訳できません。設定ファイルから translator_model を削除すると、TASlation が合ったモデルを自動で選びます。",
}

# Linux and macOS: the codes whose text above names install.cmd, as said where TASlation is installed again with
# install.sh, run in a terminal in its folder (`taslation.messages.TEMPLATES_ELSEWHERE`, `taslation.systemtexts`)
TEMPLATES_ELSEWHERE: dict[str, str] = {
    "ollama.model_missing": "翻訳モデル {model} がインストールされていません。インストールするには、TASlation フォルダーでターミナルを開き、./install.sh をもう一度実行してください。",
    "translator.model_missing": "この言語の翻訳モデル {name} がインストールされていません。インストールするには、TASlation フォルダーでターミナルを開き、./install.sh をもう一度実行してください。",
    "translator.other_model": "この言語の翻訳モデル {name} がインストールされていないため、当面は {used} で翻訳します。{name} をインストールするには、TASlation フォルダーでターミナルを開き、./install.sh をもう一度実行してください。",
    "ocr.model_missing": "日本語を読み取る部分がありません。TASlation フォルダーでターミナルを開き、./install.sh を実行してください。翻訳済みのページは表示できます。",
    "ocr.one_reader": "日本語の読み取りは簡易版で動いています。TASlation フォルダーでターミナルを開いて ./install.sh を実行すると、読み取りがよくなります。",
    "layout.classical": "絵の上の文字は簡易な方法で探しています。TASlation フォルダーでターミナルを開いて ./install.sh を実行すると、より多く見つかります。",
    "health.ollama_not_installed": "翻訳プログラムがインストールされていません。TASlation フォルダーでターミナルを開き、./install.sh を実行してください。",
    "health.ocr_missing": "日本語を読み取る部分がありません。TASlation フォルダーでターミナルを開き、./install.sh を実行してください。翻訳済みのページは表示できます。",
}

# Linux and macOS: the codes whose text above names a part of Windows (the PC, a Windows user), as said there
# (`taslation.messages.TEMPLATES_WORDS`, `taslation.systemtexts`); macOS's own words after them
TEMPLATES_WORDS: dict[str, str] = {
    "ollama.http_error": "翻訳プログラムが要求を断りました（{status}）。「翻訳」を押してもう一度試してください。繰り返すときはパソコンを再起動してください。",
    "health.ollama_no_answer": "翻訳プログラムが起動しませんでした。パソコンを再起動してから、もう一度 TASlation を開いてください。翻訳済みのページは読めます。",
    "store.protected": "保存ファイル {files} 件を保護しました。今後は、このユーザーだけが、このパソコンでだけ開けます。",
    "store.not_here": "保存ファイル {files} 件は、このユーザーではこのパソコンで開けません。別のユーザーか別のパソコンで保存されたか、壊れています。TASlation がこれを上書きすることはありません。その本は最初からになり、元のファイルは名前を変えて横に残します。本の翻訳をここへ移すには、保存した側で書き出して（ファイル > 翻訳本棚... > 訳文を書き出す...）、そのファイルをここで取り込んでください（取り込む...）。",
    "store.set_aside": "この本の保存ファイルを、このユーザーではこのパソコンで開けません。別のユーザーか別のパソコンで保存されたか、壊れています。ファイルは {path} として残し、この本はここでは最初からになります。翻訳をここへ移すには、保存した側で書き出して（ファイル > 翻訳本棚... > 訳文を書き出す...）、そのファイルをここで取り込んでください（取り込む...）。",
}
TEMPLATES_MAC_WORDS: dict[str, str] = {
    "ollama.http_error": "翻訳プログラムが要求を断りました（{status}）。「翻訳」を押してもう一度試してください。繰り返すときは Mac を再起動してください。",
    "health.ollama_no_answer": "翻訳プログラムが起動しませんでした。Mac を再起動してから、もう一度 TASlation を開いてください。翻訳済みのページは読めます。",
}

# in an installed package (`taslation.messages.TEMPLATES_PACKAGED`): no install.cmd there
TEMPLATES_PACKAGED: dict[str, str] = {
    "ollama.model_missing": "翻訳モデル {model} がインストールされていません。TASlation を閉じてからもう一度起動すると、ダウンロードの案内が表示されます。",
    "translator.model_missing": "この言語の翻訳モデル {name} がインストールされていません。「ファイル」>「モデルをダウンロード」でインストールできます。",
    "translator.other_model": "この言語の翻訳モデル {name} がインストールされていないため、当面は {used} で翻訳します。{name} は「ファイル」>「モデルをダウンロード」でインストールできます。",
    "ocr.model_missing": "日本語を読み取る部分がありません。TASlation を閉じてからもう一度起動すると、ダウンロードの案内が表示されます。翻訳済みのページは表示できます。",
    "ocr.one_reader": "日本語の読み取りは簡易版で動いています。TASlation を閉じてからもう一度起動すると、足りないもののダウンロードの案内が表示されます。",
    "layout.classical": "絵の上の文字は簡易な方法で探しています。",
    "health.ollama_not_installed": "翻訳プログラムが TASlation のファイルの中に見つかりません。「設定」>「アプリ」で TASlation を修復するか、インストールし直してください。",
    "health.ocr_missing": "日本語を読み取る部分がありません。TASlation を閉じてからもう一度起動すると、ダウンロードの案内が表示されます。翻訳済みのページは表示できます。",
}
