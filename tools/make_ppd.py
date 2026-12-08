#!/usr/bin/env python3
"""Génère le PPD du pilote natif VEVOR Y468BT.

usage : make_ppd.py <chemin du filtre> <fichier PPD de sortie>
"""
import sys

# (mot-clé, largeur, hauteur) en points : mêmes formats et mêmes dimensions que le pilote constructeur.
SIZES = [
    ("w283h340", 283, 340),
    ("w283h481", 283, 481),
    ("w283h510", 283, 510),
    ("w283h566", 283, 566),
    ("w283h708", 283, 708),
    ("w90h18", 88, 14),
    ("w90h162", 88, 159),
    ("w108h18", 105, 14),
    ("w108h36", 105, 34),
    ("w108h72", 105, 68),
    ("w108h144", 105, 142),
    ("w144h26", 142, 23),
    ("w144h36", 142, 34),
    ("w144h72", 142, 68),
    ("w144h90", 142, 88),
    ("w144h144", 142, 142),
    ("w144h288", 142, 283),
    ("w144h396", 142, 391),
    ("w162h36", 159, 34),
    ("w162h90", 159, 88),
    ("w162h288", 159, 283),
    ("w162h396", 159, 391),
    ("w171h396", 167, 391),
    ("w180h72", 178, 68),
    ("w180h144", 178, 142),
    ("w198h90", 195, 88),
    ("w216h72", 212, 68),
    ("w216h90", 212, 88),
    ("w216h144", 212, 142),
    ("w216h216", 212, 212),
    ("w216h360", 212, 354),
    ("w234h144", 232, 142),
    ("w234h360", 232, 354),
    ("w234h396", 232, 391),
    ("w234h419", 232, 413),
    ("w234h563", 232, 558),
    ("w252h72", 249, 68),
    ("w288h72", 283, 68),
    ("w288h144", 283, 142),
    ("w288h180", 283, 178),
    ("w288h216", 283, 212),
    ("w288h288", 283, 283),
    ("w288h360", 283, 354),
    ("w288h432", 283, 425),
    ("w288h468", 283, 461),
    ("w288h936", 283, 928),
]
DEFAULT_SIZE = "w288h432"


def size_label(name, width, height):
    mm = "%d x %d mm" % (round(width * 25.4 / 72), round(height * 25.4 / 72))
    if name.startswith("w283"):
        return mm
    w, h = (int(v) for v in name[1:].split("h"))
    inches = "%s x %s" % (("%.2f" % (w / 72)).rstrip("0").rstrip("."), ("%.2f" % (h / 72)).rstrip("0").rstrip("."))
    return "%s po (%s)" % (inches, mm)


def pick_one(keyword, label, default, choices, order=20, code='"%%"'):
    lines = ["*OpenUI *%s/%s: PickOne" % (keyword, label), "*OrderDependency: %d AnySetup *%s" % (order, keyword),
             "*Default%s: %s" % (keyword, default)]
    lines += ["*%s %s/%s: %s" % (keyword, value, text, code) for value, text in choices]
    lines.append("*CloseUI: *%s" % keyword)
    return lines


