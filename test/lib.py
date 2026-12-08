import struct
HDR = 1796
def read_ras(path):
    d = open(path, "rb").read()
    assert d[:4] in (b"3SaR", b"2SaR"), d[:4]
    pages = []; pos = 4
    while pos + HDR <= len(d):
        h = d[pos:pos+HDR]; pos += HDR
        g = lambda off: struct.unpack("<I", h[off:off+4])[0]
        W, H, bpl = g(372), g(376), g(392)
        info = dict(W=W, H=H, bpl=bpl, bpp=g(388), cs=g(400), copies=g(340), orient=g(344),
                    res=(g(276), g(280)), pagesize=(g(352), g(356)), comp=g(404),
                    name=h[1732:1796].split(b"\0")[0].decode())
        pages.append((info, d[pos:pos+bpl*H])); pos += bpl*H
    return pages
def read_bitmap(path, n=0):
    d = open(path, "rb").read(); pos = 0
    for _ in range(n+1):
        i = d.find(b"BITMAP", pos); k = i
        for _ in range(5): k = d.find(b",", k) + 1
        f = d[i:k].decode().split(","); wb, h = int(f[2]), int(f[3]); pos = k + wb*h
    return wb, h, d[k:k+wb*h]

def synth(path, W, H, copies=1, res=300, pattern=None, base="def.ras", npages=1):
    """Fabrique un raster CUPS 8 bits gris de taille arbitraire à partir de l'en-tête d'un raster existant."""
    d = open(base, "rb").read(); h = bytearray(d[4:4+HDR])
    def put(off, v): h[off:off+4] = struct.pack("<I", v)
    put(372, W); put(376, H); put(392, W); put(340, copies); put(276, res); put(280, res)
    pw, ph = round(W*72/res), round(H*72/res); put(352, pw); put(356, ph)
    h[428:436] = struct.pack("<ff", W*72/res, H*72/res)
    body = bytearray()
    for y in range(H):
        body += bytes((pattern(x, y) if pattern else (0 if (x*7 + y*13) % 31 < 9 else 255)) for x in range(W))
    open(path, "wb").write(d[:4] + (bytes(h) + bytes(body))*npages)
