"""Faixas de cisalhamento das lajes: FOR####.FAT do TQS × estribos do Estructo, no modelo-padrão de lajes (D-2610).

Uso: python tools/bench/cisalhamento_lajes_tqs.py <FOR0003.FAT> [--uni | --uni-furo | --geometria] [--pavimento 1]

Formato em `docs/inventario/TQS-LAJES-FAT.md`. O TQS lista os trechos em que V > VRd1, um por barra da grelha; o arquivo do lote
não traz o Asw. As coordenadas do .FAT são as do modelo, em cm.
"""
from __future__ import annotations

import argparse
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

KN_POR_TF = 9.80665


def ler_fat(dados: bytes) -> list[dict]:
    """[{x, y, comprimento, largura (cm), angulo (°), vk (tf/m)}] das faixas gravadas (as vazias têm −1 em tudo)."""
    saida, o = [], 4
    while o + 24 <= len(dados):
        x, y, comp, larg, ang = struct.unpack_from("<5f", dados, o)
        vk = struct.unpack_from("<f", dados, o - 4)[0]
        if (struct.unpack_from("<i", dados, o + 20)[0] == -1 and ang in (0.0, 90.0, 180.0, 270.0) and 1.0 <= larg <= 1000.0
                and 1.0 <= comp <= 5000.0 and 0.1 < vk < 1000.0 and abs(x) < 1e5 and abs(y) < 1e5):
            saida.append({"x": x, "y": y, "comprimento": comp, "largura": larg, "angulo": ang, "vk": vk})
            o += 24
        else:
            o += 1
    return saida


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("fat")
    ap.add_argument("--uni", action="store_true")
    ap.add_argument("--uni-furo", action="store_true")
    ap.add_argument("--geometria", action="store_true", help="o modelo-padrão de geometria especial, com capitéis (D-2613)")
    ap.add_argument("--pavimento", type=int, default=1)
    a = ap.parse_args(argv)
    from estructo.lajes import processamento as pl
    from tools.obra_padrao_lajes_tqs import projeto_lajes
    if a.geometria:
        from estructo.lajes import trelicada as tl
        from tools.obra_padrao_geo_tqs import projeto_geometria
        proj, negativo = projeto_geometria(), tl.negativo
        # o negativo das bordas não cabe com os critérios padrão e pararia a laje; aqui só interessa o cortante
        tl.negativo = lambda painel, lado, d, m, *r, **k: negativo(painel, lado, d, min(m, 1.0), *r, **k)
    else:
        proj = projeto_lajes(a.uni, uni_furo=a.uni_furo)
    ed = proj.edificios[0]
    lajes = pl.processar_pavimento(proj, ed, ed.pavimentos[a.pavimento].id).lajes.values()
    nossos = [(lp.nome, d, n, e) for lp in lajes if lp.nervurada is not None for d in ("x", "y")
              for n in lp.nervurada.nervuras[d] for e in n.estribos]
    usados = set()
    print("dir  linha(m)  TQS de–até (m)   VSd TQS | laje  de–até (m)     VSd   s(cm)")
    for f in sorted(ler_fat(Path(a.fat).read_bytes()), key=lambda q: (q["angulo"], q["y"], q["x"])):
        d = "x" if f["angulo"] in (0.0, 180.0) else "y"
        u, c = (f["x"], f["y"]) if d == "x" else (f["y"], f["x"])
        sinal = -1 if f["angulo"] >= 180.0 else 1
        u0, u1 = sorted((u / 100, (u + sinal * f["comprimento"]) / 100))
        vsd = 1.4 * f["vk"] * f["largura"] / 100 * KN_POR_TF
        texto = f"{d}  {c / 100:8.3f}  {u0:6.2f} – {u1:5.2f}  {vsd:7.2f}  | "
        nosso = next(((i, q) for i, q in enumerate(nossos) if q[1] == d and abs(q[2].coord - c / 100) < 0.01 and
                      min(q[3].inicio, q[3].fim) < u1 and max(q[3].inicio, q[3].fim) > u0), None)
        if nosso is None:
            print(texto + "sem estribo")
            continue
        usados.add(nosso[0])
        nome, _d, _n, e = nosso[1]
        v0, v1 = sorted((e.inicio, e.fim))
        print(texto + f"{nome}  {v0:6.2f} – {v1:5.2f}  {e.vsd:7.2f}  C/{e.s * 100:.0f}")
    for i, (nome, d, n, e) in enumerate(nossos):
        if i not in usados:
            print(f"só no Estructo: {nome} {d} {n.coord:.3f}  {e.inicio:.2f} a {e.fim:.2f}  VSd {e.vsd:.2f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
