#!/bin/bash
# Installe le pilote natif VEVOR Y468BT (Apple Silicon) et lui confie l'imprimante VEVOR_Y468BT.
# Si l'imprimante existe déjà avec le pilote VEVOR d'origine, elle est basculée sur le pilote natif.
# Lancé depuis le dossier d'installation (cas de l'installateur .pkg), il ne fait que régler l'imprimante.
# DRY_RUN=1 affiche les commandes sans rien modifier.
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
DEST=/Library/Printers/VevorY468Natif
QUEUE=VEVOR_Y468BT
TEMP_QUEUE=VEVOR_Y468BT_Natif          # file créée par les premières versions de ce script
FALLBACK_URI="usb://VEVOR/Y468BT?serial=0000000"

run() { if [ -n "${DRY_RUN:-}" ]; then printf '[simulation] %s\n' "$*"; else "$@"; fi; }

if [ -z "${DRY_RUN:-}" ] && [ "$(id -u)" -ne 0 ]; then
  echo "Ce script doit être lancé avec sudo :  sudo bash \"$0\"" >&2
  exit 1
fi

for f in rastertovevor pdftolabel VEVOR-Y468BT-natif.ppd; do
  [ -f "$HERE/$f" ] || { echo "Fichier manquant : $HERE/$f (lancer « make » d'abord)" >&2; exit 1; }
done

if [ "$HERE" != "$DEST" ]; then
  # CUPS n'exécute un filtre que s'il appartient à root et n'est modifiable par personne d'autre.
  run install -d -o root -g wheel -m 755 "$DEST"
  run install -o root -g wheel -m 755 "$HERE/rastertovevor" "$DEST/rastertovevor"
  run install -o root -g wheel -m 755 "$HERE/pdftolabel" "$DEST/pdftolabel"
  run install -o root -g wheel -m 644 "$HERE/VEVOR-Y468BT-natif.ppd" "$DEST/VEVOR-Y468BT-natif.ppd"
  for f in install.sh uninstall.sh supprimer-pilote-intel.sh; do
    run install -o root -g wheel -m 755 "$HERE/$f" "$DEST/$f"
  done
  run xattr -d com.apple.quarantine "$DEST/rastertovevor" "$DEST/pdftolabel" 2>/dev/null || true
fi

# Adresse USB : celle d'une file existante, sinon détection, sinon adresse connue.
URI=""
for q in "$QUEUE" "$TEMP_QUEUE"; do
  [ -n "$URI" ] || URI="$(lpstat -v "$q" 2>/dev/null | grep -o 'usb://[^ ]*' | head -1 || true)"
done
[ -n "$URI" ] || URI="$(lpinfo -v 2>/dev/null | grep -o 'usb://VEVOR/Y468BT[^ ]*' | head -1 || true)"
if [ -z "$URI" ]; then
  URI="$FALLBACK_URI"
  echo "Imprimante non détectée (éteinte ou débranchée ?) : adresse par défaut utilisée."
fi

run lpadmin -p "$QUEUE" -E -v "$URI" -P "$DEST/VEVOR-Y468BT-natif.ppd" -D "VEVOR Y468BT" -o printer-is-shared=false

if lpstat -p "$TEMP_QUEUE" >/dev/null 2>&1; then
  run lpadmin -x "$TEMP_QUEUE"
fi

echo
echo "Pilote natif installé dans $DEST"
echo "Imprimante $QUEUE -> $URI (pilote natif Apple Silicon)"

if [ -e /Library/LaunchDaemons/com.launch.vevor.plist ]; then
  echo
  echo "Le pilote Intel de VEVOR est encore présent et peut reprendre la main sur l'imprimante."
  echo "Pour le retirer :  sudo bash $DEST/supprimer-pilote-intel.sh"
fi
