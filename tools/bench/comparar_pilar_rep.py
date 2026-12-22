"""PL.9: o relatório de pilares do Estructo contra o PILAR.REP do TQS (formato em docs/inventario/TQS-PILAR-REP.md).

comparar_pilar_rep.py <PILAR.REP> <global guardado por capturar_pl8.py .pkl>

Por lance, do topo para a base: σ, λ, a maior VSd/Vc e a maior VSd/VRd2. Só leitura; a saída tem dados do TQS (nunca o
repositório)."""
import gzip
import os
import pickle
import statistics as st
import sys
import xml.etree.ElementTree as ET


def _nome(e):
    return e.tag.rsplit("}", 1)[-1]


def ler_no(e) -> dict:
    """Os pares chave/valor de um nó da árvore; nó filho vira dicionário."""
    saida = {}
    for data in (x for x in e if _nome(x) == "data"):
        if any(_nome(x) == "data" for x in data):
            saida.update(ler_no(data))
            continue
        for kv in data:
            campos = {_nome(c): c for c in kv}
            v = campos["Value"]
            saida[campos["Key"].text] = ler_no(v) if any(_nome(x) == "data" for x in v) else v.text
    return saida


def ler_rep(caminho: str) -> dict:
    with gzip.open(caminho) as f:
        return ler_no(ET.fromstring(f.read()))


def lista(no: dict, prefixo: str) -> list[dict]:
    return [v for k, v in no.items() if k.startswith(prefixo + "[")]


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    sys.setrecursionlimit(20000)
    from estructo import relatorios_pilares_tqs as rpt
    from estructo import relatorios_resultados as rr
    tqs = {c["NAME"]: c for c in lista(ler_rep(sys.argv[1]), "COLUMN")}
    with open(sys.argv[2], "rb") as f:
        proj, r = pickle.load(f)
    ctx = rr.Contexto(proj.edificios[0], r, projeto=proj)
    razoes = {}
    print("pilar lance   σ TQS/Est (kgf/cm²)    λx,λy TQS / Est      VSd/Vc % TQS x,y / Est x,y")
    for p in sorted(proj.edificios[0].pilares, key=lambda p: rpt.chave_natural(p.nome)):
        vaos = sorted(lista(tqs[p.nome], "SPAN"), key=lambda s: -int(s["INDEX"]))
        for s, la in zip(vaos, sorted(ctx.lances(p.id), key=lambda x: -x.numero)):
            sig_t, sig_e = float(s["TENSAOCALC"]) / 0.0980665, rpt.sigma_e_nu(ctx, p.id, la)[0] / 98.0665
            lam = next(((float(c["SLENDER_LAMBDAx"]), float(c["SLENDER_LAMBDAy"]))
                        for c in lista(s, "INTERNALFORCES_CASE") if "SLENDER_LAMBDAx" in c), (0, 0))
            corte = [max(abs(float(c[f"NORMAL{e}_VU"])) / float(c[f"NORMAL{e}_VC"]) for c in lista(s, "CORTE_CASE")
                         if float(c[f"NORMAL{e}_VC"])) for e in "XY"]
            vx, vy = rpt._vsd_vc(ctx, p.id, la.numero)
            ex, ey = la.esbeltez if la.esbeltez else (0, 0)
            razoes.setdefault("σ", []).append(sig_e / sig_t)
            for a, b, k in ((ex, lam[0], "λx"), (ey, lam[1], "λy"), (vx or 0, corte[0], "Vx"), (vy or 0, corte[1], "Vy")):
                if b:
                    razoes.setdefault(k, []).append(a / b)
            print(f"{p.nome:>5}{s['INDEX']:>5}{sig_t:>10.1f}{sig_e:>8.1f}   {lam[0]:>6.0f}{lam[1]:>5.0f} /{ex:>5.0f}{ey:>5.0f}"
                  f"   {corte[0] * 100:>7.1f}{corte[1] * 100:>7.1f} /{(vx or 0) * 100:>7.1f}{(vy or 0) * 100:>7.1f}")
    for k, v in razoes.items():
        print(f"{k}: Estructo/TQS mediana {st.median(v):.3f}, de {min(v):.3f} a {max(v):.3f} em {len(v)} lances")
