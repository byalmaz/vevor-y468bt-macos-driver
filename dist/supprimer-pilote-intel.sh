#!/bin/bash
# Supprime le pilote Intel fourni par VEVOR (paquet com.mygreatcompany.pkg.VevorPrinter)
# après avoir basculé l'imprimante sur le pilote natif Apple Silicon.
# Pour revenir en arrière : réinstaller le paquet VEVOR d'origine.
# DRY_RUN=1 affiche les commandes sans rien modifier.
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
DEST=/Library/Printers/VevorY468Natif
QUEUE=VEVOR_Y468BT
DAEMON=com.launch.vevor
PKG_ID=com.mygreatcompany.pkg.VevorPrinter

run() { if [ -n "${DRY_RUN:-}" ]; then printf '[simulation] %s\n' "$*"; else "$@"; fi; }

if [ -z "${DRY_RUN:-}" ] && [ "$(id -u)" -ne 0 ]; then
  echo "Ce script doit être lancé avec sudo :  sudo bash \"$0\"" >&2
  exit 1
fi

# 1. Arrêter le programme VEVOR d'arrière-plan : il réinstalle son pilote sur l'imprimante.
run launchctl bootout "system/$DAEMON" 2>/dev/null || true
run pkill -x LaunchVevor 2>/dev/null || true
run rm -f "/Library/LaunchDaemons/$DAEMON.plist"

# 2. Installer le pilote natif et lui confier l'imprimante (avant de supprimer quoi que ce soit d'autre).
bash "$HERE/install.sh"

if [ -z "${DRY_RUN:-}" ]; then
  if [ ! -x "$DEST/rastertovevor" ] || ! grep -q "$DEST/rastertovevor" "/etc/cups/ppd/$QUEUE.ppd" 2>/dev/null; then
    echo "L'imprimante $QUEUE n'utilise pas le pilote natif : suppression du pilote Intel annulée." >&2
    exit 1
  fi
fi

# 3. Supprimer les fichiers du pilote Intel et son reçu d'installation.
run rm -rf /Library/Printers/VevorPrinter /Library/Printers/VevorPrinter300
run rm -f "/Library/Printers/PPDs/Contents/Resources/Vevor Label Printer.ppd.gz" \
          "/Library/Printers/PPDs/Contents/Resources/Vevor Label Printer 300.ppd.gz"
run pkgutil --forget "$PKG_ID" || true

echo
echo "Pilote Intel VEVOR supprimé. L'imprimante $QUEUE utilise le pilote natif Apple Silicon."
