# Pilote natif macOS pour VEVOR Y468BT

Pilote d'impression CUPS pour l'imprimante d'étiquettes thermique **VEVOR Y468BT** (300 dpi, USB),
compilé pour **Apple Silicon** : il fonctionne sans Rosetta.

Projet indépendant, non affilié à VEVOR.

[English version](README.md)

## Pourquoi

Le pilote macOS fourni par VEVOR (v1.0.4) est un binaire Intel uniquement : sur un Mac Apple Silicon
il dépend de Rosetta. Il installe aussi un programme d'arrière-plan qui se relance en permanence.

Ce pilote :

- imprime les mêmes étiquettes : avec les réglages par défaut, il envoie à l'imprimante exactement
  les mêmes octets que le pilote VEVOR pour chaque page non vide qui tient sur l'étiquette ;
- ajuste à l'étiquette les pages plus grandes qu'elle au lieu d'en imprimer seulement un coin, ce
  qui arrive quand la fenêtre d'impression de macOS garde le format A4 ou Letter d'une autre imprimante ;
- ne fait pas sortir d'étiquette vide pour une page blanche ;
- peut tramer les images en niveaux de gris, avec un mode automatique qui ne touche ni au texte ni
  aux codes-barres ;
- peut laisser l'imprimante répéter les étiquettes identiques au lieu de renvoyer chaque copie ;
- peut arrêter le papier continu juste après la dernière ligne imprimée ;
- affiche ses options dans 10 langues, selon la langue de macOS ;
- n'installe aucun programme d'arrière-plan.

## Installation

Il faut un Mac Apple Silicon avec macOS 11 ou plus récent. Xcode n'est pas nécessaire.

