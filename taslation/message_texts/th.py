"""Thai (ไทย) templates for `taslation.messages` (see `taslation.message_texts`): polite and neutral, with กรุณา where the
window asks for something and no gendered ending; its buttons as the window names them (หยุด).
Thai has no plural: a count stands before its noun or counter and nothing agrees with it ({bubbles} บอลลูน). No full
stops: sentences are parted by a space, which is also where a line can break, so none runs long without one.

Machine-translated; no native review."""

TEMPLATES: dict[str, str] = {
    "batch.reply_unusable": "ใช้คำตอบของโมเดลไม่ได้",
    "batch.note_gave_up": "หน่วยหน้า {units} หน่วยถูกยกเลิกหลังล้มเหลวซ้ำ ๆ จะแปลเมื่ออ่านถึงหน้านั้น",
    "batch.note_retry_failed": "คำขอสำหรับ {bubbles} บรรทัดล้มเหลว ({error}) กำลังลองใหม่โดยแบ่งเป็นสองส่วน",
    "batch.note_retry_unusable": "คำขอสำหรับ {bubbles} บรรทัดกลับมาแบบใช้ไม่ได้ กำลังลองใหม่โดยแบ่งเป็นสองส่วน",
    "batch.note_unit_failed": "หน่วยหน้า {unit}: {error} จะแปลเมื่ออ่านถึงหน้านั้น",
    "batch.note_incomplete": "{incomplete} จาก {units} หน่วยหน้ากลับมาไม่ครบ กำลังขอใหม่เฉพาะหน่วยเหล่านั้น",
    "batch.note_unit_incomplete": "หน่วยหน้า {unit}: คำแปลไม่ครบ ส่วนที่ขาดจะแปลเมื่ออ่านถึงหน้านั้น",
    "viewer.gone": "TASlation มองไม่เห็นหน้าต่างโปรแกรมอ่าน ตรวจสอบว่าเปิดอยู่และไม่ได้ย่อไว้",
    "viewer.no_area": "TASlation มองไม่เห็นหน้าต่างโปรแกรมอ่าน ตรวจสอบว่าเปิดอยู่และไม่ได้ย่อไว้",
    "viewer.windows_only": "การจับภาพหน้าต่างใช้ได้บน Windows เท่านั้น",
    "viewer.api_failed": "TASlation มองไม่เห็นหน้าต่างโปรแกรมอ่าน ตรวจสอบว่าเปิดอยู่และไม่ได้ย่อไว้",
    "viewer.window_api_failed": "TASlation มองไม่เห็นหน้าต่างโปรแกรมอ่าน ตรวจสอบว่าเปิดอยู่และไม่ได้ย่อไว้",
    "viewer.empty_rect": "TASlation มองไม่เห็นหน้าต่างโปรแกรมอ่าน ตรวจสอบว่าเปิดอยู่และไม่ได้ย่อไว้",
    "viewer.error": "{detail}",
    "viewer.wayland_full_screen": "กรุณาให้โปรแกรมอ่านแสดงเต็มทั้งหน้าจอ บน Wayland TASlation จะอ่านได้เฉพาะขณะที่โปรแกรมอ่านแสดงเต็มหน้าจอ",
    "viewer.wayland_asking": "กรุณาเลือกหน้าต่างโปรแกรมอ่านในกล่องโต้ตอบการแชร์ของเดสก์ท็อป",
    "viewer.wayland_stopped": "หน้าต่างโปรแกรมอ่านไม่ได้ถูกแชร์แล้ว กรุณาเลือกโปรแกรมอ่านอีกครั้งใน TASlation เพื่อแชร์",
    "viewer.wayland_not_shared": "ไม่มีหน้าต่างใดถูกแชร์ กรุณาเลือกโปรแกรมอ่านอีกครั้งใน TASlation เพื่อแชร์",
    "viewer.wayland_no_portal": "เดสก์ท็อปนี้ไม่มีพอร์ทัลการแชร์หน้าจอ ซึ่ง TASlation ต้องใช้บน Wayland",
    "viewer.wayland_no_window_source": "เดสก์ท็อปนี้แชร์ได้เฉพาะทั้งหน้าจอ ไม่ใช่หน้าต่างเดียว ซึ่ง TASlation ต้องใช้บน Wayland",
    "viewer.wayland_share_failed": "เดสก์ท็อปไม่ได้แชร์หน้าต่าง กรุณาเลือกโปรแกรมอ่านอีกครั้งใน TASlation เพื่อลองใหม่",
    "viewer.wayland_asking_both": "กรุณาเลือกหน้าต่างโปรแกรมอ่านในกล่องโต้ตอบการแชร์ของเดสก์ท็อป และเลือกหน้าจอที่หน้าต่างนั้นอยู่ด้วย เว้นแต่จะให้โปรแกรมอ่านแสดงเต็มทั้งหน้าจอ",
    "viewer.wayland_asking_screen": "กรุณาเลือกหน้าจอที่โปรแกรมอ่านอยู่ในกล่องโต้ตอบการแชร์ของเดสก์ท็อป TASlation จะค้นหาเพียงตำแหน่งของหน้าต่างบนหน้าจอนั้น",
    "viewer.wayland_fill_or_share": "กรุณาให้โปรแกรมอ่านแสดงเต็มทั้งหน้าจอ หรือเลือกโปรแกรมอ่านอีกครั้งใน TASlation เพื่อแชร์หน้าจอที่โปรแกรมอ่านอยู่ด้วย แล้ว TASlation จะหาหน้าต่างของโปรแกรมอ่านบนหน้าจอนั้น",
    "viewer.wayland_not_found": "TASlation หาหน้าต่างโปรแกรมอ่านบนหน้าจอที่แชร์ไม่พบ กรุณาตรวจสอบว่าหน้าต่างอยู่บนหน้าจอนั้นและไม่มีสิ่งใดบังอยู่",
    "viewer.wayland_screen_only": "มีการแชร์เพียงหน้าจอ ไม่ได้แชร์หน้าต่างโปรแกรมอ่าน กรุณาเลือกโปรแกรมอ่านอีกครั้งใน TASlation และเลือกหน้าต่างของโปรแกรมอ่านในกล่องโต้ตอบ",
    "viewer.wayland_screen_unseen": "TASlation ไม่ได้รับภาพของหน้าจอที่แชร์ จึงหาหน้าต่างโปรแกรมอ่านบนหน้าจอนั้นไม่พบ กรุณาให้โปรแกรมอ่านแสดงเต็มทั้งหน้าจอ แล้ว TASlation จะอ่านโปรแกรมอ่านได้โดยไม่ต้องใช้ภาพหน้าจอ",
    "pipeline.stage_finding": "กำลังค้นหาบอลลูน...",
    "pipeline.stage_reading": "กำลังอ่านข้อความ {done}/{total}...",
    "pipeline.stage_translating": "กำลังแปล {bubbles} บอลลูนด้วย {translator}...",
    "pipeline.stage_rendering": "กำลังเรนเดอร์...",
    "pipeline.no_translator": "ไม่ได้ตั้งค่าตัวแปล",
    "pipeline.cancelled": "ยกเลิกแล้ว",
    "pipeline.from_cache": "แสดง {bubbles} บรรทัดจากคำแปลก่อนหน้า",
    "pipeline.translated": "แปล {bubbles} บรรทัดใน {seconds:.0f} วินาที",
    "pipeline.to_review": "ควรดูสักหน่อย {review} จุด: ตรวจทาน > ตรวจคำแปล (หน้า)...",
    "pipeline.page_error": "{error}",
    "pipeline.no_content": "ไม่พบหน้าในโปรแกรมอ่าน ตรวจสอบว่าเปิดหนังสืออยู่ หรือใช้ ไฟล์ > กำหนดพื้นที่อ่านด้วยตนเอง...",
    "ollama.unreachable": "TASlation เชื่อมต่อโปรแกรมแปลไม่ได้ กด แปล อีกสักครู่ โปรแกรมจะเริ่มเอง",
    "ollama.model_missing": "ยังไม่ได้ติดตั้งโมเดลแปล {model} เรียก install.cmd อีกครั้งเพื่อติดตั้ง",
    "ollama.http_error": "โปรแกรมแปลปฏิเสธ ({status}) กด แปล เพื่อลองอีกครั้ง หากเกิดซ้ำ ให้รีสตาร์ตคอมพิวเตอร์",
    "ollama.timeout": "การแปลใช้เวลานานเกินไป กด แปล เพื่อลองอีกครั้ง",
    "ollama.connection_failed": "โปรแกรมแปลหยุดตอบ กด แปล เพื่อลองอีกครั้ง",
    "ollama.bad_json": "โปรแกรมแปลให้คำตอบที่ TASlation ใช้ไม่ได้ กด แปล เพื่อลองอีกครั้ง",
    "ollama.reported_error": "โปรแกรมแปลให้คำตอบที่ TASlation ใช้ไม่ได้ กด แปล เพื่อลองอีกครั้ง",
    "ollama.broke_off": "โปรแกรมแปลให้คำตอบที่ TASlation ใช้ไม่ได้ กด แปล เพื่อลองอีกครั้ง",
    "ollama.bad_answer": "โปรแกรมแปลให้คำตอบที่ TASlation ใช้ไม่ได้ กด แปล เพื่อลองอีกครั้ง",
    "ollama.not_loopback": "ที่อยู่ของโปรแกรมแปลต้องเป็นที่อยู่ http แบบ loopback แต่ได้รับ '{url}'",
    "ollama.slow": "โปรแกรมแปลตอบช้า (อาจยังโหลดอยู่) “หยุด” จะยกเลิกหน้านี้",
    "ollama.no_answer": "โปรแกรมแปลไม่ตอบเป็นเวลา {seconds:.0f} วินาที TASlation จึงถามอีกครั้ง",
    "ollama.restarting": "โปรแกรมแปลยังไม่ตอบ TASlation จึงเริ่มโปรแกรมใหม่...",
    "ollama.not_answering": "โปรแกรมแปลในคอมพิวเตอร์นี้ไม่ตอบ รีสตาร์ตโปรแกรมแปล (หรือรีสตาร์ต TASlation) แล้วกด แปล",
    "ollama.loaded": "การแปลพร้อมแล้ว",
    "ollama.loading": "กำลังเตรียมการแปล...",
    "ollama.gpu_unusable": "การแปลทำงานบนโปรเซสเซอร์ เพราะโปรแกรมแปลใช้การ์ดจอไม่ได้ (ไดรเวอร์การ์ดจออาจเก่าเกินไป) การแปลจึงช้าลง",
    "translator.failed": "{detail}",
    "ocr.model_missing": ("ไม่มีส่วนที่อ่านภาษาญี่ปุ่น ดับเบิลคลิก install.cmd ในโฟลเดอร์ TASlation หน้าที่แปลแล้วยังแสดงได้"),
    "ocr.error": "{detail}",
    "ocr.one_reader": "การอ่านภาษาญี่ปุ่นทำงานในแบบพื้นฐาน ดับเบิลคลิก install.cmd เพื่อให้อ่านได้ดีขึ้น",
    "layout.classical": "ตัวอักษรบนภาพวาดถูกค้นหาด้วยวิธีพื้นฐาน ดับเบิลคลิก install.cmd เพื่อให้พบมากขึ้น",
    "health.ollama_not_installed": "ยังไม่ได้ติดตั้งโปรแกรมแปล ดับเบิลคลิก install.cmd ในโฟลเดอร์ TASlation",
    "health.ollama_no_answer": ("โปรแกรมแปลไม่เริ่มทำงาน รีสตาร์ตคอมพิวเตอร์ แล้วเปิด TASlation อีกครั้ง หน้าที่แปลแล้วยังอ่านได้"),
    "health.engine_library_missing": "โปรแกรมแปลเริ่มทำงานไม่ได้ เพราะไม่มีไลบรารีของระบบ {library} ติดตั้งด้วยตัวจัดการแพ็กเกจของระบบ แล้วเปิด TASlation อีกครั้ง หน้าที่แปลแล้วยังอ่านได้",
    "health.ocr_missing": ("ไม่มีส่วนที่อ่านภาษาญี่ปุ่น ดับเบิลคลิก install.cmd ในโฟลเดอร์ TASlation หน้าที่แปลแล้วยังแสดงได้"),
    "pipeline.no_text": "หน้านี้ไม่มีข้อความ",
    "rename.unreadable": "อ่าน {path} ไม่ได้ ย้ายออกจาก {folder} แล้วลองอีกครั้ง",
    "rename.busy": "เปิด {path} ไม่ได้ในขณะนี้ ปิดโปรแกรมที่ใช้ไฟล์นี้อยู่ แล้วลองอีกครั้ง",
    "rename.in_way": "{path} ขวางอยู่ ย้ายออกจาก {folder} แล้วลองอีกครั้ง",
    "rename.no_name": "ชื่อนั้นไม่ได้ระบุหนังสือ โปรดตั้งชื่อเฉพาะให้หนังสือ",
    "rename.same_name": "หนังสือเล่มนี้ชื่อ {book} อยู่แล้ว",
    "store.protected": "ป้องกันไฟล์ที่บันทึกไว้ {files} ไฟล์แล้ว ต่อจากนี้เฉพาะผู้ใช้ Windows คนนี้เท่านั้นที่เปิดได้ บนคอมพิวเตอร์เครื่องนี้",
    "store.not_protected": "ยังป้องกันไฟล์ที่บันทึกไว้ {files} ไฟล์ไม่ได้ เพราะโปรแกรมอื่นกำลังใช้อยู่ TASlation จะลองอีกครั้งเมื่อเริ่มครั้งถัดไป",
    "store.not_here": "ผู้ใช้ Windows คนนี้เปิดไฟล์ที่บันทึกไว้ {files} ไฟล์บนคอมพิวเตอร์เครื่องนี้ไม่ได้ เพราะบันทึกโดยผู้ใช้ Windows คนอื่นหรือบนคอมพิวเตอร์เครื่องอื่น หรือไฟล์เสียหาย TASlation จะไม่เขียนทับไฟล์เหล่านี้เด็ดขาด หนังสือเล่มนั้นจะเริ่มใหม่ และไฟล์เดิมจะถูกเก็บไว้ข้างกันด้วยชื่อใหม่ หากต้องการนำคำแปลของหนังสือมาที่นี่ ให้ส่งออกจากที่ที่บันทึกไว้ (ไฟล์ > ชั้นหนังสือคำแปล... > ส่งออกคำแปล...) แล้วนำเข้าไฟล์นั้นที่นี่ (นำเข้า...)",
    "store.set_aside": "ผู้ใช้ Windows คนนี้เปิดไฟล์ที่บันทึกไว้ของหนังสือเล่มนี้บนคอมพิวเตอร์เครื่องนี้ไม่ได้ เพราะบันทึกโดยผู้ใช้ Windows คนอื่นหรือบนคอมพิวเตอร์เครื่องอื่น หรือไฟล์เสียหาย ไฟล์ถูกเก็บไว้เป็น {path} และหนังสือเล่มนี้จะเริ่มใหม่ที่นี่ หากต้องการนำคำแปลมาที่นี่ ให้ส่งออกจากที่ที่บันทึกไว้ (ไฟล์ > ชั้นหนังสือคำแปล... > ส่งออกคำแปล...) แล้วนำเข้าไฟล์นั้นที่นี่ (นำเข้า...)",
    # the translation model the target language chooses (translate/models.py, translate/plamo.py)
    "translator.model_missing": "ยังไม่ได้ติดตั้งโมเดลแปลสำหรับภาษานี้ ({name}) เรียก install.cmd อีกครั้งเพื่อติดตั้ง",
    "translator.other_model": "ยังไม่ได้ติดตั้งโมเดลแปลสำหรับภาษานี้ ({name}) ตอนนี้จึงแปลด้วย {used} เรียก install.cmd อีกครั้งเพื่อติดตั้ง {name}",
    "plamo.cannot_write": "โมเดลที่เลือกไว้ในการตั้งค่าแปลเป็นภาษานี้ไม่ได้ ลบ translator_model ออกจากไฟล์การตั้งค่า แล้ว TASlation จะเลือกโมเดลที่เหมาะสมเอง",
}

