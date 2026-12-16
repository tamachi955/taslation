"""Vietnamese (Tiếng Việt) templates for `taslation.messages` (see `taslation.message_texts`): bạn, as the window;
its buttons as the window names them (Dừng). Nouns do not change after a number,
so counts need no plural words.

Machine-translated; no native review."""

TEMPLATES: dict[str, str] = {
    "batch.reply_unusable": "không dùng được câu trả lời của mô hình",
    "batch.note_gave_up": "bỏ qua {units} đơn vị trang sau nhiều lần thất bại; chúng sẽ được dịch khi đọc trang",
    "batch.note_retry_failed": "yêu cầu cho {bubbles} dòng thất bại ({error}); chia đôi rồi thử lại",
    "batch.note_retry_unusable": "yêu cầu cho {bubbles} dòng trả về kết quả không dùng được; chia đôi rồi thử lại",
    "batch.note_unit_failed": "đơn vị trang {unit}: {error}; sẽ dịch khi đọc trang",
    "batch.note_incomplete": "{incomplete}/{units} đơn vị trang trả về chưa đầy đủ; đang yêu cầu lại các đơn vị đó",
    "batch.note_unit_incomplete": "đơn vị trang {unit}: bản dịch chưa đầy đủ; phần còn thiếu sẽ dịch khi đọc trang",
    "viewer.gone": "TASlation không thấy cửa sổ trình xem. Hãy kiểm tra cửa sổ đang mở và không bị thu nhỏ.",
    "viewer.no_area": "TASlation không thấy cửa sổ trình xem. Hãy kiểm tra cửa sổ đang mở và không bị thu nhỏ.",
    "viewer.windows_only": "chỉ chụp được cửa sổ trên Windows",
    "viewer.api_failed": "TASlation không thấy cửa sổ trình xem. Hãy kiểm tra cửa sổ đang mở và không bị thu nhỏ.",
    "viewer.window_api_failed": "TASlation không thấy cửa sổ trình xem. Hãy kiểm tra cửa sổ đang mở và không bị thu nhỏ.",
    "viewer.empty_rect": "TASlation không thấy cửa sổ trình xem. Hãy kiểm tra cửa sổ đang mở và không bị thu nhỏ.",
    "viewer.error": "{detail}",
    "viewer.wayland_full_screen": "Hãy để trình xem chiếm toàn bộ màn hình: trên Wayland, TASlation chỉ đọc nó khi nó chiếm toàn màn hình.",
    "viewer.wayland_asking": "Hãy chọn cửa sổ trình xem trong hộp thoại chia sẻ của màn hình nền.",
    "viewer.wayland_stopped": "Cửa sổ trình xem không còn được chia sẻ. Hãy chọn lại trình xem trong TASlation để chia sẻ nó.",
    "viewer.wayland_not_shared": "Không có cửa sổ nào được chia sẻ. Hãy chọn lại trình xem trong TASlation để chia sẻ nó.",
    "viewer.wayland_no_portal": "Màn hình nền này không có cổng chia sẻ màn hình mà TASlation cần trên Wayland.",
    "viewer.wayland_no_window_source": "Màn hình nền này chỉ chia sẻ toàn bộ màn hình, không chia sẻ một cửa sổ, điều TASlation cần trên Wayland.",
    "viewer.wayland_share_failed": "Màn hình nền đã không chia sẻ cửa sổ. Hãy chọn lại trình xem trong TASlation để thử lại.",
    "viewer.wayland_asking_both": "Hãy chọn cửa sổ trình xem trong hộp thoại chia sẻ của màn hình nền, và cả màn hình chứa nó, trừ khi trình xem sẽ chiếm toàn bộ màn hình.",
    "viewer.wayland_asking_screen": "Hãy chọn trong hộp thoại chia sẻ của màn hình nền màn hình đang chứa trình xem: TASlation chỉ tìm ở đó vị trí cửa sổ của nó.",
    "viewer.wayland_fill_or_share": "Hãy để trình xem chiếm toàn bộ màn hình, hoặc chọn lại trình xem trong TASlation để chia sẻ cả màn hình chứa nó: khi đó TASlation sẽ tìm thấy cửa sổ của nó ở đó.",
    "viewer.wayland_not_found": "TASlation không tìm thấy cửa sổ trình xem trên màn hình được chia sẻ. Hãy kiểm tra xem nó có ở trên màn hình đó và không bị thứ gì che không.",
    "viewer.wayland_screen_only": "Chỉ một màn hình được chia sẻ, không phải cửa sổ trình xem. Hãy chọn lại trình xem trong TASlation và chọn cửa sổ của nó trong hộp thoại.",
    "viewer.wayland_screen_unseen": "TASlation không nhận được hình ảnh nào của màn hình được chia sẻ nên không tìm thấy cửa sổ trình xem trên đó. Hãy để trình xem chiếm toàn bộ màn hình: khi đó TASlation sẽ đọc nó mà không cần màn hình.",
    "pipeline.stage_finding": "Đang tìm bong bóng...",
    "pipeline.stage_reading": "Đang đọc chữ {done}/{total}...",
    "pipeline.stage_translating": "Đang dịch {bubbles} bong bóng bằng {translator}...",
    "pipeline.stage_rendering": "Đang vẽ trang...",
    "pipeline.no_translator": "chưa cấu hình trình dịch",
    "pipeline.cancelled": "đã hủy",
    "pipeline.from_cache": "Đã hiện {bubbles} dòng từ các bản dịch trước.",
    "pipeline.translated": "Đã dịch {bubbles} dòng trong {seconds:.0f} giây.",
    "pipeline.to_review": "{review} chỗ đáng xem lại: Rà soát > Kiểm tra bản dịch (trang)...",
    "pipeline.page_error": "{error}",
    "pipeline.no_content": "Không tìm thấy trang trong trình xem. Hãy kiểm tra sách đang mở, hoặc dùng Tệp > Đặt vùng đọc thủ công...",
    "ollama.unreachable": "TASlation không kết nối được với chương trình dịch. Hãy bấm Dịch sau một lát; chương trình tự khởi động.",
    "ollama.model_missing": ("Mô hình dịch {model} chưa được cài đặt. Hãy chạy lại install.cmd để cài đặt."),
    "ollama.http_error": "Chương trình dịch đã từ chối ({status}). Bấm Dịch để thử lại; nếu lặp lại, hãy khởi động lại máy tính.",
    "ollama.timeout": "Bản dịch mất quá nhiều thời gian. Bấm Dịch để thử lại.",
    "ollama.connection_failed": "Chương trình dịch đã ngừng trả lời. Bấm Dịch để thử lại.",
    "ollama.bad_json": "Chương trình dịch đưa ra câu trả lời mà TASlation không dùng được. Bấm Dịch để thử lại.",
    "ollama.reported_error": "Chương trình dịch đưa ra câu trả lời mà TASlation không dùng được. Bấm Dịch để thử lại.",
    "ollama.broke_off": "Chương trình dịch đưa ra câu trả lời mà TASlation không dùng được. Bấm Dịch để thử lại.",
    "ollama.bad_answer": "Chương trình dịch đưa ra câu trả lời mà TASlation không dùng được. Bấm Dịch để thử lại.",
    "ollama.not_loopback": "địa chỉ của chương trình dịch phải là địa chỉ http loopback (máy này), nhận được: “{url}”",
    "ollama.slow": "Chương trình dịch trả lời chậm (có thể vẫn đang tải). Dừng sẽ hủy trang này.",
    "ollama.no_answer": "Chương trình dịch không trả lời trong {seconds:.0f} giây, nên TASlation hỏi lại.",
    "ollama.restarting": "Chương trình dịch vẫn không trả lời, nên TASlation khởi động lại nó...",
    "ollama.not_answering": ("Chương trình dịch trên máy tính này không trả lời. Hãy khởi động lại nó (hoặc khởi "
                             "động lại TASlation), rồi bấm Dịch."),
    "ollama.loaded": "Bộ dịch đã sẵn sàng.",
    "ollama.loading": "Đang chuẩn bị bộ dịch...",
    "ollama.gpu_unusable": "Việc dịch đang chạy trên bộ xử lý, vì chương trình dịch không dùng được card đồ họa (trình điều khiển của nó có thể đã quá cũ). Dịch sẽ chậm hơn.",
    "translator.failed": "{detail}",
    "ocr.model_missing": ("Thiếu phần đọc tiếng Nhật. Hãy nhấp đúp vào install.cmd trong thư mục TASlation. Các trang đã dịch vẫn hiển thị."),
    "ocr.error": "{detail}",
    "ocr.one_reader": "Phần đọc tiếng Nhật đang chạy ở dạng cơ bản. Hãy nhấp đúp vào install.cmd để đọc tốt hơn.",
    "layout.classical": "Chữ trên hình vẽ đang được tìm theo cách cơ bản. Hãy nhấp đúp vào install.cmd để tìm được nhiều hơn.",
    "health.ollama_not_installed": "Chưa cài chương trình dịch. Hãy nhấp đúp vào install.cmd trong thư mục TASlation.",
    "health.ollama_no_answer": ("Chương trình dịch đã không khởi động. Hãy khởi động lại máy tính rồi mở lại TASlation. Các trang đã dịch vẫn đọc được."),
    "health.engine_library_missing": "Chương trình dịch không thể khởi động: thiếu thư viện hệ thống {library}. Hãy cài đặt bằng trình quản lý gói của hệ thống rồi mở lại TASlation. Các trang đã dịch vẫn đọc được.",
    "health.ocr_missing": ("Thiếu phần đọc tiếng Nhật. Hãy nhấp đúp vào install.cmd trong thư mục TASlation. Các trang đã dịch vẫn hiển thị."),
    "pipeline.no_text": "Trang này không có chữ.",
    "rename.unreadable": "Không đọc được {path}. Hãy chuyển nó ra khỏi {folder} rồi thử lại.",
    "rename.busy": "Hiện không mở được {path}. Hãy đóng chương trình đang giữ nó rồi thử lại.",
    "rename.in_way": "{path} đang cản trở. Hãy chuyển nó ra khỏi {folder} rồi thử lại.",
    "rename.no_name": "Tên đó không chỉ một cuốn sách nào; hãy đặt cho sách tên riêng.",
    "rename.same_name": "Sách đã có tên {book} rồi.",
    "store.protected": "Đã bảo vệ {files} tệp đã lưu: từ nay chỉ người dùng Windows này mới mở được chúng, trên máy tính này.",
    "store.not_protected": "Chưa bảo vệ được {files} tệp đã lưu: một chương trình khác đang dùng chúng. TASlation sẽ thử lại ở lần khởi động sau.",
    "store.not_here": "{files} tệp đã lưu không mở được bằng người dùng Windows này trên máy tính này: chúng được lưu bởi người dùng Windows khác hoặc trên máy tính khác, hoặc đã hỏng. TASlation không bao giờ ghi đè lên chúng: cuốn sách đó bắt đầu lại từ đầu, và tệp của nó được giữ bên cạnh dưới tên mới. Để đưa bản dịch của một cuốn sách sang đây, hãy xuất chúng ở nơi đã lưu (Tệp > Kệ sách bản dịch... > Xuất bản dịch...) rồi nhập tệp đó ở đây (Nhập...).",
    "store.set_aside": "Một tệp đã lưu của cuốn sách này không mở được bằng người dùng Windows này trên máy tính này: nó được lưu bởi người dùng Windows khác hoặc trên máy tính khác, hoặc đã hỏng. Tệp được giữ lại với tên {path}, và cuốn sách bắt đầu lại từ đầu ở đây. Để đưa bản dịch sang đây, hãy xuất chúng ở nơi đã lưu (Tệp > Kệ sách bản dịch... > Xuất bản dịch...) rồi nhập tệp đó ở đây (Nhập...).",
    # the translation model the target language chooses (translate/models.py, translate/plamo.py)
    "translator.model_missing": "Mô hình dịch cho ngôn ngữ này, {name}, chưa được cài đặt. Hãy chạy lại install.cmd để cài đặt.",
    "translator.other_model": "Mô hình dịch cho ngôn ngữ này, {name}, chưa được cài; tạm thời dịch bằng {used}. Hãy chạy lại install.cmd để cài {name}.",
    "plamo.cannot_write": "Mô hình được chọn trong phần cài đặt không dịch được sang ngôn ngữ này. Hãy xoá translator_model khỏi tệp cài đặt, TASlation sẽ tự chọn mô hình phù hợp.",
}