def build(filter_path):
    out = [
        '*PPD-Adobe: "4.3"',
        '*FormatVersion: "4.3"',
        '*FileVersion: "1.0"',
        "*LanguageVersion: French",
        "*LanguageEncoding: ISOLatin1",
        '*PCFileName: "VEVY468N.PPD"',
        '*Manufacturer: "VEVOR"',
        '*Product: "(VEVOR Y468BT)"',
        '*ModelName: "VEVOR Y468BT natif"',
        '*ShortNickName: "VEVOR Y468BT natif"',
        '*NickName: "VEVOR Y468BT - pilote natif (300 dpi)"',
        '*PSVersion: "(3010.000) 0"',
        '*LanguageLevel: "3"',
        "*ColorDevice: False",
        "*DefaultColorSpace: Gray",
        "*FileSystem: False",
        '*Throughput: "1"',
        "*LandscapeOrientation: Plus90",
        "*TTRasterizer: Type42",
        "*cupsVersion: 1.4",
        "*cupsModelNumber: 20",
        "*cupsManualCopies: True",
        '*cupsFilter: "application/vnd.cups-raster 0 %s"' % filter_path,
        "",
    ]

    for keyword in ("PageSize", "PageRegion"):
        out += ["*OpenUI *%s/Format d'étiquette: PickOne" % keyword, "*OrderDependency: 10 AnySetup *%s" % keyword,
                "*Default%s: %s" % (keyword, DEFAULT_SIZE)]
        out += ['*%s %s/%s: "<</PageSize[%d %d]/ImagingBBox null>>setpagedevice"' % (keyword, n, size_label(n, w, h), w, h)
                for n, w, h in SIZES]
        out += ["*CloseUI: *%s" % keyword, ""]

    out.append("*DefaultImageableArea: %s" % DEFAULT_SIZE)
    out += ['*ImageableArea %s/%s: "0 0 %d %d"' % (n, size_label(n, w, h), w, h) for n, w, h in SIZES]
    out += ["", "*DefaultPaperDimension: %s" % DEFAULT_SIZE]
    out += ['*PaperDimension %s/%s: "%d %d"' % (n, size_label(n, w, h), w, h) for n, w, h in SIZES]
    out += [
        "",
        '*MaxMediaWidth: "294"',
        '*MaxMediaHeight: "5670"',
        "*HWMargins: 0 0 0 0",
        '*CustomPageSize True: "pop pop pop <</PageSize[5 -2 roll]/ImagingBBox null>>setpagedevice"',
        "*ParamCustomPageSize Width: 1 points 36 294",
        "*ParamCustomPageSize Height: 2 points 36 5670",
        "*ParamCustomPageSize WidthOffset: 3 points 0 0",
        "*ParamCustomPageSize HeightOffset: 4 points 0 0",
        "*ParamCustomPageSize Orientation: 5 int 0 0",
        "",
    ]

    out += pick_one("Resolution", "Résolution", "300dpi", [("300dpi", "300 ppp")], order=10,
                    code='"<</HWResolution[300 300]/cupsBitsPerColor 8/cupsRowCount 8/cupsRowFeed 0/cupsRowStep 0/cupsColorSpace 0>>setpagedevice"')

    mm = lambda values: [(str(v), "%d mm" % v) for v in values]

    out += ["", "*OpenGroup: PrinterSettings/Réglages de l'imprimante"]
    out += pick_one("zeMediaTracking", "Type de support", "Gap",
                    [("Gap", "Étiquettes séparées par un espace"), ("BLine", "Étiquettes à marque noire"),
                     ("Continuous", "Papier continu")], code='""')
    out += pick_one("GapOrMarkHeight", "Hauteur de l'espace ou de la marque", "3", mm(range(11)), order=160)
    out += pick_one("GapOrMarkOffset", "Décalage de l'espace ou de la marque", "0", mm(range(11)), order=160)
    out += pick_one("Darkness", "Noirceur", "8",
                    [("Default", "Réglage de l'imprimante")] + [(str(v), str(v)) for v in range(16)])
    speeds = ["1.5", "2", "2.5", "3", "3.5", "4", "4.5", "5", "5.5", "6", "6.5", "7", "7.5", "8"]
    out += pick_one("zePrintRate", "Vitesse d'impression", "3.5",
                    [("Default", "Réglage de l'imprimante")] +
                    [(s, "%s po/s (%d mm/s)" % (s.replace(".", ","), round(float(s) * 25.4))) for s in speeds], code='""')
    out += pick_one("Tramage", "Images en niveaux de gris", "Seuil",
                    [("Seuil", "Noir et blanc net (étiquettes, codes-barres)"), ("Diffusion", "Tramage (photos, logos gris)")])
    out += ["*CloseGroup: PrinterSettings", "", "*OpenGroup: PageSet/Mise en page"]
    out += pick_one("AdjustHoriaontal", "Décalage horizontal", "0", mm(range(-20, 21)), order=130)
    out += pick_one("AdjustVertical", "Décalage vertical", "0", mm(range(-20, 21)), order=130)
    out += pick_one("Rotate", "Rotation", "0", [("0", "0°"), ("1", "180°"), ("2", "90°"), ("3", "270°")], order=160)
    out += pick_one("AutoDotted", "Ligne pointillée entre les étiquettes", "0", [("0", "Non"), ("1", "Oui")], order=160)
    out += ["*CloseGroup: PageSet", "", "*DefaultFont: Courier", '*Font Courier: Standard "(1.05)" Standard ROM', ""]
    return "\n".join(out)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    with open(sys.argv[2], "w", encoding="latin-1", newline="\n") as f:
        f.write(build(sys.argv[1]))
