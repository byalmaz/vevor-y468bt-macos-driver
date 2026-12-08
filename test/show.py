import re, sys
def show(path):
    d = open(path, "rb").read()
    out = []; pos = 0
    while pos < len(d):
        if d[pos] == 0:
            n = pos
            while n < len(d) and d[n] == 0: n += 1
            out.append(f"<{n-pos} x 00>"); pos = n; continue
        if d.startswith(b"BITMAP", pos):
            k = pos
            for _ in range(5): k = d.find(b",", k) + 1
            f = d[pos:k].decode().split(",")
            wb, h = int(f[2]), int(f[3])
            out.append(d[pos:k].decode() + f"<{wb*h} octets>"); pos = k + wb*h; continue
        e = d.find(b"\n", pos)
        if e < 0: e = len(d) - 1
        out.append(repr(d[pos:e+1].decode("latin-1"))[1:-1]); pos = e + 1
    return " | ".join(out)
for p in sys.argv[1:]:
    print(f"{p:>14}: {show(p)}")
