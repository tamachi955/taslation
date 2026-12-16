"""Brazilian Portuguese (Português (Brasil)) templates for `taslation.messages` (see `taslation.message_texts`): você,
as the window; its buttons as the window names them (Parar).

Machine-translated; no native review."""

TEMPLATES: dict[str, str] = {
    "batch.reply_unusable": "não foi possível usar a resposta do modelo",
    "batch.note_gave_up": "após falhas repetidas, {units:unidade de página ficou|unidades de página ficaram} sem tradução; são traduzidas quando você ler a página",
    "batch.note_retry_failed": "a solicitação de {bubbles:linha|linhas} falhou ({error}); tentando de novo em duas metades",
    "batch.note_retry_unusable": "a solicitação de {bubbles:linha|linhas} voltou inutilizável; tentando de novo em duas metades",
    "batch.note_unit_failed": "unidade de página {unit}: {error}; é traduzida quando você ler a página",
    "batch.note_incomplete": "unidades de página incompletas: {incomplete} de {units}; pedindo essas de novo",
    "batch.note_unit_incomplete": ("unidade de página {unit}: tradução incompleta; o que falta é traduzido quando "
                                   "você ler a página"),
    "viewer.gone": "O TASlation não consegue ver a janela do visualizador. Verifique se ela está aberta e não minimizada.",
    "viewer.no_area": "O TASlation não consegue ver a janela do visualizador. Verifique se ela está aberta e não minimizada.",
    "viewer.windows_only": "a captura de janelas só está disponível no Windows",
    "viewer.api_failed": "O TASlation não consegue ver a janela do visualizador. Verifique se ela está aberta e não minimizada.",
    "viewer.window_api_failed": "O TASlation não consegue ver a janela do visualizador. Verifique se ela está aberta e não minimizada.",
    "viewer.empty_rect": "O TASlation não consegue ver a janela do visualizador. Verifique se ela está aberta e não minimizada.",
    "viewer.error": "{detail}",
    "viewer.wayland_full_screen": "Faça o visualizador ocupar a tela inteira: no Wayland, o TASlation só o lê enquanto ele ocupa a tela.",
    "viewer.wayland_asking": "Escolha a janela do visualizador na caixa de diálogo de compartilhamento da área de trabalho.",
    "viewer.wayland_stopped": "A janela do visualizador não está mais compartilhada. Escolha o visualizador de novo no TASlation para compartilhá-la.",
    "viewer.wayland_not_shared": "Nenhuma janela foi compartilhada. Escolha o visualizador de novo no TASlation para compartilhá-la.",
    "viewer.wayland_no_portal": "Esta área de trabalho não tem um portal de compartilhamento de tela, que o TASlation exige no Wayland.",
    "viewer.wayland_no_window_source": "Esta área de trabalho compartilha apenas telas inteiras, não uma janela, que é o que o TASlation exige no Wayland.",
    "viewer.wayland_share_failed": "A área de trabalho não compartilhou a janela. Escolha o visualizador de novo no TASlation para tentar outra vez.",
    "viewer.wayland_asking_both": "Escolha a janela do visualizador na caixa de diálogo de compartilhamento da área de trabalho e também a tela em que ela está, a menos que o visualizador vá ocupar a tela inteira.",
    "viewer.wayland_asking_screen": "Escolha na caixa de diálogo de compartilhamento da área de trabalho a tela em que o visualizador está: o TASlation só procura ali onde está a janela dele.",
    "viewer.wayland_fill_or_share": "Faça o visualizador ocupar a tela inteira, ou escolha o visualizador de novo no TASlation para compartilhar também a tela em que ele está: o TASlation então encontra a janela dele ali.",
    "viewer.wayland_not_found": "O TASlation não encontra a janela do visualizador na tela compartilhada. Verifique se ela está nessa tela e se nada a cobre.",
    "viewer.wayland_screen_only": "Só uma tela foi compartilhada, não a janela do visualizador. Escolha o visualizador de novo no TASlation e escolha a janela dele na caixa de diálogo.",
    "viewer.wayland_screen_unseen": "O TASlation não recebe nenhuma imagem da tela compartilhada, por isso não encontra nela a janela do visualizador. Faça o visualizador ocupar a tela inteira: o TASlation então o lê sem a tela.",
    "pipeline.stage_finding": "Procurando balões...",
    "pipeline.stage_reading": "Lendo o texto {done}/{total}...",
    "pipeline.stage_translating": "Traduzindo {bubbles:balão|balões} com {translator}...",
    "pipeline.stage_rendering": "Desenhando a página...",
    "pipeline.no_translator": "nenhum tradutor configurado",
    "pipeline.cancelled": "cancelado",
    "pipeline.from_cache": "{bubbles:linha mostrada|linhas mostradas} de traduções anteriores.",
    "pipeline.translated": "{bubbles:linha traduzida|linhas traduzidas} em {seconds:.0f} s.",
    "pipeline.to_review": "{review:linha merece|linhas merecem} uma olhada: Revisar > Verificar traduções (página)...",
    "pipeline.page_error": "{error}",
    "pipeline.no_content": "Nenhuma página encontrada no visualizador. Verifique se o livro está aberto ou use Arquivo > Definir manualmente a área de leitura...",
    "ollama.unreachable": "O TASlation não conseguiu chegar ao programa de tradução. Clique em Traduzir daqui a pouco; ele inicia sozinho.",
    "ollama.model_missing": "O modelo de tradução {model} não está instalado. Execute install.cmd novamente para "
                             "instalá-lo.",
    "ollama.http_error": "O programa de tradução recusou ({status}). Clique em Traduzir para tentar de novo; se repetir, reinicie o PC.",
    "ollama.timeout": "A tradução demorou demais. Clique em Traduzir para tentar de novo.",
    "ollama.connection_failed": "O programa de tradução parou de responder. Clique em Traduzir para tentar de novo.",
    "ollama.bad_json": "O programa de tradução deu uma resposta que o TASlation não pôde usar. Clique em Traduzir para tentar de novo.",
    "ollama.reported_error": "O programa de tradução deu uma resposta que o TASlation não pôde usar. Clique em Traduzir para tentar de novo.",
    "ollama.broke_off": "O programa de tradução deu uma resposta que o TASlation não pôde usar. Clique em Traduzir para tentar de novo.",
    "ollama.bad_answer": ("O programa de tradução deu uma resposta que o TASlation não pôde usar. Clique em Traduzir para tentar de novo."),
    "ollama.not_loopback": "o endereço do programa de tradução deve ser um endereço http de loopback (este computador); recebido: “{url}”",
    "ollama.slow": "O programa de tradução está demorando a responder (talvez ainda esteja carregando). Parar cancela esta página.",
    "ollama.no_answer": "O programa de tradução não respondeu por {seconds:.0f} s, então o TASlation pergunta de novo.",
    "ollama.restarting": "O programa de tradução ainda não responde, então o TASlation o inicia de novo...",
    "ollama.not_answering": ("O programa de tradução deste computador não responde. Reinicie-o (ou reinicie o "
                             "TASlation) e depois clique em Traduzir."),
    "ollama.loaded": "Tradutor pronto.",
    "ollama.loading": "Preparando o tradutor...",
    "ollama.gpu_unusable": "A tradução está rodando no processador, porque o programa de tradução não conseguiu usar a placa de vídeo (o driver dela pode estar desatualizado). Traduzir fica mais lento.",
    "translator.failed": "{detail}",
    "ocr.model_missing": ("Falta a parte que lê japonês. Clique duas vezes em install.cmd na pasta do TASlation. As páginas já traduzidas continuam aparecendo."),
    "ocr.error": "{detail}",
    "ocr.one_reader": "A leitura do japonês funciona na forma básica. Clique duas vezes em install.cmd para melhorá-la.",
    "layout.classical": "O texto sobre o desenho é procurado da forma básica. Clique duas vezes em install.cmd para encontrar mais.",
    "health.ollama_not_installed": "O programa de tradução não está instalado. Clique duas vezes em install.cmd na pasta do TASlation.",
    "health.ollama_no_answer": ("O programa de tradução não iniciou. Reinicie o PC e abra o TASlation de novo. As páginas já traduzidas ainda podem ser lidas."),
    "health.engine_library_missing": "O programa de tradução não consegue iniciar: falta a biblioteca do sistema {library}. Instale-a com o gerenciador de pacotes do seu sistema e abra o TASlation de novo. As páginas já traduzidas ainda podem ser lidas.",
    "health.ocr_missing": ("Falta a parte que lê japonês. Clique duas vezes em install.cmd na pasta do TASlation. As páginas já traduzidas continuam aparecendo."),
    "pipeline.no_text": "Não há texto nesta página.",
    "rename.unreadable": "{path} não pode ser lido. Tire-o de {folder} e tente de novo.",
    "rename.busy": "{path} não pode ser aberto agora. Feche o programa que o está usando e tente de novo.",
    "rename.in_way": "{path} está atrapalhando. Tire-o de {folder} e tente de novo.",
    "rename.no_name": "Esse nome não indica nenhum livro; dê ao livro um nome próprio.",
    "rename.same_name": "O livro já se chama {book}.",
    "store.protected": "Protegidos {files:arquivo salvo|arquivos salvos}: a partir de agora só este usuário do Windows pode abri-los, neste computador.",
    "store.not_protected": "Ainda não protegidos: {files:arquivo salvo|arquivos salvos}, abertos por outro programa. O TASlation tenta de novo na próxima inicialização.",
    "store.not_here": "Este usuário do Windows não consegue abrir neste computador {files:arquivo salvo|arquivos salvos}: salvos por outro usuário do Windows ou em outro computador, ou danificados. O TASlation nunca grava por cima deles: um livro assim começa do zero, e o arquivo dele fica ao lado com um novo nome. Para trazer para cá as traduções de um livro, exporte-as onde foram salvas (Arquivo > Estante de traduções... > Exportar traduções...) e importe esse arquivo aqui (Importar...).",
    "store.set_aside": "Este usuário do Windows não consegue abrir neste computador um arquivo salvo deste livro: ele foi salvo por outro usuário do Windows ou em outro computador, ou está danificado. Ele fica guardado como {path}, e o livro começa do zero aqui. Para trazer para cá as traduções, exporte-as onde foram salvas (Arquivo > Estante de traduções... > Exportar traduções...) e importe esse arquivo aqui (Importar...).",
    # the translation model the target language chooses (translate/models.py, translate/plamo.py)
    "translator.model_missing": "O modelo de tradução para este idioma, {name}, não está instalado. Execute install.cmd novamente para instalá-lo.",
    "translator.other_model": "O modelo de tradução para este idioma, {name}, não está instalado; por enquanto a tradução usa {used}. Execute install.cmd novamente para instalar {name}.",
    "plamo.cannot_write": "O modelo escolhido nas configurações não consegue traduzir para este idioma. Remova translator_model do arquivo de configurações, e o TASlation escolherá sozinho o modelo certo.",
}

