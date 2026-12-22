"""Grelha de uma planta numa região: Estructo × .GRE/.RSX do TQS, barra a barra (VI.11y, 15/12/2026).

Monta o projeto como o `tools/validar_obra.py` (mesmos critérios do TQS), gera a grelha carregada da planta pedida e
lista, dentro do retângulo [x0, x1] × [y0, y1] (m, coordenadas da planta): os nós, as cargas concentradas e nodais, e
as barras que tocam esses nós com a força cortante (Fz) nas duas pontas num caso (tf). Ao lado, o mesmo do .GRE/.RSX
do TQS da planta (caso NC1 por padrão: todas as cargas). Serve para achar a carga que entra num ponto de uma viga
(ex.: Piso 2 da obra-padrão, V8 vão 1, o salto do cortante perto de y = 2,8).

Uso (na pasta do repositório; QT_QPA_PLATFORM=offscreen):
    python tools/bench/diag_grelha_regiao.py <pasta TQS> "Piso 2" 14.6 15.4 1.5 3.6 [--caso Permanente]
Os dados das obras ficam fora do repositório (só no /tmp ou no material privado).
"""
from __future__ import annotations

import argparse
import glob
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

TF = 9.80665


def _projeto(pasta: str, extra: dict | None = None):
    from pathlib import Path

    from estructo.modelo import Obra, Projeto
    from estructo.tqs import edificio_pasta as ep
    from tools.validar_obra import _fck_do_tqs
    fck_v, fck_p = _fck_do_tqs(pasta)
    lido = ep.ler_pasta(pasta)
    edificio, _av = ep.importar(lido, fck_v or 25.0, semente_ids=f"VI.10:{Path(pasta).name}",
                                fck_vigas_por_planta=True)
    if fck_p:
        edificio.fck_pilares = fck_p
    projeto = Projeto(obra=Obra("diagnóstico", autores=["Eng. Rodrigo"]), edificios=[edificio],
                      criterios=ep.criterios_do_tqs(lido, edificio))
    if extra:
        from estructo import criterios as cr
        from estructo.modelo import Criterio
        projeto.criterios = [c for c in projeto.criterios if c.chave not in extra]
        projeto.criterios += [Criterio(k, bool(v) if cr.POR_CHAVE[k].tipo == "sim/não" else v, "edifício",
                                       edificio.id) for k, v in extra.items()]
    return projeto, edificio


def estructo(pasta: str, planta: str, caixa, caso: str | None, extra: dict | None = None) -> None:
    from PySide6.QtWidgets import QApplication
    _app = QApplication.instance() or QApplication([])          # noqa: F841
    from estructo.analitico import grelha
    from estructo.vigas import processamento as vp
    projeto, edificio = _projeto(pasta, extra)
    pav = next(p for p in edificio.pavimentos if p.nome.strip().upper() == planta.strip().upper())
    snap = vp.grelha_carregada(projeto, edificio, pav.id)
    x0, x1, y0, y1 = caixa
    dentro = {n.id: n for n in snap.nos if x0 <= n.x <= x1 and y0 <= n.y <= y1}
    casos = [c.id for c in snap.casos]
    caso = caso or casos[0]
    print(f"Estructo, casos {casos}; caso {caso}")
    if caso == "todos":          # soma dos casos, para comparar com o NC1 do TQS (todas as cargas)
        from types import SimpleNamespace
        partes = [grelha.resolvido(snap, c) for c in casos]
        def _soma(dicts):
            out = {}
            for d in dicts:
                for k, v in d.items():
                    out[k] = [a + b for a, b in zip(out[k], v)] if k in out else list(v)
            return out
        res = SimpleNamespace(reacoes=_soma([r.reacoes for r in partes]), esforcos=_soma([r.esforcos for r in partes]))
    else:
        res = grelha.resolvido(snap, caso)
    for n in sorted(dentro.values(), key=lambda n: (n.x, n.y)):
        r = res.reacoes.get(n.id)
        print(f"  nó {n.id[:10]:10s} ({n.x:7.3f}; {n.y:7.3f})" + (f"  reação Fz {r[2] / TF:7.3f}" if r else ""))
    for c in snap.cargas_concentradas:
        if c.caso == caso:
            b = next((b for b in snap.barras if b.id == c.barra_id), None)
            if b is not None and (b.no_i in dentro or b.no_j in dentro):
                print(f"  carga concentrada na barra {b.id[:10]} a {c.posicao:.3f}: Fz {c.forca[2] / TF:7.3f} tf")
    for c in snap.cargas:            # VI.11z11: as cargas distribuídas nas barras da região (tf/m)
        if c.caso == caso:
            b = next((b for b in snap.barras if b.id == c.barra_id), None)
            if b is not None and (b.no_i in dentro or b.no_j in dentro):
                ni, nj = snap.no(b.no_i), snap.no(b.no_j)
                print(f"  carga distribuída na barra ({ni.x:7.3f}; {ni.y:7.3f}) → ({nj.x:7.3f}; {nj.y:7.3f}):"
                      f" q {c.q[2] / TF:7.4f} tf/m" + (f" trecho {c.trecho}" if getattr(c, "trecho", None) else ""))
    for c in snap.cargas_nodais:
        if c.caso == caso and c.no in dentro:
            print(f"  carga nodal no nó {c.no[:10]}: Fz {c.forca[2] / TF:7.3f} tf")
    for b in snap.barras:
        if b.no_i in dentro or b.no_j in dentro:
            ni, nj = snap.no(b.no_i), snap.no(b.no_j)
            e = res.esforcos.get(b.id)
            fz = (f"Fz i {e[2] / TF:7.3f}  j {e[8] / TF:7.3f}  Mx i {e[3] / TF:7.3f}  My i {e[4] / TF:7.3f}  j {e[10] / TF:7.3f}"
                  if e else "(sem esforço)")
            print(f"  barra {b.tipo:12s} ({ni.x:7.3f}; {ni.y:7.3f}) → ({nj.x:7.3f}; {nj.y:7.3f})  {fz}")