# Linux and macOS: the codes whose text above names install.cmd, as said where TASlation is installed again with
# install.sh, run in a terminal in its folder (`taslation.messages.TEMPLATES_ELSEWHERE`, `taslation.systemtexts`)
TEMPLATES_ELSEWHERE: dict[str, str] = {
    "ollama.model_missing": "Mô hình dịch {model} chưa được cài đặt. Để cài đặt, hãy mở terminal trong thư mục TASlation và chạy lại ./install.sh.",
    "translator.model_missing": "Mô hình dịch cho ngôn ngữ này, {name}, chưa được cài đặt. Để cài đặt, hãy mở terminal trong thư mục TASlation và chạy lại ./install.sh.",
    "translator.other_model": "Mô hình dịch cho ngôn ngữ này, {name}, chưa được cài; tạm thời dịch bằng {used}. Để cài {name}, hãy mở terminal trong thư mục TASlation và chạy lại ./install.sh.",
    "ocr.model_missing": "Thiếu phần đọc tiếng Nhật. Hãy mở terminal trong thư mục TASlation và chạy ./install.sh. Các trang đã dịch vẫn hiển thị.",
    "ocr.one_reader": "Phần đọc tiếng Nhật đang chạy ở dạng cơ bản. Để đọc tốt hơn, hãy mở terminal trong thư mục TASlation và chạy ./install.sh.",
    "layout.classical": "Chữ trên hình vẽ đang được tìm theo cách cơ bản. Để tìm được nhiều hơn, hãy mở terminal trong thư mục TASlation và chạy ./install.sh.",
    "health.ollama_not_installed": "Chưa cài chương trình dịch. Hãy mở terminal trong thư mục TASlation và chạy ./install.sh.",
    "health.ocr_missing": "Thiếu phần đọc tiếng Nhật. Hãy mở terminal trong thư mục TASlation và chạy ./install.sh. Các trang đã dịch vẫn hiển thị.",
}