# Linux and macOS: the codes whose text above names install.cmd, as said where TASlation is installed again with
# install.sh, run in a terminal in its folder (`taslation.messages.TEMPLATES_ELSEWHERE`, `taslation.systemtexts`)
TEMPLATES_ELSEWHERE: dict[str, str] = {
    "ollama.model_missing": "O modelo de tradução {model} não está instalado. Para instalá-lo, abra um terminal na pasta do TASlation e execute ./install.sh novamente.",
    "translator.model_missing": "O modelo de tradução para este idioma, {name}, não está instalado. Para instalá-lo, abra um terminal na pasta do TASlation e execute ./install.sh novamente.",
    "translator.other_model": "O modelo de tradução para este idioma, {name}, não está instalado; por enquanto a tradução usa {used}. Para instalar {name}, abra um terminal na pasta do TASlation e execute ./install.sh novamente.",
    "ocr.model_missing": "Falta a parte que lê japonês. Abra um terminal na pasta do TASlation e execute ./install.sh. As páginas já traduzidas continuam aparecendo.",
    "ocr.one_reader": "A leitura do japonês funciona na forma básica. Para melhorá-la, abra um terminal na pasta do TASlation e execute ./install.sh.",
    "layout.classical": "O texto sobre o desenho é procurado da forma básica. Para encontrar mais, abra um terminal na pasta do TASlation e execute ./install.sh.",
    "health.ollama_not_installed": "O programa de tradução não está instalado. Abra um terminal na pasta do TASlation e execute ./install.sh.",
    "health.ocr_missing": "Falta a parte que lê japonês. Abra um terminal na pasta do TASlation e execute ./install.sh. As páginas já traduzidas continuam aparecendo.",
}

