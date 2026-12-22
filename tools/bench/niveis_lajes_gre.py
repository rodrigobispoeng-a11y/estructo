"""GR.7: para cada GRE####.DWG do TQS com o FOR####M.GRE ao lado, os níveis das barras de laje e o que as barras de
cada nível têm em comum no .GRE (seção, h, terceira coordenada do rótulo). Só leitura.
niveis_lajes_gre.py <raiz do repositório Estructo> <GRE.DWG> [...]"""
import collections, math, os, struct, sys
sys.path.insert(0, sys.argv[1])
from estructo.tqs import dwg_r10 as r

def gre(p):
    L = open(p, encoding="latin1").read().split("\n")
    i = next(k for k, l in enumerate(L) if l.startswith("NOS")); n = int(L[i].split()[1]); nos = {}
    for l in L[i + 1:i + 1 + n]:
        a = l.split(); nos[int(a[0])] = (float(a[1]), float(a[2]))
    i = next(k for k, l in enumerate(L) if l.startswith("SECOES")); n = int(L[i].split()[1]); sec = {}
    for l in L[i + 1:i + 1 + n]:
        a = l.split(); sec[int(a[0])] = (float(a[5]), float(a[6]), a[8] if len(a) > 8 else "")
    i = next(k for k, l in enumerate(L) if l.startswith("BARRAS")); n = int(L[i].split()[1]); bar = []
    for l in L[i + 1:i + 1 + n]:
        a = l.split()
        try: z = float(a[12])
        except (IndexError, ValueError): z = None
        bar.append((int(a[1]), int(a[2]), int(a[4]), z))
    return nos, sec, bar

for dwg in sys.argv[2:]:
    pasta, nome = os.path.split(dwg)
    g = os.path.join(pasta, "FOR" + nome[3:7] + "M.GRE")
    nos, sec, bar = gre(g)
    d = r.conteudo(dwg); t = r.tabela_niveis(d)
    linhas = []
    for e in r.entidades_r10(d):
        if e.tipo != 1: continue
        n = t.get(e.nivel, (e.nivel, 0))[0]
        if n in (1, 2, 4, 5, 6, 11, 12, 207, 234, 236): continue
        x1, y1, x2, y2 = struct.unpack_from("<4d", e.registro, 8)
        linhas.append((n, x1, y1, x2, y2, min(x1, x2) - 1e-4, max(x1, x2) + 1e-4, min(y1, y2) - 1e-4, max(y1, y2) + 1e-4))
    res = collections.defaultdict(collections.Counter)
    for a, b, s, z in bar:
        m = ((nos[a][0] + nos[b][0]) / 2, (nos[a][1] + nos[b][1]) / 2)
        for n, x1, y1, x2, y2, xa, xb, ya, yb in linhas:
            if not (xa <= m[0] <= xb and ya <= m[1] <= yb): continue
            dx, dy = x2 - x1, y2 - y1; L2 = dx * dx + dy * dy or 1e-12
            u = ((m[0] - x1) * dx + (m[1] - y1) * dy) / L2
            if math.hypot(x1 + u * dx - m[0], y1 + u * dy - m[1]) > 1e-4: continue
            h = sec.get(s, (0, 0, 0))
            res[n][(s, h[0], h[1], h[2], z)] += 1
    print("==", dwg)
    for n in sorted(res):
        print(" ", n, sorted(res[n].items(), key=lambda kv: -kv[1])[:6])
