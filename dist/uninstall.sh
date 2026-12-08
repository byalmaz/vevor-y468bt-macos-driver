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

rm -f "$DEST/rastertovevor" "$DEST/VEVOR-Y468BT-natif.ppd"
rmdir "$DEST" 2>/dev/null || true

echo "Pilote natif désinstallé."
