#!/usr/bin/env python3
"""Tests autonomes du pilote : n'ont besoin ni de l'imprimante ni du pilote VEVOR d'origine.

Chaque cas fabrique un raster CUPS, le passe au filtre et compare l'image produite à une
réécriture indépendante du traitement en Python.

usage : features.py [filtre] [fichier PPD]
"""
import os, random, shutil, struct, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
FILTER = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "build", "rastertovevor")
HEADER_SIZE = 1796
BLACK_MAX, TONE_MIN, TONE_MAX, TONE_RADIUS = 200, 64, 223, 4


def raster(pages, width, height):
    """Raster CUPS version 3 non compressé, 8 bits niveaux de gris, 300 dpi."""
    header = bytearray(HEADER_SIZE)
    def put(offset, value): header[offset:offset + 4] = struct.pack("<I", value)
    put(276, 300); put(280, 300)                                   # HWResolution
    put(340, 1)                                                    # NumCopies
    put(352, round(width * 72 / 300)); put(356, round(height * 72 / 300))   # PageSize
    put(372, width); put(376, height)                              # cupsWidth, cupsHeight
    put(384, 8); put(388, 8); put(392, width)                      # bits par couleur, par point, octets par ligne
    put(400, 0); put(420, 1)                                       # espace W, 1 couleur
    header[428:436] = struct.pack("<ff", width * 72 / 300, height * 72 / 300)
    return b"3SaR" + b"".join(bytes(header) + bytes(page) for page in pages)


def run(ppd, pages, width, height, options=""):
    with tempfile.NamedTemporaryFile(suffix=".ras") as f:
        f.write(raster(pages, width, height)); f.flush()
        r = subprocess.run([FILTER, "1", "user", "test", "1", options, f.name], env=dict(os.environ, PPD=ppd),
                           capture_output=True)
    assert r.returncode == 0, r.stderr.decode()
    return parse(r.stdout), r.stderr.decode()


def parse(data):
    """Découpe la sortie TSPL en étiquettes."""
    labels, pos = [], 0
    while pos < len(data):
        assert data[pos:pos + 200] == bytes(200), "200 octets nuls attendus"
        pos += 200
        end = data.index(b"BITMAP ", pos)
        commands = data[pos:end].decode().split("\r\n")[:-1]
        comma = end
        for _ in range(5): comma = data.index(b",", comma) + 1
        fields = data[end:comma].decode().split(",")
        assert fields[0] == "BITMAP 0" and fields[1] == "0" and fields[4] == "1", fields
        row_bytes, rows = int(fields[2]), int(fields[3])
        bitmap = data[comma:comma + row_bytes * rows]; pos = comma + row_bytes * rows
        end = data.index(b"\r\n", pos)
        tail = data[pos:end].decode(); pos = end + 2
        assert tail.startswith("\nPRINT 1,"), tail
        labels.append(dict(commands=commands, row_bytes=row_bytes, rows=rows, bitmap=bitmap, copies=int(tail[9:])))
    return labels


# --- réécriture indépendante du traitement d'image ---