# Linux and macOS: the codes whose text above names a part of Windows (the PC, a Windows user), as said there
# (`taslation.messages.TEMPLATES_WORDS`, `taslation.systemtexts`); macOS's own words after them
TEMPLATES_WORDS: dict[str, str] = {
    "ollama.http_error": "O programa de tradução recusou ({status}). Clique em Traduzir para tentar de novo; se repetir, reinicie o computador.",
    "health.ollama_no_answer": "O programa de tradução não iniciou. Reinicie o computador e abra o TASlation de novo. As páginas já traduzidas ainda podem ser lidas.",
    "store.protected": "Protegidos {files:arquivo salvo|arquivos salvos}: a partir de agora só este usuário pode abri-los, neste computador.",
    "store.not_here": "Este usuário não consegue abrir neste computador {files:arquivo salvo|arquivos salvos}: salvos por outro usuário ou em outro computador, ou danificados. O TASlation nunca grava por cima deles: um livro assim começa do zero, e o arquivo dele fica ao lado com um novo nome. Para trazer para cá as traduções de um livro, exporte-as onde foram salvas (Arquivo > Estante de traduções... > Exportar traduções...) e importe esse arquivo aqui (Importar...).",
    "store.set_aside": "Este usuário não consegue abrir neste computador um arquivo salvo deste livro: ele foi salvo por outro usuário ou em outro computador, ou está danificado. Ele fica guardado como {path}, e o livro começa do zero aqui. Para trazer para cá as traduções, exporte-as onde foram salvas (Arquivo > Estante de traduções... > Exportar traduções...) e importe esse arquivo aqui (Importar...).",
}
TEMPLATES_MAC_WORDS: dict[str, str] = {
    "ollama.http_error": "O programa de tradução recusou ({status}). Clique em Traduzir para tentar de novo; se repetir, reinicie o Mac.",
    "health.ollama_no_answer": "O programa de tradução não iniciou. Reinicie o Mac e abra o TASlation de novo. As páginas já traduzidas ainda podem ser lidas.",
}

