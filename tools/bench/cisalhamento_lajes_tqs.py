"""Faixas de cisalhamento das lajes: FOR####.FAT do TQS × estribos do Estructo, no modelo-padrão de lajes (D-2610).

Uso: python tools/bench/cisalhamento_lajes_tqs.py <FOR0003.FAT> [--uni | --uni-furo | --geometria | --shaft] [--pavimento 1]

Formato em `docs/inventario/TQS-LAJES-FAT.md`. O TQS lista os trechos em que V > VRd1, um por barra da grelha; o arquivo do lote
não traz o Asw. As coordenadas do .FAT são as do modelo, em cm.
"""
from __future__ import annotations

import argparse
import re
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


def ler_fet(dados: bytes) -> list[dict]:
    """[{x, y (cm), bitola (mm), s (cm), ramos, largura, altura (cm), quantidade}] do FOR####.FET, na ordem do .FAT (D-2548)."""
    saida = []
    for m in re.finditer(rb"ES[AB][RT]\d{4}I", dados):
        o = m.start()
        phi, s, x, y = struct.unpack_from("<4f", dados, o - 96)
        ramos, b, h = struct.unpack_from("<3f", dados, o - 40)
        saida.append({"x": x, "y": y, "bitola": round(phi, 1), "s": s, "ramos": int(ramos), "largura": b, "altura": h,
                      "quantidade": struct.unpack_from("<h", dados, o - 108)[0]})
    return saida


def _do_shaft(faixas: list[dict], lajes) -> int:
    """Os trechos do .FAT que nenhum estribo junto do shaft cobre (linha dentro da faixa armada, trecho a até 5 cm) e a conta."""
    conjuntos = [(fe.direcao, fe.coords[0], fe.faixa, *sorted((fe.estribo.inicio, fe.estribo.fim)))
                 for lp in lajes for fe in lp.estribos_do_shaft]
    print("trechos do TQS sem estribo aqui:\ndir  linha(m)  de–até (m)     b(cm)  VSd TQS")
    cobertos = 0
    for f in faixas:
        d = "x" if f["angulo"] in (0.0, 180.0) else "y"
        u, c = (f["x"], f["y"]) if d == "x" else (f["y"], f["x"])
        u0, u1 = sorted((u / 100, (u + (-1 if f["angulo"] >= 180.0 else 1) * f["comprimento"]) / 100))
        if any(q == d and abs(k - c / 100) < b / 2 + f["largura"] / 200 - 0.004 and i - 0.05 < u1 and j + 0.05 > u0
               for q, k, b, i, j in conjuntos):
            cobertos += 1
            continue
        vsd = 1.4 * f["vk"] * f["largura"] / 100 * KN_POR_TF
        print(f"{d}  {c / 100:8.3f}  {u0:6.2f} – {u1:5.2f}  {f['largura']:5.1f}  {vsd:7.2f}")
    print(f"cobertos {cobertos} de {len(faixas)}; avisos de cortante: "
          f"{sum('VRd1' in t for lp in lajes for t in lp.avisos)}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("fat")
    ap.add_argument("--uni", action="store_true")
    ap.add_argument("--uni-furo", action="store_true")
    ap.add_argument("--geometria", action="store_true", help="o modelo-padrão de geometria especial, com capitéis (D-2613)")
    ap.add_argument("--shaft", action="store_true", help="a treliçada com shafts, EST-OP-TRE-SHAFT (CT.10, D-2546)")
    ap.add_argument("--pavimento", type=int, default=1)
    a = ap.parse_args(argv)
    from estructo.lajes import processamento as pl
    from tools.obra_padrao_lajes_tqs import projeto_lajes
    if a.shaft:
        from tools.sonda_trelicada_shaft_tqs import projeto
        from estructo.lajes.estribos_do_shaft import POR_TRECHO
        from estructo.modelo import Criterio
        proj = projeto()
        proj.criterios.append(Criterio("lajes_trelicada_estribo_arranjo", POR_TRECHO, "edifício", proj.edificios[0].id))      # D-2549
    elif a.geometria:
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
    if a.shaft:
        return _do_shaft(ler_fat(Path(a.fat).read_bytes()), lajes)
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
