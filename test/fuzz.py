# Test différentiel aléatoire : pilote d'origine vs nouveau pilote, sur des rasters et options tirés au hasard.
import os, random, struct, subprocess, sys
sys.path.insert(0, "."); from lib import HDR
random.seed(int(sys.argv[2]) if len(sys.argv) > 2 else 468); N = int(sys.argv[1]) if len(sys.argv) > 1 else 150
PPDF = "/etc/cups/ppd/VEVOR_Y468BT.ppd"; ORIG = "/Library/Printers/VevorPrinter300/Filter/rastertolabel"; NEW = "../build/rastertovevor"
base = open("def.ras", "rb").read(); sync, hdr0 = base[:4], base[4:4+HDR]
OPTS = {
 "Darkness": ["Default"] + [str(i) for i in range(16)],
 "zePrintRate": ["Default", "1", "1.5", "2", "2.5", "3", "3.5", "4", "4.5", "5", "5.5", "6", "6.5", "7", "7.5", "8"],
 "zeMediaTracking": ["Continuous", "Gap", "BLine"],
 "GapOrMarkHeight": [str(i) for i in range(11)], "GapOrMarkOffset": [str(i) for i in range(11)],
 "MediaMethod": ["Normal", "Direct"], "AutoDotted": ["0", "1"], "Rotate": ["0", "1", "2", "3"],
 "AdjustHoriaontal": [str(i) for i in range(-20, 21)], "AdjustVertical": [str(i) for i in range(-20, 21)],
}
def page(W, H):
    h = bytearray(hdr0)
    for off, v in ((372, W), (376, H), (392, W), (340, random.choice([1, 1, 2])), (352, round(W*72/300)), (356, round(H*72/300))):
        h[off:off+4] = struct.pack("<I", v)
    mode = random.randrange(4)
    if mode == 0:   body = os.urandom(W*H)                                              # bruit
    elif mode == 1: body = bytes(random.choice((198, 199, 200, 201, 202, 0, 255)) for _ in range(W*H))  # autour du seuil
    elif mode == 2: body = bytes(((x*255)//max(W-1, 1)) for x in range(W)) * H           # dégradé
    else:           body = bytes(0 if ((x//5 + y//3) & 1) else 255 for y in range(H) for x in range(W))  # damier
    return bytes(h) + body
os.makedirs("fuzz", exist_ok=True)
bad = 0
for i in range(N):
    W = random.choice([1, 7, 8, 9, 15, 16, 17, 23, 24, 25, 100, 367, 592, 636, 1179, 1200, random.randint(1, 1225)])
    H = random.choice([1, 2, 11, 12, 13, 24, 96, random.randint(1, 400)])
    npages = random.choice([1, 1, 1, 2, 3])
    opts = " ".join(f"{k}={random.choice(v)}" for k, v in OPTS.items() if random.random() < 0.6)
    path = f"fuzz/f{i}.ras"
    open(path, "wb").write(sync + b"".join(page(W, H) for _ in range(npages)))
    env = dict(os.environ, PPD=PPDF, DEVICE_URI="usb://VEVOR/Y468BT?serial=0000000", PRINTER="VEVOR_Y468BT")
    a = subprocess.run([ORIG, "1", "u", "t", "1", opts, path], env=env, capture_output=True)
    b = subprocess.run([NEW, "1", "u", "t", "1", opts + " SkipBlankLabels=0", path], env=env, capture_output=True)   # le pilote d'origine imprime les pages vides
    if a.returncode != b.returncode or a.stdout != b.stdout:
        bad += 1; print(f"DIFF #{i}: {W}x{H} pages={npages} opts=[{opts}] codes={a.returncode}/{b.returncode} tailles={len(a.stdout)}/{len(b.stdout)}")
    else:
        os.remove(path)
print(f"{N} cas aléatoires : {N-bad} identiques, {bad} différents")
