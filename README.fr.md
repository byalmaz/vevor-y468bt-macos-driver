# Pilote natif macOS pour VEVOR Y468BT

Pilote d'impression CUPS pour l'imprimante d'étiquettes thermique **VEVOR Y468BT** (300 dpi, USB),
compilé pour **Apple Silicon** : il fonctionne sans Rosetta.

Projet indépendant, non affilié à VEVOR.

[English version](README.md)

## Pourquoi

Le pilote macOS fourni par VEVOR (v1.0.4) est un binaire Intel uniquement : sur un Mac Apple Silicon
il dépend de Rosetta. Il installe aussi un programme d'arrière-plan qui se relance en permanence.

Ce pilote :

- envoie à l'imprimante les mêmes commandes TSPL que le pilote VEVOR, avec les réglages par défaut ;
- ajoute une option de tramage pour les images en niveaux de gris (photos, logos) ;
- affiche ses options dans 10 langues, selon la langue de macOS ;
- n'installe aucun programme d'arrière-plan.

## Installation

Il faut les outils de développement Apple (`xcode-select --install`).

```bash
make
sudo bash dist/install.sh
```

L'imprimante `VEVOR_Y468BT` est créée, ou basculée sur ce pilote si elle existait déjà.

Pour retirer en plus le pilote Intel de VEVOR :

```bash
sudo bash dist/supprimer-pilote-intel.sh
```

Désinstallation :

```bash
sudo bash dist/uninstall.sh
```

## Options

| Option | Valeurs | Défaut |
|---|---|---|
| Format d'étiquette | 46 formats, de 1,25 x 0,25 po à 4 x 13 po, et format personnalisé | 4 x 6 po (100 x 150 mm) |
| Type de support | espace, marque noire, continu | espace |
| Noirceur | 0 à 15 | 8 |
| Vitesse | 1,5 à 8 po/s | 3,5 po/s |
| Images en niveaux de gris | noir et blanc net, tramage | noir et blanc net |
| Rotation | 0°, 90°, 180°, 270° | 0° |
| Décalage horizontal / vertical | -20 à +20 mm | 0 |

Les noms d'options sont ceux du pilote VEVOR, donc les commandes `lp -o ...` existantes continuent de fonctionner.

## Langues

La fenêtre d'impression affiche les options dans la langue de macOS : anglais, chinois simplifié, hindi,
espagnol, français, arabe, bengali, portugais, russe ou ourdou. Les autres langues obtiennent l'anglais.

Les traductions se trouvent dans `tools/make_ppd.py`. Elles n'ont pas été relues par des locuteurs natifs :
les corrections sont les bienvenues.

## Fonctionnement

`src/rastertovevor.c` est un filtre CUPS : il lit le raster 8 bits produit par macOS, le convertit en
image 1 bit et l'envoie avec les commandes TSPL `SIZE`, `GAP`, `DENSITY`, `SPEED`, `BITMAP`, `PRINT`.
`tools/make_ppd.py` génère le fichier PPD qui décrit l'imprimante et ses options.

## Tests

Les tests comparent la sortie de ce pilote à celle du pilote VEVOR, octet pour octet. Ils demandent
donc que le pilote VEVOR soit installé.

```bash
test/regen.sh                # enregistre les cas de référence avec le pilote VEVOR
test/compare.sh              # les compare à la sortie de ce pilote
test/pipeline.sh             # chaîne complète PDF -> CUPS -> pilote
cd test && python3 fuzz.py   # options et images aléatoires
```

## Limites

- L'imprimante ne répond à aucune demande d'état par USB : le pilote ne peut pas signaler une fin de
  rouleau ou un capot ouvert.
- Aucune commande ne permet d'éteindre l'imprimante ou son voyant : il faut couper son alimentation.
- Seul le modèle Y468BT en USB a été testé.

`tools/usbprobe.c` permet d'envoyer des commandes brutes à l'imprimante pour expérimenter.
