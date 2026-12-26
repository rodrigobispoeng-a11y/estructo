"""As′ dos apoios com armadura dupla × barras de baixo detalhadas (VI.11d2s7, D-2621, 23/12/2026).

Rearma as vigas do pickle do `diag_vigas_obra.py` com e sem o critério `vigas_comprimida_do_apoio_embaixo` (segundos,
sem refazer grelha e pórtico) e lista, em cada apoio com armadura dupla, a As′ pedida e a menor área de baixo ancorada
nas faces, e o peso de aço das vigas nos dois casos.

Uso (na pasta do repositório; QT_QPA_PLATFORM=offscreen):
    python tools/bench/comprimida_no_apoio.py /tmp/vigas.pkl <pasta TQS> [--lista] [--dxf=<pasta de saída>:<planta>:<viga>]
`--dxf`: grava antes.dxf e depois.dxf do desenho da viga (`render_dxf_lado_a_lado.py` faz o PNG).
Os dados das obras ficam fora do repositório.
"""
from __future__ import annotations

import os
import pickle
import sys
from dataclasses import replace
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


def main() -> None:
    from estructo.modelo import Obra, Projeto
    from estructo.tqs import edificio_pasta as ep
    from estructo.vigas import armacao as am
    from estructo.vigas import processamento as vpr
    arquivo, pasta = [a for a in sys.argv[1:] if not a.startswith("--")][:2]
    with open(arquivo, "rb") as fh:
        dados = pickle.load(fh)
    lido = ep.ler_pasta(pasta)
    edificio, _av = ep.importar(lido, 25.0, semente_ids=f"VI.10:{Path(pasta).name}", fck_vigas_por_planta=True)
    projeto = Projeto(obra=Obra("diagnóstico", autores=["Eng. Rodrigo"]), edificios=[edificio],
                      criterios=ep.criterios_do_tqs(lido, edificio))
    pedido = next((a[6:].rsplit(":", 2) for a in sys.argv if a.startswith("--dxf=")), None)
    tot = {False: [0, 0, 0.0, 0], True: [0, 0, 0.0, 0]}      # apoios com As′, cobertos, kg, vigas com erro
    mudam = []
    for pav in edificio.pavimentos:
        for vp in dados.get(pav.nome.strip().upper(), {}).values():
            res = vp.dimensionamento
            if res is None:
                continue
            par = vpr.parametros_armacao(projeto, edificio, type("V", (), {"id": vp.viga_id})())
            linhas, pesos = {}, {}
            for sim in (False, True):
                try:
                    arm = am.armar_viga(res, replace(par, comprimida_do_apoio=sim))
                except ValueError as e:
                    tot[sim][3] += 1
                    print(f"{pav.nome} {vp.nome} ({'sim' if sim else 'não'}): {e}")
                    continue
                if pedido and (pav.nome, vp.nome) == tuple(pedido[1:]):
                    from estructo.aplicacoes import viga_desenho as vd
                    from estructo.desenho import dxf_documento as dx
                    dx.exportar(vd.documento(res, arm), Path(pedido[0]) / f"{'depois' if sim else 'antes'}.dxf")
                pesos[sim] = am.massa_kg(arm)
                tot[sim][2] += pesos[sim]
                pv = res.parametros
                for s in res.flexao:
                    if not s.rotulo.startswith("Apoio ") or not s.resultado.armadura_dupla:
                        continue
                    ap = next(a for a in res.entrada.apoios if f"Apoio {a.nome}" == s.rotulo)
                    faces = [x for x, v in ((ap.s0, any(v.apoio_dir is ap for v in res.entrada.vaos)),
                                            (ap.s1, any(v.apoio_esq is ap for v in res.entrada.vaos))) if v]
                    tem = min(am.area_de_baixo_no_ponto(arm.barras, x, lambda f: am.lb_cm(pv.fck, f, pv.fyk, True, pv.crit)
                                                        / 100.0) for x in faces)
                    pede = max(s.resultado.as_comp, s.as_comp_vao or 0.0)
                    tot[sim][0] += 1
                    tot[sim][1] += tem >= pede - 0.005
                    linhas.setdefault(s.rotulo, [pede]).append(tem)
            if len(pesos) == 2 and abs(pesos[True] - pesos[False]) > 0.05:
                mudam.append((pav.nome, vp.nome, pesos))
            if "--lista" in sys.argv:
                for r, (pede, *tem) in linhas.items():
                    print(f"{pav.nome:12s} {vp.nome:4s} {r:12s} As′ {pede:6.2f}  embaixo antes/depois "
                          + " / ".join(f"{x:6.2f}" for x in tem))
    for sim, (n, ok, kg, erros) in tot.items():
        print(f"critério {'sim' if sim else 'não'}: {ok} de {n} apoios cobertos; aço das vigas {kg:.0f} kg; erros {erros}")
    print(f"{len(mudam)} vigas mudam: " + "; ".join(f"{p} {v} {k[False]:.0f}→{k[True]:.0f} kg" for p, v, k in mudam))


if __name__ == "__main__":
    main()
