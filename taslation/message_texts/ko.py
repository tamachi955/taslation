"""Korean (한국어) templates for `taslation.messages` (see `taslation.message_texts`): -습니다/-세요, as the window; its
buttons as the window names them (중지). Counts take a counter (말풍선 {bubbles}개); no particle
follows a placeholder whose last sound is unknown (it goes on a noun after it: "{model} 모델이", "'{title}' 탭이").

Machine-translated; no native review."""

TEMPLATES: dict[str, str] = {
    "batch.reply_unusable": "모델의 응답을 사용할 수 없었습니다",
    "batch.note_gave_up": "페이지 단위 {units}개는 실패가 반복되어 포기했습니다. 그 페이지를 읽을 때 번역합니다",
    "batch.note_retry_failed": "{bubbles}줄에 대한 요청이 실패했습니다 ({error}). 절반씩 나누어 다시 시도합니다",
    "batch.note_retry_unusable": "{bubbles}줄에 대한 요청의 응답을 쓸 수 없었습니다. 절반씩 나누어 다시 시도합니다",
    "batch.note_unit_failed": "페이지 단위 {unit}: {error}. 그 페이지를 읽을 때 번역합니다",
    "batch.note_incomplete": "페이지 단위 {units}개 중 {incomplete}개가 불완전하게 돌아왔습니다. 해당 단위를 다시 요청합니다",
    "batch.note_unit_incomplete": "페이지 단위 {unit}: 번역이 불완전합니다. 빠진 부분은 그 페이지를 읽을 때 번역합니다",
    "viewer.gone": "TASlation이 뷰어 창을 볼 수 없습니다. 창이 열려 있고 최소화되지 않았는지 확인하세요.",
    "viewer.no_area": "TASlation이 뷰어 창을 볼 수 없습니다. 창이 열려 있고 최소화되지 않았는지 확인하세요.",
    "viewer.windows_only": "창 캡처는 Windows에서만 사용할 수 있습니다",
    "viewer.api_failed": "TASlation이 뷰어 창을 볼 수 없습니다. 창이 열려 있고 최소화되지 않았는지 확인하세요.",
    "viewer.window_api_failed": "TASlation이 뷰어 창을 볼 수 없습니다. 창이 열려 있고 최소화되지 않았는지 확인하세요.",
    "viewer.empty_rect": "TASlation이 뷰어 창을 볼 수 없습니다. 창이 열려 있고 최소화되지 않았는지 확인하세요.",
    "viewer.error": "{detail}",
    "viewer.wayland_full_screen": "뷰어가 화면 전체를 채우게 하세요. Wayland에서는 TASlation이 뷰어가 화면을 채우는 동안에만 읽습니다.",
    "viewer.wayland_asking": "데스크톱의 공유 대화 상자에서 뷰어 창을 선택하세요.",
    "viewer.wayland_stopped": "뷰어 창이 더 이상 공유되지 않습니다. 공유하려면 TASlation에서 뷰어를 다시 선택하세요.",
    "viewer.wayland_not_shared": "공유된 창이 없습니다. 공유하려면 TASlation에서 뷰어를 다시 선택하세요.",
    "viewer.wayland_no_portal": "이 데스크톱에는 Wayland에서 TASlation에 필요한 화면 공유 포털이 없습니다.",
    "viewer.wayland_no_window_source": "이 데스크톱은 화면 전체만 공유하고 창 하나는 공유하지 못합니다. Wayland에서 TASlation에는 창 공유가 필요합니다.",
    "viewer.wayland_share_failed": "데스크톱이 창을 공유하지 않았습니다. 다시 시도하려면 TASlation에서 뷰어를 다시 선택하세요.",
    "viewer.wayland_asking_both": "데스크톱의 공유 대화 상자에서 뷰어 창을 선택하세요. 뷰어가 화면 전체를 채우지 않는다면 뷰어가 있는 화면도 함께 선택하세요.",
    "viewer.wayland_asking_screen": "데스크톱의 공유 대화 상자에서 뷰어가 있는 화면을 선택하세요. TASlation은 그 화면에서 창의 위치만 찾습니다.",
    "viewer.wayland_fill_or_share": "뷰어가 화면 전체를 채우게 하거나, TASlation에서 뷰어를 다시 선택해 뷰어가 있는 화면도 공유하세요. 그러면 TASlation이 그 화면에서 창을 찾습니다.",
    "viewer.wayland_not_found": "TASlation이 공유된 화면에서 뷰어 창을 찾을 수 없습니다. 창이 그 화면에 있고 아무것도 가리고 있지 않은지 확인하세요.",
    "viewer.wayland_screen_only": "뷰어 창이 아니라 화면만 공유되었습니다. TASlation에서 뷰어를 다시 선택하고 대화 상자에서 그 창을 선택하세요.",
    "viewer.wayland_screen_unseen": "TASlation이 공유된 화면의 영상을 받지 못해 그 화면에서 뷰어 창을 찾을 수 없습니다. 뷰어가 화면 전체를 채우게 하세요. 그러면 TASlation이 화면 영상 없이 뷰어를 읽습니다.",
    "pipeline.stage_finding": "말풍선 찾는 중...",
    "pipeline.stage_reading": "글자 읽는 중 {done}/{total}...",
    "pipeline.stage_translating": "말풍선 {bubbles}개 번역 중 ({translator})...",
    "pipeline.stage_rendering": "페이지 그리는 중...",
    "pipeline.no_translator": "번역기가 설정되지 않았습니다",
    "pipeline.cancelled": "취소됨",
    "pipeline.from_cache": "이전 번역에서 {bubbles}줄을 표시했습니다.",
    "pipeline.translated": "{bubbles}줄을 {seconds:.0f}초 만에 번역했습니다.",
    "pipeline.to_review": "살펴볼 만한 곳 {review}개: 검토 > 번역 확인(페이지)...",
    "pipeline.page_error": "{error}",
    "pipeline.no_content": "뷰어에서 페이지를 찾지 못했습니다. 책이 열려 있는지 확인하거나 파일 > 읽을 영역 직접 설정...을 사용하세요.",
    "ollama.unreachable": "TASlation이 번역 프로그램에 연결하지 못했습니다. 잠시 후 번역을 누르세요. 프로그램은 저절로 시작됩니다.",
    "ollama.model_missing": "{model} 번역 모델이 설치되어 있지 않습니다. install.cmd를 다시 실행하여 설치하세요.",
    "ollama.http_error": "번역 프로그램이 거부했습니다 ({status}). 번역을 눌러 다시 시도하세요. 반복되면 PC를 다시 시작하세요.",
    "ollama.timeout": "번역에 시간이 너무 오래 걸렸습니다. 번역을 눌러 다시 시도하세요.",
    "ollama.connection_failed": "번역 프로그램이 응답을 멈췄습니다. 번역을 눌러 다시 시도하세요.",
    "ollama.bad_json": "번역 프로그램의 답을 TASlation이 사용할 수 없었습니다. 번역을 눌러 다시 시도하세요.",
    "ollama.reported_error": "번역 프로그램의 답을 TASlation이 사용할 수 없었습니다. 번역을 눌러 다시 시도하세요.",
    "ollama.broke_off": "번역 프로그램의 답을 TASlation이 사용할 수 없었습니다. 번역을 눌러 다시 시도하세요.",
    "ollama.bad_answer": "번역 프로그램의 답을 TASlation이 사용할 수 없었습니다. 번역을 눌러 다시 시도하세요.",
    "ollama.not_loopback": "번역 프로그램 주소는 이 컴퓨터를 가리키는 루프백 http 주소여야 합니다. 받은 값: '{url}'",
    "ollama.slow": "번역 프로그램의 응답이 느립니다 (아직 불러오는 중일 수 있습니다). 중지를 누르면 이 페이지를 취소합니다.",
    "ollama.no_answer": "번역 프로그램이 {seconds:.0f}초 동안 응답하지 않아 TASlation이 다시 요청합니다.",
    "ollama.restarting": "번역 프로그램이 여전히 응답하지 않아 TASlation이 다시 시작합니다...",
    "ollama.not_answering": ("이 컴퓨터의 번역 프로그램이 응답하지 않습니다. 번역 프로그램(또는 TASlation)을 다시 시작한 다음 번역을 누르세요."),
    "ollama.loaded": "번역 준비가 끝났습니다.",
    "ollama.loading": "번역을 준비하는 중...",
    "ollama.gpu_unusable": "번역 프로그램이 그래픽 카드를 사용할 수 없어 번역이 프로세서에서 실행됩니다(그래픽 카드 드라이버가 너무 오래되었을 수 있습니다). 번역이 느려집니다.",
    "translator.failed": "{detail}",
    "ocr.model_missing": ("일본어를 읽는 부분이 없습니다. TASlation 폴더의 install.cmd를 두 번 클릭하세요. 이미 번역한 페이지는 계속 표시됩니다."),
    "ocr.error": "{detail}",
    "ocr.one_reader": "일본어 읽기가 기본 형태로 실행 중입니다. install.cmd를 두 번 클릭하면 더 잘 읽습니다.",
    "layout.classical": "그림 위의 글자는 기본 방식으로 찾고 있습니다. install.cmd를 두 번 클릭하면 더 많이 찾습니다.",
    "health.ollama_not_installed": "번역 프로그램이 설치되어 있지 않습니다. TASlation 폴더의 install.cmd를 두 번 클릭하세요.",
    "health.ollama_no_answer": "번역 프로그램이 시작되지 않았습니다. PC를 다시 시작한 다음 TASlation을 다시 여세요. 이미 번역한 페이지는 읽을 수 있습니다.",
    "health.engine_library_missing": "번역 프로그램을 시작할 수 없습니다. 시스템 라이브러리 {library}이(가) 없습니다. 시스템의 패키지 관리자로 설치한 다음 TASlation을 다시 여세요. 이미 번역한 페이지는 읽을 수 있습니다.",
    "health.ocr_missing": "일본어를 읽는 부분이 없습니다. TASlation 폴더의 install.cmd를 두 번 클릭하세요. 이미 번역한 페이지는 계속 표시됩니다.",
    "pipeline.no_text": "이 페이지에는 글자가 없습니다.",
    "rename.unreadable": "{path}을(를) 읽을 수 없습니다. {folder} 밖으로 옮긴 다음 다시 시도하세요.",
    "rename.busy": "{path}을(를) 지금 열 수 없습니다. 그 파일을 쓰는 프로그램을 닫은 다음 다시 시도하세요.",
    "rename.in_way": "{path}이(가) 방해가 됩니다. {folder} 밖으로 옮긴 다음 다시 시도하세요.",
    "rename.no_name": "그 이름은 책을 가리키지 않습니다. 책에 고유한 이름을 주세요.",
    "rename.same_name": "이 책의 이름은 이미 {book}입니다.",
    "store.protected": "저장된 파일 {files}개를 보호했습니다. 이제 이 Windows 사용자만 이 컴퓨터에서 열 수 있습니다.",
    "store.not_protected": "저장된 파일 {files}개를 아직 보호하지 못했습니다. 다른 프로그램이 사용 중입니다. TASlation이 다음 시작 때 다시 시도합니다.",
    "store.not_here": "저장된 파일 {files}개를 이 Windows 사용자는 이 컴퓨터에서 열 수 없습니다. 다른 Windows 사용자나 다른 컴퓨터에서 저장되었거나 손상되었습니다. TASlation은 이 파일을 절대 덮어쓰지 않습니다. 그런 책은 처음부터 다시 시작하고, 원래 파일은 새 이름으로 옆에 남겨 둡니다. 책의 번역을 여기로 옮기려면 저장한 곳에서 내보낸 다음(파일 > 번역 책장... > 번역 내보내기...) 그 파일을 여기서 가져오세요(가져오기...).",
    "store.set_aside": "이 책의 저장된 파일을 이 Windows 사용자는 이 컴퓨터에서 열 수 없습니다. 다른 Windows 사용자나 다른 컴퓨터에서 저장되었거나 손상되었습니다. 파일은 {path}(으)로 남겨 두었고, 이 책은 여기서 처음부터 다시 시작합니다. 번역을 여기로 옮기려면 저장한 곳에서 내보낸 다음(파일 > 번역 책장... > 번역 내보내기...) 그 파일을 여기서 가져오세요(가져오기...).",
    # the translation model the target language chooses (translate/models.py, translate/plamo.py)
    "translator.model_missing": "이 언어의 번역 모델 {name}이(가) 설치되어 있지 않습니다. install.cmd를 다시 실행하여 설치하세요.",
    "translator.other_model": "이 언어의 번역 모델 {name}이(가) 설치되어 있지 않아 당분간 {used} 모델로 번역합니다. {name} 모델을 설치하려면 install.cmd를 다시 실행하세요.",
    "plamo.cannot_write": "설정에서 선택한 모델은 이 언어로 번역할 수 없습니다. 설정 파일에서 translator_model을 지우면 TASlation이 알맞은 모델을 직접 고릅니다.",
}

