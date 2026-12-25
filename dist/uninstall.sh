#!/bin/bash
# Retire le pilote natif VEVOR Y468BT et son imprimante.
set -euo pipefail

DEST=/Library/Printers/VevorY468Natif

if [ "$(id -u)" -ne 0 ]; then
  echo "Ce script doit être lancé avec sudo :  sudo bash \"$0\"" >&2
  exit 1
fi

for q in VEVOR_Y468BT VEVOR_Y468BT_Natif; do
  if grep -q "$DEST/rastertovevor" "/etc/cups/ppd/$q.ppd" 2>/dev/null; then
    lpadmin -x "$q"
  fi
done

rm -f "$DEST/rastertovevor" "$DEST/pdftolabel" "$DEST/VEVOR-Y468BT-natif.ppd" \
      "$DEST/install.sh" "$DEST/uninstall.sh" "$DEST/supprimer-pilote-intel.sh"
rmdir "$DEST" 2>/dev/null || true
pkgutil --forget com.github.byalmaz.vevor-y468bt-driver >/dev/null 2>&1 || true

echo "Pilote natif désinstallé."