def pack(values, width, height):
    """0 = noir, 255 = blanc -> 1 bit par point, 1 = blanc, fin de ligne complétée par du blanc."""
    row_bytes = (width + 7) // 8; out = bytearray(b"\xff" * (row_bytes * height))
    for y in range(height):
        for x in range(width):
            if values[y * width + x] == 0: out[y * row_bytes + x // 8] &= ~(0x80 >> (x & 7)) & 0xff
    return bytes(out)


def threshold(pixels): return [0 if v <= BLACK_MAX else 255 for v in pixels]


def diffuse(pixels, width, height, mask=None):
    out = list(pixels); cur = [0] * (width + 2)
    for y in range(height):
        nxt = [0] * (width + 2)
        for x in range(width):
            i = y * width + x
            if mask is not None and not mask[i]:
                out[i] = 0 if out[i] <= BLACK_MAX else 255; continue
            e = cur[x + 1]
            value = out[i] + (e // 16 if e >= 0 else -(-e // 16))      # division tronquée, comme en C
            o = 255 if value > 127 else 0; err = value - o
            out[i] = o; cur[x + 2] += err * 7; nxt[x] += err * 3; nxt[x + 1] += err * 5; nxt[x + 2] += err
        cur = nxt
    return out


def window(x, y, width, height):
    return [(u, v) for v in range(max(0, y - TONE_RADIUS), min(height, y + TONE_RADIUS + 1))
                   for u in range(max(0, x - TONE_RADIUS), min(width, x + TONE_RADIUS + 1))]


def tone_mask(pixels, width, height):
    """Ouverture morphologique écrite naïvement (le filtre, lui, utilise des passes séparables)."""
    gray = [TONE_MIN <= v <= TONE_MAX for v in pixels]
    eroded = [all(gray[v * width + u] for u, v in window(x, y, width, height))
              for y in range(height) for x in range(width)]
    return [any(eroded[v * width + u] for u, v in window(x, y, width, height))
            for y in range(height) for x in range(width)]


# --- images de test ---

def mixed_image(width, height, rng):
    """Aplats gris, dégradé, traits fins gris, barres noires à bords lissés, bruit."""
    px = [255] * (width * height)
    def rect(x0, y0, x1, y1, value):
        for y in range(max(0, y0), min(height, y1)):
            for x in range(max(0, x0), min(width, x1)): px[y * width + x] = value(x, y) if callable(value) else value
    rect(5, 5, 60, 40, 128)                                         # aplat gris
    rect(0, 50, width, 70, lambda x, y: x * 255 // (width - 1))     # dégradé jusqu'aux bords
    rect(70, 5, 73, 45, 100)                                        # trait gris trop fin pour être tramé
    rect(80, 5, 88, 45, 100)                                        # 8 points : encore trop fin
    rect(95, 5, 104, 45, 100)                                       # 9 points : tramé
    for i, x in enumerate(range(110, width - 12, 12)):              # code-barres à bords lissés
        rect(x, 5, x + 6, 45, 0); rect(x - 1, 5, x, 45, 150); rect(x + 6, 5, x + 7, 45, 90 + 20 * (i % 3))
    rect(10, 80, 70, height, lambda x, y: rng.randrange(256))       # bruit
    rect(80, 80, width, height, lambda x, y: rng.choice((0, 30, 63, 64, 65, 199, 200, 201, 223, 224, 255)))
    rect(0, height - 6, 40, height, 180)                            # aplat gris dans un coin
    return px


def text_image(width, height):
    """Noir et blanc avec bords lissés : aucune zone à tramer."""
    px = [255] * (width * height)
    for y in range(height):
        for x in range(width):
            k = (x // 3 + y // 5) % 4
            if k == 0: px[y * width + x] = 0
            elif k == 1 and x % 3 == 0: px[y * width + x] = 140
    return px


def make_pdf(path, pages):
    """pages : liste de (largeur, hauteur, contenu, rotation) en points."""
    objs, kids = [b"<< /Type /Catalog /Pages 2 0 R >>", None], []
    for width, height, content, rotation in pages:
        n = len(objs) + 1; kids.append(n)
        objs.append(b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %d %d] /Rotate %d /Contents %d 0 R >>" % (width, height, rotation, n + 1))
        objs.append(b"<< /Length %d >>\nstream\n" % len(content) + content.encode() + b"\nendstream")
    objs[1] = b"<< /Type /Pages /Kids [%s] /Count %d >>" % (b" ".join(b"%d 0 R" % k for k in kids), len(kids))
    out, offsets = b"%PDF-1.4\n", []
    for i, o in enumerate(objs):
        offsets.append(len(out)); out += b"%d 0 obj\n" % (i + 1) + o + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1) + b"".join(b"%010d 00000 n \n" % o for o in offsets)
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, xref)
    open(path, "wb").write(out)


def label_art(x, y, scale, width=280, height=424):
    """Une étiquette : cadre, barres, bandeau noir."""
    c = "q %.3f 0 0 %.3f %.3f %.3f cm 0 g 3 w 2 2 %d %d re S " % (scale, scale, x, y, width, height)
    for i in range(28): c += "%d %d %d 110 re f " % (16 + i * 8, height // 2 - 40, 2 + i % 3)
    return c + "16 30 %d 36 re f Q" % (width - 40)


def printed_box(data):
    """Pour chaque étiquette de la sortie TSPL : (largeur, hauteur) du contenu imprimé, en mm."""
    boxes = []
    for label in parse(data):
        rb, rows, bm = label["row_bytes"], label["rows"], label["bitmap"]
        ys = [y for y in range(rows) if any(b != 0xff for b in bm[y * rb:(y + 1) * rb])]
        xs = [x for x in range(rb * 8) if any(not (bm[y * rb + x // 8] >> (7 - x % 8)) & 1 for y in ys[::2])]
        boxes.append(((xs[-1] - xs[0] + 1) / 11.81, (ys[-1] - ys[0] + 1) / 11.81) if ys else (0, 0))
    return boxes


def prefilter_checks():
    """Pages plus grandes que l'étiquette (préfiltre pdftolabel), à travers toute la chaîne CUPS."""
    prefilter = os.path.join(os.path.dirname(os.path.abspath(FILTER)), "pdftolabel")
    if not os.path.exists(prefilter) or not shutil.which("cupsfilter"):
        check("préfiltre pdftolabel présent", False, "(introuvable : %s)" % prefilter)
        return
    # CUPS refuse les chemins de filtre qui contiennent des espaces : copie dans un dossier temporaire.
    with tempfile.TemporaryDirectory() as tmp:
        for f in (FILTER, prefilter):
            shutil.copy(f, tmp)
        ppd = os.path.join(tmp, "test.ppd")
        subprocess.run([sys.executable, os.path.join(HERE, "..", "tools", "make_ppd.py"), os.path.join(tmp, os.path.basename(FILTER)), ppd], check=True)
        def pdf(name, pages):
            path = os.path.join(tmp, name); make_pdf(path, pages); return path
        def prefilter_run(path, options=""):
            return subprocess.run([os.path.join(tmp, "pdftolabel"), "1", "u", "t", "1", options, path], env=dict(os.environ, PPD=ppd), capture_output=True)
        def chain(path, *options):
            args = []
            for o in options: args += ["-o", o]
            r = subprocess.run(["cupsfilter", "-e", "-p", ppd, "-m", "printer/foo"] + args + [path], capture_output=True)
            assert r.returncode == 0, r.stderr.decode(errors="replace")
            return printed_box(r.stdout)

        label = pdf("label.pdf", [(288, 432, label_art(0, 0, 1.0), 0)])
        s = min(595 / 288, 842 / 432)
        preview = pdf("preview.pdf", [(595, 842, label_art((595 - 288 * s) / 2, (842 - 432 * s) / 2, s), 0)])
        carrier = pdf("carrier.pdf", [(595, 842, label_art(30, 382, 1.0), 0)])
        landscape = pdf("landscape.pdf", [(595, 842, label_art(40, 300, 1.0, 424, 280), 0)])
        blank = pdf("blank.pdf", [(595, 842, "", 0)])
        junk = os.path.join(tmp, "junk.pdf"); open(junk, "wb").write(b"pas un PDF" * 50)

        r = prefilter_run(label)
        check("préfiltre : page au format transmise telle quelle", r.returncode == 0 and r.stdout == open(label, "rb").read())
        r = prefilter_run(preview, "FitOversize=Crop")
        check("préfiltre : Rogner transmet tel quel", r.returncode == 0 and r.stdout == open(preview, "rb").read())
        r = prefilter_run(junk)
        check("préfiltre : document illisible transmis tel quel", r.returncode == 0 and r.stdout == open(junk, "rb").read())
        box = chain(preview, "media=iso_a4_210x297mm")
        check("A4 d'Aperçu : étiquette pleine taille", len(box) == 1 and box[0][0] > 95 and box[0][1] > 145, str(box))
        box = chain(preview, "media=iso_a4_210x297mm", "FitOversize=Crop")
        check("A4 d'Aperçu, Rogner : rogné comme avant", len(box) == 1 and box[0][0] < 95, str(box))
        box = chain(carrier)
        check("étiquette en haut d'un A4 : extraite", len(box) == 1 and box[0][0] > 92 and box[0][1] > 140, str(box))
        box = chain(landscape)
        check("étiquette paysage sur A4 : tournée", len(box) == 1 and box[0][1] > box[0][0] > 92, str(box))
        box = chain(blank)
        check("A4 vide : aucune étiquette", box == [], str(box))


failures = []
def check(name, condition, detail=""):
    print("%-58s %s" % (name, "ok" if condition else "ÉCHEC " + detail))
    if not condition: failures.append(name)


def main():
    rng = random.Random(468)
    with tempfile.TemporaryDirectory() as tmp:
        ppd = os.path.join(tmp, "test.ppd")
        if len(sys.argv) > 2: ppd = sys.argv[2]
        else: subprocess.run([sys.executable, os.path.join(HERE, "..", "tools", "make_ppd.py"), FILTER, ppd], check=True)

        # 1. Traitement d'image : seuil, diffusion, automatique.
        for width, height in ((160, 110), (97, 133), (9, 9), (1, 1), (300, 8)):
            images = {"mixte": mixed_image(width, height, rng) if width >= 160 else [rng.randrange(256) for _ in range(width * height)],
                      "texte": text_image(width, height)}
            for kind, px in images.items():
                size = "%dx%d %s" % (width, height, kind)
                plain, _ = run(ppd, [px], width, height)
                check("seuil " + size, plain[0]["bitmap"] == pack(threshold(px), width, height))
                diff, _ = run(ppd, [px], width, height, "Tramage=Diffusion")
                check("diffusion " + size, diff[0]["bitmap"] == pack(diffuse(px, width, height), width, height))
                mask = tone_mask(px, width, height)
                auto, _ = run(ppd, [px], width, height, "Tramage=Auto")
                check("automatique " + size, auto[0]["bitmap"] == pack(diffuse(px, width, height, mask), width, height),
                      "(%d points à tramer)" % sum(mask))
                if kind == "texte":
                    check("automatique = seuil sans zone grise " + size, not any(mask) and auto[0]["bitmap"] == plain[0]["bitmap"])
                elif width >= 160:
                    check("automatique : zones grises tramées " + size, any(mask) and auto[0]["bitmap"] != plain[0]["bitmap"])

        # 2. Rotation combinée au tramage automatique : mêmes points, déplacés.
        width, height = 160, 110; px = mixed_image(width, height, rng)
        ref = diffuse(px, width, height, tone_mask(px, width, height))
        turned, _ = run(ppd, [px], width, height, "Tramage=Auto Rotate=1")
        check("automatique + rotation 180", turned[0]["bitmap"] == pack(ref[::-1], width, height))

        # 3. Étiquettes vides.
        width, height = 120, 60; ink = text_image(width, height); blank = [255] * (width * height); faint = [201] * (width * height)
        labels, log = run(ppd, [ink, blank, faint, ink], width, height)
        check("pages vides ignorées par défaut", len(labels) == 2 and log.count("PAGE:") == 2)
        labels, log = run(ppd, [ink, blank, faint, ink], width, height, "SkipBlankLabels=0")
        check("pages vides imprimées sur demande", len(labels) == 4 and log.count("PAGE:") == 4)
        labels, log = run(ppd, [blank], width, height)
        check("document entièrement vide : rien d'envoyé", labels == [])

        # 4. Économie de papier continu.
        width, height = 120, 600; px = [255] * (width * height)
        for y in range(100, 131):
            for x in range(20, 60): px[y * width + x] = 0
        full, _ = run(ppd, [px], width, height, "zeMediaTracking=Continuous")
        cut, _ = run(ppd, [px], width, height, "zeMediaTracking=Continuous SavePaper=1")
        check("papier continu : page entière par défaut", full[0]["rows"] == 600 and full[0]["commands"][0] == "SIZE 10 mm,50 mm")
        check("papier continu : fin vide coupée", cut[0]["rows"] == 131 + 36 and cut[0]["commands"][0] == "SIZE 10 mm,14 mm"
              and cut[0]["bitmap"] == full[0]["bitmap"][:cut[0]["row_bytes"] * cut[0]["rows"]], str(cut[0]["commands"][0]))
        gap, _ = run(ppd, [px], width, height, "SavePaper=1")
        check("étiquettes à espace : jamais coupées", gap[0]["rows"] == 600)
        tiny = [255] * (width * height); tiny[5 * width + 5] = 0
        cut, _ = run(ppd, [tiny], width, height, "zeMediaTracking=Continuous SavePaper=1")
        check("papier continu : au moins 10 mm", cut[0]["rows"] == 120)
        low = [255] * (width * height); low[(height - 1) * width] = 0
        cut, _ = run(ppd, [low], width, height, "zeMediaTracking=Continuous SavePaper=1")
        check("papier continu : page pleine inchangée", cut[0]["rows"] == 600)

        # 5. Copies répétées par l'imprimante.
        width, height = 120, 60; a = text_image(width, height); b = list(a); b[0] = 255
        labels, log = run(ppd, [a, a, a, b, a], width, height)
        check("copies : une étiquette par page par défaut", [l["copies"] for l in labels] == [1] * 5)
        merged, log = run(ppd, [a, a, a, b, a], width, height, "PrinterCopies=1")
        check("copies : étiquettes identiques regroupées", [l["copies"] for l in merged] == [3, 1, 1] and log.count("PAGE:") == 5
              and [l["bitmap"] for l in merged] == [labels[0]["bitmap"], labels[3]["bitmap"], labels[4]["bitmap"]])
        merged, log = run(ppd, [a, [255] * (width * height), a], width, height, "PrinterCopies=1")
        check("copies : une page vide ignorée ne sépare pas", [l["copies"] for l in merged] == [2])
        merged, log = run(ppd, [a, [255] * (width * height), a], width, height, "PrinterCopies=1 SkipBlankLabels=0")
        check("copies : une page vide imprimée sépare", [l["copies"] for l in merged] == [1, 1, 1])

    prefilter_checks()

    print("\n%s" % ("Tout est conforme." if not failures else "%d échec(s) : %s" % (len(failures), ", ".join(failures))))
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
