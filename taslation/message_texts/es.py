"""Spanish (Español) templates for `taslation.messages` (see `taslation.message_texts`): tú, as the window; its
buttons as the window names them (Detener).

Machine-translated; no native review."""

TEMPLATES: dict[str, str] = {
    "batch.reply_unusable": "no se pudo usar la respuesta del modelo",
    "batch.note_gave_up": "abandono tras fallos repetidos ({units:unidad de página|unidades de página}); se traducen al leer su página",
    "batch.note_retry_failed": "la solicitud de {bubbles:línea|líneas} falló ({error}); reintentando en dos mitades",
    "batch.note_retry_unusable": "la solicitud de {bubbles:línea|líneas} volvió inutilizable; reintentando en dos mitades",
    "batch.note_unit_failed": "unidad de página {unit}: {error}; se traduce al leer su página",
    "batch.note_incomplete": "unidades de página incompletas: {incomplete} de {units}; se vuelven a pedir",
    "batch.note_unit_incomplete": ("unidad de página {unit}: traducción incompleta; lo que falta se traduce al leer "
                                   "su página"),
    "viewer.gone": "TASlation no puede ver la ventana del visor. Comprueba que esté abierta y no minimizada.",
    "viewer.no_area": "TASlation no puede ver la ventana del visor. Comprueba que esté abierta y no minimizada.",
    "viewer.windows_only": "la captura de ventanas solo está disponible en Windows",
    "viewer.api_failed": "TASlation no puede ver la ventana del visor. Comprueba que esté abierta y no minimizada.",
    "viewer.window_api_failed": "TASlation no puede ver la ventana del visor. Comprueba que esté abierta y no minimizada.",
    "viewer.empty_rect": "TASlation no puede ver la ventana del visor. Comprueba que esté abierta y no minimizada.",
    "viewer.error": "{detail}",
    "viewer.wayland_full_screen": "Haz que el visor ocupe toda la pantalla: con Wayland, TASlation solo lo lee mientras ocupa la pantalla.",
    "viewer.wayland_asking": "Elige la ventana del visor en el diálogo para compartir del escritorio.",
    "viewer.wayland_stopped": "La ventana del visor ya no se comparte. Vuelve a elegir el visor en TASlation para compartirla.",
    "viewer.wayland_not_shared": "No se compartió ninguna ventana. Vuelve a elegir el visor en TASlation para compartirla.",
    "viewer.wayland_no_portal": "Este escritorio no tiene un portal para compartir pantalla, que TASlation necesita con Wayland.",
    "viewer.wayland_no_window_source": "Este escritorio solo comparte pantallas enteras, no una ventana, que es lo que TASlation necesita con Wayland.",
    "viewer.wayland_share_failed": "El escritorio no compartió la ventana. Vuelve a elegir el visor en TASlation para intentarlo de nuevo.",
    "viewer.wayland_asking_both": "Elige la ventana del visor en el diálogo para compartir del escritorio y también la pantalla en la que está, salvo que el visor vaya a ocupar toda la pantalla.",
    "viewer.wayland_asking_screen": "Elige en el diálogo para compartir del escritorio la pantalla en la que está el visor: TASlation solo busca allí dónde está su ventana.",
    "viewer.wayland_fill_or_share": "Haz que el visor ocupe toda la pantalla, o vuelve a elegir el visor en TASlation para compartir también la pantalla en la que está: TASlation encontrará allí su ventana.",
    "viewer.wayland_not_found": "TASlation no encuentra la ventana del visor en la pantalla compartida. Comprueba que está en esa pantalla y que nada la tapa.",
    "viewer.wayland_screen_only": "Solo se compartió una pantalla, no la ventana del visor. Vuelve a elegir el visor en TASlation y elige su ventana en el diálogo.",
    "viewer.wayland_screen_unseen": "TASlation no recibe ninguna imagen de la pantalla compartida, así que no encuentra en ella la ventana del visor. Haz que el visor ocupe toda la pantalla: TASlation lo leerá entonces sin la pantalla.",
    "pipeline.stage_finding": "Buscando bocadillos...",
    "pipeline.stage_reading": "Leyendo el texto {done}/{total}...",
    "pipeline.stage_translating": "Traduciendo {bubbles:bocadillo|bocadillos} con {translator}...",
    "pipeline.stage_rendering": "Dibujando la página...",
    "pipeline.no_translator": "no hay ningún traductor configurado",
    "pipeline.cancelled": "cancelado",
    "pipeline.from_cache": "{bubbles:línea mostrada|líneas mostradas} de traducciones anteriores.",
    "pipeline.translated": "{bubbles:línea traducida|líneas traducidas} en {seconds:.0f} s.",
    "pipeline.to_review": "{review:línea merece|líneas merecen} un vistazo: Revisar > Revisar traducciones (página)...",
    "pipeline.page_error": "{error}",
    "pipeline.no_content": "No se encontró ninguna página en el visor. Comprueba que el libro esté abierto o usa Archivo > Establecer a mano el área de lectura...",
    "ollama.unreachable": "TASlation no pudo conectar con el programa de traducción. Pulsa Traducir dentro de un momento; arranca solo.",
    "ollama.model_missing": ("El modelo de traducción {model} no está instalado. Ejecuta install.cmd de nuevo para "
                             "instalarlo."),
    "ollama.http_error": "El programa de traducción se negó ({status}). Pulsa Traducir para volver a intentarlo; si se repite, reinicia el PC.",
    "ollama.timeout": "La traducción tardó demasiado. Pulsa Traducir para volver a intentarlo.",
    "ollama.connection_failed": "El programa de traducción dejó de responder. Pulsa Traducir para volver a intentarlo.",
    "ollama.bad_json": "El programa de traducción dio una respuesta que TASlation no pudo usar. Pulsa Traducir para volver a intentarlo.",
    "ollama.reported_error": "El programa de traducción dio una respuesta que TASlation no pudo usar. Pulsa Traducir para volver a intentarlo.",
    "ollama.broke_off": "El programa de traducción dio una respuesta que TASlation no pudo usar. Pulsa Traducir para volver a intentarlo.",
    "ollama.bad_answer": "El programa de traducción dio una respuesta que TASlation no pudo usar. Pulsa Traducir para volver a intentarlo.",
    "ollama.not_loopback": "la dirección del programa de traducción debe ser una dirección http de loopback (este equipo); se recibió «{url}»",
    "ollama.slow": "El programa de traducción tarda en responder (quizá aún esté cargando). Detener cancela esta página.",
    "ollama.no_answer": "El programa de traducción no respondió durante {seconds:.0f} s, así que TASlation vuelve a preguntarle.",
    "ollama.restarting": "El programa de traducción sigue sin responder, así que TASlation lo inicia de nuevo...",
    "ollama.not_answering": ("El programa de traducción de este equipo no responde. Reinícialo (o reinicia "
                             "TASlation) y luego pulsa Traducir."),
    "ollama.loaded": "Traductor listo.",
    "ollama.loading": "Preparando el traductor...",
    "ollama.gpu_unusable": "La traducción se ejecuta en el procesador, porque el programa de traducción no pudo usar la tarjeta gráfica (puede que su controlador sea demasiado antiguo). Traducir es más lento.",
    "translator.failed": "{detail}",
    "ocr.model_missing": ("Falta la parte que lee japonés. Haz doble clic en install.cmd en la carpeta de TASlation. Las páginas ya traducidas se siguen mostrando."),
    "ocr.error": "{detail}",
    "ocr.one_reader": "La lectura del japonés funciona en su forma básica. Haz doble clic en install.cmd para mejorarla.",
    "layout.classical": "El texto sobre el dibujo se busca de la forma básica. Haz doble clic en install.cmd para encontrar más.",
    "health.ollama_not_installed": "El programa de traducción no está instalado. Haz doble clic en install.cmd en la carpeta de TASlation.",
    "health.ollama_no_answer": ("El programa de traducción no arrancó. Reinicia el PC y abre TASlation de nuevo. Las páginas ya traducidas se pueden seguir leyendo."),
    "health.engine_library_missing": "El programa de traducción no puede arrancar: falta la biblioteca del sistema {library}. Instálala con el gestor de paquetes de tu sistema y abre TASlation de nuevo. Las páginas ya traducidas se pueden seguir leyendo.",
    "health.ocr_missing": ("Falta la parte que lee japonés. Haz doble clic en install.cmd en la carpeta de TASlation. Las páginas ya traducidas se siguen mostrando."),
    "pipeline.no_text": "No hay texto en esta página.",
    "rename.unreadable": "{path} no se puede leer. Sácalo de {folder} y vuelve a intentarlo.",
    "rename.busy": "{path} no se puede abrir ahora. Cierra el programa que lo tiene abierto y vuelve a intentarlo.",
    "rename.in_way": "{path} estorba. Sácalo de {folder} y vuelve a intentarlo.",
    "rename.no_name": "Ese nombre no nombra ningún libro; dale al libro su propio nombre.",
    "rename.same_name": "El libro ya se llama {book}.",
    "store.protected": "Se protegieron {files:archivo guardado|archivos guardados}: desde ahora solo este usuario de Windows puede abrirlos, en este equipo.",
    "store.not_protected": "Aún no se pudieron proteger {files:archivo guardado|archivos guardados}: otro programa los está usando. TASlation lo intentará de nuevo en el próximo inicio.",
    "store.not_here": "Este usuario de Windows no puede abrir en este equipo {files:archivo guardado|archivos guardados}: se guardaron con otro usuario de Windows o en otro equipo, o están dañados. TASlation nunca los sobrescribe: un libro así empieza de cero, y su archivo se conserva al lado con un nombre nuevo. Para traer aquí las traducciones de un libro, expórtalas donde se guardaron (Archivo > Estantería de traducciones... > Exportar traducciones...) e importa aquí ese archivo (Importar...).",
    "store.set_aside": "Este usuario de Windows no puede abrir en este equipo un archivo guardado de este libro: se guardó con otro usuario de Windows o en otro equipo, o está dañado. Se conserva como {path}, y el libro empieza de cero aquí. Para traer aquí sus traducciones, expórtalas donde se guardaron (Archivo > Estantería de traducciones... > Exportar traducciones...) e importa aquí ese archivo (Importar...).",
    # the translation model the target language chooses (translate/models.py, translate/plamo.py)
    "translator.model_missing": "El modelo de traducción para este idioma, {name}, no está instalado. Ejecuta install.cmd de nuevo para instalarlo.",
    "translator.other_model": "El modelo de traducción para este idioma, {name}, no está instalado; por ahora se traduce con {used}. Ejecuta install.cmd de nuevo para instalar {name}.",
    "plamo.cannot_write": "El modelo elegido en la configuración no puede traducir a este idioma. Quita translator_model del archivo de configuración y TASlation elegirá el modelo adecuado por sí solo.",
}

