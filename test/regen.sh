#!/bin/bash
# Régénère les cas de référence (*.ras, *.orig) du manifeste avec le pilote VEVOR d'origine.
cd "$(dirname "$0")"
while IFS='|' read -r name source copies opts; do
  [ -z "$name" ] && continue
  case "$source" in
    synth:*)
      python3 - "$name" "${source#synth:}" <<'PY'
import sys; sys.path.insert(0, ".")
from lib import synth
name, spec = sys.argv[1], sys.argv[2].split(":")
w, h = (int(v) for v in spec[0].split("x"))
synth(name + ".ras", w, h, res=int(spec[1]) if len(spec) > 1 else 300, copies=int(spec[2]) if len(spec) > 2 else 1)
PY
      DEVICE_URI="usb://VEVOR/Y468BT?serial=0000000" PRINTER=VEVOR_Y468BT PPD=/etc/cups/ppd/VEVOR_Y468BT.ppd \
        /Library/Printers/VevorPrinter300/Filter/rastertolabel 1 user test 1 "$opts" "$name.ras" > "$name.orig" 2>/dev/null ;;
    *) ./probe.sh "$name" "$opts" "$copies" "$source" ;;
  esac
done < manifest.txt
echo "$(ls *.orig | wc -l | tr -d ' ') cas de référence régénérés"
