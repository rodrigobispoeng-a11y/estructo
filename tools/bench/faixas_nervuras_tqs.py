"""Confere a regra das faixas positivas das nervuras em T da bidirecional do TQS (D-2690): em cada faixa do FAP, o momento de cada nervura
dela, gravado no próprio arquivo, e M̄ = maior(%M1·Mmáx; média com o menor valor `piso`), ao lado do Mk da faixa. Só leitura.

Uso: python tools/bench/faixas_nervuras_tqs.py <FOR####.FAP> [--pm1 0.80] [--piso-x 7.611] [--piso-y 7.603] [--registros]
     --registros lista todas as faixas do arquivo (serve também para o .FAN)

Registros de 282 bytes. O primeiro de cada bloco traz γf (double) em +36; os seguintes, da mesma laje, vêm a cada 282 bytes até o próximo.
+8 int16 laje, +86 float Mk, +90 cinco floats x, y, comprimento, largura (cm) e ângulo, +114 float As (cm²), doubles b +270, d +278,
bf +286 e hf +294 (cm). Com b ≤ 0 o registro é uma nervura da faixa, com o Mk dela, em tf·m por metro de `B_NERVURA`.
"""
from __future__ import annotations

import argparse
import struct
from pathlib import Path

PASSO = 282
B_NERVURA = 0.1605                      # m: a largura média da alma 12,55/19,55 × 30 dos modelos-padrão
KNM = B_NERVURA * 1.4 * 9.80665         # tf·m/m característico → kN·m de cálculo por nervura
GAMAS = {round(1.4 * (1 + 0.05 * k), 4) for k in range(10)}


def _inicios(dados: bytes) -> list[int]:
    saida = []
    for b in range(0, len(dados) - 120, 2):
        g = struct.unpack_from("<d", dados, b + 36)[0]
        if not 1.39 <= g <= 2.1 or round(g, 4) not in GAMAS:
            continue
        x, y, c, larg, ang = struct.unpack_from("<5f", dados, b + 90)
        if (c == larg == -1) or (0 < c < 1e5 and 0 < larg < 1e5 and -361 < ang < 361 and abs(x) < 1e6 and abs(y) < 1e6):
            saida.append(b)
    return saida


def registros(dados: bytes) -> list[dict]:
    """[{laje, mk, x, y, comp, larg, ang, as_, b, d, bf, hf}] de todas as faixas e nervuras, com os vazios (−1) fora."""
    inicios, saida = _inicios(dados), []
    for i, a in enumerate(inicios):
        fim = inicios[i + 1] if i + 1 < len(inicios) else len(dados)
        for o in range(a, len(dados) - 309, PASSO):
            if o != a and o + 310 > fim:
                break
            x, y, comp, larg, ang = struct.unpack_from("<5f", dados, o + 90)
            if comp > 0 and larg > 0:
                b, d, bf, hf = struct.unpack_from("<4d", dados, o + 270)
                saida.append({"laje": struct.unpack_from("<h", dados, a + 8)[0], "mk": struct.unpack_from("<f", dados, o + 86)[0],
                              "x": x, "y": y, "comp": comp, "larg": larg, "ang": ang,
                              "as_": struct.unpack_from("<f", dados, o + 114)[0], "b": b, "d": d, "bf": bf, "hf": hf})
    return saida


def faixas_t(regs: list[dict]) -> list[tuple[dict, str, list[float]]]:
    """[(faixa em T, direção, Md de cada nervura dela em kN·m)]."""
    saida = []
    for r in regs:
        if not r["bf"] > r["b"] > 0:
            continue
        u, t = ("x", "y") if round(r["ang"]) % 180 == 0 else ("y", "x")
        ms = [q["mk"] * KNM for q in regs if q["b"] <= 0 and q["laje"] == r["laje"] and q["ang"] == r["ang"] and q["larg"] < 17
              and abs(q[t] - r[t]) <= r["larg"] / 2 and q[u] >= r[u] - 1 and q[u] + q["comp"] <= r[u] + r["comp"] + 1]
        if ms:
            saida.append((r, u, ms))
    return saida


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("arquivo")
    ap.add_argument("--pm1", type=float, default=0.80)
    ap.add_argument("--piso-x", type=float, default=7.611)
    ap.add_argument("--piso-y", type=float, default=7.603)
    ap.add_argument("--registros", action="store_true")
    a = ap.parse_args(argv)
    regs = registros(Path(a.arquivo).read_bytes())
    if a.registros:
        for r in regs:
            print("L{laje} x{x:.1f} y{y:.1f} comp {comp:.1f} larg {larg:.1f} {ang:.0f}° Mk {mk:.4f} As {as_:.4f} b {b:.2f} d {d:.2f} bf {bf:.1f}"
                  .format(**r))
        return 0
    print("laje dir  linha(cm) nervuras  Mmáx   média    M̄ regra  M̄ TQS   dif.")
    for r, u, ms in faixas_t(regs):
        media = sum(max(m, a.piso_x if u == "x" else a.piso_y) for m in ms) / len(ms)
        regra, tqs = max(a.pm1 * max(ms), media), r["mk"] * KNM
        print(f"L{r['laje']} {u} {r['y' if u == 'x' else 'x']:9.1f} {len(ms):5d} {max(ms):9.3f} {media:8.3f} {regra:8.3f} {tqs:8.3f} "
              f"{100 * (regra / tqs - 1):+.2f} %")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