# Linux and macOS: the codes whose text above names a part of Windows (the PC, a Windows user), as said there
# (`taslation.messages.TEMPLATES_WORDS`, `taslation.systemtexts`); macOS's own words after them
TEMPLATES_WORDS: dict[str, str] = {
    "ollama.http_error": "Chương trình dịch đã từ chối ({status}). Bấm Dịch để thử lại; nếu lặp lại, hãy khởi động lại máy tính.",
    "health.ollama_no_answer": "Chương trình dịch đã không khởi động. Hãy khởi động lại máy tính rồi mở lại TASlation. Các trang đã dịch vẫn đọc được.",
    "store.protected": "Đã bảo vệ {files} tệp đã lưu: từ nay chỉ người dùng này mới mở được chúng, trên máy tính này.",
    "store.not_here": "{files} tệp đã lưu không mở được bằng người dùng này trên máy tính này: chúng được lưu bởi người dùng khác hoặc trên máy tính khác, hoặc đã hỏng. TASlation không bao giờ ghi đè lên chúng: cuốn sách đó bắt đầu lại từ đầu, và tệp của nó được giữ bên cạnh dưới tên mới. Để đưa bản dịch của một cuốn sách sang đây, hãy xuất chúng ở nơi đã lưu (Tệp > Kệ sách bản dịch... > Xuất bản dịch...) rồi nhập tệp đó ở đây (Nhập...).",
    "store.set_aside": "Một tệp đã lưu của cuốn sách này không mở được bằng người dùng này trên máy tính này: nó được lưu bởi người dùng khác hoặc trên máy tính khác, hoặc đã hỏng. Tệp được giữ lại với tên {path}, và cuốn sách bắt đầu lại từ đầu ở đây. Để đưa bản dịch sang đây, hãy xuất chúng ở nơi đã lưu (Tệp > Kệ sách bản dịch... > Xuất bản dịch...) rồi nhập tệp đó ở đây (Nhập...).",
}
TEMPLATES_MAC_WORDS: dict[str, str] = {
    "ollama.http_error": "Chương trình dịch đã từ chối ({status}). Bấm Dịch để thử lại; nếu lặp lại, hãy khởi động lại máy Mac.",
    "health.ollama_no_answer": "Chương trình dịch đã không khởi động. Hãy khởi động lại máy Mac rồi mở lại TASlation. Các trang đã dịch vẫn đọc được.",
}

