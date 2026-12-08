#!/bin/bash
# Chaîne complète via CUPS : le nouveau PPD donne-t-il le même raster que l'ancien,
# et PDF -> nouveau pilote donne-t-il la même sortie que le pilote VEVOR d'origine ?
cd "$(dirname "$0")"; OLDPPD=/etc/cups/ppd/VEVOR_Y468BT.ppd; n=0; ok=0
# CUPS n'accepte pas d'espace dans le chemin d'un filtre : on travaille sur une copie temporaire.
TMP="$(mktemp -d /tmp/vevor-test.XXXXXX)"; trap 'rm -rf "$TMP"' EXIT
cp ../dist/rastertovevor "$TMP/rastertovevor" && python3 ../tools/make_ppd.py "$TMP/rastertovevor" "$TMP/local.ppd" || exit 1
while IFS='|' read -r pdf opts; do
  [ -z "$pdf" ] && continue; n=$((n+1)); oargs=(); for o in $opts; do oargs+=(-o "$o"); done
  cupsfilter -p $OLDPPD -m application/vnd.cups-raster "${oargs[@]}" "$pdf" > "$TMP/old.ras" 2>/dev/null
  cupsfilter -p "$TMP/local.ppd" -m application/vnd.cups-raster "${oargs[@]}" "$pdf" > "$TMP/new.ras" 2>/dev/null
  DEVICE_URI="usb://VEVOR/Y468BT?serial=0000000" PRINTER=VEVOR_Y468BT PPD=$OLDPPD /Library/Printers/VevorPrinter300/Filter/rastertolabel 1 u t 1 "$opts" "$TMP/old.ras" > "$TMP/old.bin" 2>/dev/null
  cupsfilter -e -p "$TMP/local.ppd" -m printer/foo "${oargs[@]}" "$pdf" > "$TMP/new.bin" 2>/dev/null
  r1=DIFF; cmp -s "$TMP/old.ras" "$TMP/new.ras" && r1=ok
  r2=DIFF; [ -s "$TMP/new.bin" ] && cmp -s "$TMP/old.bin" "$TMP/new.bin" && r2=ok
  [ "$r1$r2" = okok ] && ok=$((ok+1))
  printf "raster:%-4s sortie:%-4s %8s octets  %s [%s]\n" $r1 $r2 "$(wc -c < "$TMP/new.bin" | tr -d ' ')" "$pdf" "$opts"
done <<'LIST'
test.pdf|
test.pdf|PageSize=w288h432 media=w288h432 fit-to-page
gray.pdf|PageSize=w288h432 Darkness=12 zePrintRate=5
two.pdf|PageSize=w283h340 Rotate=2
gray.pdf|PageSize=w144h72 zeMediaTracking=Continuous
test.pdf|PageSize=Custom.200x300 AdjustHoriaontal=-3 AdjustVertical=4 AutoDotted=1
two.pdf|PageSize=w288h432 Rotate=1 zeMediaTracking=BLine GapOrMarkHeight=4
gray.pdf|PageSize=w288h936 zePrintRate=Default Darkness=Default
two.pdf|PageSize=w90h18 Rotate=3
LIST
echo "$ok/$n identiques"