# Linux and macOS: the codes whose text above names install.cmd, as said where TASlation is installed again with
# install.sh, run in a terminal in its folder (`taslation.messages.TEMPLATES_ELSEWHERE`, `taslation.systemtexts`)
TEMPLATES_ELSEWHERE: dict[str, str] = {
    "ollama.model_missing": "ยังไม่ได้ติดตั้งโมเดลแปล {model} หากต้องการติดตั้ง ให้เปิดเทอร์มินัลในโฟลเดอร์ TASlation แล้วเรียก ./install.sh อีกครั้ง",
    "translator.model_missing": "ยังไม่ได้ติดตั้งโมเดลแปลสำหรับภาษานี้ ({name}) หากต้องการติดตั้ง ให้เปิดเทอร์มินัลในโฟลเดอร์ TASlation แล้วเรียก ./install.sh อีกครั้ง",
    "translator.other_model": "ยังไม่ได้ติดตั้งโมเดลแปลสำหรับภาษานี้ ({name}) ตอนนี้จึงแปลด้วย {used} หากต้องการติดตั้ง {name} ให้เปิดเทอร์มินัลในโฟลเดอร์ TASlation แล้วเรียก ./install.sh อีกครั้ง",
    "ocr.model_missing": "ไม่มีส่วนที่อ่านภาษาญี่ปุ่น เปิดเทอร์มินัลในโฟลเดอร์ TASlation แล้วเรียก ./install.sh หน้าที่แปลแล้วยังแสดงได้",
    "ocr.one_reader": "การอ่านภาษาญี่ปุ่นทำงานในแบบพื้นฐาน เปิดเทอร์มินัลในโฟลเดอร์ TASlation แล้วเรียก ./install.sh เพื่อให้อ่านได้ดีขึ้น",
    "layout.classical": "ตัวอักษรบนภาพวาดถูกค้นหาด้วยวิธีพื้นฐาน เปิดเทอร์มินัลในโฟลเดอร์ TASlation แล้วเรียก ./install.sh เพื่อให้พบมากขึ้น",
    "health.ollama_not_installed": "ยังไม่ได้ติดตั้งโปรแกรมแปล เปิดเทอร์มินัลในโฟลเดอร์ TASlation แล้วเรียก ./install.sh",
    "health.ocr_missing": "ไม่มีส่วนที่อ่านภาษาญี่ปุ่น เปิดเทอร์มินัลในโฟลเดอร์ TASlation แล้วเรียก ./install.sh หน้าที่แปลแล้วยังแสดงได้",
}