# in an installed package (`taslation.messages.TEMPLATES_PACKAGED`): no install.cmd there
TEMPLATES_PACKAGED: dict[str, str] = {
    "ollama.model_missing": "Mô hình dịch {model} chưa được cài đặt. Hãy đóng TASlation rồi mở lại: khi đó nó sẽ đề nghị tải xuống.",
    "translator.model_missing": "Mô hình dịch cho ngôn ngữ này, {name}, chưa được cài đặt. Tệp > Tải mô hình sẽ cài đặt nó.",
    "translator.other_model": "Mô hình dịch cho ngôn ngữ này, {name}, chưa được cài; tạm thời dịch bằng {used}. Tệp > Tải mô hình sẽ cài {name}.",
    "ocr.model_missing": "Thiếu phần đọc tiếng Nhật. Hãy đóng TASlation rồi mở lại: khi đó nó sẽ đề nghị tải xuống. Các trang đã dịch vẫn hiển thị.",
    "ocr.one_reader": "Phần đọc tiếng Nhật đang chạy ở dạng cơ bản. Hãy đóng TASlation rồi mở lại: khi đó nó sẽ đề nghị tải những gì còn thiếu.",
    "layout.classical": "Chữ trên hình vẽ đang được tìm theo cách cơ bản.",
    "health.ollama_not_installed": "Chương trình dịch không có trong các tệp của TASlation. Hãy sửa chữa TASlation trong Cài đặt > Ứng dụng, hoặc cài đặt lại.",
    "health.ocr_missing": "Thiếu phần đọc tiếng Nhật. Hãy đóng TASlation rồi mở lại: khi đó nó sẽ đề nghị tải xuống. Các trang đã dịch vẫn hiển thị.",
}