def tqs(pasta: str, planta: str, caixa, caso: str) -> None:
    from estructo.tqs import rsx_grelha as rg
    rsx = sorted(glob.glob(os.path.join(pasta, planta, "FOR*M.RSX")))
    if not rsx:
        print("TQS: sem FOR*M.RSX na planta")
        return
    g = rg.ler_grelha_tqs(rsx[0])
    t = g.topologia
    x0, x1, y0, y1 = caixa
    dentro = {k: v for k, v in t.nos.items() if x0 <= v[0] <= x1 and y0 <= v[1] <= y1}
    print(f"TQS {os.path.basename(rsx[0])}, caso {caso}")
    for k, (x, y) in sorted(dentro.items(), key=lambda kv: kv[1]):
        r = f"  reação Fz {g.reacao_do_no(k, caso).fz:7.3f}" if k in t.apoios else ""
        print(f"  nó {k:5d} ({x:7.3f}; {y:7.3f}){r}")
    for b in t.barras.values():
        if b.no_i in dentro or b.no_f in dentro:
            e = g.esforcos_da_barra(b.id, caso)
            pi, pf = t.nos[b.no_i], t.nos[b.no_f]
            print(f"  barra {b.id:5d} seção {b.secao:3d} ({pi[0]:7.3f}; {pi[1]:7.3f}) → ({pf[0]:7.3f}; {pf[1]:7.3f})"
                  f"  Fz i {e.fz_i:7.3f}  f {e.fz_f:7.3f}  Mx i {e.mx_i:7.3f}  My i {e.my_i:7.3f}  f {e.my_f:7.3f}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("pasta")
    ap.add_argument("planta")
    ap.add_argument("caixa", nargs=4, type=float, metavar=("X0", "X1", "Y0", "Y1"))
    ap.add_argument("--caso", default=None, help="caso do Estructo (padrão: o primeiro; «todos» soma os casos, como o NC1)")
    ap.add_argument("--caso-tqs", default="NC1")
    ap.add_argument("--so-tqs", action="store_true")
    ap.add_argument("--criterio", action="append", default=[], metavar="NOME=VALOR")
    a = ap.parse_args()
    tqs(a.pasta, a.planta, a.caixa, a.caso_tqs)
    if not a.so_tqs:
        extra = {k: float(v) for k, v in (c.split("=", 1) for c in a.criterio)}
        estructo(a.pasta, a.planta, a.caixa, a.caso, extra)


if __name__ == "__main__":
    main()
