# TASlation

[English](../../README.md) · [日本語](../../README.ja.md) · [Español](README.es.md) · [Português (Brasil)](README.pt.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · [Italiano](README.it.md) · [Nederlands](README.nl.md) · [Polski](README.pl.md) · [Русский](README.ru.md) · [Türkçe](README.tr.md) · [Bahasa Indonesia](README.id.md) · [Tiếng Việt](README.vi.md) · [简体中文](README.zh.md) · [繁體中文](README.zh-tw.md) · [한국어](README.ko.md) · [ไทย](README.th.md)

Đây là bản dịch máy, chưa được người bản ngữ xem lại (Machine-translated; no native review.). Văn bản tiếng Nhật, [README.ja.md](../../README.ja.md), là bản gốc và được ưu tiên ở những chỗ hai bản khác nhau. Hướng dẫn sử dụng, cài đặt và vị trí pháp lý mà văn bản này liên kết tới đều bằng tiếng Anh.

**Công cụ để đọc manga của chính bạn trên máy tính của chính bạn, vừa đọc vừa dịch**

TASlation (Tool Assisting Self-translation of manga) đọc trang manga mà trình xem của bạn đang hiển thị, dịch ngay trên máy tính này và hiển thị bản dịch đè lên trang trong trình xem. TASlation không có cửa sổ riêng: chỉ có một lớp trong suốt phía trên trình xem và hai khung bên cạnh trang.

* **Không giới hạn**: không giới hạn số trang hay số lần, và không cần tài khoản.
* **Không gì rời khỏi máy**: trang, lời thoại và những gì bạn đã đọc đều không ra khỏi máy tính này.
* **Đọc như thường lệ**: trong trình xem quen thuộc, lật trang bằng các phím quen thuộc.

https://github.com/user-attachments/assets/5c046a79-19c0-4df8-aae2-bd92cf994990

Các trang trong video trên lấy từ バルーンドリーム của Mitsuki Kuchitaka (朽鷹みつき), có trong [bộ dữ liệu OpenMantra](https://github.com/mantra-inc/open-mantra-dataset) (do Mantra Inc. công bố; Hinami, Ishiwatari, Yasuda, Matsui, "Towards Fully Automated Manga Translation", AAAI 2021). Bộ dữ liệu được cung cấp theo giấy phép [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) (ghi công, phi thương mại); các trang trong video đã được chỉnh sửa.

## Tính năng

* **Dịch thời gian thực**: khi bạn lật trang trong trình xem, các bong bóng của trang được thay bằng bản dịch ngay tại chỗ, theo thứ tự đọc (bắt đầu từ bong bóng ở góc trên bên phải). Trên máy tính khuyến nghị, bong bóng đầu tiên xuất hiện khoảng 0,8 giây sau khi lật trang (trên màn hình hiển thị một hoặc hai trang), và sau đó bản dịch thường tiến nhanh hơn tốc độ bạn đọc.
* **Đè lên trình xem**: bản dịch hiện ra dưới dạng một lớp trong suốt phía trên trang mà trình xem hiển thị. Các phím vẫn đến trình xem, nên cách lật trang vẫn là của trình xem (TASlation chỉ nhận vài phím: F2 hiện hoặc ẩn bản dịch, Shift+F2 dịch trang, Ctrl+F2 mở menu, và khi đang chỉnh sửa, Insert thêm chỗ cần dịch, Delete bỏ các vùng đã chọn, Ctrl+Z và Ctrl+Y hoàn tác và làm lại. Có thể đổi các phím này trong Công cụ → "Phím tắt..."). Nếu đánh dấu "Chế độ người đọc" ở khung bên trái, cả cú bấm chuột và con lăn cũng đến trình xem. Ở chế độ người đọc, khi đặt con trỏ lên một bản dịch, chỉ bong bóng đó hiện chữ gốc, và khung bên cạnh hiện chữ gốc cùng bản dịch để sao chép hoặc dịch lại.
* **Dịch trong nền**: trang bạn lật qua trước khi dịch xong vẫn tiếp tục được đọc và dịch trong nền (trang mà trình xem đã hiển thị từ 0,8 giây trở lên). Khi bạn quay lại trang đó, bản dịch đã có sẵn. Khung bên phải hiển thị tiến độ.
* **Không giới hạn**: miễn phí dù bạn đọc bao nhiêu trang và dịch lại bao nhiêu lần. Không tài khoản, không hạn mức.
* **Hoàn toàn cục bộ**: việc đọc và dịch đều diễn ra trên máy tính này, trang và bản dịch không được gửi ra ngoài. Bản ghi về những gì bạn đã đọc chỉ có trên máy tính này. Cũng không có việc huấn luyện thêm AI.
* **Trình xem nào cũng được**: cửa sổ của trình xem được đọc bằng cách chụp màn hình. Hoạt động với mọi trình xem có thể chụp ảnh màn hình. TASlation không gửi phím hay cú bấm nào đến trình xem và không di chuyển cửa sổ của nó.
* **Nhiều ngôn ngữ**: dịch sang 20 ngôn ngữ (tiếng Anh, tiếng Tây Ban Nha, tiếng Bồ Đào Nha (Brazil), tiếng Pháp, tiếng Đức, tiếng Ý, tiếng Nga, tiếng Ba Lan, tiếng Hà Lan, tiếng Thổ Nhĩ Kỳ, tiếng Indonesia, tiếng Việt, tiếng Thái, tiếng Trung (Giản thể), tiếng Trung (Phồn thể), tiếng Hàn, tiếng Ả Rập, tiếng Do Thái, tiếng Hindi, tiếng Bengal). Các khung và hộp thoại có 17 ngôn ngữ.
* **Dịch chính xác**: chữ được đọc bằng 3 mô hình OCR, và khi các kết quả đọc khác nhau, kết quả gần nhất với hai kết quả còn lại được chọn. Chữ được xóa theo hai cách (bong bóng trắng được tô bằng màu giấy; dưới chữ nằm trên hình vẽ, mô hình phục hồi ảnh LaMa vẽ bù phần hình). Việc dịch do PLaMo 3 Translate 2B, một mô hình chuyên dịch, thực hiện; mô hình được cung cấp ngữ cảnh của các trang trước và từ điển tên và thuật ngữ. Khi bản dịch không vừa theo chiều ngang trong một bong bóng cao và hẹp, các dòng được xoay 90 độ và đặt dọc theo bong bóng. Bản dịch không bao giờ bị rút ngắn cho vừa. Các từ tượng thanh viết tay nhận diện được sẽ được sắp chữ như từ tượng thanh.
* **Công cụ chỉnh sửa bản dịch**: khi khởi động, TASlation ở trạng thái chỉnh sửa, và bạn sửa ngay trên trình xem (khi chỉ đọc, hãy dùng "Chế độ người đọc"). Bấm để chọn một vùng, kéo để di chuyển hoặc đổi kích thước, bấm đúp để mở trình sửa vùng, Delete để bỏ, và đặt con trỏ lên trên sẽ thấy chữ gốc. Bạn có thể thêm vùng, đổi thứ tự đọc, viết lại bản dịch, chọn phông chữ, chữ đậm và chữ nghiêng, chọn cách xóa chữ được vẽ trên hình và hiệu ứng của chữ mới, giữ một từ điển tên và thuật ngữ (từ điển bộ truyện), cũng như tìm và thay thế. Bản dịch và từ điển bộ truyện có thể được xuất ra tệp `.mangamod` và nhập từ các tệp đó. Chỉnh sửa → "Hoàn tác" (Ctrl+Z) hoàn tác một thay đổi.
* **Miễn phí**: tác giả không thu lợi gì từ chương trình này. Chương trình miễn phí, không quảng cáo, không nhận quyên góp và không có bản trả phí.
* **Chạy trên máy tính cấu hình vừa phải**: GPU NVIDIA có 6 GB bộ nhớ là đủ. Với GPU 4 GB, mọi thứ trừ mô hình OCR thứ ba đều chạy trên GPU (chưa thử trên GPU 4 GB). Không có GPU vẫn chạy được, nhưng một màn hình hai trang khi đó mất khoảng 4 lần thời gian.

## Những gì không làm

TASlation không có các chức năng sau:

* lưu ảnh trang
* tự động điều khiển trình xem
* vượt qua cơ chế chống chụp màn hình

## Cài đặt

1. [Tải ZIP về](https://github.com/tamachi955/taslation/archive/refs/heads/main.zip) và giải nén toàn bộ.
2. Bấm đúp vào `install.cmd`.
3. Mở sách trong trình xem và khởi động "TASlation" từ menu Start. Để thoát, dùng Tệp → "Thoát" ở khung bên trái, hoặc nút TASlation trên thanh tác vụ.

Các câu hỏi (ngôn ngữ đích, việc đồng ý với giấy phép của các mô hình, v.v.) được hỏi gộp ngay từ đầu. Sau đó việc cài đặt mất khoảng 15–60 phút.

### Cập nhật

Ở khung bên trái, chọn Trợ giúp → "Kiểm tra bản cập nhật..." rồi bấm "Cập nhật ngay". Hoặc tải ZIP mới, đóng TASlation rồi bấm đúp vào `update.cmd`. TASlation phiên bản 0.8.1 trở về trước cần được cập nhật một lần bằng ZIP.

Việc cập nhật từ TASlation 1.x lên 2.0.0 trở lên không thể hoàn tác. Vì 2.0.0 không dùng Ollama, bản cập nhật này xóa các mô hình của TASlation khỏi Ollama. Do đó, nó hỏi một lần trước khi thay đổi bất cứ điều gì.

### Gỡ cài đặt

Bấm đúp vào `uninstall.cmd`, và xóa thư mục khi đã xong.

### Linux và macOS (thử nghiệm)

TASlation cho Linux và macOS là bản thử nghiệm trong 2.8.0. Nó chỉ được kiểm chứng trên các máy do GitHub lưu trữ, chỉ bằng bộ xử lý: toàn bộ bộ kiểm thử, và chương trình từ đầu đến cuối với một trình xem thay thế trên Linux với X11, trên Linux với Wayland (GNOME, với cửa sổ của trình xem ở bất kỳ trạng thái nào) và trên macOS. Nó chưa từng chạy trên một máy tính Linux thật hay một máy Mac thật, cũng như trên GPU của chúng. Hệ thống mà TASlation đã được kiểm chứng là Windows.

1. Tải ZIP về, giải nén toàn bộ, vào thư mục đó trong cửa sổ dòng lệnh (terminal) và chạy `bash install.sh` (chỉ hiển thị bằng tiếng Anh, không cài gì vào hệ thống, và cho biết cách lấy những gì còn thiếu).
2. Trên Linux, khởi động "TASlation" từ menu ứng dụng hoặc bằng `./TASlation.sh` (cần một phiên X11 hoặc Wayland). Trên macOS, bấm đúp vào `TASlation.command` sau khi đã cấp cho chương trình mà trình cài đặt nêu ở cuối hai quyền được nêu ở đó (ghi màn hình và trợ năng). Trên máy Mac, phím trên trang là ⌃⌥ cùng một chữ cái (⌃⌥S hiện hoặc ẩn bản dịch).

Trên Wayland, TASlation đọc trình xem qua hộp thoại chia sẻ màn hình của môi trường màn hình nền. Trên một môi trường màn hình nền không gửi hình ảnh của màn hình được chia sẻ, nó chỉ hoạt động khi trình xem chiếm toàn bộ màn hình, và trên KDE Plasma chưa thể kiểm chứng trình xem trong một cửa sổ thông thường.

Cập nhật bằng Trợ giúp → "Kiểm tra bản cập nhật..." hoặc bằng `./update.sh`. Những khác biệt khác, và những gì chưa được kiểm chứng, có trong [docs/INSTALL.md](../INSTALL.md).

## Yêu cầu hệ thống

| Mục | Cần có |
|---|---|
| Hệ điều hành | Windows 10 (phiên bản 1903 trở lên) / 11 (64-bit). Thử nghiệm: Linux (x86-64, một phiên X11 hoặc Wayland) và macOS 14 trở lên (Apple silicon) |
| GPU | Khuyến nghị GPU NVIDIA (6 GB bộ nhớ). Với 4 GB, hoặc không có GPU, vẫn chạy được |
| Trình điều khiển đồ họa | Nếu dùng GPU NVIDIA, trình điều khiển NVIDIA mới nhất (đã kiểm tra với 621.47 của tháng 12 năm 2026). Với trình điều khiển cũ hơn, việc dịch chạy trên bộ xử lý cho đến khi cập nhật |
| Màn hình | Khuyến nghị 1920×1080 trở lên. Màn hình nhỏ hơn hoặc tỷ lệ 16:10 cũng dùng được; ở nơi có ít chỗ bên cạnh trang, các khung sẽ hẹp lại |
| RAM | Khuyến nghị 16 GB |
| Dung lượng đĩa trống | Khoảng 4,6 GB (gồm mô hình dịch khoảng 1,8 GB). Trên máy có GPU NVIDIA, thêm khoảng 3,7 GB |
| Mạng | Chỉ dùng khi cài đặt và cập nhật |
| Trình xem | Ứng dụng hoặc trình duyệt hiển thị sách |

Chương trình dịch mà TASlation khởi động chỉ trả lời TASlation, bên trong máy tính này, và dừng khi đóng TASlation.

Với GPU của hãng khác ngoài NVIDIA, việc dịch chạy trên GPU đó qua Vulkan, với trình điều khiển mới nhất của hãng đó. Trên Windows, việc đọc trang (OCR và xóa chữ) cũng chạy trên GPU đó qua Vulkan nếu vượt qua bước kiểm tra của TASlation khi khởi động; nếu không thì chạy trên bộ xử lý. Trên máy có GPU Intel Arc, hoặc có một số Radeon RX 7000 / RX 9000 hay một số GPU tích hợp của bộ xử lý Ryzen AI, `install.cmd` sẽ hỏi có dùng bản dựng thử nghiệm, vốn thực hiện cả việc đọc trang trên GPU đó, hay không (danh sách các GPU này có trong [docs/INSTALL.md](../INSTALL.md)). Dự án chưa thực hiện bất kỳ phép đo nào trên phần cứng như vậy. Nếu đặt `translator_device = "cpu"` trong tệp cài đặt (Công cụ → "Mở tệp cài đặt"), việc dịch sẽ chạy trên bộ xử lý.

Khi ngay cả khung đã thu hẹp cũng không có chỗ (ví dụ, hiển thị hai trang toàn màn hình trên màn hình 16:10 với tỷ lệ hiển thị 200 %), phím của "Mở menu" sẽ mở menu. Có thể xem phím đó trong Công cụ → "Phím tắt..." (Ctrl+F2 nếu bạn chưa đổi).

Khi dịch sang tiếng Bồ Đào Nha (Brazil) và tiếng Thổ Nhĩ Kỳ, một mô hình dịch khác (khoảng 2,7 GB) được dùng, nên cần khoảng 5,5 GB dung lượng đĩa trống.

| Xử lý | Có GPU | Không có GPU |
|---|---|---|
| Một màn hình hiển thị một trang (khoảng 7 dòng) | khoảng 2 giây | khoảng 8 giây |
| Một màn hình hiển thị hai trang (khoảng 17 dòng) | khoảng 4 giây | khoảng 18 giây |

Đo trên Intel Core i7-9700F với 48 GB RAM và GeForce GTX 1660 Ti (6 GB).

## Tài liệu

* [Hướng dẫn sử dụng](../MANUAL.md): cách dùng, cài đặt, các giới hạn
* [Chi tiết về cài đặt và yêu cầu hệ thống](../INSTALL.md)
* [Vị trí pháp lý](../LEGAL.md): theo từng nước
* [Quyền riêng tư](../../PRIVACY.md): những gì ở lại trên máy tính và khi nào mạng được dùng (tiếng Anh)
* [Lịch sử thay đổi](../../CHANGELOG.md)

## Giấy phép

Mã nguồn của TASlation theo giấy phép MIT (`LICENSE`). Các dự án và mô hình mà nó dùng, cùng giấy phép của chúng, được liệt kê trong [docs/THIRD_PARTY.md](../THIRD_PARTY.md). Trọng số của 3 mô hình OCR theo giấy phép CC BY-NC-SA 4.0, và mỗi người tự đồng ý rồi tải về khi cài đặt. Chương trình dịch là máy chủ của llama.cpp (giấy phép MIT), được trình cài đặt tải về từ các bản phát hành chính thức của llama.cpp.

Built with PLaMo: việc dịch dùng PLaMo 3 Translate 2B của Preferred Networks (PLaMo Community License, sửa đổi ngày 17 tháng 11 năm 2026). Tiếng Bồ Đào Nha (Brazil) và tiếng Thổ Nhĩ Kỳ dùng Qwen3.5 4B (Apache-2.0).
