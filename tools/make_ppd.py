#!/usr/bin/env python3
"""Génère le PPD du pilote natif VEVOR Y468BT.

usage : make_ppd.py <chemin du filtre> <fichier PPD de sortie>

Le préfiltre pdftolabel doit se trouver dans le même dossier que le filtre.

Le texte de base est en anglais ; les autres langues sont ajoutées par les mots-clés
de traduction de CUPS (*xx.Translation ...), que macOS choisit selon la langue de l'utilisateur.
"""
import os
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

# CUPS limite chaque libellé à 80 octets en UTF-8, et les titres de groupe (clés grp_*) à 39 :
# au-delà, il coupe le texte au milieu d'un caractère.
MAX_TEXT = 80
MAX_GROUP_TEXT = 39

# Libellés : clé -> texte, par langue. "en" est le texte de base du PPD.
TEXT = {
    "en": {
        "size": "Label size", "res": "Resolution", "grp_printer": "Printer settings",
        "media": "Media type", "media_gap": "Labels with gap", "media_bline": "Labels with black mark",
        "media_cont": "Continuous paper", "gap_h": "Gap or mark height", "gap_o": "Gap or mark offset",
        "dark": "Darkness", "printer_default": "Printer setting", "speed": "Print speed",
        "gray": "Grayscale images", "gray_thr": "Sharp black and white", "gray_dither": "Dithering (photos, logos)",
        "grp_layout": "Layout", "h_off": "Horizontal offset", "v_off": "Vertical offset", "rot": "Rotation",
        "dotted": "Dotted line between labels", "no": "No", "yes": "Yes",
        "custom": "Custom size", "rot_none": "None", "rot_180": "180 degrees", "rot_cw": "90 degrees clockwise", "rot_ccw": "90 degrees counterclockwise",
        "gray_auto": "Automatic (sharp text, dithered images)",
        "copies": "Printer repeats identical labels", "grp_eco": "Paper saving",
        "skip_blank": "Skip blank labels", "save_paper": "Trim blank end (continuous paper)",
        "oversize": "Pages larger than the label", "oversize_fit": "Fit to the label", "oversize_crop": "Crop",
    },
    "zh_CN": {
        "size": "标签尺寸", "res": "分辨率", "grp_printer": "打印机设置",
        "media": "介质类型", "media_gap": "间隙标签", "media_bline": "黑标标签",
        "media_cont": "连续纸", "gap_h": "间隙或黑标高度", "gap_o": "间隙或黑标偏移",
        "dark": "打印浓度", "printer_default": "使用打印机设置", "speed": "打印速度",
        "gray": "灰度图像", "gray_thr": "清晰黑白", "gray_dither": "抖动（照片、徽标）",
        "grp_layout": "布局", "h_off": "水平偏移", "v_off": "垂直偏移", "rot": "旋转",
        "dotted": "标签间虚线", "no": "否", "yes": "是",
        "custom": "自定义尺寸", "rot_none": "无", "rot_180": "180°", "rot_cw": "顺时针 90°", "rot_ccw": "逆时针 90°",
        "gray_auto": "自动（文字清晰，图像抖动）",
        "copies": "由打印机重复相同标签", "grp_eco": "节省纸张",
        "skip_blank": "跳过空白标签", "save_paper": "裁掉末尾空白（连续纸）",
        "oversize": "大于标签的页面", "oversize_fit": "缩放以适合标签", "oversize_crop": "裁剪",
    },
    "hi": {
        "size": "लेबल का आकार", "res": "रिज़ॉल्यूशन", "grp_printer": "प्रिंटर",
        "media": "मीडिया का प्रकार", "media_gap": "गैप वाले लेबल", "media_bline": "काले निशान वाले लेबल",
        "media_cont": "निरंतर कागज़", "gap_h": "गैप या निशान की ऊँचाई", "gap_o": "गैप या निशान का ऑफ़सेट",
        "dark": "गहरापन", "printer_default": "प्रिंटर की सेटिंग", "speed": "प्रिंट गति",
        "gray": "ग्रेस्केल छवियाँ", "gray_thr": "स्पष्ट काला-सफ़ेद", "gray_dither": "डिथरिंग (फ़ोटो, लोगो)",
        "grp_layout": "लेआउट", "h_off": "क्षैतिज ऑफ़सेट", "v_off": "ऊर्ध्वाधर ऑफ़सेट", "rot": "घुमाव",
        "dotted": "लेबलों के बीच बिंदीदार रेखा", "no": "नहीं", "yes": "हाँ",
        "custom": "कस्टम आकार", "rot_none": "कोई नहीं", "rot_180": "180°", "rot_cw": "90° दक्षिणावर्त", "rot_ccw": "90° वामावर्त",
        "gray_auto": "ऑटो (स्पष्ट पाठ, डिथर छवियाँ)",
        "copies": "समान लेबल प्रिंटर दोहराए", "grp_eco": "कागज़ की बचत",
        "skip_blank": "खाली लेबल छोड़ें", "save_paper": "खाली अंत हटाएँ (निरंतर कागज़)",
        "oversize": "लेबल से बड़े पेज", "oversize_fit": "लेबल में फ़िट करें", "oversize_crop": "काटें",
    },
    "es": {
        "size": "Tamaño de etiqueta", "res": "Resolución", "grp_printer": "Ajustes de la impresora",
        "media": "Tipo de soporte", "media_gap": "Etiquetas con separación", "media_bline": "Etiquetas con marca negra",
        "media_cont": "Papel continuo", "gap_h": "Altura de la separación o marca",
        "gap_o": "Desplazamiento de la separación o marca",
        "dark": "Oscuridad", "printer_default": "Ajuste de la impresora", "speed": "Velocidad de impresión",
        "gray": "Imágenes en escala de grises", "gray_thr": "Blanco y negro nítido", "gray_dither": "Tramado (fotos, logotipos)",
        "grp_layout": "Diseño", "h_off": "Desplazamiento horizontal", "v_off": "Desplazamiento vertical", "rot": "Rotación",
        "dotted": "Línea de puntos entre etiquetas", "no": "No", "yes": "Sí",
        "custom": "Tamaño personalizado", "rot_none": "Ninguna", "rot_180": "180°", "rot_cw": "90° en sentido horario", "rot_ccw": "90° en sentido antihorario",
        "gray_auto": "Automático (texto nítido, imágenes tramadas)",
        "copies": "La impresora repite las etiquetas idénticas", "grp_eco": "Ahorro de papel",
        "skip_blank": "Omitir etiquetas en blanco", "save_paper": "Recortar el final en blanco (papel continuo)",
        "oversize": "Páginas más grandes que la etiqueta", "oversize_fit": "Ajustar a la etiqueta", "oversize_crop": "Recortar",
    },
    "fr": {
        "size": "Format d'étiquette", "res": "Résolution", "grp_printer": "Réglages de l'imprimante",
        "media": "Type de support", "media_gap": "Étiquettes séparées par un espace",
        "media_bline": "Étiquettes à marque noire", "media_cont": "Papier continu",
        "gap_h": "Hauteur de l'espace ou de la marque", "gap_o": "Décalage de l'espace ou de la marque",
        "dark": "Noirceur", "printer_default": "Réglage de l'imprimante", "speed": "Vitesse d'impression",
        "gray": "Images en niveaux de gris", "gray_thr": "Noir et blanc net", "gray_dither": "Tramage (photos, logos)",
        "grp_layout": "Mise en page", "h_off": "Décalage horizontal", "v_off": "Décalage vertical", "rot": "Rotation",
        "dotted": "Ligne pointillée entre les étiquettes", "no": "Non", "yes": "Oui",
        "custom": "Format personnalisé", "rot_none": "Aucune", "rot_180": "180°", "rot_cw": "90° sens horaire", "rot_ccw": "90° sens antihoraire",
        "gray_auto": "Automatique (texte net, images tramées)",
        "copies": "Copies répétées par l'imprimante", "grp_eco": "Économie de papier",
        "skip_blank": "Ne pas imprimer les étiquettes vides", "save_paper": "Couper la fin vide (papier continu)",
        "oversize": "Pages plus grandes que l'étiquette", "oversize_fit": "Ajuster à l'étiquette", "oversize_crop": "Rogner",
    },
    "ar": {
        "size": "حجم الملصق", "res": "الدقة", "grp_printer": "إعدادات الطابعة",
        "media": "نوع الوسائط", "media_gap": "ملصقات بفاصل", "media_bline": "ملصقات بعلامة سوداء",
        "media_cont": "ورق متصل", "gap_h": "ارتفاع الفاصل أو العلامة", "gap_o": "إزاحة الفاصل أو العلامة",
        "dark": "درجة القتامة", "printer_default": "إعداد الطابعة", "speed": "سرعة الطباعة",
        "gray": "الصور بتدرج الرمادي", "gray_thr": "أبيض وأسود واضح", "gray_dither": "تنقيط (صور، شعارات)",
        "grp_layout": "التخطيط", "h_off": "الإزاحة الأفقية", "v_off": "الإزاحة الرأسية", "rot": "التدوير",
        "dotted": "خط منقط بين الملصقات", "no": "لا", "yes": "نعم",
        "custom": "حجم مخصص", "rot_none": "بدون", "rot_180": "180°", "rot_cw": "90° مع عقارب الساعة", "rot_ccw": "90° عكس عقارب الساعة",
        "gray_auto": "تلقائي (نص واضح، صور منقطة)",
        "copies": "الطابعة تكرر الملصقات المتطابقة", "grp_eco": "توفير الورق",
        "skip_blank": "تخطي الملصقات الفارغة", "save_paper": "قص النهاية الفارغة (ورق متصل)",
        "oversize": "صفحات أكبر من الملصق", "oversize_fit": "ملاءمة مع الملصق", "oversize_crop": "قص",
    },
    "bn": {
        "size": "লেবেলের আকার", "res": "রেজোলিউশন", "grp_printer": "প্রিন্টার",
        "media": "মিডিয়ার ধরন", "media_gap": "ফাঁকযুক্ত লেবেল", "media_bline": "কালো চিহ্নযুক্ত লেবেল",
        "media_cont": "অবিচ্ছিন্ন কাগজ", "gap_h": "ফাঁক বা চিহ্নের উচ্চতা", "gap_o": "ফাঁক বা চিহ্নের অফসেট",
        "dark": "গাঢ়ত্ব", "printer_default": "প্রিন্টারের সেটিং", "speed": "প্রিন্টের গতি",
        "gray": "গ্রেস্কেল ছবি", "gray_thr": "স্পষ্ট সাদা-কালো", "gray_dither": "ডিদারিং (ছবি, লোগো)",
        "grp_layout": "লেআউট", "h_off": "অনুভূমিক অফসেট", "v_off": "উল্লম্ব অফসেট", "rot": "ঘূর্ণন",
        "dotted": "লেবেলের মাঝে ডটেড লাইন", "no": "না", "yes": "হ্যাঁ",
        "custom": "কাস্টম আকার", "rot_none": "নেই", "rot_180": "180°", "rot_cw": "90° ঘড়ির কাঁটার দিকে", "rot_ccw": "90° ঘড়ির কাঁটার বিপরীতে",
        "gray_auto": "অটো (স্পষ্ট লেখা, ডিদার ছবি)",
        "copies": "প্রিন্টারে কপি পুনরাবৃত্তি", "grp_eco": "কাগজ সাশ্রয়",
        "skip_blank": "ফাঁকা লেবেল বাদ দিন", "save_paper": "ফাঁকা শেষ অংশ ছাঁটুন (রোল কাগজ)",
        "oversize": "লেবেলের চেয়ে বড় পৃষ্ঠা", "oversize_fit": "লেবেলে মানিয়ে নিন", "oversize_crop": "কেটে ফেলুন",
    },
    "pt": {
        "size": "Tamanho da etiqueta", "res": "Resolução", "grp_printer": "Ajustes da impressora",
        "media": "Tipo de mídia", "media_gap": "Etiquetas com espaço", "media_bline": "Etiquetas com marca preta",
        "media_cont": "Papel contínuo", "gap_h": "Altura do espaço ou da marca", "gap_o": "Deslocamento do espaço ou da marca",
        "dark": "Tonalidade", "printer_default": "Ajuste da impressora", "speed": "Velocidade de impressão",
        "gray": "Imagens em tons de cinza", "gray_thr": "Preto e branco nítido", "gray_dither": "Pontilhamento (fotos, logotipos)",
        "grp_layout": "Layout", "h_off": "Deslocamento horizontal", "v_off": "Deslocamento vertical", "rot": "Rotação",
        "dotted": "Linha pontilhada entre etiquetas", "no": "Não", "yes": "Sim",
        "custom": "Tamanho personalizado", "rot_none": "Nenhuma", "rot_180": "180°", "rot_cw": "90° no sentido horário", "rot_ccw": "90° no sentido anti-horário",
        "gray_auto": "Automático (texto nítido, imagens pontilhadas)",
        "copies": "A impressora repete etiquetas idênticas", "grp_eco": "Economia de papel",
        "skip_blank": "Ignorar etiquetas em branco", "save_paper": "Cortar o final em branco (papel contínuo)",
        "oversize": "Páginas maiores que a etiqueta", "oversize_fit": "Ajustar à etiqueta", "oversize_crop": "Cortar",
    },
    "ru": {
        "size": "Размер этикетки", "res": "Разрешение", "grp_printer": "Настройки принтера",
        "media": "Тип носителя", "media_gap": "Этикетки с зазором", "media_bline": "Этикетки с чёрной меткой",
        "media_cont": "Непрерывная лента", "gap_h": "Высота зазора или метки", "gap_o": "Смещение зазора или метки",
        "dark": "Плотность печати", "printer_default": "Настройка принтера", "speed": "Скорость печати",
        "gray": "Оттенки серого", "gray_thr": "Чёткое чёрно-белое", "gray_dither": "Растрирование (фото, логотипы)",
        "grp_layout": "Макет", "h_off": "Смещение по горизонтали", "v_off": "Смещение по вертикали", "rot": "Поворот",
        "dotted": "Пунктир между этикетками", "no": "Нет", "yes": "Да",
        "custom": "Произвольный размер", "rot_none": "Нет", "rot_180": "180°", "rot_cw": "90° по часовой стрелке", "rot_ccw": "90° против часовой стрелки",
        "gray_auto": "Авто (чёткий текст, растр для изображений)",
        "copies": "Принтер повторяет одинаковые этикетки", "grp_eco": "Экономия бумаги",
        "skip_blank": "Пропускать пустые этикетки", "save_paper": "Обрезать пустой конец (непрерывная лента)",
        "oversize": "Страницы больше этикетки", "oversize_fit": "Вписать в этикетку", "oversize_crop": "Обрезать",
    },
    "ur": {
        "size": "لیبل کا سائز", "res": "ریزولوشن", "grp_printer": "پرنٹر کی ترتیبات",
        "media": "میڈیا کی قسم", "media_gap": "وقفے والے لیبل", "media_bline": "سیاہ نشان والے لیبل",
        "media_cont": "مسلسل کاغذ", "gap_h": "وقفے یا نشان کی اونچائی", "gap_o": "وقفے یا نشان کا آفسیٹ",
        "dark": "گہرا پن", "printer_default": "پرنٹر کی ترتیب", "speed": "پرنٹ کی رفتار",
        "gray": "گرے اسکیل تصاویر", "gray_thr": "واضح سیاہ و سفید", "gray_dither": "ڈیدرنگ (تصاویر، لوگو)",
        "grp_layout": "لے آؤٹ", "h_off": "افقی آفسیٹ", "v_off": "عمودی آفسیٹ", "rot": "گردش",
        "dotted": "لیبلوں کے درمیان نقطہ دار لکیر", "no": "نہیں", "yes": "ہاں",
        "custom": "حسب ضرورت سائز", "rot_none": "کوئی نہیں", "rot_180": "180°", "rot_cw": "90° گھڑی کی سمت", "rot_ccw": "90° گھڑی کی مخالف سمت",
        "gray_auto": "خودکار (واضح متن، ڈیدر تصاویر)",
        "copies": "یکساں لیبل پرنٹر خود دہرائے", "grp_eco": "کاغذ کی بچت",
        "skip_blank": "خالی لیبل چھوڑ دیں", "save_paper": "خالی آخری حصہ کاٹیں (مسلسل کاغذ)",
        "oversize": "لیبل سے بڑے صفحات", "oversize_fit": "لیبل میں فٹ کریں", "oversize_crop": "کاٹ دیں",
    },
}
LANGUAGES = [lang for lang in TEXT if lang != "en"]