# Linux and macOS: the codes whose text above names install.cmd, as said where TASlation is installed again with
# install.sh, run in a terminal in its folder (`taslation.messages.TEMPLATES_ELSEWHERE`, `taslation.systemtexts`)
TEMPLATES_ELSEWHERE: dict[str, str] = {
    "ollama.model_missing": "El modelo de traducción {model} no está instalado. Para instalarlo, abre una terminal en la carpeta de TASlation y ejecuta ./install.sh de nuevo.",
    "translator.model_missing": "El modelo de traducción para este idioma, {name}, no está instalado. Para instalarlo, abre una terminal en la carpeta de TASlation y ejecuta ./install.sh de nuevo.",
    "translator.other_model": "El modelo de traducción para este idioma, {name}, no está instalado; por ahora se traduce con {used}. Para instalar {name}, abre una terminal en la carpeta de TASlation y ejecuta ./install.sh de nuevo.",
    "ocr.model_missing": "Falta la parte que lee japonés. Abre una terminal en la carpeta de TASlation y ejecuta ./install.sh. Las páginas ya traducidas se siguen mostrando.",
    "ocr.one_reader": "La lectura del japonés funciona en su forma básica. Para mejorarla, abre una terminal en la carpeta de TASlation y ejecuta ./install.sh.",
    "layout.classical": "El texto sobre el dibujo se busca de la forma básica. Para encontrar más, abre una terminal en la carpeta de TASlation y ejecuta ./install.sh.",
    "health.ollama_not_installed": "El programa de traducción no está instalado. Abre una terminal en la carpeta de TASlation y ejecuta ./install.sh.",
    "health.ocr_missing": "Falta la parte que lee japonés. Abre una terminal en la carpeta de TASlation y ejecuta ./install.sh. Las páginas ya traducidas se siguen mostrando.",
}

