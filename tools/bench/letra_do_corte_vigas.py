"""Letras dos símbolos do corte encostadas em textos ou cruzadas por linhas no detalhe das vigas, numa obra já processada
(CAL.23, 25/12/2026).

    letra_do_corte_vigas.py <raiz> <estado.pkl>

`estado.pkl` como em `faces_sobre_textos_vigas.py`; lista cada letra a menos de 0,05 cm de papel de outro texto."""
import math
import pickle
import sys


def separacao(p, q):
    """Distância entre dois retângulos convexos (negativa: sobrepostos)."""
    d = -math.inf
    for r in (p, q):
        for (x0, y0), (x1, y1) in zip(r, r[1:] + r[:1]):
            n = math.hypot(x1 - x0, y1 - y0)
            ux, uy = (y1 - y0) / n, (x0 - x1) / n
            a, b = [x * ux + y * uy for x, y in p], [x * ux + y * uy for x, y in q]
            d = max(d, min(b) - max(a), min(a) - max(b))
    return d


def medir(raiz: str, estado: str) -> None:
    sys.path.insert(0, raiz)
    sys.setrecursionlimit(100000)
    from estructo.aplicacoes import viga_desenho as vd
    from estructo.desenho import colisao_textos as ct
    from estructo.desenho import fonte_romans as fr
    from estructo.vigas import armacao as am
    from estructo.vigas import processamento as vpr
    with open(estado, "rb") as f:
        pj, ed, r = pickle.load(f)
    vigas = {v.id: v for p in ed.pavimentos for v in getattr(p, "vigas", [])}
    m, n = vd.E / 100.0, 0
    for pg in r.vigas.values():
        for vid, vp in pg.vigas.items():
            res = vp.dimensionamento
            if res is None:
                continue
            try:
                doc = vd.documento(res, am.armar_viga(res, vpr.parametros_armacao(pj, ed, vigas[vid])), vp.nome)
            except Exception as e:  # noqa: BLE001   # a viga que não arma não tem desenho: fica registrada
                print(vp.nome, "sem desenho:", e)
                continue
            n += 1
            textos, linhas = ct.textos_e_linhas(doc, largura=fr.largura_do_texto)[:2]
            for i, (letra, ret, *_x) in enumerate(textos):
                if len(letra) != 1 or not letra.isalpha() or abs(ret[1][0] - ret[0][0]) > 1e-6:
                    continue
                lado = "baixo" if ret[0][1] < 0 else "cima"
                for j, (t, outro, *_y) in enumerate(textos):
                    if i != j and separacao(ret, outro) / m < 0.05:
                        print(vp.nome, letra, lado, "×", t, round(separacao(ret, outro) / m, 3))
                q = ct._encolher(ret, 0.0001 * vd.E)
                k = sum(any(ct._cruza(a, b, q[i], q[(i + 1) % 4]) for i in range(4)) for a, b in linhas)
                if k:
                    print(vp.nome, letra, lado, "×", k, "linhas")
    print(n, "vigas")


if __name__ == "__main__":
    medir(*sys.argv[1:3])