# in an installed package (`taslation.messages.TEMPLATES_PACKAGED`): no install.cmd there
TEMPLATES_PACKAGED: dict[str, str] = {
    "ollama.model_missing": "O modelo de tradução {model} não está instalado. Feche o TASlation e abra-o de novo: ele então oferece baixá-lo.",
    "translator.model_missing": "O modelo de tradução para este idioma, {name}, não está instalado. Arquivo > Baixar o modelo o instala.",
    "translator.other_model": "O modelo de tradução para este idioma, {name}, não está instalado; por enquanto a tradução usa {used}. Arquivo > Baixar o modelo instala {name}.",
    "ocr.model_missing": "Falta a parte que lê japonês. Feche o TASlation e abra-o de novo: ele então oferece baixá-la. As páginas já traduzidas continuam aparecendo.",
    "ocr.one_reader": "A leitura do japonês funciona na forma básica. Feche o TASlation e abra-o de novo: ele então oferece baixar o que falta.",
    "layout.classical": "O texto sobre o desenho é procurado da forma básica.",
    "health.ollama_not_installed": "O programa de tradução está faltando nos arquivos do TASlation. Repare ou reinstale o TASlation em Configurações > Aplicativos.",
    "health.ocr_missing": "Falta a parte que lê japonês. Feche o TASlation e abra-o de novo: ele então oferece baixá-la. As páginas já traduzidas continuam aparecendo.",
}
