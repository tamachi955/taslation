# TASlation

[English](../../README.md) · [日本語](../../README.ja.md) · [Español](README.es.md) · [Português (Brasil)](README.pt.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · [Italiano](README.it.md) · [Nederlands](README.nl.md) · [Polski](README.pl.md) · [Русский](README.ru.md) · [Türkçe](README.tr.md) · [Bahasa Indonesia](README.id.md) · [Tiếng Việt](README.vi.md) · [简体中文](README.zh.md) · [繁體中文](README.zh-tw.md) · [한국어](README.ko.md) · [ไทย](README.th.md)

Esta é uma tradução automática, sem revisão de um falante nativo (Machine-translated; no native review.). O texto em japonês, [README.ja.md](../../README.ja.md), é o original e prevalece onde os dois forem diferentes. O manual, a instalação e a situação legal para os quais este texto aponta estão em inglês.

**Uma ferramenta para ler os seus próprios mangás no seu próprio computador, traduzindo enquanto você lê**

O TASlation (Tool Assisting Self-translation of manga) lê a página de mangá que o seu visualizador está mostrando, traduz a página neste computador e mostra a tradução sobreposta à página no visualizador. O TASlation não tem janela própria: uma camada transparente sobre o visualizador e dois painéis ao lado da página são tudo o que existe.

* **Sem limites**: não há limite de páginas nem de vezes, e não é preciso conta.
* **Nada sai do computador**: nem as páginas, nem as falas, nem o que você leu saem deste computador.
* **Leia como sempre**: no visualizador de sempre, virando as páginas com as teclas de sempre.

https://github.com/user-attachments/assets/5c046a79-19c0-4df8-aae2-bd92cf994990

As páginas que aparecem no vídeo acima são de バルーンドリーム, de Mitsuki Kuchitaka (朽鷹みつき), incluída no [conjunto de dados OpenMantra](https://github.com/mantra-inc/open-mantra-dataset) (publicado pela Mantra Inc.; Hinami, Ishiwatari, Yasuda, Matsui, "Towards Fully Automated Manga Translation", AAAI 2021). O conjunto de dados é oferecido sob [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) (atribuição, não comercial); as páginas do vídeo foram modificadas.

## Recursos

* **Tradução em tempo real**: quando você vira uma página no visualizador, os balões são substituídos pela tradução na hora, na ordem de leitura (a partir do balão do canto superior direito). No computador recomendado, o primeiro balão chega cerca de 0,8 segundo depois de virar a página (numa tela com uma ou duas páginas), e daí em diante a tradução em geral avança mais rápido do que você lê.
* **Sobre o visualizador**: as traduções aparecem como uma camada transparente sobre a página que o visualizador mostra. As teclas continuam chegando ao visualizador, então as páginas são viradas como no próprio visualizador (o TASlation fica só com algumas teclas: F2 mostra ou oculta a tradução, Shift+F2 traduz a página, Ctrl+F2 abre o menu e, durante a edição, Insert adiciona um local para traduzir, Delete remove as regiões escolhidas, e Ctrl+Z e Ctrl+Y desfazem e refazem. Elas são alteradas em Ferramentas → "Teclas de atalho..."). Ao marcar "Modo leitor" no painel esquerdo, os cliques e a roda do mouse também chegam ao visualizador. No modo leitor, ao pôr o ponteiro sobre uma tradução, só aquele balão mostra o original, e o painel ao lado mostra o original e a tradução, para copiar ou traduzir de novo.
* **Tradução em segundo plano**: uma página que você vira antes de a tradução terminar continua sendo lida e traduzida em segundo plano (uma página que o visualizador mostrou por 0,8 segundo ou mais). Quando você volta a ela, a tradução já está pronta. O painel direito mostra o andamento.
* **Sem limites**: é grátis, não importa quantas páginas você leia nem quantas vezes traduza de novo. Sem conta e sem cota de usos.
* **Totalmente local**: a leitura e a tradução são feitas neste computador, e nem as páginas nem as traduções são enviadas para fora. O registro do que você leu existe só neste computador. Também não é feito nenhum treinamento adicional de IA.
* **Qualquer visualizador**: a janela do visualizador é lida por captura de tela. Funciona com todo visualizador do qual se possa tirar uma captura de tela. O TASlation não envia teclas nem cliques ao visualizador e não move a janela dele.
* **Vários idiomas**: traduz para 20 idiomas (inglês, espanhol, português (Brasil), francês, alemão, italiano, russo, polonês, holandês, turco, indonésio, vietnamita, tailandês, chinês (simplificado), chinês (tradicional), coreano, árabe, hebraico, hindi, bengali). Os painéis e as caixas de diálogo estão em 17 idiomas.
* **Tradução precisa**: o texto é lido por 3 modelos de OCR e, quando as leituras divergem, é escolhida a mais próxima das outras duas. O texto é apagado de duas maneiras (um balão branco é preenchido com a cor do papel; sob o texto sobre o desenho, o modelo de reconstrução de imagem LaMa completa o desenho). A tradução é feita pelo PLaMo 3 Translate 2B, um modelo feito só para traduzir, que recebe o contexto das páginas anteriores e o dicionário de nomes e termos. Quando uma tradução não cabe na horizontal num balão alto e estreito, as linhas são giradas em 90 graus e postas ao longo do balão. A tradução nunca é encurtada para caber. As onomatopeias escritas à mão que são reconhecidas são letreiradas como onomatopeias.
* **Ferramentas para editar a tradução**: o TASlation começa no modo de edição, e você corrige diretamente sobre o visualizador (quando só for ler, use o "Modo leitor"). Um clique seleciona uma região, arrastar move ou redimensiona, um clique duplo a abre no editor de regiões, Delete a remove, e com o ponteiro parado sobre ela aparece o original. Você pode adicionar regiões, mudar a ordem de leitura, reescrever a tradução, escolher a fonte, negrito e itálico, escolher como é apagado o letreiramento desenhado na imagem e os efeitos do novo letreiramento, manter um dicionário de nomes e termos (o dicionário da série) e localizar e substituir. As traduções e o dicionário da série podem ser exportados para arquivos `.mangamod` e importados deles. As alterações são desfeitas com Editar → "Desfazer" (Ctrl+Z).
* **Grátis**: o autor não tem nenhum lucro com este programa. É gratuito, sem anúncios, sem aceitar doações e sem versão paga.
* **Funciona em computadores modestos**: funciona com uma GPU NVIDIA de 6 GB de memória. Com uma GPU de 4 GB, tudo menos o terceiro modelo de OCR roda na GPU (não testado numa GPU de 4 GB). Também funciona sem GPU, mas uma tela com duas páginas leva cerca de 4 vezes mais tempo.

## O que ele não faz

O TASlation não tem estes recursos:

* salvar imagens das páginas
* operar o visualizador automaticamente
* contornar a proteção contra captura

## Instalação

1. [Baixe o ZIP](https://github.com/tamachi955/taslation/archive/refs/heads/main.zip) e extraia tudo.
2. Clique duas vezes em `install.cmd`.
3. Abra o livro no visualizador e inicie o "TASlation" pelo menu Iniciar. Para sair, use Arquivo → "Sair" no painel esquerdo ou o botão do TASlation na barra de tarefas.

As perguntas (o idioma para o qual traduzir, a aceitação das licenças dos modelos etc.) são feitas todas no começo. Depois disso, a instalação termina em cerca de 15 a 60 minutos.

### Atualização

No painel esquerdo, escolha Ajuda → "Verificar atualizações..." e clique em "Atualizar agora". Ou baixe o ZIP novo, feche o TASlation e clique duas vezes em `update.cmd`. Um TASlation da versão 0.8.1 ou anterior deve ser atualizado uma vez pelo ZIP.

A atualização do TASlation 1.x para o 2.0.0 ou posterior não pode ser desfeita. Como o 2.0.0 não usa o Ollama, essa atualização remove do Ollama os modelos do TASlation. Por isso, ela pergunta uma vez antes de mudar qualquer coisa.

### Desinstalação

Clique duas vezes em `uninstall.cmd` e, quando terminar, exclua a pasta.

### Linux e macOS (experimental)

O TASlation para Linux e macOS é experimental na 2.8.0. Ele foi verificado apenas nas máquinas hospedadas do GitHub, só no processador: o conjunto completo de testes e o programa do início ao fim com um visualizador substituto no Linux com X11, no Linux com Wayland (GNOME, com a janela do visualizador em qualquer estado) e no macOS. Ainda não foi executado em um PC com Linux de verdade nem em um Mac de verdade, nem nas GPUs deles. O sistema em que o TASlation é verificado é o Windows.

1. Baixe o ZIP, extraia tudo, vá até essa pasta em um terminal e execute `bash install.sh` (ele fala só inglês, não instala nada no sistema e diz como obter o que falta).
2. No Linux, inicie o "TASlation" pelo menu de aplicativos ou com `./TASlation.sh` (é preciso uma sessão X11 ou Wayland). No macOS, clique duas vezes em `TASlation.command` depois de dar ao programa que o instalador indica no final as duas permissões que ele indica ali (gravação de tela e acessibilidade). Num Mac, as teclas sobre a página são ⌃⌥ com uma letra (⌃⌥S mostra ou oculta a tradução).

No Wayland, o TASlation lê o visualizador pela caixa de diálogo de compartilhamento de tela da área de trabalho. Em uma área de trabalho que não envia nenhuma imagem da tela compartilhada, ele só funciona com o visualizador ocupando a tela inteira, e no KDE Plasma não foi possível verificar um visualizador em uma janela comum.

Atualize com Ajuda → "Verificar atualizações..." ou com `./update.sh`. O que mais muda, e o que não foi verificado, está em [docs/INSTALL.md](../INSTALL.md).

## Requisitos

| Item | O que é preciso |
|---|---|
| Sistema operacional | Windows 10 (versão 1903 ou posterior) / 11 (64 bits). Experimental: Linux (x86-64, uma sessão X11 ou Wayland) e macOS 14 ou posterior (Apple silicon) |
| GPU | Recomenda-se uma GPU NVIDIA (6 GB de memória). Também funciona com 4 GB e sem GPU |
| Driver gráfico | Com uma GPU NVIDIA, o driver NVIDIA mais recente (verificado com o 621.47, de dezembro de 2026). Com um driver mais antigo, a tradução roda no processador até o driver ser atualizado |
| Tela | Recomenda-se 1920×1080 ou maior. Uma tela menor ou de 16:10 também funciona; onde há pouco espaço ao lado da página, os painéis ficam mais estreitos |
| RAM | Recomendam-se 16 GB |
| Espaço livre em disco | Cerca de 4,6 GB (incluindo o modelo de tradução, de cerca de 1,8 GB). Num computador com GPU NVIDIA, cerca de 3,7 GB a mais |
| Rede | Usada apenas na instalação e na atualização |
| Visualizador | Um aplicativo ou um navegador que mostre o livro |

O programa de tradução que o TASlation inicia responde só ao TASlation, dentro deste computador, e para quando o TASlation é fechado.

Com uma GPU de outro fabricante que não a NVIDIA, a tradução roda nessa GPU por meio do Vulkan, com o driver mais recente desse fabricante. No Windows, a leitura da página (o OCR e o apagamento do texto) também roda nessa GPU por meio do Vulkan se passar na verificação do TASlation ao iniciar; caso contrário, no processador. Num computador com uma GPU Intel Arc, ou com algumas Radeon RX 7000 / RX 9000 ou algumas GPUs integradas de processadores Ryzen AI, o `install.cmd` oferece uma compilação experimental que faz também a leitura da página nessa GPU (a lista dessas GPUs está em [docs/INSTALL.md](../INSTALL.md)). O projeto não fez nenhuma medição nesse tipo de hardware. Com `translator_device = "cpu"` no arquivo de configurações (Ferramentas → "Abrir o arquivo de configurações"), a tradução roda no processador.

Quando nem com painéis mais estreitos há espaço para eles (por exemplo, com duas páginas em tela cheia numa tela de 16:10 com escala de 200 %), a tecla de "Abrir o menu" abre o menu. A tecla pode ser vista em Ferramentas → "Teclas de atalho..." (Ctrl+F2, se você não a mudou).

Para traduzir para português (Brasil) e turco é usado outro modelo de tradução (cerca de 2,7 GB), por isso são necessários cerca de 5,5 GB de espaço livre em disco.

| Processo | Com GPU | Sem GPU |
|---|---|---|
| Uma tela com uma página (cerca de 7 linhas) | cerca de 2 s | cerca de 8 s |
| Uma tela com duas páginas (cerca de 17 linhas) | cerca de 4 s | cerca de 18 s |

Medido num Intel Core i7-9700F com 48 GB de RAM e uma GeForce GTX 1660 Ti (6 GB).

## Documentação

* [Manual](../MANUAL.md): como usar, as configurações, as limitações
* [Instalação e requisitos em detalhe](../INSTALL.md)
* [Situação legal](../LEGAL.md): um resumo por país
* [Privacidade](../../PRIVACY.md): o que fica no computador e quando a rede é usada (em inglês)
* [Histórico de alterações](../../CHANGELOG.md)

## Licença

O código do TASlation está sob a licença MIT (`LICENSE`). Os projetos e modelos que ele usa, e as licenças deles, estão em [docs/THIRD_PARTY.md](../THIRD_PARTY.md). Os pesos dos 3 modelos de OCR estão sob CC BY-NC-SA 4.0, e cada pessoa os aceita e os obtém ao instalar. O programa de tradução é o servidor do llama.cpp (licença MIT), que o instalador baixa das versões oficiais do llama.cpp.

Built with PLaMo: a tradução usa o PLaMo 3 Translate 2B, da Preferred Networks (PLaMo Community License, revisada em 17 de novembro de 2026). Para português (Brasil) e turco, é usado o Qwen3.5 4B (Apache-2.0).