# Linux and macOS: the codes whose text above names a part of Windows (the PC, a Windows user), as said there
# (`taslation.messages.TEMPLATES_WORDS`, `taslation.systemtexts`); macOS's own words after them
TEMPLATES_WORDS: dict[str, str] = {
    "ollama.http_error": "โปรแกรมแปลปฏิเสธ ({status}) กด แปล เพื่อลองอีกครั้ง หากเกิดซ้ำ ให้รีสตาร์ตคอมพิวเตอร์",
    "health.ollama_no_answer": "โปรแกรมแปลไม่เริ่มทำงาน รีสตาร์ตคอมพิวเตอร์ แล้วเปิด TASlation อีกครั้ง หน้าที่แปลแล้วยังอ่านได้",
    "store.protected": "ป้องกันไฟล์ที่บันทึกไว้ {files} ไฟล์แล้ว ต่อจากนี้เฉพาะผู้ใช้คนนี้เท่านั้นที่เปิดได้ บนคอมพิวเตอร์เครื่องนี้",
    "store.not_here": "ผู้ใช้คนนี้เปิดไฟล์ที่บันทึกไว้ {files} ไฟล์บนคอมพิวเตอร์เครื่องนี้ไม่ได้ เพราะบันทึกโดยผู้ใช้คนอื่นหรือบนคอมพิวเตอร์เครื่องอื่น หรือไฟล์เสียหาย TASlation จะไม่เขียนทับไฟล์เหล่านี้เด็ดขาด หนังสือเล่มนั้นจะเริ่มใหม่ และไฟล์เดิมจะถูกเก็บไว้ข้างกันด้วยชื่อใหม่ หากต้องการนำคำแปลของหนังสือมาที่นี่ ให้ส่งออกจากที่ที่บันทึกไว้ (ไฟล์ > ชั้นหนังสือคำแปล... > ส่งออกคำแปล...) แล้วนำเข้าไฟล์นั้นที่นี่ (นำเข้า...)",
    "store.set_aside": "ผู้ใช้คนนี้เปิดไฟล์ที่บันทึกไว้ของหนังสือเล่มนี้บนคอมพิวเตอร์เครื่องนี้ไม่ได้ เพราะบันทึกโดยผู้ใช้คนอื่นหรือบนคอมพิวเตอร์เครื่องอื่น หรือไฟล์เสียหาย ไฟล์ถูกเก็บไว้เป็น {path} และหนังสือเล่มนี้จะเริ่มใหม่ที่นี่ หากต้องการนำคำแปลมาที่นี่ ให้ส่งออกจากที่ที่บันทึกไว้ (ไฟล์ > ชั้นหนังสือคำแปล... > ส่งออกคำแปล...) แล้วนำเข้าไฟล์นั้นที่นี่ (นำเข้า...)",
}
TEMPLATES_MAC_WORDS: dict[str, str] = {
    "ollama.http_error": "โปรแกรมแปลปฏิเสธ ({status}) กด แปล เพื่อลองอีกครั้ง หากเกิดซ้ำ ให้รีสตาร์ต Mac",
    "health.ollama_no_answer": "โปรแกรมแปลไม่เริ่มทำงาน รีสตาร์ต Mac แล้วเปิด TASlation อีกครั้ง หน้าที่แปลแล้วยังอ่านได้",
}