**Avec l'installateur.** Téléchargez
[VEVOR-Y468BT-Driver.pkg](https://github.com/byalmaz/vevor-y468bt-macos-driver/releases/latest/download/VEVOR-Y468BT-Driver.pkg)
et ouvrez-le. Le paquet n'est pas signé avec un certificat de développeur Apple : macOS le bloque
donc la première fois. Ouvrez Réglages Système > Confidentialité et sécurité, descendez et cliquez
sur « Ouvrir quand même ».

**Ou avec une seule commande.** Collez ceci dans le Terminal. Le mot de passe du Mac est demandé et
aucun avertissement ne s'affiche :

```bash
curl -fsSL -o /tmp/vevor-y468bt.pkg https://github.com/byalmaz/vevor-y468bt-macos-driver/releases/latest/download/VEVOR-Y468BT-Driver.pkg && sudo installer -pkg /tmp/vevor-y468bt.pkg -target /
```

Dans les deux cas, l'imprimante `VEVOR_Y468BT` est créée, ou basculée sur ce pilote si elle existait
déjà. Réinstaller met le pilote à jour.

Pour retirer en plus le pilote Intel de VEVOR :

```bash
sudo bash /Library/Printers/VevorY468Natif/supprimer-pilote-intel.sh
```

Désinstallation :

```bash
sudo bash /Library/Printers/VevorY468Natif/uninstall.sh
```

## Options

| Option | Valeurs | Défaut |
|---|---|---|
| Format d'étiquette | 46 formats, de 1,25 x 0,25 po à 4 x 13 po, et format personnalisé | 4 x 6 po (100 x 150 mm) |
| Type de support | espace, marque noire, continu | espace |
| Noirceur | 0 à 15 | 8 |
| Vitesse | 1,5 à 8 po/s | 3,5 po/s |
| Images en niveaux de gris | noir et blanc net, tramage, automatique | noir et blanc net |
| Copies répétées par l'imprimante | non, oui | non |
| Rotation | 0°, 90°, 180°, 270° | 0° |
| Décalage horizontal / vertical | -20 à +20 mm | 0 |
| Ne pas imprimer les étiquettes vides | non, oui | oui |
| Pages plus grandes que l'étiquette | ajuster à l'étiquette, rogner | ajuster à l'étiquette |
| Couper la fin vide (papier continu) | non, oui | non |

Les noms d'options sont ceux du pilote VEVOR, donc les commandes `lp -o ...` existantes continuent de fonctionner.

### Options absentes du pilote VEVOR

**Images en niveaux de gris** (`Tramage`). Par défaut, tout gris plus foncé que 78 % de blanc est
imprimé en noir plein, comme avec le pilote VEVOR. `Diffusion` trame toute la page. `Auto` ne trame
que les zones grises d'au moins 9 points (0,75 mm) de large et imprime tout le reste, y compris les
contours lissés du texte et des codes-barres, exactement comme le réglage par défaut. Utilisez
`Auto` pour les étiquettes créées sur ordinateur qui portent un logo ou une photo. Gardez le réglage
par défaut pour les étiquettes scannées ou photographiées, dont le fond est rarement tout à fait
blanc.

**Copies répétées par l'imprimante** (`PrinterCopies`). Les étiquettes identiques qui se suivent
sont envoyées une seule fois avec un nombre de répétitions, ce qui est plus rapide pour beaucoup de
copies. L'option est désactivée par défaut parce que l'imprimante imprime alors toutes les copies
même si la tâche est annulée sur le Mac. Vérifié sur papier avec le micrologiciel 1.2.2.

**Ne pas imprimer les étiquettes vides** (`SkipBlankLabels`). Une page sans rien à imprimer ne fait
sortir aucune étiquette. Mettez `0` pour faire sortir les étiquettes vides.

**Pages plus grandes que l'étiquette** (`FitOversize`). Quand on choisit cette imprimante dans la
fenêtre d'impression, macOS garde le format de papier de l'imprimante précédente, souvent A4 ou
Letter. L'application met alors la page en forme pour ce format, et le pilote VEVOR n'imprime que le
coin qui tient sur l'étiquette. Ce pilote retire au contraire les marges blanches de la page et
ajuste son contenu à l'étiquette, sans jamais l'agrandir par rapport au document. Une page en
paysage, comme une étiquette 6 x 4 po, est tournée. Une étiquette d'envoi placée sur une page A4 est
aussi extraite, tant que la page ne contient rien d'autre. Les pages qui tiennent déjà sur
l'étiquette, à 5 % près, ne sont pas modifiées. Choisissez `Crop` (« Rogner ») pour l'ancien
comportement.

Laissez donc le format de papier tel quel pour imprimer une étiquette. Si vous le mettez sur 4 x 6 po
et choisissez ensuite une autre imprimante dans la même fenêtre, macOS garde le 4 x 6 po pour cette
autre imprimante. Cela vient de macOS, et un pilote ne peut pas le changer.

**Couper la fin vide** (`SavePaper`). Sur papier continu, la page s'arrête 3 mm après la dernière
ligne imprimée, avec un minimum de 10 mm. Sans effet avec les étiquettes à espace ou à marque noire.

Pour une impression :

```bash
lp -d VEVOR_Y468BT -o Tramage=Auto -o PrinterCopies=1 -n 20 etiquette.pdf
```

Comme réglage par défaut de l'imprimante :

```bash
lpadmin -p VEVOR_Y468BT -o PrinterCopies=1
```

## Langues

La fenêtre d'impression affiche les options dans la langue de macOS : anglais, chinois simplifié, hindi,
espagnol, français, arabe, bengali, portugais, russe ou ourdou. Les autres langues obtiennent l'anglais.

Les traductions se trouvent dans `tools/make_ppd.py`. Elles n'ont pas été relues par des locuteurs natifs :
les corrections sont les bienvenues.

## Fonctionnement

`src/rastertovevor.c` est un filtre CUPS : il lit le raster 8 bits produit par macOS, le convertit en
image 1 bit et l'envoie avec les commandes TSPL `SIZE`, `GAP`, `DENSITY`, `SPEED`, `BITMAP`, `PRINT`.
Avant lui, `src/pdftolabel.c` ajuste les pages PDF plus grandes que l'étiquette avec Core Graphics,
ce qui garde le contenu vectoriel jusqu'à la résolution de l'imprimante. `tools/make_ppd.py` génère
le fichier PPD qui décrit l'imprimante et ses options.

## Compiler soi-même

Il faut les outils de développement en ligne de commande d'Apple (`xcode-select --install`).

```bash
make                         # compile le pilote
sudo bash dist/install.sh    # l'installe
make pkg                     # ou fabrique l'installateur
```

## Tests

`make check` lance des tests qui n'ont besoin ni de l'imprimante ni du pilote VEVOR. Ils donnent des
pages fabriquées au pilote et comparent sa sortie à une réécriture indépendante du traitement
d'image en Python.

Les autres tests comparent la sortie de ce pilote à celle du pilote VEVOR, octet pour octet. Ils
demandent donc que le pilote VEVOR soit installé.

```bash
test/regen.sh                # enregistre les cas de référence avec le pilote VEVOR
test/compare.sh              # les compare à la sortie de ce pilote
test/pipeline.sh             # chaîne complète PDF -> CUPS -> pilote
cd test && python3 fuzz.py   # options et images aléatoires
```

## Limites

- L'installateur n'est ni signé ni notarisé par Apple.
- L'imprimante ne répond à aucune demande d'état par USB : le pilote ne peut pas signaler une fin de
  rouleau ou un capot ouvert.
- Aucune commande ne permet d'éteindre l'imprimante ou son voyant : il faut couper son alimentation.
- Seul le modèle Y468BT en USB a été testé, sous macOS 27 sur Apple Silicon.

`tools/usbprobe.c` permet d'envoyer des commandes brutes à l'imprimante pour expérimenter.