# Linux and macOS: the codes whose text above names install.cmd, as said where TASlation is installed again with
# install.sh, run in a terminal in its folder (`taslation.messages.TEMPLATES_ELSEWHERE`, `taslation.systemtexts`)
TEMPLATES_ELSEWHERE: dict[str, str] = {
    "ollama.model_missing": "{model} 번역 모델이 설치되어 있지 않습니다. 설치하려면 TASlation 폴더에서 터미널을 열고 ./install.sh를 다시 실행하세요.",
    "translator.model_missing": "이 언어의 번역 모델 {name}이(가) 설치되어 있지 않습니다. 설치하려면 TASlation 폴더에서 터미널을 열고 ./install.sh를 다시 실행하세요.",
    "translator.other_model": "이 언어의 번역 모델 {name}이(가) 설치되어 있지 않아 당분간 {used} 모델로 번역합니다. {name} 모델을 설치하려면 TASlation 폴더에서 터미널을 열고 ./install.sh를 다시 실행하세요.",
    "ocr.model_missing": "일본어를 읽는 부분이 없습니다. TASlation 폴더에서 터미널을 열고 ./install.sh를 실행하세요. 이미 번역한 페이지는 계속 표시됩니다.",
    "ocr.one_reader": "일본어 읽기가 기본 형태로 실행 중입니다. TASlation 폴더에서 터미널을 열고 ./install.sh를 실행하면 더 잘 읽습니다.",
    "layout.classical": "그림 위의 글자는 기본 방식으로 찾고 있습니다. TASlation 폴더에서 터미널을 열고 ./install.sh를 실행하면 더 많이 찾습니다.",
    "health.ollama_not_installed": "번역 프로그램이 설치되어 있지 않습니다. TASlation 폴더에서 터미널을 열고 ./install.sh를 실행하세요.",
    "health.ocr_missing": "일본어를 읽는 부분이 없습니다. TASlation 폴더에서 터미널을 열고 ./install.sh를 실행하세요. 이미 번역한 페이지는 계속 표시됩니다.",
}