# Linux and macOS: the codes whose text above names a part of Windows (the PC, a Windows user), as said there
# (`taslation.messages.TEMPLATES_WORDS`, `taslation.systemtexts`); macOS's own words after them
TEMPLATES_WORDS: dict[str, str] = {
    "ollama.http_error": "El programa de traducción se negó ({status}). Pulsa Traducir para volver a intentarlo; si se repite, reinicia el equipo.",
    "health.ollama_no_answer": "El programa de traducción no arrancó. Reinicia el equipo y abre TASlation de nuevo. Las páginas ya traducidas se pueden seguir leyendo.",
    "store.protected": "Se protegieron {files:archivo guardado|archivos guardados}: desde ahora solo este usuario puede abrirlos, en este equipo.",
    "store.not_here": "Este usuario no puede abrir en este equipo {files:archivo guardado|archivos guardados}: se guardaron con otro usuario o en otro equipo, o están dañados. TASlation nunca los sobrescribe: un libro así empieza de cero, y su archivo se conserva al lado con un nombre nuevo. Para traer aquí las traducciones de un libro, expórtalas donde se guardaron (Archivo > Estantería de traducciones... > Exportar traducciones...) e importa aquí ese archivo (Importar...).",
    "store.set_aside": "Este usuario no puede abrir en este equipo un archivo guardado de este libro: se guardó con otro usuario o en otro equipo, o está dañado. Se conserva como {path}, y el libro empieza de cero aquí. Para traer aquí sus traducciones, expórtalas donde se guardaron (Archivo > Estantería de traducciones... > Exportar traducciones...) e importa aquí ese archivo (Importar...).",
}
TEMPLATES_MAC_WORDS: dict[str, str] = {
    "ollama.http_error": "El programa de traducción se negó ({status}). Pulsa Traducir para volver a intentarlo; si se repite, reinicia el Mac.",
    "health.ollama_no_answer": "El programa de traducción no arrancó. Reinicia el Mac y abre TASlation de nuevo. Las páginas ya traducidas se pueden seguir leyendo.",
}

