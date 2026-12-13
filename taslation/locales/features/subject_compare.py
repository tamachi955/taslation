"""The window's words for the region editor's Compare, beside its Subject list (`ui.dialogs.review`: `COMPARE_WORD`,
`COMPARE_TIP`, `ASKING`'s "compare", `COMPARED`): the button, its tip, the line while the model is asked for the line
with each subject (`subjects.KEYS`), and the line once the translations are listed under the Subject row. The rows
themselves are labelled with the subjects' own words (`locales.features.subjects`), joined by " / ".

Machine-translated; no native review."""

TEXTS: dict[str, dict[str, str]] = {
    "Compare": {
        "ja": "比べる",
        "es": "Comparar",
        "pt": "Comparar",
        "fr": "Comparer",
        "de": "Vergleichen",
        "it": "Confronta",
        "nl": "Vergelijken",
        "pl": "Porównaj",
        "ru": "Сравнить",
        "tr": "Karşılaştır",
        "id": "Bandingkan",
        "vi": "So sánh",
        "zh": "比较",
        "zh-tw": "比較",
        "ko": "비교",
        "th": "เปรียบเทียบ",
    },
    "Ask the model for this line with each subject and show the translations side by side. Pick the one that fits "
    "the picture.": {
        "ja": "この台詞を主語ごとにモデルに訳してもらい、訳文を並べて表示します。絵に合うものを選んでください。",
        "es": "Pide al modelo esta línea con cada sujeto y muestra las traducciones una junto a otra. Elige la que "
              "encaje con el dibujo.",
        "pt": "Pede esta fala ao modelo com cada sujeito e mostra as traduções lado a lado. Escolha a que combina "
              "com o desenho.",
        "fr": "Demande cette réplique au modèle avec chaque sujet et affiche les traductions côte à côte. "
              "Choisissez celle qui correspond à l'image.",
        "de": "Fragt das Modell mit jedem Subjekt nach dieser Zeile und zeigt die Übersetzungen nebeneinander. "
              "Wählen Sie die, die zum Bild passt.",
        "it": "Chiede questa battuta al modello con ogni soggetto e mostra le traduzioni una accanto all'altra. "
              "Scegli quella adatta all'immagine.",
        "nl": "Vraagt het model om deze regel met elk onderwerp en toont de vertalingen naast elkaar. Kies de "
              "vertaling die bij het beeld past.",
        "pl": "Prosi model o tę kwestię z każdym podmiotem i pokazuje tłumaczenia obok siebie. Wybierz to, które "
              "pasuje do obrazka.",
        "ru": "Запрашивает у модели эту реплику с каждым подлежащим и показывает переводы рядом. Выберите тот, "
              "что подходит к рисунку.",
        "tr": "Bu satırı modelden her özneyle ister ve çevirileri yan yana gösterir. Resme uyanı seçin.",
        "id": "Meminta baris ini kepada model dengan setiap subjek dan menampilkan terjemahannya berdampingan. "
              "Pilih yang cocok dengan gambarnya.",
        "vi": "Hỏi mô hình dòng này với từng chủ ngữ và hiển thị các bản dịch cạnh nhau. Hãy chọn bản hợp với hình.",
        "zh": "按每个主语向模型请求这一句，并把译文并排显示。请选择与画面相符的那一条。",
        "zh-tw": "按每個主語向模型請求這一句，並把譯文並排顯示。請選擇與畫面相符的那一條。",
        "ko": "이 대사를 주어마다 모델에 요청하고 번역을 나란히 보여 줍니다. 그림에 맞는 것을 고르세요.",
        "th": "ขอให้โมเดลแปลบรรทัดนี้ด้วยประธานแต่ละแบบ แล้วแสดงคำแปลเรียงกัน เลือกอันที่เข้ากับภาพ",
    },
    "Asking the model with each subject...": {
        "ja": "主語ごとにモデルに問い合わせ中...",
        "es": "Pidiendo al modelo la línea con cada sujeto...",
        "pt": "Pedindo ao modelo a fala com cada sujeito...",
        "fr": "Demande de la réplique au modèle avec chaque sujet...",
        "de": "Das Modell wird mit jedem Subjekt gefragt...",
        "it": "Chiedo al modello la battuta con ogni soggetto...",
        "nl": "Het model wordt met elk onderwerp gevraagd...",
        "pl": "Prośba do modelu z każdym podmiotem...",
        "ru": "Запрос у модели с каждым подлежащим...",
        "tr": "Modele her özneyle soruluyor...",
        "id": "Meminta model dengan setiap subjek...",
        "vi": "Đang hỏi mô hình với từng chủ ngữ...",
        "zh": "正在按每个主语向模型请求...",
        "zh-tw": "正在按每個主語向模型要求...",
        "ko": "주어마다 모델에 요청하는 중...",
        "th": "กำลังขอคำแปลจากโมเดลด้วยประธานแต่ละแบบ...",
    },
    "The translations with each subject are under the Subject list: click the one that fits the picture.": {
        "ja": "主語ごとの訳文を「主語」の下に並べました。絵に合うものをクリックしてください。",
        "es": "Las traducciones con cada sujeto están bajo la lista Sujeto: haz clic en la que encaje con el dibujo.",
        "pt": "As traduções com cada sujeito estão sob a lista Sujeito: clique na que combina com o desenho.",
        "fr": "Les traductions avec chaque sujet sont sous la liste Sujet : cliquez sur celle qui correspond à "
              "l'image.",
        "de": "Die Übersetzungen mit jedem Subjekt stehen unter der Liste „Subjekt“: Klicken Sie auf die, die zum "
              "Bild passt.",
        "it": "Le traduzioni con ogni soggetto sono sotto l'elenco Soggetto: fai clic su quella adatta "
              "all'immagine.",
        "nl": "De vertalingen met elk onderwerp staan onder de lijst Onderwerp: klik op de vertaling die bij het "
              "beeld past.",
        "pl": "Tłumaczenia z każdym podmiotem są pod listą Podmiot: kliknij to, które pasuje do obrazka.",
        "ru": "Переводы с каждым подлежащим — под списком «Подлежащее»: щёлкните тот, что подходит к рисунку.",
        "tr": "Her özneyle çeviriler Özne listesinin altında: resme uyana tıklayın.",
        "id": "Terjemahan dengan setiap subjek ada di bawah daftar Subjek: klik yang cocok dengan gambarnya.",
        "vi": "Các bản dịch với từng chủ ngữ nằm dưới danh sách Chủ ngữ: hãy nhấp vào bản hợp với hình.",
        "zh": "按每个主语的译文已列在“主语”下方：请点击与画面相符的那一条。",
        "zh-tw": "按每個主語的譯文已列在「主語」下方：請按一下與畫面相符的那一條。",
        "ko": "주어마다의 번역을 '주어' 목록 아래에 나열했습니다. 그림에 맞는 것을 클릭하세요.",
        "th": "คำแปลตามประธานแต่ละแบบอยู่ใต้รายการ ประธาน: คลิกอันที่เข้ากับภาพ",
    },
}