# Linux and macOS: the codes whose text above names a part of Windows (the PC, a Windows user), as said there
# (`taslation.messages.TEMPLATES_WORDS`, `taslation.systemtexts`); macOS's own words after them
TEMPLATES_WORDS: dict[str, str] = {
    "ollama.http_error": "번역 프로그램이 거부했습니다 ({status}). 번역을 눌러 다시 시도하세요. 반복되면 컴퓨터를 다시 시작하세요.",
    "health.ollama_no_answer": "번역 프로그램이 시작되지 않았습니다. 컴퓨터를 다시 시작한 다음 TASlation을 다시 여세요. 이미 번역한 페이지는 읽을 수 있습니다.",
    "store.protected": "저장된 파일 {files}개를 보호했습니다. 이제 이 사용자만 이 컴퓨터에서 열 수 있습니다.",
    "store.not_here": "저장된 파일 {files}개를 이 사용자는 이 컴퓨터에서 열 수 없습니다. 다른 사용자나 다른 컴퓨터에서 저장되었거나 손상되었습니다. TASlation은 이 파일을 절대 덮어쓰지 않습니다. 그런 책은 처음부터 다시 시작하고, 원래 파일은 새 이름으로 옆에 남겨 둡니다. 책의 번역을 여기로 옮기려면 저장한 곳에서 내보낸 다음(파일 > 번역 책장... > 번역 내보내기...) 그 파일을 여기서 가져오세요(가져오기...).",
    "store.set_aside": "이 책의 저장된 파일을 이 사용자는 이 컴퓨터에서 열 수 없습니다. 다른 사용자나 다른 컴퓨터에서 저장되었거나 손상되었습니다. 파일은 {path}(으)로 남겨 두었고, 이 책은 여기서 처음부터 다시 시작합니다. 번역을 여기로 옮기려면 저장한 곳에서 내보낸 다음(파일 > 번역 책장... > 번역 내보내기...) 그 파일을 여기서 가져오세요(가져오기...).",
}
TEMPLATES_MAC_WORDS: dict[str, str] = {
    "ollama.http_error": "번역 프로그램이 거부했습니다 ({status}). 번역을 눌러 다시 시도하세요. 반복되면 Mac을 다시 시작하세요.",
    "health.ollama_no_answer": "번역 프로그램이 시작되지 않았습니다. Mac을 다시 시작한 다음 TASlation을 다시 여세요. 이미 번역한 페이지는 읽을 수 있습니다.",
}

