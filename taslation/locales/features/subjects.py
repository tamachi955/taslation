"""The window's words for the subject a line leaves out, as the region editor offers it (`taslation.subjects`): its
label, its tip and the persons of its list (none is the Kind list's "(not set)"). A region keeps a fixed key for each
person, never these words; they are shown in the editor's list and in a box's label in translator mode. Where the
window's language has one word for two persons (she and they in German and Dutch, he and she in Turkish, Indonesian
and Thai), the word says which.

Machine-translated; no native review."""

TEXTS: dict[str, dict[str, str]] = {
    "Subject:": {
        "ja": "主語:",
        "es": "Sujeto:",
        "pt": "Sujeito:",
        "fr": "Sujet :",
        "de": "Subjekt:",
        "it": "Soggetto:",
        "nl": "Onderwerp:",
        "pl": "Podmiot:",
        "ru": "Подлежащее:",
        "tr": "Özne:",
        "id": "Subjek:",
        "vi": "Chủ ngữ:",
        "zh": "主语：",
        "zh-tw": "主語：",
        "ko": "주어:",
        "th": "ประธาน:",
    },
    "Who does what the line says, where the Japanese leaves it out and the translation gets the person wrong. "
    "Ask again then translates the line with it.": {
        "ja": "日本語で省略されていて、訳文で人称を取り違えたときの、この台詞の主語です。"
              "選んでから「もう一度訳す」を押すと、その主語で訳し直します。",
        "es": "Quién hace lo que dice la línea, cuando el japonés lo omite y la traducción se equivoca de persona. "
              "Después, «Traducir de nuevo» traduce la línea con él.",
        "pt": "Quem faz o que a linha diz, quando o japonês o omite e a tradução erra a pessoa. "
              "Depois, \"Traduzir de novo\" traduz a linha com ele.",
        "fr": "Qui fait ce que dit la ligne, quand le japonais l'omet et que la traduction se trompe de personne. "
              "« Retraduire » traduit ensuite la ligne avec lui.",
        "de": "Wer tut, was die Zeile sagt, wenn das Japanische es weglässt und die Übersetzung die Person "
              "verwechselt. „Noch einmal übersetzen“ übersetzt die Zeile dann damit.",
        "it": "Chi fa ciò che dice la riga, quando il giapponese lo omette e la traduzione sbaglia persona. "
              "Poi «Traduci di nuovo» traduce la riga con esso.",
        "nl": "Wie doet wat de regel zegt, als het Japans het weglaat en de vertaling de persoon verwisselt. "
              "\"Opnieuw vertalen\" vertaalt de regel daarna ermee.",
        "pl": "Kto robi to, o czym mówi wiersz, gdy japoński to pomija, a tłumaczenie myli osobę. "
              "„Przetłumacz ponownie” tłumaczy wtedy wiersz z nim.",
        "ru": "Кто делает то, о чём говорит строка, когда японский текст это опускает, а перевод путает лицо. "
              "Затем «Перевести снова» переводит строку с ним.",
        "tr": "Japonca öğeyi atladığında ve çeviri kişiyi karıştırdığında, satırın söylediğini kim yapıyor. "
              "Ardından \"Yeniden çevir\" satırı bununla çevirir.",
        "id": "Siapa yang melakukan apa yang dikatakan baris ini, saat bahasa Jepangnya menghilangkannya dan "
              "terjemahannya salah orang. Lalu \"Terjemahkan lagi\" menerjemahkan baris itu dengannya.",
        "vi": "Ai làm điều câu thoại nói, khi tiếng Nhật lược bỏ nó và bản dịch nhầm ngôi. "
              "Sau đó \"Dịch lại\" dịch câu với chủ ngữ này.",
        "zh": "这句台词的主语：日语省略了它、译文弄错了人称时选择。之后“重新翻译”会按这个主语重新翻译。",
        "zh-tw": "這句台詞的主語：日語省略了它、譯文弄錯了人稱時選擇。之後「重新翻譯」會按這個主語重新翻譯。",
        "ko": "일본어에서 생략되어 번역이 인칭을 잘못 짚었을 때의 이 대사의 주어입니다. "
              "그다음 '다시 번역'이 이 주어로 다시 번역합니다.",
        "th": "ใครเป็นผู้ทำสิ่งที่บรรทัดนี้พูด เมื่อภาษาญี่ปุ่นละไว้และคำแปลใช้บุคคลผิด "
              "จากนั้น \"ถามอีกครั้ง\" จะแปลบรรทัดนี้ใหม่ด้วยประธานนี้",
    },
    "I": {
        "ja": "私",
        "es": "Yo",
        "pt": "Eu",
        "fr": "Je",
        "de": "Ich",
        "it": "Io",
        "nl": "Ik",
        "pl": "Ja",
        "ru": "Я",
        "tr": "Ben",
        "id": "Aku",
        "vi": "Tôi",
        "zh": "我",
        "zh-tw": "我",
        "ko": "나",
        "th": "ฉัน",
    },
    "We": {
        "ja": "私たち",
        "es": "Nosotros",
        "pt": "Nós",
        "fr": "Nous",
        "de": "Wir",
        "it": "Noi",
        "nl": "Wij",
        "pl": "My",
        "ru": "Мы",
        "tr": "Biz",
        "id": "Kami",
        "vi": "Chúng tôi",
        "zh": "我们",
        "zh-tw": "我們",
        "ko": "우리",
        "th": "พวกเรา",
    },
    "You": {
        "ja": "あなた",
        "es": "Tú / ustedes",
        "pt": "Você / vocês",
        "fr": "Tu / vous",
        "de": "Du / ihr",
        "it": "Tu / voi",
        "nl": "Jij / jullie",
        "pl": "Ty / wy",
        "ru": "Ты / вы",
        "tr": "Sen / siz",
        "id": "Kamu / kalian",
        "vi": "Bạn",
        "zh": "你 / 你们",
        "zh-tw": "你 / 你們",
        "ko": "너 / 너희",
        "th": "คุณ",
    },
    "He": {
        "ja": "彼",
        "es": "Él",
        "pt": "Ele",
        "fr": "Il",
        "de": "Er",
        "it": "Lui",
        "nl": "Hij",
        "pl": "On",
        "ru": "Он",
        "tr": "O (erkek)",
        "id": "Dia (laki-laki)",
        "vi": "Anh ấy",
        "zh": "他",
        "zh-tw": "他",
        "ko": "그",
        "th": "เขา (ผู้ชาย)",
    },
    "She": {
        "ja": "彼女",
        "es": "Ella",
        "pt": "Ela",
        "fr": "Elle",
        "de": "Sie (eine)",
        "it": "Lei",
        "nl": "Zij (één)",
        "pl": "Ona",
        "ru": "Она",
        "tr": "O (kadın)",
        "id": "Dia (perempuan)",
        "vi": "Cô ấy",
        "zh": "她",
        "zh-tw": "她",
        "ko": "그녀",
        "th": "เธอ (ผู้หญิง)",
    },
    "They": {
        "ja": "彼ら",
        "es": "Ellos / ellas",
        "pt": "Eles / elas",
        "fr": "Ils / elles",
        "de": "Sie (mehrere)",
        "it": "Loro",
        "nl": "Zij (meer)",
        "pl": "Oni / one",
        "ru": "Они",
        "tr": "Onlar",
        "id": "Mereka",
        "vi": "Họ",
        "zh": "他们",
        "zh-tw": "他們",
        "ko": "그들",
        "th": "พวกเขา",
    },
}
