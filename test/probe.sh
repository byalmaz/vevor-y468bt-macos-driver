#!/bin/bash
# usage: probe.sh <nom> "<options>" [copies] [pdf]  -> génère <nom>.ras et <nom>.orig avec le pilote VEVOR d'origine
name="$1"; opts="$2"; copies="${3:-1}"; pdf="${4:-test.pdf}"
PPDF=/etc/cups/ppd/VEVOR_Y468BT.ppd
oargs=(); for o in $opts; do oargs+=(-o "$o"); done
cupsfilter -p $PPDF -m application/vnd.cups-raster -n "$copies" "${oargs[@]}" "$pdf" > "$name.ras" 2>/dev/null
DEVICE_URI="usb://VEVOR/Y468BT?serial=0000000" PRINTER=VEVOR_Y468BT PPD=$PPDF \
  /Library/Printers/VevorPrinter300/Filter/rastertolabel 1 user test "$copies" "$opts" "$name.ras" > "$name.orig" 2>/dev/null
