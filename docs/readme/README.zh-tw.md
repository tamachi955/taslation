# TASlation

[English](../../README.md) · [日本語](../../README.ja.md) · [Español](README.es.md) · [Português (Brasil)](README.pt.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · [Italiano](README.it.md) · [Nederlands](README.nl.md) · [Polski](README.pl.md) · [Русский](README.ru.md) · [Türkçe](README.tr.md) · [Bahasa Indonesia](README.id.md) · [Tiếng Việt](README.vi.md) · [简体中文](README.zh.md) · [繁體中文](README.zh-tw.md) · [한국어](README.ko.md) · [ไทย](README.th.md)

本文為機器翻譯，未經母語人士審閱（Machine-translated; no native review.）。日文文本 [README.ja.md](../../README.ja.md) 為原文，兩者不一致時以日文為準。本文連結的手冊、安裝說明和法律定位皆為英文。

**在自己的電腦上，邊翻譯邊閱讀自己的漫畫的工具**

TASlation（Tool Assisting Self-translation of manga）讀取您的檢視器正在顯示的漫畫頁面，在這台電腦上翻譯，並把譯文疊加顯示在檢視器的頁面上。TASlation 沒有自己的視窗，只有檢視器上方的一層透明圖層和頁面旁邊的兩個窗格。

* **沒有上限**：頁數和次數都沒有上限，也不需要帳號。
* **不離開您的電腦**：頁面、台詞以及您讀過什麼，都不會離開這台電腦。
* **照常閱讀**：在平常的檢視器裡，用平常的按鍵翻頁即可。

https://github.com/user-attachments/assets/5c046a79-19c0-4df8-aae2-bd92cf994990

上面影片中的頁面來自 [OpenMantra 資料集](https://github.com/mantra-inc/open-mantra-dataset)（Mantra Inc. 發布；Hinami, Ishiwatari, Yasuda, Matsui，「Towards Fully Automated Manga Translation」，AAAI 2021）收錄的《バルーンドリーム》（朽鷹みつき 著），該資料集以 [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/)（姓名標示－非商業性）提供（影片中有修改）。

## 功能

* **即時翻譯**：在檢視器中翻頁後，頁面上的對話框會依閱讀順序（從右上角的對話框開始）當場換成譯文。在建議配備下，從翻頁到第一個對話框約 0.8 秒（雙頁顯示時也一樣），之後翻譯的速度通常比閱讀速度更快。
* **疊加在檢視器上**：譯文以透明圖層的形式顯示在檢視器所顯示的頁面上。按鍵照樣傳給檢視器，所以翻頁方式仍是檢視器自己的（TASlation 只接收少數幾個按鍵：F2 顯示或隱藏譯文，Shift+F2 翻譯頁面，Ctrl+F2 開啟選單；編輯時，Insert 新增要翻譯的位置，Delete 刪除所選區域，Ctrl+Z 和 Ctrl+Y 復原和重做。可在「工具」→「快速鍵...」中變更）。在左側窗格中勾選「讀者模式」後，點選和滾輪也都會傳給檢視器。在讀者模式下，把指標停在譯文上，只有那個對話框會顯示原文，旁邊的窗格會顯示原文和譯文，可以複製或重新翻譯。
* **背景翻譯**：譯文完成前就翻過去的頁面，也會在背景繼續讀取和翻譯（檢視器顯示了 0.8 秒以上的頁面）。回到那一頁時，譯文已經準備好了。進度顯示在右側窗格中。
* **沒有上限**：無論讀多少頁、重新翻譯多少次，都是免費的。沒有帳號，也沒有次數配額。
* **完全本機**：讀取和翻譯都在這台電腦內進行，頁面和譯文都不會傳送到外部。讀過什麼的紀錄只存在於這台電腦上。也不會對 AI 進行追加訓練。
* **任何檢視器**：透過擷取檢視器視窗的螢幕畫面來讀取。凡是能擷取螢幕畫面的檢視器都支援。TASlation 既不會向檢視器傳送按鍵或點選，也不會移動檢視器的視窗。
* **多語言**：可翻譯成 20 種語言（英語、西班牙語、葡萄牙語（巴西）、法語、德語、義大利語、俄語、波蘭語、荷蘭語、土耳其語、印尼語、越南語、泰語、簡體中文、繁體中文、韓語、阿拉伯語、希伯來語、印地語、孟加拉語）。窗格和對話方塊支援 17 種語言。
* **準確的翻譯**：文字由 3 個 OCR 模型讀取，讀取結果不一致時，採用與另外 2 個最接近的結果。文字擦除分兩種方式（白色對話框用紙張的顏色填滿；畫面上的文字則由影像修補模型 LaMa 補全畫面）。翻譯使用翻譯專用模型 PLaMo 3 Translate 2B，並向其提供前面頁面的上下文以及名字和用語的辭典。在細長的直式對話框中橫排放不下的譯文，會把行旋轉 90 度，沿著對話框排列。不會為了放得下而縮短譯文。能辨識出的手寫狀聲詞會以狀聲詞的方式排版。
* **翻譯編輯工具**：啟動時處於編輯狀態，可以直接在檢視器上修改（只閱讀時請切換到「讀者模式」）。按一下選取區域，拖曳可移動或改變大小，按兩下開啟區域編輯器，按 Delete 刪除，指標停在上面時可以看到原文。可以新增區域、調整閱讀順序、改寫譯文、指定字型、粗體和斜體、指定畫在畫面上的文字的擦除方式和新文字的效果、使用名字和用語的辭典（系列辭典）、尋找和取代。譯文和系列辭典可以匯出為 `.mangamod` 檔案，也可以從這些檔案匯入。變更可以用「編輯」→「復原」（Ctrl+Z）還原。
* **免費**：作者不透過本程式獲得任何收益。免費，沒有廣告，不接受捐款，也沒有付費版。
* **在一般電腦上執行**：記憶體 6 GB 的 NVIDIA GPU 即可執行。4 GB 的 GPU 上，除第 3 個 OCR 模型外全部在 GPU 上執行（未在 4 GB 的 GPU 上試過）。沒有 GPU 也能執行，但雙頁的畫面約需 4 倍的時間。

## 不做的事

TASlation 沒有以下功能：

* 儲存頁面影像
* 自動操作檢視器
* 解除擷取保護

## 安裝

1. [下載 ZIP](https://github.com/tamachi955/taslation/archive/refs/heads/main.zip) 並全部解壓縮。
2. 按兩下 `install.cmd`。
3. 在檢視器中開啟書，從「開始」功能表的「TASlation」啟動。結束時，使用左側窗格的「檔案」→「結束」，或工作列上 TASlation 的按鈕。

問題（翻譯的目標語言、是否同意模型的授權等）會在開始時一併詢問。之後大約 15～60 分鐘完成。

### 更新

在左側窗格中選擇「說明」→「檢查更新...」，然後按「立即更新」。或者下載新的 ZIP，關閉 TASlation 後按兩下 `update.cmd`。0.8.1 及更早版本的 TASlation，請用 ZIP 更新一次。

從 TASlation 1.x 更新到 2.0.0 及之後的版本後無法還原。由於 2.0.0 不使用 Ollama，這次更新會從 Ollama 中刪除 TASlation 的模型。因此，在做任何變更之前會確認一次。

### 解除安裝

按兩下 `uninstall.cmd`，完成後刪除資料夾。

### Linux 和 macOS（試驗性）

Linux 和 macOS 版 TASlation 在 2.8.0 中是試驗性的。只在 GitHub 代管的機器上、只用處理器驗證過：完整的測試套件，以及用替代檢視器在使用 X11 的 Linux、使用 Wayland 的 Linux（GNOME，檢視器視窗處於任何狀態）和 macOS 上從頭到尾執行程式。還沒有在真實的 Linux 電腦或真實的 Mac 上執行過，也沒有在它們的 GPU 上執行過。經過驗證的系統是 Windows。

1. 下載 ZIP 並全部解壓縮，在終端機中進入該資料夾，執行 `bash install.sh`（只以英文顯示，不在系統中安裝任何東西，缺少的東西會告訴你如何取得）。
2. 在 Linux 上，從應用程式選單中的「TASlation」或用 `./TASlation.sh` 啟動（需要 X11 或 Wayland 工作階段）。在 macOS 上，先給安裝程式最後指出的程式授予那裡指出的兩項權限（螢幕錄製和輔助使用），然後按兩下 `TASlation.command`。在 Mac 上，頁面上的按鍵是 ⌃⌥ 加字母鍵（⌃⌥S 顯示或隱藏譯文）。

在 Wayland 下，TASlation 透過桌面的螢幕分享對話方塊讀取檢視器。在不傳送分享螢幕畫面的桌面上，只有檢視器佔滿整個螢幕時才能使用；在 KDE Plasma 上，未能驗證一般視窗中的檢視器。

用「說明」→「檢查更新...」或 `./update.sh` 更新。其他不同之處以及尚未驗證的內容，請見 [docs/INSTALL.md](../INSTALL.md)。

## 系統需求

| 項目 | 需要的條件 |
|---|---|
| 作業系統 | Windows 10（版本 1903 以上）/ 11（64 位元）。試驗性：Linux（x86-64，X11 或 Wayland 工作階段）和 macOS 14 以上（Apple 晶片） |
| GPU | 建議使用 NVIDIA 的 GPU（記憶體 6 GB）。4 GB 或沒有 GPU 也能執行 |
| 顯示卡驅動程式 | 使用 NVIDIA 的 GPU 時，需要最新的 NVIDIA 驅動程式（已用 2026 年 12 月的 621.47 確認）。驅動程式較舊時，在更新之前翻譯在處理器上執行 |
| 螢幕 | 建議 1920×1080 以上。較小的螢幕或 16:10 的螢幕也能使用。頁面旁空間較少時，窗格會變窄 |
| 記憶體 | 建議 16 GB |
| 可用磁碟空間 | 約 4.6 GB（含約 1.8 GB 的翻譯模型）。有 NVIDIA GPU 的電腦還需約 3.7 GB |
| 網路 | 僅在安裝及更新時使用 |
| 檢視器 | 顯示書籍的應用程式或瀏覽器 |

TASlation 啟動的翻譯程式只在這台電腦內回應 TASlation，關閉 TASlation 後即停止。

使用 NVIDIA 以外廠商的 GPU 時，翻譯在該廠商的最新驅動程式下透過 Vulkan 在該 GPU 上執行。在 Windows 上，頁面讀取（OCR 和文字擦除）若通過 TASlation 啟動時的檢查，也透過 Vulkan 在該 GPU 上執行，否則在處理器上執行。在裝有 Intel Arc GPU，或者部分 Radeon RX 7000 / RX 9000 或部分 Ryzen AI 內建 GPU 的電腦上，`install.cmd` 會詢問是否使用把頁面讀取也放到該 GPU 上進行的試驗性版本（適用的 GPU 清單見 [docs/INSTALL.md](../INSTALL.md)）。本專案沒有在這類硬體上做過任何測量。在設定檔（「工具」→「開啟設定檔」）中設為 `translator_device = "cpu"` 後，翻譯會在處理器上執行。

窗格變窄後仍然放不下時（例如在顯示比例 200 % 的 16:10 螢幕上全螢幕顯示雙頁時），可以用「開啟選單」的按鍵開啟選單。按鍵可在「工具」→「快速鍵...」中查看（未變更時為 Ctrl+F2）。

翻譯成葡萄牙語（巴西）和土耳其語時會使用另一個翻譯模型（約 2.7 GB），因此需要約 5.5 GB 的可用磁碟空間。

| 處理 | 有 GPU | 無 GPU |
|---|---|---|
| 一個畫面顯示 1 頁（約 7 行） | 約 2 秒 | 約 8 秒 |
| 一個畫面顯示 2 頁（約 17 行） | 約 4 秒 | 約 18 秒 |

測量環境為 Intel Core i7-9700F、記憶體 48 GB、GeForce GTX 1660 Ti（6 GB）。

## 文件

* [手冊](../MANUAL.md)：使用方法、設定、限制事項
* [安裝和系統需求詳情](../INSTALL.md)
* [法律定位](../LEGAL.md)：各國概況
* [隱私](../../PRIVACY.md)：留在電腦上的內容，以及何時使用網路（英文）
* [變更記錄](../../CHANGELOG.md)

## 授權

TASlation 的程式碼採用 MIT 授權（`LICENSE`）。所使用的專案和模型及其授權見 [docs/THIRD_PARTY.md](../THIRD_PARTY.md)。3 個 OCR 模型的權重採用 CC BY-NC-SA 4.0，由每個人在安裝時自行同意並取得。翻譯程式是 llama.cpp 的伺服器（MIT 授權），由安裝程式從 llama.cpp 的官方發行版本下載。

Built with PLaMo：翻譯使用 Preferred Networks 的 PLaMo 3 Translate 2B（PLaMo Community License，2026 年 11 月 17 日修訂）。葡萄牙語（巴西）和土耳其語使用 Qwen3.5 4B（Apache-2.0）。
