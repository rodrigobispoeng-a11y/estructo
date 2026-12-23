"""Malha da laje na grelha, TQS × Estructo (VI.11e3h): em cada retângulo pedido, os trechos de cada linha de barras de laje
com a mesma seção (início, fim, b × h em cm), só nas linhas ou trechos que diferem; `--tudo` lista também as iguais.
Serve para ver o que o TQS faz junto de um furo ou de um capitel: onde a nervura para, que transversais põe e com que
seção. O TQS vem do FOR####M.GRE; o Estructo, da grelha com os critérios lidos do TQS. Só leitura.

A nervura T do Estructo sai com o b da alma média e a marca «T»; no .GRE, a seção com mesa (bf > 0) também.

Uso: QT_QPA_PLATFORM=offscreen python tools/bench/linhas_secoes_grelha_tqs.py <pasta TQS> <planta> x0,x1,y0,y1 [...]
     [--secoes-de-viga 1,2,3] [--criterio NOME=VALOR] [--tudo]
"""
from __future__ import annotations

import argparse
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

TOL = 0.006                              # m: o .GRE arredonda as coordenadas e as medidas do desenho a 0,5 cm


def trechos(barras) -> dict:
    """{(direção, coordenada): [[início, fim, seção]]} de [(ponto i, ponto j, seção)]; a barra inclinada fica de fora."""
    linhas = defaultdict(list)
    for a, b, sec in barras:
        k = 0 if abs(a[1] - b[1]) < 2e-4 else 1 if abs(a[0] - b[0]) < 2e-4 else None      # o .GRE arredonda a 0,1 mm
        if k is not None:
            linhas["xy"[k], round(a[1 - k], 3)].append([*sorted((a[k], b[k])), sec])
    saida = {}
    for chave, lista in linhas.items():
        juntos = []
        for t in sorted(lista):
            if juntos and juntos[-1][2] == t[2] and abs(juntos[-1][1] - t[0]) < 1e-3:
                juntos[-1][1] = t[1]
            else:
                juntos.append(list(t))
        saida[chave] = juntos
    return saida


def iguais(a, b) -> bool:
    return len(a) == len(b) and all(abs(p[0] - q[0]) < TOL and abs(p[1] - q[1]) < TOL and p[2] == q[2]
                                    for p, q in zip(a, b))


def comparar(tqs: dict, estructo: dict) -> list:
    """[(chave, trechos do TQS, trechos do Estructo)], com as linhas a até `TOL` uma da outra na mesma entrada."""
    saida, livres = [], dict(estructo)
    for chave in sorted(tqs):
        par = min((k for k in livres if k[0] == chave[0] and abs(k[1] - chave[1]) < TOL),
                  key=lambda k: abs(k[1] - chave[1]), default=None)
        saida.append((chave, tqs[chave], livres.pop(par) if par else []))
    return sorted(saida + [(k, [], v) for k, v in livres.items()], key=lambda s: s[0])


def _secao(b: float, h: float, mesa: bool) -> str:
    return f"{b * 100:.1f}x{h * 100:.0f}{'T' if mesa else ''}"


def _dentro(a, b, caixa) -> bool:
    x0, x1, y0, y1 = caixa
    return x0 <= (a[0] + b[0]) / 2 <= x1 and y0 <= (a[1] + b[1]) / 2 <= y1


def _do_estructo(snap, caixa) -> list:
    from estructo.analitico import contrato as ct
    secoes, saida = {s.id: s for s in snap.secoes}, []
    for b in snap.barras:
        if b.tipo != "grelha_laje":
            continue
        ni, nj, s = snap.no(b.no_i), snap.no(b.no_j), secoes[b.secao_id]
        if not _dentro((ni.x, ni.y), (nj.x, nj.y), caixa):
            continue
        m = dict(s.dimensoes)
        if s.forma == "T_nervura":
            larg = (m["bw_inferior"] + m["bw_superior"]) / 2
            ret = ct.id_da_nervura(m["largura"], m["bw_inferior"], m["bw_superior"], m["h"], m["capa"], m["intereixo"], True)
            nome = _secao(larg, m["h"], s.id != ret)
        else:
            nome = _secao(m.get("b", m.get("bw", 0.0)), m["h"], False)
        saida.append(((ni.x, ni.y), (nj.x, nj.y), nome))
    return saida


def _texto(lista) -> str:
    return "; ".join(f"{a:.3f}–{b:.3f} {s}" for a, b, s in lista) or "não tem"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("pasta")
    ap.add_argument("planta")
    ap.add_argument("caixas", nargs="+")
    ap.add_argument("--secoes-de-viga", default="1,2,3")
    ap.add_argument("--criterio", action="append", default=[])
    ap.add_argument("--tudo", action="store_true")
    a = ap.parse_args(argv)
    from PySide6.QtWidgets import QApplication
    _app = QApplication.instance() or QApplication([])          # noqa: F841
    from estructo.vigas import processamento as vp
    from tools.bench.diag_grelha_regiao import _projeto
    from tools.bench.gre_tqs_solver import ler

    nos, _m, secs, bars, _r, _c = ler(str(next((Path(a.pasta) / a.planta).glob("FOR*M.GRE"))))
    vigas = {int(v) for v in a.secoes_de_viga.split(",")}
    extra = {k: float(v) for k, v in (c.split("=") for c in a.criterio)}
    projeto, edificio = _projeto(a.pasta, extra)
    pav = next(p for p in edificio.pavimentos if p.nome.upper() == a.planta.upper())
    snap = vp.grelha_carregada(projeto, edificio, pav.id)
    for texto in a.caixas:
        caixa = tuple(float(v) for v in texto.split(","))
        do_tqs = [(nos[i], nos[j], _secao(secs[s][4], secs[s][3], secs[s][6] > 0)) for i, j, _mat, s in bars.values()
                  if s not in vigas and _dentro(nos[i], nos[j], caixa)]
        linhas = comparar(trechos(do_tqs), trechos(_do_estructo(snap, caixa)))
        diferentes = [q for q in linhas if not iguais(q[1], q[2])]
        print(f"##### {texto}: {len(linhas)} linhas, {len(diferentes)} diferentes")
        for (d, c), t, e in linhas if a.tudo else diferentes:
            print(f"  {d} {c:7.3f}  TQS       {_texto(t)}\n             Estructo  {_texto(e)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
