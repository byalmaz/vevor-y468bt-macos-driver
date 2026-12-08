#!/bin/bash
# Compare la sortie du nouveau pilote à celle du pilote VEVOR d'origine, octet pour octet.
cd "$(dirname "$0")"; NEW=../build/rastertovevor; PPDF="${1:-/etc/cups/ppd/VEVOR_Y468BT.ppd}"; ok=0; ko=0
while IFS='|' read -r name source copies opts; do
  [ -z "$name" ] && continue
  PPD="$PPDF" "$NEW" 1 user test 1 "$opts" "$name.ras" > "$name.new" 2> "$name.newlog"; code=$?
  if [ $code -eq 0 ] && cmp -s "$name.orig" "$name.new"; then ok=$((ok+1)); else ko=$((ko+1)); echo "DIFFÉRENT: $name (code $code) [$opts]"; cmp "$name.orig" "$name.new" | head -1; fi
done < manifest.txt
echo "identiques: $ok   différents: $ko"