# in an installed package (`taslation.messages.TEMPLATES_PACKAGED`): no install.cmd there
TEMPLATES_PACKAGED: dict[str, str] = {
    "ollama.model_missing": "ยังไม่ได้ติดตั้งโมเดลแปล {model} ปิด TASlation แล้วเปิดใหม่ จากนั้นโปรแกรมจะเสนอให้ดาวน์โหลด",
    "translator.model_missing": "ยังไม่ได้ติดตั้งโมเดลแปลสำหรับภาษานี้ ({name}) ไฟล์ > ดาวน์โหลดโมเดล จะติดตั้งให้",
    "translator.other_model": "ยังไม่ได้ติดตั้งโมเดลแปลสำหรับภาษานี้ ({name}) ตอนนี้จึงแปลด้วย {used} ไฟล์ > ดาวน์โหลดโมเดล จะติดตั้ง {name} ให้",
    "ocr.model_missing": "ไม่มีส่วนที่อ่านภาษาญี่ปุ่น ปิด TASlation แล้วเปิดใหม่ จากนั้นโปรแกรมจะเสนอให้ดาวน์โหลด หน้าที่แปลแล้วยังแสดงได้",
    "ocr.one_reader": "การอ่านภาษาญี่ปุ่นทำงานในแบบพื้นฐาน ปิด TASlation แล้วเปิดใหม่ จากนั้นโปรแกรมจะเสนอให้ดาวน์โหลดส่วนที่ขาด",
    "layout.classical": "ตัวอักษรบนภาพวาดถูกค้นหาด้วยวิธีพื้นฐาน",
    "health.ollama_not_installed": "ไม่มีโปรแกรมแปลในไฟล์ของ TASlation ให้ซ่อมแซมหรือติดตั้ง TASlation ใหม่ใน การตั้งค่า > แอป",
    "health.ocr_missing": "ไม่มีส่วนที่อ่านภาษาญี่ปุ่น ปิด TASlation แล้วเปิดใหม่ จากนั้นโปรแกรมจะเสนอให้ดาวน์โหลด หน้าที่แปลแล้วยังแสดงได้",
}