# in an installed package (`taslation.messages.TEMPLATES_PACKAGED`): no install.cmd there
TEMPLATES_PACKAGED: dict[str, str] = {
    "ollama.model_missing": "{model} 번역 모델이 설치되어 있지 않습니다. TASlation을 닫았다가 다시 시작하면 다운로드를 안내합니다.",
    "translator.model_missing": "이 언어의 번역 모델 {name}이(가) 설치되어 있지 않습니다. 파일 > 모델 다운로드로 설치할 수 있습니다.",
    "translator.other_model": "이 언어의 번역 모델 {name}이(가) 설치되어 있지 않아 당분간 {used} 모델로 번역합니다. {name} 모델은 파일 > 모델 다운로드로 설치할 수 있습니다.",
    "ocr.model_missing": "일본어를 읽는 부분이 없습니다. TASlation을 닫았다가 다시 시작하면 다운로드를 안내합니다. 이미 번역한 페이지는 계속 표시됩니다.",
    "ocr.one_reader": "일본어 읽기가 기본 형태로 실행 중입니다. TASlation을 닫았다가 다시 시작하면 부족한 것의 다운로드를 안내합니다.",
    "layout.classical": "그림 위의 글자는 기본 방식으로 찾고 있습니다.",
    "health.ollama_not_installed": "TASlation의 파일에 번역 프로그램이 없습니다. 설정 > 앱에서 TASlation을 복구하거나 다시 설치하세요.",
    "health.ocr_missing": "일본어를 읽는 부분이 없습니다. TASlation을 닫았다가 다시 시작하면 다운로드를 안내합니다. 이미 번역한 페이지는 계속 표시됩니다.",
}
