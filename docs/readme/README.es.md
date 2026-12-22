# TASlation

[English](../../README.md) · [日本語](../../README.ja.md) · [Español](README.es.md) · [Português (Brasil)](README.pt.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · [Italiano](README.it.md) · [Nederlands](README.nl.md) · [Polski](README.pl.md) · [Русский](README.ru.md) · [Türkçe](README.tr.md) · [Bahasa Indonesia](README.id.md) · [Tiếng Việt](README.vi.md) · [简体中文](README.zh.md) · [繁體中文](README.zh-tw.md) · [한국어](README.ko.md) · [ไทย](README.th.md)

Esta es una traducción automática, sin revisión de un hablante nativo (Machine-translated; no native review.). El texto japonés, [README.ja.md](../../README.ja.md), es el original y prevalece donde los dos difieran. El manual, la instalación y la situación legal a los que enlaza este texto están en inglés.

**Una herramienta para leer tus propios mangas en tu propio ordenador, traduciéndolos mientras lees**

TASlation (Tool Assisting Self-translation of manga) lee la página de manga que muestra tu visor, la traduce en este ordenador y muestra la traducción superpuesta a la página del visor. TASlation no tiene ventana propia: una capa transparente sobre el visor y dos paneles junto a la página son todo lo que hay.

* **Sin límites**: no hay límite de páginas ni de veces, y no hace falta ninguna cuenta.
* **Nada sale del ordenador**: ni las páginas, ni los diálogos, ni lo que lees salen de este ordenador.
* **Lees como siempre**: en tu visor de siempre, pasando las páginas con las teclas de siempre.

https://github.com/user-attachments/assets/5c046a79-19c0-4df8-aae2-bd92cf994990

Las páginas que aparecen en el vídeo de arriba son de バルーンドリーム, de Mitsuki Kuchitaka (朽鷹みつき), incluida en el [conjunto de datos OpenMantra](https://github.com/mantra-inc/open-mantra-dataset) (publicado por Mantra Inc.; Hinami, Ishiwatari, Yasuda, Matsui, «Towards Fully Automated Manga Translation», AAAI 2021). El conjunto de datos se ofrece bajo [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) (atribución, no comercial); las páginas del vídeo están modificadas.

## Características

* **Traducción en tiempo real**: al pasar una página en el visor, sus globos se sustituyen por la traducción al momento, en orden de lectura (desde el globo de arriba a la derecha). En el equipo recomendado, el primer globo llega unos 0,8 segundos después de pasar la página (en una pantalla con una o dos páginas), y a partir de ahí la traducción avanza, en general, más rápido de lo que se lee.
* **Sobre el visor**: las traducciones aparecen como una capa transparente sobre la página que muestra el visor. Las teclas siguen llegando al visor, así que las páginas se pasan como en el visor (TASlation toma solo unas pocas teclas: F2 muestra u oculta la traducción, Mayús+F2 traduce la página, Ctrl+F2 abre el menú y, durante la edición, Insert añade un lugar para traducir, Supr elimina las regiones elegidas, y Ctrl+Z y Ctrl+Y deshacen y rehacen. Se cambian en Herramientas → «Atajos de teclado...»). Si marcas «Modo lector» en el panel izquierdo, también los clics y la rueda llegan al visor. En el modo lector, al poner el puntero sobre una traducción, solo ese globo muestra el original, y el panel de al lado muestra el original y la traducción, para copiarlos o traducir de nuevo.
* **Traducción en segundo plano**: una página que pasas antes de que termine su traducción se sigue leyendo y traduciendo en segundo plano (una página que el visor mostró durante 0,8 segundos o más). Al volver a esa página, la traducción ya está hecha. El panel derecho muestra el avance.
* **Sin límites**: es gratis por muchas páginas que leas y por muchas veces que vuelvas a traducir. Sin cuenta y sin cupo de usos.
* **Totalmente local**: la lectura y la traducción se hacen en este ordenador, y ni las páginas ni las traducciones se envían fuera. El registro de lo que lees solo existe en este ordenador. Tampoco se hace ningún entrenamiento adicional de IA.
* **Cualquier visor**: lee la ventana del visor mediante una captura de pantalla. Funciona con todo visor del que se pueda hacer una captura de pantalla. TASlation no envía teclas ni clics al visor, ni mueve su ventana.
* **Muchos idiomas**: traduce a 20 idiomas (inglés, español, portugués (Brasil), francés, alemán, italiano, ruso, polaco, neerlandés, turco, indonesio, vietnamita, tailandés, chino (simplificado), chino (tradicional), coreano, árabe, hebreo, hindi, bengalí). Los paneles y los cuadros de diálogo están en 17 idiomas.
* **Traducción precisa**: el texto se lee con 3 modelos de OCR y, cuando sus lecturas difieren, se toma la más cercana a las otras dos. El texto se borra de dos maneras (un globo blanco se rellena con el color de su papel; bajo el texto sobre el dibujo, el modelo de reconstrucción de imagen LaMa completa el dibujo). La traducción la hace PLaMo 3 Translate 2B, un modelo hecho solo para traducir, que recibe el contexto de las páginas anteriores y el diccionario de nombres y términos. Cuando una traducción no cabe en horizontal en un globo alto y estrecho, sus líneas se giran 90 grados y se colocan a lo largo del globo. La traducción nunca se acorta para que quepa. Las onomatopeyas escritas a mano que se reconocen se rotulan como onomatopeyas.
* **Herramientas para editar la traducción**: TASlation arranca en edición, y puedes corregir directamente sobre el visor (cuando solo lees, usa el «Modo lector»). Un clic selecciona una región, al arrastrarla se mueve o cambia de tamaño, un doble clic la abre en el editor de regiones, Supr la elimina, y al dejar el puntero encima se ve el original. Puedes añadir regiones, cambiar el orden de lectura, reescribir la traducción, elegir la fuente, la negrita y la cursiva, elegir cómo se borra el rotulado dibujado en la imagen y los efectos del nuevo rotulado, llevar un diccionario de nombres y términos (el diccionario de la serie) y buscar y reemplazar. Las traducciones y el diccionario de la serie se pueden exportar a archivos `.mangamod` e importar desde ellos. Los cambios se deshacen con Edición → «Deshacer» (Ctrl+Z).
* **Gratis**: el autor no obtiene ningún beneficio de este programa. Es gratuito, sin publicidad, sin aceptar donaciones y sin versión de pago.
* **Funciona en equipos modestos**: funciona con una GPU NVIDIA de 6 GB de memoria. Con una GPU de 4 GB, todo menos el tercer modelo de OCR se ejecuta en la GPU (no se ha probado con una GPU de 4 GB). También funciona sin GPU, pero una pantalla con dos páginas tarda unas 4 veces más.

## Lo que no hace

TASlation no tiene estas funciones:

* guardar imágenes de las páginas
* manejar el visor automáticamente
* eludir la protección contra capturas

## Instalación

1. [Descarga el ZIP](https://github.com/tamachi955/taslation/archive/refs/heads/main.zip) y extrae todo su contenido.
2. Haz doble clic en `install.cmd`.
3. Abre el libro en el visor e inicia «TASlation» desde el menú Inicio. Para salir, usa Archivo → «Salir» en el panel izquierdo o el botón de TASlation en la barra de tareas.

Las preguntas (el idioma al que traducir, la aceptación de las licencias de los modelos, etc.) se hacen todas al principio. Después, la instalación termina en unos 15 a 60 minutos.

### Actualización

En el panel izquierdo, elige Ayuda → «Buscar actualizaciones...» y pulsa «Actualizar ahora». O bien descarga el ZIP nuevo, cierra TASlation y haz doble clic en `update.cmd`. Un TASlation de la versión 0.8.1 o anterior debe actualizarse una vez con el ZIP.

La actualización de TASlation 1.x a 2.0.0 o posterior no se puede deshacer. Como 2.0.0 no usa Ollama, esta actualización elimina de Ollama los modelos de TASlation. Por eso pregunta una vez antes de cambiar nada.

### Desinstalación

Haz doble clic en `uninstall.cmd` y, cuando termine, elimina la carpeta.

### Linux y macOS (experimental)

TASlation para Linux y macOS es experimental en la 2.8.0. Solo se ha comprobado en las máquinas alojadas de GitHub, solo con el procesador: todo el conjunto de pruebas y el programa de principio a fin con un visor sustituto en Linux con X11, en Linux con Wayland (GNOME, con la ventana del visor en cualquier estado) y en macOS. Todavía no se ha ejecutado en un PC con Linux real ni en un Mac real, ni en sus GPU. El sistema en el que TASlation está comprobado es Windows.

1. Descarga el ZIP, extrae todo su contenido, ve a esa carpeta en una terminal y ejecuta `bash install.sh` (solo habla inglés, no instala nada en el sistema y dice cómo conseguir lo que falta).
2. En Linux, inicia «TASlation» desde el menú de aplicaciones o con `./TASlation.sh` (necesita una sesión X11 o Wayland). En macOS, haz doble clic en `TASlation.command` después de dar al programa que el instalador nombra al final los dos permisos que nombra allí (grabación de pantalla y accesibilidad). En un Mac, las teclas sobre la página son ⌃⌥ con una letra (⌃⌥S muestra u oculta la traducción).

Con Wayland, TASlation lee el visor a través del diálogo para compartir pantalla del escritorio. En un escritorio que no envía ninguna imagen de la pantalla compartida solo funciona con el visor ocupando toda la pantalla, y en KDE Plasma no se ha podido comprobar un visor en una ventana normal.

Actualiza con Ayuda → «Buscar actualizaciones...» o con `./update.sh`. Lo demás que cambia, y lo que no se ha comprobado, está en [docs/INSTALL.md](../INSTALL.md).

## Requisitos

| Elemento | Lo que se necesita |
|---|---|
| Sistema operativo | Windows 10 (versión 1903 o posterior) / 11 (64 bits). Experimental: Linux (x86-64, una sesión X11 o Wayland) y macOS 14 o posterior (Apple silicon) |
| GPU | Se recomienda una GPU NVIDIA (6 GB de memoria). También funciona con 4 GB y sin GPU |
| Controlador gráfico | Con una GPU NVIDIA, el controlador NVIDIA más reciente (comprobado con el 621.47, de diciembre de 2026). Con un controlador más antiguo, la traducción se ejecuta en el procesador hasta que se actualice |
| Pantalla | Se recomienda 1920×1080 o más. También sirve una pantalla más pequeña o de 16:10; donde hay poco espacio junto a la página, los paneles se estrechan |
| RAM | Se recomiendan 16 GB |
| Espacio libre en disco | Unos 4,6 GB (incluido el modelo de traducción, de unos 1,8 GB). En un ordenador con GPU NVIDIA, unos 3,7 GB más |
| Red | Solo se usa al instalar y al actualizar |
| Visor | Una aplicación o un navegador que muestre el libro |

El programa de traducción que inicia TASlation solo responde a TASlation, dentro de este ordenador, y se detiene al cerrar TASlation.

Con una GPU de un fabricante distinto de NVIDIA, la traducción se ejecuta en esa GPU a través de Vulkan, con el controlador más reciente de ese fabricante. En Windows, la lectura de la página (el OCR y el borrado del texto) también se ejecuta en esa GPU a través de Vulkan si supera la comprobación de TASlation al iniciarse; si no, en el procesador. En un ordenador con una GPU Intel Arc, o con algunas Radeon RX 7000 / RX 9000 o algunas GPU integradas de procesadores Ryzen AI, `install.cmd` ofrece una compilación experimental que también hace la lectura de la página en esa GPU (la lista de esas GPU está en [docs/INSTALL.md](../INSTALL.md)). El proyecto no ha hecho ninguna medición en este tipo de hardware. Con `translator_device = "cpu"` en el archivo de ajustes (Herramientas → «Abrir el archivo de ajustes»), la traducción se ejecuta en el procesador.

Cuando ni estrechando los paneles hay sitio para ellos (por ejemplo, con dos páginas a pantalla completa en una pantalla de 16:10 con una escala de 200 %), la tecla de «Abrir el menú» abre el menú. La tecla se puede ver en Herramientas → «Atajos de teclado...» (Ctrl+F2 si no la has cambiado).

Para traducir al portugués (Brasil) y al turco se usa otro modelo de traducción (unos 2,7 GB), así que hacen falta unos 5,5 GB de espacio libre en disco.

| Proceso | Con GPU | Sin GPU |
|---|---|---|
| Una pantalla con una página (unas 7 líneas) | unos 2 s | unos 8 s |
| Una pantalla con dos páginas (unas 17 líneas) | unos 4 s | unos 18 s |

Medido con un Intel Core i7-9700F, 48 GB de RAM y una GeForce GTX 1660 Ti (6 GB).

## Documentación

* [Manual](../MANUAL.md): cómo usarlo, los ajustes, las limitaciones
* [Instalación y requisitos en detalle](../INSTALL.md)
* [Situación legal](../LEGAL.md): un resumen por países
* [Privacidad](../../PRIVACY.md): qué queda en el ordenador y cuándo se usa la red (en inglés)
* [Historial de cambios](../../CHANGELOG.md)

## Licencia

El código de TASlation tiene licencia MIT (`LICENSE`). Los proyectos y modelos que usa, y sus licencias, están en [docs/THIRD_PARTY.md](../THIRD_PARTY.md). Los pesos de los 3 modelos de OCR están bajo CC BY-NC-SA 4.0, y cada persona los acepta y los obtiene al instalar. El programa de traducción es el servidor de llama.cpp (licencia MIT), que el instalador descarga de las versiones oficiales de llama.cpp.

Built with PLaMo: para la traducción se usa PLaMo 3 Translate 2B, de Preferred Networks (PLaMo Community License, revisada el 17 de noviembre de 2026). Para el portugués (Brasil) y el turco se usa Qwen3.5 4B (Apache-2.0).