def tr(key):
    """Libellé traduit : dépend de la langue."""
    return lambda lang: TEXT[lang][key]


def same(text):
    """Libellé identique dans toutes les langues (nombres et unités)."""
    return lambda lang: text


def check_texts():
    for lang, table in TEXT.items():
        diff = set(TEXT["en"]) ^ set(table)
        if diff:
            sys.exit("Clés de traduction différentes de l'anglais (%s) : %s" % (lang, ", ".join(sorted(diff))))
        for key, text in table.items():
            limit = MAX_GROUP_TEXT if key.startswith("grp_") else MAX_TEXT
            if len(text.encode("utf-8")) > limit or ":" in text or "\n" in text:
                sys.exit("Libellé invalide ou trop long (%s, %s) : %s" % (lang, key, text))
    if not all(text.isascii() for text in TEXT["en"].values()):
        sys.exit("Le texte de base (anglais) doit rester en ASCII.")


def size_label(name, width, height):
    mm = "%d x %d mm" % (round(width * 25.4 / 72), round(height * 25.4 / 72))
    if name.startswith("w283"):
        return mm
    w, h = (int(v) for v in name[1:].split("h"))
    inches = "%s x %s" % (("%.2f" % (w / 72)).rstrip("0").rstrip("."), ("%.2f" % (h / 72)).rstrip("0").rstrip("."))
    return "%s in (%s)" % (inches, mm)


