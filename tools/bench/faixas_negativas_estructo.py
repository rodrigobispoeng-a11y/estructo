"""Faixas do negativo de continuidade do Estructo × FAN do TQS, apoio a apoio (D-2468). Para cada apoio imprime as
faixas das duas grelhas e, na linha de cada faixa do TQS, o As necessário do Estructo no meio dela.

Uso: python tools/bench/faixas_negativas_estructo.py <pasta TQS> <faixas.csv> <planta> [--criterio NOME=VALOR ...]
     (mesmos argumentos do camadas_lajes_tqs.py, que monta o projeto; faixas.csv: leitor das FAP/FAN)
"""
from __future__ import annotations

import contextlib
import csv
import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

G = 9.80665


def main(argv=None) -> int:
    args = list(argv or sys.argv[1:])
    import camadas_lajes_tqs as base
    from estructo.lajes import processamento as pl
    guardado, original = [], pl.processar_pavimento

    def processar(*a, **k):
        guardado.append(original(*a, **k))
        return guardado[-1]

    pl.processar_pavimento = processar
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            base.main(args)
    finally:
        pl.processar_pavimento = original
    res = guardado[-1]
    tqs: dict = {}
    with open(args[1], encoding="utf-8-sig") as arq:
        for r in csv.DictReader(arq, delimiter=";"):
            if r["planta"] == args[2] and r["sinal"] == "-" and len(r["lajes"].split()) == 2:
                em_x = r["dir"].upper() == "X"
                t = float(r["y_meio" if em_x else "x_meio"]) / 100
                tqs.setdefault((frozenset(r["lajes"].split()), r["dir"].lower()), []).append(
                    (t - float(r["largura"]) / 200, t + float(r["largura"]) / 200, -float(r["Mk"]) * G * float(r["gama"]),
                     float(r["As_cm2_m"])))
    for lp in sorted(res.lajes.values(), key=lambda x: x.nome):
        for lado, ap in sorted(lp.momentos.apoios.items() if lp.momentos else ()):
            nomes, d = frozenset((lp.nome, lp.painel.apoios[lado].vizinha)), lado[0]
            cam = next(c for c in lp.dimensionamento.camadas if c.lado == lado and c.papel == pl.dm.NEGATIVA_CONTINUIDADE)
            print(f"{' '.join(sorted(nomes))} {d}  limite do comprimento {ap.c_lim:.2f} m; {ap.motivo}")
            for z in ap.faixas:
                a, b = z.linhas[0], z.linhas[-1]
                print(f"   calculada {a.coord - a.largura / 2:6.2f}..{b.coord + b.largura / 2:5.2f} {z.tipo:6} Md {z.md:6.3f}  C "
                      + " ".join(f"{f.comprimento:.2f}" for f in z.linhas))
            trechos = ap.trechos()
            for lado_, _ls, t0, t1 in trechos:
                c = ap.lados.get(lado_, cam)
                print(f"   detalhada {t0:6.2f}..{t1:5.2f} As {c.as_necessaria:.3f} ø{c.bitola:g} c/{c.espacamento * 100:.1f} = "
                      f"{c.as_efetiva:.3f}")
            for t0, t1, md, as_ in sorted(tqs.get((nomes, d), ())):
                meio = (t0 + t1) / 2
                z = min(ap.faixas, key=lambda q: min(abs(f.coord - meio) for f in q.linhas))
                lado_ = next((n for n, _ls, a, b in trechos if a <= meio <= b), "")
                c = ap.lados.get(lado_, cam)
                print(f"   TQS       {t0:6.2f}..{t1:5.2f} Md {md:6.3f} × {z.md:6.3f} ({(z.md / md - 1) * 100:+5.1f} %)  As {as_:.3f} × "
                      f"{c.as_necessaria:.3f} ({(c.as_necessaria / as_ - 1) * 100:+5.1f} %)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
