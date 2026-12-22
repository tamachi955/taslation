# TASlation

[English](../../README.md) · [日本語](../../README.ja.md) · [Español](README.es.md) · [Português (Brasil)](README.pt.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · [Italiano](README.it.md) · [Nederlands](README.nl.md) · [Polski](README.pl.md) · [Русский](README.ru.md) · [Türkçe](README.tr.md) · [Bahasa Indonesia](README.id.md) · [Tiếng Việt](README.vi.md) · [简体中文](README.zh.md) · [繁體中文](README.zh-tw.md) · [한국어](README.ko.md) · [ไทย](README.th.md)

Ceci est une traduction automatique, sans relecture par un locuteur natif (Machine-translated; no native review.). Le texte japonais, [README.ja.md](../../README.ja.md), est l'original et fait foi en cas de différence. Le manuel, l'installation et la situation juridique vers lesquels ce texte renvoie sont en anglais.

**Un outil pour lire vos propres mangas sur votre propre ordinateur, en les traduisant au fil de la lecture**

TASlation (Tool Assisting Self-translation of manga) lit la page de manga qu'affiche votre visionneuse, la traduit sur cet ordinateur et affiche la traduction par-dessus la page dans la visionneuse. TASlation n'a pas de fenêtre à lui : un calque transparent au-dessus de la visionneuse et deux volets à côté de la page, c'est tout.

* **Aucune limite** : aucune limite de pages ni de nombre de fois, et aucun compte.
* **Rien ne sort de l'ordinateur** : ni les pages, ni les répliques, ni ce que vous avez lu ne sortent de cet ordinateur.
* **Lire comme d'habitude** : dans votre visionneuse habituelle, en tournant les pages avec ses touches habituelles.

https://github.com/user-attachments/assets/5c046a79-19c0-4df8-aae2-bd92cf994990

Les pages de la vidéo ci-dessus proviennent de バルーンドリーム, de Mitsuki Kuchitaka (朽鷹みつき), qui fait partie du [jeu de données OpenMantra](https://github.com/mantra-inc/open-mantra-dataset) (publié par Mantra Inc. ; Hinami, Ishiwatari, Yasuda, Matsui, « Towards Fully Automated Manga Translation », AAAI 2021). Le jeu de données est fourni sous [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) (attribution, pas d'utilisation commerciale) ; les pages de la vidéo sont modifiées.

## Fonctionnalités

* **Traduction en temps réel** : quand vous tournez une page dans la visionneuse, ses bulles sont remplacées par leur traduction sur-le-champ, dans l'ordre de lecture (à partir de la bulle en haut à droite). Sur l'ordinateur recommandé, la première bulle arrive environ 0,8 seconde après le changement de page (sur un écran d'une ou de deux pages), puis la traduction avance en général plus vite que vous ne lisez.
* **Par-dessus la visionneuse** : les traductions s'affichent sur un calque transparent au-dessus de la page qu'affiche la visionneuse. Les touches continuent d'aller à la visionneuse, si bien que l'on tourne les pages comme dans la visionneuse (TASlation ne prend que quelques touches : F2 affiche ou masque la traduction, Maj+F2 traduit la page, Ctrl+F2 ouvre le menu et, pendant la modification, Inser ajoute un endroit à traduire, Suppr supprime les zones choisies, Ctrl+Z et Ctrl+Y annulent et rétablissent. Outils → « Raccourcis clavier... » permet de les changer). Si vous cochez « Mode lecteur » dans le volet gauche, les clics et la molette vont aussi à la visionneuse. En mode lecteur, quand vous placez le pointeur sur une traduction, seule cette bulle montre l'original, et le volet à côté affiche l'original et la traduction, pour les copier ou retraduire.
* **Traduction en arrière-plan** : une page que vous tournez avant la fin de sa traduction continue d'être lue et traduite en arrière-plan (une page que la visionneuse a affichée 0,8 seconde ou plus). Quand vous y revenez, la traduction est prête. Le volet droit montre l'avancement.
* **Aucune limite** : c'est gratuit, quel que soit le nombre de pages lues et de retraductions. Ni compte, ni quota.
* **Entièrement local** : la lecture et la traduction se font sur cet ordinateur, et ni les pages ni les traductions ne sont envoyées à l'extérieur. La trace de ce que vous lisez n'existe que sur cet ordinateur. Aucun entraînement supplémentaire d'IA n'est fait non plus.
* **N'importe quelle visionneuse** : la fenêtre de la visionneuse est lue par capture d'écran. Toute visionneuse dont on peut faire une capture d'écran convient. TASlation n'envoie ni touche ni clic à la visionneuse et ne déplace jamais sa fenêtre.
* **Nombreuses langues** : traduction vers 20 langues (anglais, espagnol, portugais (Brésil), français, allemand, italien, russe, polonais, néerlandais, turc, indonésien, vietnamien, thaï, chinois (simplifié), chinois (traditionnel), coréen, arabe, hébreu, hindi, bengali). Les volets et les boîtes de dialogue existent en 17 langues.
* **Traduction précise** : le texte est lu par 3 modèles d'OCR et, quand leurs lectures divergent, c'est celle qui est la plus proche des deux autres qui est retenue. Le texte est effacé de deux façons (une bulle blanche est remplie de la couleur de son papier ; sous le texte posé sur le dessin, le modèle de reconstruction d'image LaMa complète le dessin). La traduction est faite par PLaMo 3 Translate 2B, un modèle conçu uniquement pour la traduction, qui reçoit le contexte des pages précédentes et le dictionnaire des noms et des termes. Quand une traduction ne tient pas à l'horizontale dans une bulle haute et étroite, ses lignes sont tournées de 90 degrés et posées le long de la bulle. La traduction n'est jamais raccourcie pour tenir. Les onomatopées dessinées à la main qui sont reconnues sont lettrées comme des onomatopées.
* **Outils de modification de la traduction** : TASlation démarre en modification, et vous corrigez directement par-dessus la visionneuse (quand vous ne faites que lire, passez en « Mode lecteur »). Un clic sélectionne une zone, un glisser la déplace ou la redimensionne, un double-clic l'ouvre dans l'éditeur de zone, Suppr la supprime, et le pointeur posé dessus montre l'original. Vous pouvez ajouter des zones, changer l'ordre de lecture, réécrire une traduction, choisir la police, le gras et l'italique, choisir comment le lettrage dessiné sur l'image est effacé et les effets du nouveau lettrage, tenir un dictionnaire des noms et des termes (le dictionnaire de la série), rechercher et remplacer. Les traductions et le dictionnaire de la série peuvent être exportés vers des fichiers `.mangamod` et importés depuis ceux-ci. Édition → « Annuler » (Ctrl+Z) annule une modification.
* **Gratuit** : l'auteur ne tire aucun profit de ce programme. Il est gratuit, sans publicité, sans dons acceptés et sans version payante.
* **Fonctionne sur un ordinateur modeste** : un GPU NVIDIA de 6 Go de mémoire suffit. Avec un GPU de 4 Go, tout sauf le troisième modèle d'OCR tourne sur le GPU (non essayé sur un GPU de 4 Go). Il fonctionne aussi sans GPU, mais un écran de deux pages prend alors environ 4 fois plus de temps.

## Ce qu'il ne fait pas

TASlation n'a aucune de ces fonctions :

* l'enregistrement des images des pages
* le pilotage automatique de la visionneuse
* le contournement de la protection contre la capture

## Installation

1. [Téléchargez le ZIP](https://github.com/tamachi955/taslation/archive/refs/heads/main.zip) et extrayez-en tout le contenu.
2. Double-cliquez sur `install.cmd`.
3. Ouvrez votre livre dans la visionneuse et lancez « TASlation » depuis le menu Démarrer. Pour quitter, utilisez Fichier → « Quitter » dans le volet gauche, ou le bouton de TASlation dans la barre des tâches.

Les questions (la langue vers laquelle traduire, l'acceptation des licences des modèles, etc.) sont toutes posées au début. Ensuite, l'installation se termine en 15 à 60 minutes environ.

### Mise à jour

Dans le volet gauche, choisissez Aide → « Rechercher des mises à jour... » et cliquez sur « Mettre à jour maintenant ». Ou bien téléchargez le nouveau ZIP, fermez TASlation et double-cliquez sur `update.cmd`. Un TASlation de version 0.8.1 ou antérieure doit être mis à jour une fois avec le ZIP.

La mise à jour de TASlation 1.x vers 2.0.0 ou une version ultérieure ne peut pas être annulée. Comme 2.0.0 n'utilise pas Ollama, cette mise à jour supprime les modèles de TASlation d'Ollama. C'est pourquoi elle demande une fois avant de modifier quoi que ce soit.

### Désinstallation

Double-cliquez sur `uninstall.cmd`, puis supprimez le dossier quand c'est terminé.

### Linux et macOS (expérimental)

TASlation pour Linux et macOS est expérimental dans la version 2.8.0. Il n'a été vérifié que sur les machines hébergées de GitHub, sur le processeur seulement : toute la suite de tests, et le programme de bout en bout avec une visionneuse de substitution sous Linux avec X11, sous Linux avec Wayland (GNOME, avec la fenêtre de la visionneuse dans n'importe quel état) et sous macOS. Il n'a encore jamais tourné sur un vrai PC sous Linux ni sur un vrai Mac, ni sur leurs GPU. Le système sur lequel TASlation est vérifié est Windows.

1. Téléchargez le ZIP, extrayez-en tout le contenu, placez-vous dans ce dossier dans un terminal et lancez `bash install.sh` (il ne parle qu'anglais, n'installe rien dans le système et indique comment obtenir ce qui manque).
2. Sous Linux, lancez « TASlation » depuis le menu des applications ou avec `./TASlation.sh` (il faut une session X11 ou Wayland). Sous macOS, double-cliquez sur `TASlation.command` après avoir donné au programme que l'installateur nomme à la fin les deux autorisations qu'il y nomme (enregistrement de l'écran et accessibilité). Sur un Mac, les touches sur la page sont ⌃⌥ avec une lettre (⌃⌥S affiche ou masque la traduction).

Sous Wayland, TASlation lit la visionneuse par la boîte de dialogue de partage d'écran du bureau. Sur un bureau qui n'envoie aucune image de l'écran partagé, il ne fonctionne qu'avec la visionneuse occupant tout l'écran, et sous KDE Plasma, une visionneuse dans une fenêtre ordinaire n'a pas pu être vérifiée.

Mettez à jour avec Aide → « Rechercher des mises à jour... » ou avec `./update.sh`. Ce qui diffère par ailleurs, et ce qui n'a pas été vérifié, se trouve dans [docs/INSTALL.md](../INSTALL.md).

## Configuration requise

| Élément | Ce qu'il faut |
|---|---|
| Système d'exploitation | Windows 10 (version 1903 ou ultérieure) / 11 (64 bits). Expérimental : Linux (x86-64, une session X11 ou Wayland) et macOS 14 ou ultérieur (Apple silicon) |
| GPU | Un GPU NVIDIA (6 Go de mémoire) recommandé. Fonctionne aussi avec 4 Go, et sans GPU |
| Pilote graphique | Avec un GPU NVIDIA, le pilote NVIDIA le plus récent (vérifié avec le 621.47 de décembre 2026). Avec un pilote plus ancien, la traduction tourne sur le processeur jusqu'à la mise à jour du pilote |
| Écran | 1920×1080 ou plus recommandé. Un écran plus petit ou en 16:10 convient aussi ; là où il y a peu de place à côté de la page, les volets se rétrécissent |
| RAM | 16 Go recommandés |
| Espace disque libre | Environ 4,6 Go (modèle de traduction d'environ 1,8 Go compris). Sur un ordinateur doté d'un GPU NVIDIA, environ 3,7 Go de plus |
| Réseau | Utilisé uniquement pour l'installation et les mises à jour |
| Visionneuse | Une application ou un navigateur qui affiche le livre |

Le programme de traduction que lance TASlation ne répond qu'à TASlation, sur cet ordinateur, et s'arrête quand TASlation se ferme.

Avec un GPU d'un autre fabricant que NVIDIA, la traduction tourne sur ce GPU via Vulkan, avec le pilote le plus récent de ce fabricant. Sous Windows, la lecture de la page (l'OCR et l'effacement du texte) tourne elle aussi sur ce GPU via Vulkan si la vérification de TASlation au démarrage réussit, sinon sur le processeur. Sur un ordinateur équipé d'un GPU Intel Arc, ou de certaines Radeon RX 7000 / RX 9000 ou de certains GPU intégrés de processeurs Ryzen AI, `install.cmd` propose une version expérimentale qui fait aussi la lecture de la page sur ce GPU (la liste de ces GPU est dans [docs/INSTALL.md](../INSTALL.md)). Le projet n'a fait aucune mesure sur ce type de matériel. Avec `translator_device = "cpu"` dans le fichier de réglages (Outils → « Ouvrir le fichier de réglages »), la traduction tourne sur le processeur.

Quand même des volets rétrécis ne trouvent pas de place (par exemple, une double page en plein écran sur un écran 16:10 à une échelle d'affichage de 200 %), la touche d'« Ouvrir le menu » ouvre le menu. Cette touche est indiquée dans Outils → « Raccourcis clavier... » (Ctrl+F2 si vous ne l'avez pas changée).

La traduction vers le portugais (Brésil) et le turc utilise un autre modèle de traduction (environ 2,7 Go) ; il faut alors environ 5,5 Go d'espace disque libre.

| Traitement | Avec GPU | Sans GPU |
|---|---|---|
| Un écran d'une page (environ 7 lignes) | environ 2 s | environ 8 s |
| Un écran de deux pages (environ 17 lignes) | environ 4 s | environ 18 s |

Mesuré sur un Intel Core i7-9700F avec 48 Go de RAM et une GeForce GTX 1660 Ti (6 Go).

## Documentation

* [Manuel](../MANUAL.md) : utilisation, réglages, limites
* [Installation et configuration requise en détail](../INSTALL.md)
* [Situation juridique](../LEGAL.md) : pays par pays
* [Confidentialité](../../PRIVACY.md) : ce qui reste sur l’ordinateur et quand le réseau est utilisé (en anglais)
* [Historique des modifications](../../CHANGELOG.md)

## Licence

Le code de TASlation est sous licence MIT (`LICENSE`). Les projets et modèles qu'il utilise, et leurs licences, sont listés dans [docs/THIRD_PARTY.md](../THIRD_PARTY.md). Les poids des 3 modèles d'OCR sont sous CC BY-NC-SA 4.0, et chacun les accepte et les récupère lors de l'installation. Le programme de traduction est le serveur de llama.cpp (licence MIT), que l'installateur télécharge depuis les versions officielles de llama.cpp.

Built with PLaMo : la traduction utilise PLaMo 3 Translate 2B de Preferred Networks (PLaMo Community License, révisée le 17 novembre 2026). Le portugais (Brésil) et le turc utilisent Qwen3.5 4B (Apache-2.0).