def option(out, labels, keyword, title, default, choices, order=20, code='"%%"'):
    """Ajoute une option à choix unique.

    title et les libellés des choix sont des fonctions de la langue ; labels retient ce qu'il faudra traduire.
    """
    out += ["*OpenUI *%s/%s: PickOne" % (keyword, title("en")), "*OrderDependency: %d AnySetup *%s" % (order, keyword),
            "*Default%s: %s" % (keyword, default)]
    out += ["*%s %s/%s: %s" % (keyword, value, label("en"), code(value) if callable(code) else code)
            for value, label in choices]
    out.append("*CloseUI: *%s" % keyword)
    labels.append((keyword, title, choices))


def translations(lang, labels):
    """CUPS attend, pour chaque langue, le titre de chaque option et le libellé de chacun de ses choix."""
    lines = []
    for keyword, title, choices in labels:
        lines.append('*%s.Translation %s/%s: ""' % (lang, keyword, title(lang)))
        lines += ['*%s.%s %s/%s: ""' % (lang, keyword, value, label(lang)) for value, label in choices]
    lines.append('*%s.CustomPageSize True/%s: ""' % (lang, TEXT[lang]["custom"]))
    return lines


def build(filter_path):
    check_texts()
    en = TEXT["en"]
    labels = []

    out = [
        '*PPD-Adobe: "4.3"',
        '*FormatVersion: "4.3"',
        '*FileVersion: "1.3"',
        "*LanguageVersion: English",
        "*LanguageEncoding: ISOLatin1",
        '*PCFileName: "VEVY468N.PPD"',
        '*Manufacturer: "VEVOR"',
        '*Product: "(VEVOR Y468BT)"',
        '*ModelName: "VEVOR Y468BT native"',
        '*ShortNickName: "VEVOR Y468BT native"',
        '*NickName: "VEVOR Y468BT - native driver (300 dpi)"',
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
        '*cupsPreFilter: "application/pdf 0 %s"' % os.path.join(os.path.dirname(filter_path), "pdftolabel"),
        '*cupsLanguages: "%s"' % " ".join(LANGUAGES),
        "",
    ]

    dims = {n: (w, h) for n, w, h in SIZES}
    size_choices = [(n, same(size_label(n, w, h))) for n, w, h in SIZES]
    for keyword in ("PageSize", "PageRegion"):
        option(out, labels, keyword, tr("size"), DEFAULT_SIZE, size_choices, order=10,
               code=lambda n: '"<</PageSize[%d %d]/ImagingBBox null>>setpagedevice"' % dims[n])
        out.append("")

    out.append("*DefaultImageableArea: %s" % DEFAULT_SIZE)
    out += ['*ImageableArea %s/%s: "0 0 %d %d"' % (n, size_label(n, w, h), w, h) for n, w, h in SIZES]
    out += ["", "*DefaultPaperDimension: %s" % DEFAULT_SIZE]
    out += ['*PaperDimension %s/%s: "%d %d"' % (n, size_label(n, w, h), w, h) for n, w, h in SIZES]
    out += [
        "",
        '*MaxMediaWidth: "294"',
        '*MaxMediaHeight: "5670"',
        "*HWMargins: 0 0 0 0",
        '*CustomPageSize True/%s: "pop pop pop <</PageSize[5 -2 roll]/ImagingBBox null>>setpagedevice"' % en["custom"],
        "*ParamCustomPageSize Width: 1 points 36 294",
        "*ParamCustomPageSize Height: 2 points 36 5670",
        "*ParamCustomPageSize WidthOffset: 3 points 0 0",
        "*ParamCustomPageSize HeightOffset: 4 points 0 0",
        "*ParamCustomPageSize Orientation: 5 int 0 0",
        "",
    ]

    option(out, labels, "Resolution", tr("res"), "300dpi", [("300dpi", same("300 dpi"))], order=10,
           code='"<</HWResolution[300 300]/cupsBitsPerColor 8/cupsRowCount 8/cupsRowFeed 0/cupsRowStep 0/cupsColorSpace 0>>setpagedevice"')

    mm = lambda values: [(str(v), same("%d mm" % v)) for v in values]
    printer_default = ("Default", tr("printer_default"))
    yes_no = [("0", tr("no")), ("1", tr("yes"))]
    speeds = ["1.5", "2", "2.5", "3", "3.5", "4", "4.5", "5", "5.5", "6", "6.5", "7", "7.5", "8"]

    out += ["", "*OpenGroup: PrinterSettings/%s" % en["grp_printer"]]
    labels.append(("PrinterSettings", tr("grp_printer"), []))
    option(out, labels, "zeMediaTracking", tr("media"), "Gap",
           [("Gap", tr("media_gap")), ("BLine", tr("media_bline")), ("Continuous", tr("media_cont"))], code='""')
    option(out, labels, "GapOrMarkHeight", tr("gap_h"), "3", mm(range(11)), order=160)
    option(out, labels, "GapOrMarkOffset", tr("gap_o"), "0", mm(range(11)), order=160)
    option(out, labels, "Darkness", tr("dark"), "8", [printer_default] + [(str(v), same(str(v))) for v in range(16)])
    option(out, labels, "zePrintRate", tr("speed"), "3.5",
           [printer_default] + [(s, same("%s in/s (%d mm/s)" % (s, round(float(s) * 25.4)))) for s in speeds], code='""')
    option(out, labels, "Tramage", tr("gray"), "Seuil",
           [("Seuil", tr("gray_thr")), ("Diffusion", tr("gray_dither")), ("Auto", tr("gray_auto"))])
    option(out, labels, "PrinterCopies", tr("copies"), "0", yes_no)
    out += ["*CloseGroup: PrinterSettings", "", "*OpenGroup: PageSet/%s" % en["grp_layout"]]
    labels.append(("PageSet", tr("grp_layout"), []))
    option(out, labels, "AdjustHoriaontal", tr("h_off"), "0", mm(range(-20, 21)), order=130)
    option(out, labels, "AdjustVertical", tr("v_off"), "0", mm(range(-20, 21)), order=130)
    option(out, labels, "Rotate", tr("rot"), "0",
           [("0", tr("rot_none")), ("1", tr("rot_180")), ("2", tr("rot_cw")), ("3", tr("rot_ccw"))], order=160)
    option(out, labels, "AutoDotted", tr("dotted"), "0", yes_no, order=160)
    option(out, labels, "FitOversize", tr("oversize"), "Fit", [("Fit", tr("oversize_fit")), ("Crop", tr("oversize_crop"))])
    out += ["*CloseGroup: PageSet", "", "*OpenGroup: PaperSaving/%s" % en["grp_eco"]]
    labels.append(("PaperSaving", tr("grp_eco"), []))
    option(out, labels, "SkipBlankLabels", tr("skip_blank"), "1", yes_no)
    option(out, labels, "SavePaper", tr("save_paper"), "0", yes_no)
    out += ["*CloseGroup: PaperSaving", "", "*DefaultFont: Courier", '*Font Courier: Standard "(1.05)" Standard ROM', ""]

    for lang in LANGUAGES:
        out += translations(lang, labels) + [""]

    return "\n".join(out)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    with open(sys.argv[2], "w", encoding="utf-8", newline="\n") as f:
        f.write(build(sys.argv[1]))