# in an installed package (`taslation.messages.TEMPLATES_PACKAGED`): no install.cmd there
TEMPLATES_PACKAGED: dict[str, str] = {
    "ollama.model_missing": "El modelo de traducción {model} no está instalado. Cierra TASlation y ábrelo de nuevo: entonces ofrece descargarlo.",
    "translator.model_missing": "El modelo de traducción para este idioma, {name}, no está instalado. Archivo > Descargar el modelo lo instala.",
    "translator.other_model": "El modelo de traducción para este idioma, {name}, no está instalado; por ahora se traduce con {used}. Archivo > Descargar el modelo instala {name}.",
    "ocr.model_missing": "Falta la parte que lee japonés. Cierra TASlation y ábrelo de nuevo: entonces ofrece descargarla. Las páginas ya traducidas se siguen mostrando.",
    "ocr.one_reader": "La lectura del japonés funciona en su forma básica. Cierra TASlation y ábrelo de nuevo: entonces ofrece descargar lo que falta.",
    "layout.classical": "El texto sobre el dibujo se busca de la forma básica.",
    "health.ollama_not_installed": "Falta el programa de traducción entre los archivos de TASlation. Repara o reinstala TASlation en Configuración > Aplicaciones.",
    "health.ocr_missing": "Falta la parte que lee japonés. Cierra TASlation y ábrelo de nuevo: entonces ofrece descargarla. Las páginas ya traducidas se siguen mostrando.",
}
